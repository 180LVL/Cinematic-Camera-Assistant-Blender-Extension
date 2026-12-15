"""Professional camera animation engine.

Every movement has its own implementation that keys one or more rig
controls (pivot, base, aim, focus empty, lens). Keys are Bezier keyframes with
explicitly shaped handles, so the result stays editable in the Graph Editor.

Existing animation is protected through three modes:

* REPLACE    - only the channels this movement uses are rewritten
* EXTEND     - the move starts where the existing animation ends
* NEW_ACTION - the previous action is kept (fake user) and a new one is made
"""

import math

import bpy
from mathutils import Vector, Matrix

from . import compat, rig as rigmod, shake as shakemod

CYCLIC_MOVES = {'CIRCULAR', 'TURNTABLE'}


class MoveError(Exception):
    pass


# ---------------------------------------------------------------------------
# Keyframe shaping
# ---------------------------------------------------------------------------

def _shape_curve(fc, opts, frames, linear=False):
    """Shape only the keys this move inserted (other keys stay untouched)."""
    lo, hi = min(frames) - 1e-3, max(frames) + 1e-3
    kps = [kp for kp in fc.keyframe_points if lo <= kp.co.x <= hi]
    n = len(kps)
    if n == 0:
        return
    if linear or opts["smoothness"] <= 0.0:
        for kp in kps:
            kp.interpolation = 'LINEAR'
        fc.update()
        return
    for kp in kps:
        kp.interpolation = 'BEZIER'
        kp.handle_left_type = 'AUTO_CLAMPED' if opts["smoothness"] >= 0.5 else 'VECTOR'
        kp.handle_right_type = kp.handle_left_type
    fc.update()
    if n < 2:
        return
    # fc.update() may reallocate the key array: fetch fresh key references
    kps = [kp for kp in fc.keyframe_points if lo <= kp.co.x <= hi]
    # ease shaping on the first and last key
    first, second = kps[0], kps[1]
    last, prev = kps[-1], kps[-2]
    span_a = second.co.x - first.co.x
    span_b = last.co.x - prev.co.x
    if span_a > 0:
        slope = (second.co.y - first.co.y) / span_a
        length = span_a * (0.3 + 0.2 * opts["acceleration"])
        rise = slope * length * (1.0 - opts["ease_in"])
        first.handle_right_type = 'FREE'
        first.handle_left_type = 'FREE'
        first.handle_right = (first.co.x + length, first.co.y + rise)
        first.handle_left = (first.co.x - length, first.co.y - rise)
    if span_b > 0:
        slope = (last.co.y - prev.co.y) / span_b
        length = span_b * (0.3 + 0.2 * opts["deceleration"])
        drop = slope * length * (1.0 - opts["ease_out"])
        last.handle_left_type = 'FREE'
        last.handle_right_type = 'FREE'
        last.handle_left = (last.co.x - length, last.co.y - drop)
        last.handle_right = (last.co.x + length, last.co.y + drop)
    fc.update()


def _add_cycles(fc, mode='REPEAT'):
    for m in fc.modifiers:
        if m.type == 'CYCLES':
            fc.modifiers.remove(m)
            break
    mod = fc.modifiers.new('CYCLES')
    mod.mode_before = mode
    mod.mode_after = mode
    return mod


def key_channel(id_data, data_path, index, values, start, end, opts, linear=False, cyclic=None):
    """Key ``values`` evenly between start and end on one channel."""
    n = len(values)
    if n == 1:
        values = [values[0], values[0]]
        n = 2
    if opts.get("reverse"):
        values = list(reversed(values))
    frames = [start + (end - start) * i / (n - 1) for i in range(n)]
    if opts.get("pingpong"):
        back = list(reversed(values))[1:]
        values = list(values) + back
        frames = frames + [end + (end - start) * (i + 1) / (n - 1) for i in range(len(back))]
    for f, v in zip(frames, values):
        if index is None:
            _set_scalar(id_data, data_path, v)
            id_data.keyframe_insert(data_path=data_path, frame=f)
        else:
            id_data.path_resolve(data_path)[index] = v
            id_data.keyframe_insert(data_path=data_path, index=index, frame=f)
    fc = compat.find_fcurve(id_data, data_path, 0 if index is None else index)
    if fc is None:
        return None
    _shape_curve(fc, opts, frames, linear=linear)
    if cyclic:
        _add_cycles(fc, cyclic)
    elif opts.get("pingpong"):
        _add_cycles(fc, 'REPEAT')
    return fc


