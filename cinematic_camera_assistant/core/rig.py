"""Camera rig architecture.

Every generated camera lives in a small, editable rig::

    Subject Target (empty)          shared per subject, optionally parented to
         ^                          the subject so animated subjects are tracked
         | Copy Location (offset)
    Pivot (empty)                   orbit / turntable rotation, truck & pedestal
     |-- Aim (empty)                look-at point (composition offset)
     |-- Base (empty)  --Track To-> Aim
          |-- Camera                roll lives here; shake uses delta channels

Movements key the rig controls, never the user's own objects, so they stay
editable in the Graph Editor and do not destroy existing camera animation.
"""

import json
import math

import bpy
from mathutils import Vector

from . import scene_org, analysis, framing
from .presets_data import SHOTS, CAMERA_BODIES

META_KEY = scene_org.SHOT_KEY


# ---------------------------------------------------------------------------
# Parameter assembly
# ---------------------------------------------------------------------------

def active_shot_key(settings):
    cat = settings.shot_category
    if cat == 'PRODUCT':
        return settings.shot_product
    if cat == 'FILM':
        return settings.shot_film
    return settings.shot_hero


def sensor_from_settings(settings, cam_data=None):
    if settings.camera_body == 'CUSTOM' and cam_data is not None:
        return cam_data.sensor_width, cam_data.sensor_height, cam_data.sensor_fit
    if settings.camera_body == 'CUSTOM':
        return settings.custom_sensor_width, settings.custom_sensor_height, settings.custom_sensor_fit
    body = CAMERA_BODIES[settings.camera_body]
    return body[1], body[2], body[3]


FLAT_RATIO = 0.25


def flat_elevation(info, shot_key, elevation):
    """A tablet, plate or closed laptop lying down shows only its edge from a low product angle.
    Raise the camera the flatter the product is (up to 35 degrees), as a photographer would."""
    s = SHOTS[shot_key]
    if info is None or s["category"] != 'PRODUCT' or s["region"] or not 3.0 <= elevation < 35.0:
        return elevation
    ratio = info.height / max(info.width, info.depth, 1e-9)
    if ratio >= FLAT_RATIO or info.height <= 1e-6:
        return elevation
    return max(elevation, 35.0 * (1.0 - ratio / FLAT_RATIO))


def build_params(settings, scene, shot_key, coverage=None, info=None):
    """Merge a shot profile, coverage overrides and the user's adjustments."""
    s = SHOTS[shot_key]
    sw, sh, fit = sensor_from_settings(settings)
    az = s["azimuth"]
    el = s["elevation"]
    if coverage:
        if coverage.get("azimuth") is not None:
            az = coverage["azimuth"]
        if coverage.get("elevation") is not None:
            el = coverage["elevation"]
    el = flat_elevation(info, shot_key, el)
    params = {
        "shot": shot_key,
        "azimuth": az + settings.adj_azimuth,
        "elevation": el + settings.adj_elevation,
        "roll": s["roll"] + settings.adj_roll,
        "lens": settings.custom_lens if settings.use_custom_lens else s["lens"],
        "sensor_width": sw, "sensor_height": sh, "sensor_fit": fit,
        "margin_x": settings.margin_x if settings.use_custom_margins else s["margin"][0],
        "margin_y": settings.margin_y if settings.use_custom_margins else s["margin"][1],
        "place_x": settings.place_x if settings.use_custom_placement else s["place"][0],
        "place_y": settings.place_y if settings.use_custom_placement else s["place"][1],
        "region": s["region"],
        "aim_offset": tuple(s["aim"]),
        "fit_mode": settings.fit_mode,
        "distance": settings.fixed_distance,
        "distance_scale": settings.distance_scale,
        "respect_ground": settings.respect_ground,
        "ground_clearance": 0.02,
        "clip_start": 0.05,
        "fstop": s["fstop"],
    }
    if settings.adj_aim_height != 0.0:
        ao = list(params["aim_offset"])
        ao[2] += settings.adj_aim_height
        params["aim_offset"] = tuple(ao)
    return params


