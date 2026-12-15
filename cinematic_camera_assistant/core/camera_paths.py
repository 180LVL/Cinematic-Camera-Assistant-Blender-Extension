"""Camera path tools: follow a curve, A->B pose moves, 360° spin sets and
collision avoidance. All of them key the add-on's own rig controls."""

import json
import math

import bpy
from mathutils import Matrix, Vector
from mathutils.geometry import interpolate_bezier

from . import animation, compat, rig as rigmod, scene_org

GUARD_FLAG = "cca_collision_guard"


class PathError(Exception):
    pass


def _ease(t, mode):
    t = min(1.0, max(0.0, t))
    if mode == 'EASE':
        return t * t * (3.0 - 2.0 * t)
    if mode == 'EASE_IN':
        return t * t
    if mode == 'EASE_OUT':
        return 1.0 - (1.0 - t) * (1.0 - t)
    return t


def _parts(cam):
    parts = rigmod.parts_for_camera(cam)
    if parts is None:
        raise PathError("The active camera is not a Cinematic rig. Generate or convert a camera first.")
    return parts


def _key_linear(obj, data_path, index, frames_values):
    for f, v in frames_values:
        if index is None:
            setattr(obj, data_path, v)
            obj.keyframe_insert(data_path=data_path, frame=f)
        else:
            obj.path_resolve(data_path)[index] = v
            obj.keyframe_insert(data_path=data_path, index=index, frame=f)
    fc = compat.find_fcurve(obj, data_path, 0 if index is None else index)
    if fc is not None:
        lo, hi = frames_values[0][0], frames_values[-1][0]
        for kp in fc.keyframe_points:
            if lo - 1e-3 <= kp.co.x <= hi + 1e-3:
                kp.interpolation = 'LINEAR'
        fc.update()
    return fc


def _start_for_mode(parts, cam, mode, start):
    if mode != 'EXTEND':
        return start
    lasts = [compat.last_key_frame(o) for o in (parts['BASE'], parts['PIVOT'], parts['AIM'], cam.data)]
    lasts = [f for f in lasts if f is not None]
    return int(math.ceil(max(lasts))) if lasts else start


def _prepare(obj, path, axes, mode, name):
    animation._prepare_channels(obj, [(path, i) for i in axes], mode, name)


# ---------------------------------------------------------------------------
# Curve path
# ---------------------------------------------------------------------------

def curve_points(context, obj, samples_per_segment=24):
    """World-space polyline of the first spline of a curve object."""
    if obj is None or obj.type != 'CURVE' or not obj.data.splines:
        raise PathError("Choose a curve object for the camera path.")
    mw = obj.matrix_world
    sp = obj.data.splines[0]
    pts = []
    if sp.type == 'BEZIER':
        bps = list(sp.bezier_points)
        pairs = list(zip(bps[:-1], bps[1:]))
        if sp.use_cyclic_u and len(bps) > 1:
            pairs.append((bps[-1], bps[0]))
        for a, b in pairs:
            seg = interpolate_bezier(a.co, a.handle_right, b.handle_left, b.co, samples_per_segment + 1)
            pts.extend(seg if not pts else seg[1:])
        if len(bps) == 1:
            pts = [bps[0].co.copy()]
    elif sp.type == 'POLY':
        pts = [Vector(p.co[:3]) for p in sp.points]
        if sp.use_cyclic_u and pts:
            pts.append(pts[0].copy())
    else:  # NURBS: use the evaluated geometry
        dg = context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        try:
            pts = [v.co.copy() for v in me.vertices]
        finally:
            ev.to_mesh_clear()
        mw = Matrix.Identity(4) if not pts else mw
    pts = [mw @ Vector(p) for p in pts]
    if len(pts) < 2:
        raise PathError("The curve needs at least two points.")
    return pts