def _set_scalar(id_data, data_path, value):
    if "." in data_path:
        owner_path, attr = data_path.rsplit(".", 1)
        owner = id_data.path_resolve(owner_path)
    else:
        owner, attr = id_data, data_path
    setattr(owner, attr, value)


def key_vector(obj, data_path, vectors, start, end, opts, linear=False, cyclic=None, axes=(0, 1, 2)):
    for i in axes:
        key_channel(obj, data_path, i, [v[i] for v in vectors], start, end, opts, linear, cyclic)


# ---------------------------------------------------------------------------
# Animation modes
# ---------------------------------------------------------------------------

def _prepare_channels(id_data, channels, mode, move_name):
    """Clear / branch the animation of ``id_data`` before keying."""
    ad = id_data.animation_data
    if mode == 'NEW_ACTION':
        if ad is not None and ad.action is not None:
            ad.action.use_fake_user = True
        if ad is None:
            ad = id_data.animation_data_create()
        ad.action = bpy.data.actions.new(f"CCA_{move_name}_{id_data.name}")
        return
    if mode == 'REPLACE':
        for path, idx in channels:
            fc = compat.find_fcurve(id_data, path, idx)
            if fc is not None:
                compat.remove_fcurve(id_data, fc)


def _channels_for(path, axes=(0, 1, 2)):
    return [(path, i) for i in axes]


# ---------------------------------------------------------------------------
# Movement engine
# ---------------------------------------------------------------------------

def _opts_from_settings(st):
    return {
        "ease_in": st.ease_in, "ease_out": st.ease_out,
        "acceleration": st.acceleration, "deceleration": st.deceleration,
        "smoothness": st.smoothness, "reverse": st.reverse_animation,
        "pingpong": False,
    }


def _world_state(context, parts, frame):
    context.scene.frame_set(int(frame))
    pivot, base, aim = parts['PIVOT'], parts['BASE'], parts['AIM']
    base_w = base.matrix_world.translation.copy()
    aim_w = aim.matrix_world.translation.copy()
    pivot_rot = pivot.matrix_world.to_3x3().normalized()
    return {
        "base_local": base.location.copy(),
        "aim_local": aim.location.copy(),
        "pivot_loc": pivot.location.copy(),
        "pivot_rot_z": pivot.rotation_euler.z,
        "base_w": base_w, "aim_w": aim_w,
        "to_local": pivot_rot.inverted(),
        "lens": parts['CAMERA'].data.lens,
    }


def movement_channels(move):
    """(object role, data_path, axes) keyed by each movement."""
    base = ('BASE', 'location', (0, 1, 2))
    pivot_loc = ('PIVOT', 'location', (0, 1, 2))
    pivot_rot = ('PIVOT', 'rotation_euler', (2,))
    aim = ('AIM', 'location', (0, 1, 2))
    focus = ('FOCUS', 'location', (0, 1, 2))
    lens = ('CAMDATA', 'lens', None)
    table = {
        'DOLLY_IN': [base], 'DOLLY_OUT': [base],
        'TRUCK_LEFT': [pivot_loc], 'TRUCK_RIGHT': [pivot_loc],
        'PEDESTAL_UP': [pivot_loc], 'PEDESTAL_DOWN': [pivot_loc],
        'CRANE_UP': [base], 'CRANE_DOWN': [base],
        'ORBIT_90': [pivot_rot], 'ORBIT_180': [pivot_rot], 'ORBIT_360': [pivot_rot],
        'CIRCULAR': [pivot_rot], 'TURNTABLE': [pivot_rot],
        'ARC': [pivot_rot, base], 'TRACKING': [pivot_loc],
        'PUSH_IN': [base, lens], 'PULL_BACK': [base],
        'REVEAL': [aim, base], 'PARALLAX': [base], 'FOCUS_PULL': [focus],
        'SWEEP': [aim], 'SLOW_ROTATION': [pivot_rot, base],
        'AERIAL': [base, pivot_rot], 'HANDHELD': [base], 'STEADICAM': [base],
        'DOLLY_ZOOM_IN': [base, lens], 'DOLLY_ZOOM_OUT': [base, lens],
    }
    return table[move]