def frame_points_for(info, params, scene=None):
    region = params.get("region")
    if region:
        z0, z1, wfrac, scent = region
        return info.region_points(z0, z1, wfrac, 1.0, scent, 0.0)
    if scene is not None and params.get("elevation", 0.0) < 70.0:
        extra = podium_frame_points(scene, info)
        if extra is not None:
            import numpy as np
            return np.vstack([np.asarray(info.points), extra])
    return None


def podium_frame_points(scene, info):
    """Points on the top edge of an add-on podium under the subject (and a little of its side), so a
    product on a plinth is framed with the plinth's edge in view, as on a real set."""
    import numpy as np
    pods = [o for o in scene.objects if scene_org.role_of(o) == 'PODIUM']
    if not pods:
        return None
    pts = []
    for pod in pods:
        corners = [pod.matrix_world @ Vector(c) for c in pod.bound_box]
        top = max(c.z for c in corners)
        if abs(top - info.bottom_z) > max(info.height * 0.05, 1e-3):
            continue
        cx = sum(c.x for c in corners) / 8.0
        cy = sum(c.y for c in corners) / 8.0
        rx = (max(c.x for c in corners) - min(c.x for c in corners)) * 0.5
        ry = (max(c.y for c in corners) - min(c.y for c in corners)) * 0.5
        hgt = top - min(c.z for c in corners)
        z_low = top - min(hgt, info.height * 0.18)
        for i in range(16):
            a = 2.0 * math.pi * i / 16
            for z in (top, z_low):
                pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a), z))
    return np.array(pts) if pts else None


def solve(info, params, scene):
    pts = frame_points_for(info, params, scene)
    fr = framing.frame_subject(info, params, scene, frame_points=pts)
    # depth of the framed region along the view, used by the focus assistant
    import numpy as np
    region_pts = pts if pts is not None else info.points
    q = (region_pts - np.array(fr.aim)) @ np.array(fr.direction)
    fr.subject_depth = float(q.max() - q.min())
    fr.subject_near = float(fr.distance - q.max())
    return fr


# ---------------------------------------------------------------------------
# Targets
# ---------------------------------------------------------------------------

def subject_key(info):
    return "|".join(sorted(info.objects))[:250]


def ensure_subject_target(context, info, follow):
    """Return the shared target empty for this subject (reused, never duplicated)."""
    key = subject_key(info)
    target = None
    for obj in scene_org.iter_tagged('TARGET'):
        if obj.get(scene_org.SUBJECT_KEY) == key:
            target = obj
            break
    coll = scene_org.production_collection(context.scene, 'CAMERA_TARGETS')
    if target is None:
        base = info.primary or "Subject"
        target = bpy.data.objects.new(scene_org.unique_name(f"CCA_Target_{base}"), None)
        target.empty_display_type = 'SPHERE'
        scene_org.tag(target, 'TARGET')
        target[scene_org.SUBJECT_KEY] = key
        scene_org.link_exclusive(target, coll)
    target.empty_display_size = max(0.02, info.radius * 0.08)
    primary = bpy.data.objects.get(info.primary) if info.primary else None
    want_parent = primary if (follow and primary is not None and primary != target) else None
    if target.parent != want_parent:
        target.parent = None
        if want_parent is not None:
            target.parent = want_parent
            target.matrix_parent_inverse = want_parent.matrix_world.inverted()
    # place the target at the subject centre for the current frame:
    # local = (parent_world @ parent_inverse)^-1 @ world
    if target.parent is not None:
        pw = target.parent.matrix_world @ target.matrix_parent_inverse
        target.location = pw.inverted() @ info.center
    else:
        target.location = info.center
    return target


# ---------------------------------------------------------------------------
# Rig construction
# ---------------------------------------------------------------------------