def resample(pts, n):
    lengths = [0.0]
    for a, b in zip(pts[:-1], pts[1:]):
        lengths.append(lengths[-1] + (b - a).length)
    total = lengths[-1]
    if total <= 1e-9:
        raise PathError("The curve has zero length.")
    out = []
    j = 0
    for k in range(n):
        s = total * k / (n - 1)
        while j < len(lengths) - 2 and lengths[j + 1] < s:
            j += 1
        seg = lengths[j + 1] - lengths[j]
        t = 0.0 if seg <= 1e-12 else (s - lengths[j]) / seg
        out.append(pts[j].lerp(pts[j + 1], t))
    return out, total


def arc_point(pts, lengths, total, frac):
    s = total * min(1.0, max(0.0, frac))
    lo, hi = 0, len(lengths) - 1
    while lo < hi - 1:
        mid = (lo + hi) // 2
        if lengths[mid] <= s:
            lo = mid
        else:
            hi = mid
    seg = lengths[hi] - lengths[lo]
    t = 0.0 if seg <= 1e-12 else (s - lengths[lo]) / seg
    return pts[lo].lerp(pts[hi], t)


def create_path_curve(context, cam, info, arc_deg=120.0):
    """An editable Bezier arc starting at the camera and swinging around the subject."""
    scene = context.scene
    c = info.center
    p0 = cam.matrix_world.translation.copy()
    rel = p0 - c
    radius = Vector((rel.x, rel.y, 0.0)).length
    if radius < 1e-4:
        raise PathError("The camera is directly above the subject; move it sideways first.")
    a0 = math.atan2(rel.y, rel.x)
    n = 4
    cu = bpy.data.curves.new(scene_org.unique_name(f"PATH_Edit_{cam.name}", bpy.data.curves), 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(n - 1)
    for k, bp in enumerate(sp.bezier_points):
        a = a0 + math.radians(arc_deg) * k / (n - 1)
        bp.co = Vector((c.x + radius * math.cos(a), c.y + radius * math.sin(a), p0.z))
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    obj = bpy.data.objects.new(scene_org.unique_name(f"PATH_Edit_{cam.name}"), cu)
    scene_org.tag(obj, 'PATH_CURVE')
    obj["cca_camera"] = cam.name
    scene_org.link_exclusive(obj, scene_org.production_collection(scene, 'CAMERA_PATHS'))
    return obj


def apply_curve_path(context, cam, curve, st):
    parts = _parts(cam)
    scene = context.scene
    pts = curve_points(context, curve)
    lengths = [0.0]
    for a, b in zip(pts[:-1], pts[1:]):
        lengths.append(lengths[-1] + (b - a).length)
    total = lengths[-1]
    if total <= 1e-9:
        raise PathError("The curve has zero length.")
    mode = st.anim_mode
    start = _start_for_mode(parts, cam, mode, st.start_frame)
    dur = max(1, int(round(st.duration / max(0.05, st.speed))))
    end = start + dur
    base = parts['BASE']
    scene.frame_set(start)
    pivot_inv = parts['PIVOT'].matrix_world.inverted()
    _prepare(base, "location", (0, 1, 2), mode, "CurvePath")
    keys = min(dur + 1, 240)
    cols = [[], [], []]
    for k in range(keys):
        t = k / (keys - 1)
        frac = _ease(t, st.path_ease)
        if st.reverse_animation:
            frac = 1.0 - frac
        local = pivot_inv @ arc_point(pts, lengths, total, frac)
        f = start + dur * t
        for i in range(3):
            cols[i].append((f, local[i]))
    for i in range(3):
        _key_linear(base, "location", i, cols[i])
    if st.fit_scene_range:
        scene.frame_start = min(scene.frame_start, start)
        scene.frame_end = max(scene.frame_end, end)
    scene.frame_set(start)
    cam["cca_movement"] = "CURVE_PATH"
    return start, end, total


# ---------------------------------------------------------------------------
# A -> B pose move
# ---------------------------------------------------------------------------

def capture_pose(cam):
    parts = _parts(cam)
    return {
        "pos": tuple(cam.matrix_world.translation),
        "aim": tuple(parts['AIM'].matrix_world.translation),
        "lens": cam.data.lens,
        "roll": cam.rotation_euler.z,
    }


def store_pose(st, slot, pose):
    setattr(st, f"pose_{slot}_pos", pose["pos"])
    setattr(st, f"pose_{slot}_aim", pose["aim"])
    setattr(st, f"pose_{slot}_lens", pose["lens"])
    setattr(st, f"pose_{slot}_roll", pose["roll"])
    setattr(st, f"pose_{slot}_set", True)


def stored_pose(st, slot):
    if not getattr(st, f"pose_{slot}_set"):
        return None
    return {"pos": Vector(getattr(st, f"pose_{slot}_pos")), "aim": Vector(getattr(st, f"pose_{slot}_aim")),
            "lens": getattr(st, f"pose_{slot}_lens"), "roll": getattr(st, f"pose_{slot}_roll")}


def go_to_pose(context, cam, pose):
    """Move the rig (unkeyed) to a stored pose so it can be inspected or adjusted."""
    parts = _parts(cam)
    context.view_layer.update()
    inv = parts['PIVOT'].matrix_world.inverted()
    if compat.find_fcurve(cam, "location", 2) is None:
        cam.location = (0.0, 0.0, 0.0)
    parts['BASE'].location = inv @ pose["pos"]
    parts['AIM'].location = inv @ pose["aim"]
    cam.data.lens = pose["lens"]
    cam.rotation_euler.z = pose["roll"]


def apply_ab(context, cam, st):
    a, b = stored_pose(st, "a"), stored_pose(st, "b")
    if a is None or b is None:
        raise PathError("Set both pose A and pose B first.")
    parts = _parts(cam)
    scene = context.scene
    mode = st.anim_mode
    start = _start_for_mode(parts, cam, mode, st.start_frame)
    dur = max(1, int(round(st.duration / max(0.05, st.speed))))
    end = start + dur
    scene.frame_set(start)
    if compat.find_fcurve(cam, "location", 2) is None:
        cam.location = (0.0, 0.0, 0.0)
    inv = parts['PIVOT'].matrix_world.inverted()
    opts = animation._opts_from_settings(st)
    opts["pingpong"] = st.loop_animation
    base, aim = parts['BASE'], parts['AIM']
    _prepare(base, "location", (0, 1, 2), mode, "PoseAB")
    _prepare(aim, "location", (0, 1, 2), mode, "PoseAB")
    animation.key_vector(base, "location", [inv @ a["pos"], inv @ b["pos"]], start, end, opts)
    animation.key_vector(aim, "location", [inv @ a["aim"], inv @ b["aim"]], start, end, opts)
    if abs(a["lens"] - b["lens"]) > 1e-4:
        animation._prepare_channels(cam.data, [("lens", 0)], 'REPLACE' if mode != 'NEW_ACTION' else mode, "PoseAB")
        animation.key_channel(cam.data, "lens", None, [a["lens"], b["lens"]], start, end, opts)
    else:
        cam.data.lens = a["lens"]
    if abs(a["roll"] - b["roll"]) > 1e-5:
        animation.key_channel(cam, "rotation_euler", 2, [a["roll"], b["roll"]], start, end, opts)
    if st.fit_scene_range:
        scene.frame_start = min(scene.frame_start, start)
        scene.frame_end = max(scene.frame_end, end + (dur if st.loop_animation else 0))
    scene.frame_set(start)
    cam["cca_movement"] = "POSE_AB"
    return start, end


# ---------------------------------------------------------------------------
# 360° spin
# ---------------------------------------------------------------------------

SPIN_ROLE = 'SPIN_STUDIO'


def _studio_objects(scene):
    out = []
    for o in scene.objects:
        role = scene_org.role_of(o)
        if role in {'LIGHT', 'LIGHT_TARGET', 'BACKDROP'}:
            out.append(o)
    return out


def remove_spin(context, cam=None):
    """Undo a spin set: un-parent the studio (keeping transforms) and delete the spin empty."""
    scene = context.scene
    n = 0
    for empty in [o for o in scene.objects if scene_org.role_of(o) == SPIN_ROLE]:
        scene.frame_set(scene.frame_current)
        for child in list(empty.children):
            mw = child.matrix_world.copy()
            child.parent = None
            child.matrix_world = mw
        scene_org.remove_object_safely(empty)
        n += 1
    if cam is not None:
        parts = rigmod.parts_for_camera(cam)
        if parts and cam.get("cca_movement") == "SPIN_360":
            fc = compat.find_fcurve(parts['PIVOT'], "rotation_euler", 2)
            if fc is not None:
                compat.remove_fcurve(parts['PIVOT'], fc)
            parts['PIVOT'].rotation_euler.z = 0.0
            cam["cca_movement"] = ""
    return n


def create_spin(context, cam, info, count, start, follow_studio):
    """Key a 360° orbit over ``count`` frames (one image per angle, no duplicate end frame)."""
    parts = _parts(cam)
    scene = context.scene
    remove_spin(context)
    pivot = parts['PIVOT']
    scene.frame_set(start)
    r0 = pivot.rotation_euler.z
    step = 2.0 * math.pi / count
    _prepare(pivot, "rotation_euler", (2,), 'REPLACE', "Spin360")
    fc = _key_linear(pivot, "rotation_euler", 2, [(start, r0), (start + count, r0 + 2.0 * math.pi)])
    if fc is not None:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    moved = 0
    if follow_studio:
        studio = _studio_objects(scene)
        if studio:
            empty = bpy.data.objects.new(scene_org.unique_name("CCA_Spin_Studio"), None)
            empty.empty_display_type = 'CIRCLE'
            empty.empty_display_size = max(0.05, info.radius * 1.5)
            scene_org.tag(empty, SPIN_ROLE)
            scene_org.link_exclusive(empty, scene_org.production_collection(scene, 'CAMERA_RIGS'))
            empty.location = info.center
            context.view_layer.update()
            for o in studio:
                mw = o.matrix_world.copy()
                o.parent = empty
                o.matrix_parent_inverse = empty.matrix_world.inverted()
                o.matrix_world = mw
                moved += 1
            _key_linear(empty, "rotation_euler", 2, [(start, 0.0), (start + count, 2.0 * math.pi)])
    scene.frame_start, scene.frame_end = start, start + count - 1
    scene.frame_set(start)
    cam["cca_movement"] = "SPIN_360"
    return step, moved


# ---------------------------------------------------------------------------
# Collision guard
# ---------------------------------------------------------------------------

LENS_BACKUP = "cca_guard_lens_backup"


def _backup_lens(cam):
    """Remember the lens (static value or full F-curve) so wall avoidance can be undone exactly."""
    fc = compat.find_fcurve(cam.data, "lens", 0)
    data = {"value": cam.data.lens, "keys": None}
    if fc is not None:
        data["keys"] = [[kp.co.x, kp.co.y, kp.handle_left.x, kp.handle_left.y, kp.handle_right.x,
                         kp.handle_right.y, kp.interpolation, kp.handle_left_type, kp.handle_right_type,
                         kp.easing] for kp in fc.keyframe_points]
        data["extrapolation"] = fc.extrapolation
    cam[LENS_BACKUP] = json.dumps(data)


def _restore_lens(cam):
    raw = cam.get(LENS_BACKUP)
    if not raw:
        return
    data = json.loads(raw)
    fc = compat.find_fcurve(cam.data, "lens", 0)
    if fc is not None:
        compat.remove_fcurve(cam.data, fc)
    cam.data.lens = data["value"]
    if data.get("keys"):
        for k in data["keys"]:
            cam.data.lens = k[1]
            cam.data.keyframe_insert("lens", frame=k[0])
        fc = compat.find_fcurve(cam.data, "lens", 0)
        if fc is not None:
            for kp, k in zip(sorted(fc.keyframe_points, key=lambda p: p.co.x), sorted(data["keys"])):
                kp.interpolation = k[6]
                kp.handle_left_type, kp.handle_right_type = k[7], k[8]
                kp.easing = k[9]
                kp.handle_left = (k[2], k[3])
                kp.handle_right = (k[4], k[5])
            fc.extrapolation = data.get("extrapolation", 'CONSTANT')
            fc.update()
        cam.data.lens = data["value"]
    del cam[LENS_BACKUP]


def clear_guard(cam):
    fc = compat.find_fcurve(cam, "location", 2)
    removed = False
    if fc is not None and cam.get(GUARD_FLAG):
        compat.remove_fcurve(cam, fc)
        removed = True
    if cam.get(GUARD_FLAG) is not None:
        del cam[GUARD_FLAG]
    if cam.get(LENS_BACKUP):
        _restore_lens(cam)
        removed = True
    if not compat.find_fcurve(cam, "location", 2):
        cam.location.z = 0.0
    return removed


def _blocking_hit(scene, dg, origin, target, ignore, eps):
    d = target - origin
    dist = d.length
    if dist < 1e-6:
        return None
    d /= dist
    o = origin + d * eps
    remaining = dist - eps
    for _ in range(32):
        if remaining <= 0:
            return None
        hit, loc, _n, _i, obj, _m = scene.ray_cast(dg, o, d, distance=remaining)
        if not hit:
            return None
        src = obj.original if obj is not None else None
        if src is not None and (src.name in ignore or (scene_org.role_of(src) is not None
                                                      and scene_org.role_of(src) != 'BACKDROP')):
            step = (loc - o).length + eps
            o = loc + d * eps
            remaining -= step
            continue
        return (loc - origin).length
    return None


def collision_guard(context, cam, subject_names, start, end, clearance, step=1, keep_framing=True):
    """Push the camera towards its aim point on every frame where geometry blocks the view.

    Keys the camera's local Z (it looks down -Z, towards the aim); the rig keeps its own animation.
    Returns (frames checked, frames corrected, frames that could not be cleared)."""
    parts = _parts(cam)
    scene = context.scene
    keep = scene.frame_current
    clear_guard(cam)
    ignore = set(subject_names) | {cam.name}
    radius = 0.0
    meta = rigmod.read_meta(cam) or {}
    subj = meta.get("subject") or {}
    radius = float(subj.get("radius", 0.0))
    values = []
    lenses = []
    blocked = 0
    impossible = 0
    try:
        for f in range(start, end + 1, max(1, step)):
            scene.frame_set(f)
            dg = context.evaluated_depsgraph_get()
            cam_w = cam.matrix_world.translation.copy()
            aim_w = parts['AIM'].matrix_world.translation.copy()
            span = (cam_w - aim_w).length
            eps = max(1e-4, span * 1e-4)
            hit = _blocking_hit(scene, dg, aim_w, cam_w, ignore, eps)
            push = 0.0
            if hit is not None:
                blocked += 1
                push = span - max(0.0, hit - clearance * span)
                limit = max(0.0, span - radius * 1.1 - cam.data.clip_start)
                if push > limit:
                    push = limit
                    impossible += 1
            values.append((f, -push))
            lenses.append((f, cam.data.lens * (span - push) / span if span > 1e-9 else cam.data.lens))
    finally:
        scene.frame_set(keep)
    if blocked == 0:
        return len(values), 0, 0
    _key_linear(cam, "location", 2, values)
    cam[GUARD_FLAG] = True
    if keep_framing:
        # moving closer would crop the subject: widen the lens by the same ratio (dolly-zoom compensation)
        _backup_lens(cam)
        fc = compat.find_fcurve(cam.data, "lens", 0)
        if fc is not None:
            compat.remove_fcurve(cam.data, fc)
        _key_linear(cam.data, "lens", None, [(f, max(1.0, v)) for f, v in lenses])
    scene.frame_set(keep)
    return len(values), blocked, impossible