def apply_movement(context, cam, st):
    parts = rigmod.parts_for_camera(cam)
    if parts is None:
        raise MoveError("The active camera is not a Cinematic rig. Use 'Convert to Cinematic Rig' first.")
    move = st.movement
    scene = context.scene
    dur = max(1, int(round(st.duration / max(0.05, st.speed))))
    start = st.start_frame
    mode = st.anim_mode
    opts = _opts_from_settings(st)

    if move in {'FOCUS_PULL'}:
        rigmod.ensure_focus_empty(context, parts)
    targets = {
        'BASE': parts['BASE'], 'PIVOT': parts['PIVOT'], 'AIM': parts['AIM'],
        'FOCUS': parts.get('FOCUS'), 'CAMDATA': cam.data,
    }
    chans = movement_channels(move)

    if mode == 'EXTEND':
        lasts = [compat.last_key_frame(t) for t in targets.values() if t is not None]
        lasts = [f for f in lasts if f is not None]
        if lasts:
            start = int(math.ceil(max(lasts)))
    end = start + dur

    state = _world_state(context, parts, start)
    for role, path, axes in chans:
        idd = targets[role]
        if idd is None:
            continue
        ch = [(path, 0)] if axes is None else _channels_for(path, axes)
        _prepare_channels(idd, ch, mode, move)

    loop = st.loop_animation and move not in CYCLIC_MOVES
    opts["pingpong"] = loop
    sign = 1.0 if st.direction == 'POSITIVE' else -1.0
    amount = max(0.0, st.move_amount) * max(0.0, st.motion_intensity)

    impl = _IMPLEMENTATIONS[move]
    impl(context, parts, state, start, end, opts, amount, sign, st)

    if st.keep_in_focus:
        dof = cam.data.dof
        dof.use_dof = True
        if dof.focus_object is None:
            dof.focus_object = parts.get('FOCUS') or parts['AIM']

    if mode != 'EXTEND' or end > scene.frame_end:
        if st.fit_scene_range:
            scene.frame_start = min(scene.frame_start, start)
            scene.frame_end = max(scene.frame_end, end * (2 if loop else 1) - (start if loop else 0))
    scene.frame_set(start)
    cam["cca_movement"] = move
    return start, end


# --- helpers -----------------------------------------------------------------

def _view(state):
    v = state["aim_w"] - state["base_w"]
    dist = max(1e-4, v.length)
    fwd = v / dist
    right = fwd.cross(Vector((0.0, 0.0, 1.0)))
    if right.length < 1e-5:
        right = Vector((1.0, 0.0, 0.0))
    right.normalize()
    horiz = Vector((fwd.x, fwd.y, 0.0))
    horiz = horiz.normalized() if horiz.length > 1e-5 else Vector((0.0, 1.0, 0.0))
    return fwd, right, horiz, dist


def _local(state, world_delta):
    return state["to_local"] @ world_delta


def _lerp(a, b, t):
    return a + (b - a) * t


# --- implementations -------------------------------------------------------------

def _dolly(context, parts, s, start, end, o, amount, sign, st, direction):
    fwd, _r, _h, dist = _view(s)
    travel = dist * min(amount, 0.85) if direction > 0 else dist * amount
    b0 = s["base_local"]
    b1 = b0 + _local(s, fwd * travel * direction)
    key_vector(parts['BASE'], "location", [b0, b1], start, end, o)


def m_dolly_in(c, p, s, a, b, o, amt, sg, st):
    _dolly(c, p, s, a, b, o, amt, sg, st, 1.0)


def m_dolly_out(c, p, s, a, b, o, amt, sg, st):
    _dolly(c, p, s, a, b, o, amt, sg, st, -1.0)


def _truck(c, p, s, a, b, o, amt, side):
    _f, right, _h, dist = _view(s)
    p0 = s["pivot_loc"]
    p1 = p0 + right * dist * amt * 0.6 * side
    key_vector(p['PIVOT'], "location", [p0, p1], a, b, o)


def m_truck_left(c, p, s, a, b, o, amt, sg, st):
    _truck(c, p, s, a, b, o, amt, -1.0)


def m_truck_right(c, p, s, a, b, o, amt, sg, st):
    _truck(c, p, s, a, b, o, amt, 1.0)