def _new_empty(name, display, size, role, rig_id, coll, parent=None):
    obj = bpy.data.objects.new(scene_org.unique_name(name), None)
    obj.empty_display_type = display
    obj.empty_display_size = size
    scene_org.tag(obj, role, rig_id)
    scene_org.link_exclusive(obj, coll)
    if parent is not None:
        obj.parent = parent
    return obj


def find_existing_rig(shot_key, info, label=None):
    key = subject_key(info)
    for cam in scene_org.iter_tagged('CAMERA'):
        meta = read_meta(cam)
        if not meta:
            continue
        if meta.get("shot") == shot_key and meta.get("subject_key") == key and meta.get("label") == label:
            return cam
    return None


def build_rig(context, info, shot_key, params, settings, label=None, reuse=True):
    """Create (or update) a camera rig. Returns (camera_object, FrameResult)."""
    scene = context.scene
    fr = solve(info, params, scene)

    target = ensure_subject_target(context, info, settings.follow_subject)
    cam = find_existing_rig(shot_key, info, label) if reuse else None
    if cam is not None and scene_org.rig_of(cam):
        parts = scene_org.rig_parts(scene_org.rig_of(cam))
        if all(k in parts for k in ('PIVOT', 'BASE', 'AIM')):
            apply_frame(context, cam, parts, fr, info, params, shot_key, label)
            return cam, fr, False

    rig_id = scene_org.new_rig_id(scene)
    rigs = scene_org.production_collection(scene, 'CAMERA_RIGS')
    cams = scene_org.production_collection(scene, 'CAMERAS')
    size = max(0.02, info.radius * 0.12)

    shot_name = SHOTS[shot_key]["name"].replace(" ", "")
    nice = label.replace(" ", "") if label else shot_name
    subj = (info.primary or "Subject")[:20]
    base_name = f"CAM_{subj}_{nice}"

    pivot = _new_empty(f"{base_name}_Pivot", 'CIRCLE', size * 2.0, 'PIVOT', rig_id, rigs)
    pivot.rotation_mode = 'XYZ'
    con = pivot.constraints.new('COPY_LOCATION')
    con.name = "CCA Follow Target"
    con.target = target
    con.use_offset = True
    aim = _new_empty(f"{base_name}_Aim", 'PLAIN_AXES', size * 0.5, 'AIM', rig_id, rigs, parent=pivot)
    base = _new_empty(f"{base_name}_Base", 'CUBE', size * 0.4, 'BASE', rig_id, rigs, parent=pivot)
    track = base.constraints.new('TRACK_TO')
    track.name = "CCA Aim Lock"
    track.target = aim
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'

    cam_data = bpy.data.cameras.new(scene_org.unique_name(base_name, bpy.data.cameras))
    cam = bpy.data.objects.new(scene_org.unique_name(base_name), cam_data)
    scene_org.tag(cam, 'CAMERA', rig_id)
    scene_org.link_exclusive(cam, cams)
    cam.parent = base
    cam.rotation_mode = 'XYZ'
    cam_data.display_size = max(0.05, info.radius * 0.25)
    cam_data.show_composition_thirds = True
    cam_data.passepartout_alpha = 0.85

    parts = {'PIVOT': pivot, 'AIM': aim, 'BASE': base, 'CAMERA': cam}
    apply_frame(context, cam, parts, fr, info, params, shot_key, label)
    return cam, fr, True