def _pedestal(c, p, s, a, b, o, amt, up):
    _f, _r, _h, dist = _view(s)
    p0 = s["pivot_loc"]
    p1 = p0 + Vector((0.0, 0.0, dist * amt * 0.4 * up))
    key_vector(p['PIVOT'], "location", [p0, p1], a, b, o)


def m_pedestal_up(c, p, s, a, b, o, amt, sg, st):
    _pedestal(c, p, s, a, b, o, amt, 1.0)


def m_pedestal_down(c, p, s, a, b, o, amt, sg, st):
    _pedestal(c, p, s, a, b, o, amt, -1.0)


def _crane(c, p, s, a, b, o, amt, up):
    """Jib arc: the camera swings around a fulcrum behind it."""
    _f, _r, horiz, dist = _view(s)
    arm = dist * 0.5
    fulcrum = s["base_w"] - horiz * arm
    height = dist * amt * 0.7
    phi1 = math.asin(min(0.95, height / arm)) * up
    pts = []
    for i in range(5):
        phi = phi1 * i / 4.0
        w = fulcrum + horiz * arm * math.cos(phi) + Vector((0.0, 0.0, arm * math.sin(phi)))
        pts.append(s["base_local"] + _local(s, w - s["base_w"]))
    key_vector(p['BASE'], "location", pts, a, b, o)


def m_crane_up(c, p, s, a, b, o, amt, sg, st):
    _crane(c, p, s, a, b, o, amt, 1.0)


def m_crane_down(c, p, s, a, b, o, amt, sg, st):
    _crane(c, p, s, a, b, o, amt, -1.0)


def _orbit(c, p, s, a, b, o, angle_deg, sign, linear=False, cyclic=None):
    r0 = s["pivot_rot_z"]
    r1 = r0 + math.radians(angle_deg) * sign
    key_channel(p['PIVOT'], "rotation_euler", 2, [r0, r1], a, b, o, linear=linear, cyclic=cyclic)


def m_orbit_90(c, p, s, a, b, o, amt, sg, st):
    _orbit(c, p, s, a, b, o, 90.0, sg)


def m_orbit_180(c, p, s, a, b, o, amt, sg, st):
    _orbit(c, p, s, a, b, o, 180.0, sg)


def m_orbit_360(c, p, s, a, b, o, amt, sg, st):
    _orbit(c, p, s, a, b, o, 360.0, sg)


def m_circular(c, p, s, a, b, o, amt, sg, st):
    _orbit(c, p, s, a, b, o, 360.0, sg, linear=True, cyclic='REPEAT_OFFSET')


def m_turntable(c, p, s, a, b, o, amt, sg, st):
    _orbit(c, p, s, a, b, o, 360.0, sg, linear=True, cyclic='REPEAT_OFFSET')


def m_arc(c, p, s, a, b, o, amt, sg, st):
    _orbit(c, p, s, a, b, o, 45.0 * max(0.1, st.motion_intensity), sg)
    fwd, _r, _h, dist = _view(s)
    b0 = s["base_local"]
    key_vector(p['BASE'], "location", [b0, b0 + _local(s, fwd * dist * min(0.5, amt * 0.4))], a, b, o)


def m_tracking(c, p, s, a, b, o, amt, sg, st):
    """Slide along the subject's forward axis (rig also follows an animated subject)."""
    meta = rigmod.read_meta(p['CAMERA']) or {}
    front = Vector(meta.get("subject", {}).get("front", (0.0, -1.0, 0.0)))
    _f, _r, _h, dist = _view(s)
    p0 = s["pivot_loc"]
    lead = front * dist * amt * 0.5 * sg
    key_vector(p['PIVOT'], "location", [p0 - lead, p0 + lead], a, b, o)


def m_push_in(c, p, s, a, b, o, amt, sg, st):
    fwd, _r, _h, dist = _view(s)
    b0 = s["base_local"]
    key_vector(p['BASE'], "location", [b0, b0 + _local(s, fwd * dist * min(0.6, amt * 0.5))], a, b, o)
    lens0 = s["lens"]
    key_channel(p['CAMERA'].data, "lens", None, [lens0, lens0 * 1.12], a, b, o)