def apply_frame(context, cam, parts, fr, info, params, shot_key, label=None):
    """Write a framing solution into an existing rig."""
    pivot, aim, base = parts['PIVOT'], parts['AIM'], parts['BASE']
    target_con = pivot.constraints.get("CCA Follow Target")
    target = target_con.target if target_con else None
    # ensure_subject_target() always places the target on the subject centre,
    # so the pivot offset is zero; without a target the pivot sits there itself.
    pivot.location = (0.0, 0.0, 0.0) if target else info.center
    pivot.rotation_euler = (0.0, 0.0, 0.0)
    aim.location = fr.aim - info.center
    base.location = fr.position - info.center
    cam.location = (0.0, 0.0, 0.0)
    cam.rotation_euler = (0.0, 0.0, fr.roll)

    data = cam.data
    data.type = 'PERSP'
    data.lens = fr.lens
    data.sensor_width = params["sensor_width"]
    data.sensor_height = params["sensor_height"]
    data.sensor_fit = params["sensor_fit"]
    data.shift_x = fr.shift_x
    data.shift_y = fr.shift_y
    near_depth = max(1e-3, getattr(fr, "subject_near", fr.distance - info.radius))
    data.clip_start = max(0.001, min(0.1, near_depth * 0.2))
    data.clip_end = max(data.clip_end, (fr.distance + info.radius) * 20.0)

    meta = {
        "version": 1,
        "shot": shot_key,
        "label": label,
        "subject_key": subject_key(info),
        "subject": analysis.subject_info_to_dict(info),
        "params": {k: v for k, v in params.items() if k != "region"},
        "region": list(params["region"]) if params.get("region") else None,
        "distance": fr.distance,
        "subject_depth": getattr(fr, "subject_depth", info.depth),
        "warnings": fr.warnings,
    }
    write_meta(cam, meta)
    return cam


def read_meta(cam):
    if cam is None:
        return None
    raw = cam.get(META_KEY)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return None


def write_meta(cam, meta):
    cam[META_KEY] = json.dumps(meta)


def is_cca_camera(obj):
    return obj is not None and obj.type == 'CAMERA' and scene_org.role_of(obj) == 'CAMERA'


def parts_for_camera(cam):
    rig_id = scene_org.rig_of(cam)
    if not rig_id:
        return None
    parts = scene_org.rig_parts(rig_id)
    if not all(k in parts for k in ('PIVOT', 'BASE', 'AIM')):
        return None
    parts['CAMERA'] = cam
    return parts


def rig_is_animated(parts):
    for key in ('PIVOT', 'BASE', 'AIM'):
        ad = parts[key].animation_data
        if ad is not None and ad.action is not None:
            return True
    return False


def ensure_focus_empty(context, parts):
    focus = parts.get('FOCUS')
    if focus is None:
        rigs = scene_org.production_collection(context.scene, 'CAMERA_RIGS')
        aim = parts['AIM']
        focus = _new_empty(aim.name.replace("_Aim", "_Focus"), 'SINGLE_ARROW',
                           aim.empty_display_size, 'FOCUS', scene_org.rig_of(aim), rigs,
                           parent=parts['PIVOT'])
        focus.location = aim.location.copy()
        parts['FOCUS'] = focus
    return focus


def delete_rig(cam):
    """Delete a CCA camera rig (only tagged objects of that rig)."""
    from . import history
    rig_id = scene_org.rig_of(cam)
    if not rig_id:
        return 0
    n = 0
    parts = list(scene_org.iter_tagged(rig=rig_id))
    for obj in parts:  # a converted user camera is given back, never deleted
        if obj.get(history.CONVERTED_KEY):
            history.restore_user_camera(obj)
    for obj in parts:
        if scene_org.role_of(obj) is not None:
            scene_org.remove_object_safely(obj)
            n += 1
    return n


# ---------------------------------------------------------------------------
# Converting a user camera into a CCA rig
# ---------------------------------------------------------------------------

def _take_effects_off(scene, cam):
    """Remove the add-on's speed ramp, transition keys and shake. Returns the shake record, if any."""
    from . import camfx, shake
    shaken = None
    if shake.has_shake(cam):
        shaken = json.loads(cam[shake.SHAKE_TAG])
    if shaken is None and camfx.TRANSITION_KEY not in cam and "cca_ramp" not in cam:
        return None
    camfx.remove_speed_ramp(cam)
    camfx.remove_transitions(scene, only=cam)
    shake.remove_shake(cam)
    scene.frame_set(scene.frame_current)
    return shaken


def convert_camera(context, cam, aim_point, user_camera=True):
    """Wrap an existing camera in a rig without deleting its animation.

    The camera's own action (if any) is kept on a fake user and unassigned so
    the rig can drive the camera; its name is recorded on the camera.
    """
    from . import history
    scene = context.scene
    # effects added earlier must not become part of the remembered original; the shake continues on the rig
    shaken = _take_effects_off(scene, cam)
    if user_camera and scene_org.role_of(cam) is None:
        history.remember_user_camera(cam)
    rig_id = scene_org.new_rig_id(scene)
    rigs = scene_org.production_collection(scene, 'CAMERA_RIGS')
    world = cam.matrix_world.copy()
    position = world.translation.copy()
    size = max(0.05, (position - aim_point).length * 0.05)

    kept_action = None
    ad = cam.animation_data
    if ad is not None and ad.action is not None:
        kept_action = ad.action
        kept_action.use_fake_user = True
        cam["cca_original_action"] = kept_action.name
        ad.action = None

    # roll of the original camera relative to a level look-at
    direction = (position - aim_point).normalized()
    right, up = framing.camera_basis(direction, 0.0)
    cam_right = world.to_3x3().normalized() @ Vector((1.0, 0.0, 0.0))
    roll = math.atan2(cam_right.dot(up), cam_right.dot(right))

    pivot = _new_empty(f"{cam.name}_Pivot", 'CIRCLE', size * 2, 'PIVOT', rig_id, rigs)
    pivot.location = aim_point
    aim = _new_empty(f"{cam.name}_Aim", 'PLAIN_AXES', size, 'AIM', rig_id, rigs, parent=pivot)
    base = _new_empty(f"{cam.name}_Base", 'CUBE', size * 0.5, 'BASE', rig_id, rigs, parent=pivot)
    base.location = position - aim_point
    track = base.constraints.new('TRACK_TO')
    track.name = "CCA Aim Lock"
    track.target = aim
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'

    cam.parent = base
    cam.matrix_parent_inverse.identity()
    cam.location = (0.0, 0.0, 0.0)
    cam.rotation_mode = 'XYZ'
    cam.rotation_euler = (0.0, 0.0, roll)
    scene_org.tag(cam, 'CAMERA', rig_id)
    if shaken is not None:
        from . import shake
        st = scene.cca
        shake.apply_shake(context, cam, shaken["profile"], st, frame_range=shaken.get("range"),
                          intensity_scale=shaken.get("intensity", 1.0) / max(st.shake_intensity, 1e-6))
    return kept_action


def duplicate_rig(context, cam):
    """Duplicate a whole camera rig (independent controls, actions and camera data)."""
    from . import history
    parts = parts_for_camera(cam)
    if parts is None:
        return None
    new_id = scene_org.new_rig_id(context.scene)
    mapping = {}
    for role, obj in parts.items():
        new = obj.copy()
        if role == 'CAMERA':
            new.data = obj.data.copy()
        new[scene_org.RIG_KEY] = new_id
        for key in (history.CONVERTED_KEY, "cca_original_action"):   # only the original is the user's camera
            if key in new:
                del new[key]
        new.name = scene_org.unique_name(obj.name)
        ad = obj.animation_data
        if ad is not None and ad.action is not None:
            new.animation_data.action = ad.action.copy()
        for coll in obj.users_collection:
            coll.objects.link(new)
        mapping[obj] = new
    for old, new in mapping.items():
        if old.parent in mapping:
            new.parent = mapping[old.parent]
            new.matrix_parent_inverse = old.matrix_parent_inverse.copy()
        for con in new.constraints:
            tgt = getattr(con, "target", None)
            if tgt in mapping:
                con.target = mapping[tgt]
    new_cam = mapping[cam]
    dof = new_cam.data.dof
    if dof.focus_object in mapping:
        dof.focus_object = mapping[dof.focus_object]
    meta = read_meta(new_cam)
    if meta is not None:
        meta["label"] = (meta.get("label") or "") + " copy"
        write_meta(new_cam, meta)
    return new_cam