def _dolly_zoom(p, s, a, b, o, amt, direction):
    """Vertigo: the rig dollies and the lens is re-keyed on every frame so lens / distance stays constant,
    i.e. the subject keeps exactly its size in frame while the perspective changes."""
    fwd, _r, _h, dist = _view(s)
    if direction > 0:
        travel = dist * min(0.6, 0.15 + amt * 0.45)
    else:
        travel = -dist * min(1.5, 0.3 + amt * 0.9)
    b0 = s["base_local"]
    key_vector(p['BASE'], "location", [b0, b0 + _local(s, fwd * travel)], a, b, o)
    base, aim, data = p['BASE'], p['AIM'], p['CAMERA'].data
    fcs = [compat.find_fcurve(base, "location", i) for i in range(3)]
    if any(fc is None for fc in fcs):
        return
    last = int(math.ceil(max(kp.co.x for fc in fcs for kp in fc.keyframe_points)))
    aim_loc = aim.location.copy()
    d0 = max(1e-6, (Vector(b0) - aim_loc).length)
    lens0 = s["lens"]
    for f in range(int(a), last + 1):
        pos = Vector([fc.evaluate(f) for fc in fcs])
        data.lens = max(1.0, lens0 * (pos - aim_loc).length / d0)
        data.keyframe_insert("lens", frame=f)
    fc = compat.find_fcurve(data, "lens", 0)
    if fc is not None:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    data.lens = lens0


def m_dolly_zoom_in(c, p, s, a, b, o, amt, sg, st):
    _dolly_zoom(p, s, a, b, o, amt, 1.0)


def m_dolly_zoom_out(c, p, s, a, b, o, amt, sg, st):
    _dolly_zoom(p, s, a, b, o, amt, -1.0)


def m_pull_back(c, p, s, a, b, o, amt, sg, st):
    fwd, _r, _h, dist = _view(s)
    b0 = s["base_local"]
    w = -fwd * dist * amt * 1.2 + Vector((0.0, 0.0, dist * amt * 0.35))
    key_vector(p['BASE'], "location", [b0, b0 + _local(s, w)], a, b, o)


def m_reveal(c, p, s, a, b, o, amt, sg, st):
    meta = rigmod.read_meta(p['CAMERA']) or {}
    bottom = meta.get("subject", {}).get("bottom_z", s["aim_w"].z - 1.0)
    ground = s["base_w"] + (s["aim_w"] - s["base_w"]) * 0.45
    ground.z = bottom
    a0 = s["aim_local"] + _local(s, ground - s["aim_w"])
    key_vector(p['AIM'], "location", [a0, s["aim_local"]], a, b, o)
    _f, _r, _h, dist = _view(s)
    b1 = s["base_local"]
    b0 = b1 - _local(s, Vector((0.0, 0.0, dist * amt * 0.25)))
    key_vector(p['BASE'], "location", [b0, b1], a, b, o)


def m_parallax(c, p, s, a, b, o, amt, sg, st):
    _f, right, _h, dist = _view(s)
    off = _local(s, right * dist * amt * 0.5 * sg)
    b0 = s["base_local"]
    key_vector(p['BASE'], "location", [b0 - off, b0 + off], a, b, o)


def m_focus_pull(c, p, s, a, b, o, amt, sg, st):
    focus = p['FOCUS']
    cam = p['CAMERA']
    dof = cam.data.dof
    dof.use_dof = True
    dof.focus_object = focus
    fwd, _r, _h, dist = _view(s)
    near_w = s["base_w"] + fwd * dist * 0.3
    f0 = s["aim_local"] + _local(s, near_w - s["aim_w"])
    key_vector(focus, "location", [f0, s["aim_local"].copy()], a, b, o)


def m_sweep(c, p, s, a, b, o, amt, sg, st):
    _f, right, _h, dist = _view(s)
    side = right * dist * math.tan(math.radians(35.0)) * sg
    a0 = s["aim_local"] + _local(s, side)
    o2 = dict(o)
    o2["ease_in"] = 0.0
    o2["ease_out"] = max(o["ease_out"], 0.85)
    key_vector(p['AIM'], "location", [a0, s["aim_local"].copy()], a, b, o2)


def m_slow_rotation(c, p, s, a, b, o, amt, sg, st):
    o2 = dict(o)
    o2["ease_in"] = max(o["ease_in"], 0.8)
    o2["ease_out"] = max(o["ease_out"], 0.8)
    _orbit(c, p, s, a, b, o2, 20.0, sg)
    fwd, _r, _h, dist = _view(s)
    b0 = s["base_local"]
    key_vector(p['BASE'], "location", [b0, b0 + _local(s, fwd * dist * 0.05)], a, b, o2)


def m_aerial(c, p, s, a, b, o, amt, sg, st):
    """High, far start that descends and curves into the framed position."""
    _f, _r, horiz, dist = _view(s)
    pts = []
    for i in range(6):
        t = i / 5.0
        k = 1.0 - (1.0 - t) ** 2
        out = -horiz * dist * (1.0 + amt * 1.5) * (1.0 - k)
        up = Vector((0.0, 0.0, dist * (0.4 + amt) * (1.0 - k)))
        pts.append(s["base_local"] + _local(s, out + up))
    key_vector(p['BASE'], "location", pts, a, b, o)
    r1 = s["pivot_rot_z"]
    key_channel(p['PIVOT'], "rotation_euler", 2, [r1 + math.radians(60.0) * sg, r1], a, b, o)


def m_handheld(c, p, s, a, b, o, amt, sg, st):
    _dolly(c, p, s, a, b, o, amt * 0.3, sg, st, 1.0)
    shakemod.apply_shake(c, p['CAMERA'], 'HANDHELD_DOC', st, frame_range=(a, b), intensity_scale=0.8)


def m_steadicam(c, p, s, a, b, o, amt, sg, st):
    o2 = dict(o)
    o2["ease_in"] = max(o["ease_in"], 0.7)
    o2["ease_out"] = max(o["ease_out"], 0.7)
    _dolly(c, p, s, a, b, o2, amt * 0.6, sg, st, 1.0)
    shakemod.apply_shake(c, p['CAMERA'], 'SUBTLE', st, frame_range=(a, b), intensity_scale=1.5)


_IMPLEMENTATIONS = {
    'DOLLY_IN': m_dolly_in, 'DOLLY_OUT': m_dolly_out,
    'TRUCK_LEFT': m_truck_left, 'TRUCK_RIGHT': m_truck_right,
    'PEDESTAL_UP': m_pedestal_up, 'PEDESTAL_DOWN': m_pedestal_down,
    'CRANE_UP': m_crane_up, 'CRANE_DOWN': m_crane_down,
    'ORBIT_90': m_orbit_90, 'ORBIT_180': m_orbit_180, 'ORBIT_360': m_orbit_360,
    'CIRCULAR': m_circular, 'ARC': m_arc, 'TRACKING': m_tracking,
    'PUSH_IN': m_push_in, 'PULL_BACK': m_pull_back, 'REVEAL': m_reveal,
    'PARALLAX': m_parallax, 'FOCUS_PULL': m_focus_pull, 'SWEEP': m_sweep,
    'SLOW_ROTATION': m_slow_rotation, 'AERIAL': m_aerial, 'HANDHELD': m_handheld,
    'STEADICAM': m_steadicam, 'TURNTABLE': m_turntable,
    'DOLLY_ZOOM_IN': m_dolly_zoom_in, 'DOLLY_ZOOM_OUT': m_dolly_zoom_out,
}


def clear_rig_animation(cam):
    """Remove the rig's own animation (never the user's camera action)."""
    parts = rigmod.parts_for_camera(cam)
    if parts is None:
        return 0
    n = 0
    for key in ('PIVOT', 'BASE', 'AIM', 'FOCUS'):
        obj = parts.get(key)
        if obj is not None and obj.animation_data is not None and obj.animation_data.action is not None:
            act = obj.animation_data.action
            obj.animation_data.action = None
            if act.users == 0:
                bpy.data.actions.remove(act)
            n += 1
    if cam.data.animation_data is not None:
        fc = compat.find_fcurve(cam.data, "lens", 0)
        if fc is not None:
            compat.remove_fcurve(cam.data, fc)
            n += 1
    return n


def rig_motion_path_points(context, cam, start, end, step=2):
    """Sample the camera's world position (used for path preview)."""
    scene = context.scene
    keep = scene.frame_current
    pts = []
    for f in range(start, end + 1, max(1, step)):
        scene.frame_set(f)
        pts.append(cam.matrix_world.translation.copy())
    scene.frame_set(keep)
    return pts
