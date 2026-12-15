"""Camera timing effects: speed ramp (slow motion in the middle of a move) and transitions between shots.

Speed ramp re-samples the existing camera animation through a time curve; the original actions are kept
(with a fake user) and are put back exactly by Remove Speed Ramp.
Transitions add a few keys on the two cameras around a cut (zoom punch, roll spin) or a colour card that
fades out and in; every key they add is recorded so Remove Transitions deletes exactly those.
"""

import json
import math

import bpy

from . import compat, scene_org, rig as rigmod
from .commercial import (TRANSITION_CARD_ROLE, card_depth, card_plane, fade_material, frame_size_at,
                         key_fade, _remove_role)

RAMP_KEY = "cca_ramp_backup"
TRANSITION_KEY = "cca_transition_keys"


class CamFXError(Exception):
    pass


# ---------------------------------------------------------------------------
# Speed ramp
# ---------------------------------------------------------------------------

def _smoothstep(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def speed_profile(u, centre, width, slow):
    """Relative playback speed at normalised time u: 1 outside the ramp, ``slow`` inside it."""
    half = max(width * 0.5, 1e-3)
    edge = half * 0.6
    d = abs(u - centre)
    if d <= half - edge:
        w = 1.0
    elif d >= half + edge:
        w = 0.0
    else:
        w = 1.0 - _smoothstep((d - (half - edge)) / (2.0 * edge))
    return 1.0 + (slow - 1.0) * w


def time_map(n, centre, width, slow, steps=2000):
    """Source time (0..1) for output frames 0..n: the move covers the same total span, playing fast,
    then slowing to ``slow`` around ``centre`` and speeding up again."""
    acc = [0.0]
    for i in range(steps):
        u = (i + 0.5) / steps
        acc.append(acc[-1] + speed_profile(u, centre, width, slow) / steps)
    total = acc[-1]
    out = []
    for f in range(n + 1):
        x = f / max(n, 1) * steps
        i = min(int(x), steps - 1)
        t = x - i
        out.append((acc[i] + (acc[i + 1] - acc[i]) * t) / total)
    return out


def ramp_targets(cam):
    ids = [cam, cam.data]
    parts = rigmod.parts_for_camera(cam)
    if parts:
        ids += [parts[k] for k in ('PIVOT', 'BASE', 'AIM', 'FOCUS') if parts.get(k) is not None]
    return [i for i in ids if i.animation_data is not None and i.animation_data.action is not None]


def animated_range(ids):
    frames = [kp.co.x for i in ids for fc in compat.action_fcurves(i) for kp in fc.keyframe_points]
    if not frames:
        return None
    return int(math.floor(min(frames))), int(math.ceil(max(frames)))


def apply_speed_ramp(cam, st):
    ids = ramp_targets(cam)
    if not ids:
        raise CamFXError("The active camera has no animation to ramp. Apply a movement first.")
    remove_speed_ramp(cam)
    ids = ramp_targets(cam)
    rng = animated_range(ids)
    if rng is None or rng[1] - rng[0] < 4:
        raise CamFXError("The camera move is too short for a speed ramp.")
    start, end = rng
    n = end - start
    tmap = time_map(n, st.ramp_center, st.ramp_width, st.ramp_slow)
    for idd in ids:
        ad = idd.animation_data
        original = ad.action
        backup = original.copy()
        backup.name = scene_org.unique_name(f"CCA_RampBackup_{idd.name}", bpy.data.actions)
        backup.use_fake_user = True
        backup["cca_role"] = "RAMP_BACKUP"
        idd[RAMP_KEY] = json.dumps({"original": original.name, "backup": backup.name})
        for fc in compat.action_fcurves(idd):
            samples = [fc.evaluate(start + s * n) for s in tmap]
            for mod in list(fc.modifiers):
                fc.modifiers.remove(mod)
            kps = fc.keyframe_points
            for i in reversed(range(len(kps))):
                if start - 1e-4 <= kps[i].co.x <= end + 1e-4:
                    kps.remove(kps[i])
            for f, v in enumerate(samples):
                kp = fc.keyframe_points.insert(start + f, v, options={'FAST'})
                kp.interpolation = 'LINEAR'
            fc.update()
    cam["cca_ramp"] = json.dumps({"start": start, "end": end})
    return start, end


def remove_speed_ramp(cam):
    n = 0
    for idd in [cam, cam.data] + [p for k, p in (rigmod.parts_for_camera(cam) or {}).items()
                                  if k in ('PIVOT', 'BASE', 'AIM', 'FOCUS')]:
        raw = idd.get(RAMP_KEY)
        if raw is None:
            continue
        try:
            info = json.loads(raw)
        except (TypeError, ValueError):
            info = {}
        backup = bpy.data.actions.get(info.get("backup", ""))
        ad = idd.animation_data
        if backup is not None and ad is not None:
            ramped = ad.action
            backup.use_fake_user = False
            if "cca_role" in backup:
                del backup["cca_role"]
            ad.action = backup
            if compat.version_at_least(4, 4) and getattr(ad, "action_slot", None) is None:
                slots = getattr(backup, "slots", None)
                if slots:
                    ad.action_slot = slots[0]
            if ramped is not None and ramped != backup and ramped.users == 0:
                bpy.data.actions.remove(ramped)
            name = info.get("original")
            if name and backup.name != name and bpy.data.actions.get(name) is None:
                backup.name = name
        del idd[RAMP_KEY]
        n += 1
    if "cca_ramp" in cam:
        del cam["cca_ramp"]
    return n


# ---------------------------------------------------------------------------
# Transitions between shots
# ---------------------------------------------------------------------------

TRANSITIONS = [
    ('ZOOM', "Zoom Punch", "The outgoing shot punches in, the next one lands from a zoom"),
    ('SPIN', "Spin", "The camera rolls 90° out of one shot and into the next"),
    ('FADE_BLACK', "Fade Through Black", "Dip to black between the shots"),
    ('FADE_WHITE', "Fade Through White", "Flash to white between the shots"),
    ('FADE_BRAND', "Fade Through Brand Colour", "Dip to the brand kit's main colour"),
]


def _record(cam, entries):
    raw = cam.get(TRANSITION_KEY)
    data = json.loads(raw) if raw else []
    data.extend(entries)
    cam[TRANSITION_KEY] = json.dumps(data)


def _key(idd, path, index, frame, value, record, owner):
    target = idd.path_resolve(path) if index is not None else None
    if index is None:
        setattr(idd, path, value)
    else:
        target[index] = value
    created = compat.find_fcurve(idd, path, index or 0) is None
    if index is None:
        idd.keyframe_insert(path, frame=frame)
    else:
        idd.keyframe_insert(path, index=index, frame=frame)
    record.append({"id": "data" if idd is owner.data else "obj", "path": path, "index": index,
                   "frame": frame, "created": created})


def add_transition(scene, shot_a, shot_b, kind, length, st):
    cam_a, cam_b = shot_a.camera, shot_b.camera
    if cam_a is None or cam_b is None:
        raise CamFXError("Both shots need a camera.")
    cut = shot_b.frame_start
    length = max(2, int(length))
    if kind == 'ZOOM':
        for cam, frames in ((cam_a, ((cut - length, 1.0), (cut - 1, 2.4))),
                            (cam_b, ((cut, 2.4), (cut + length, 1.0)))):
            rec = []
            base = cam.data.lens
            for f, k in frames:
                _key(cam.data, "lens", None, f, base * k, rec, cam)
            cam.data.lens = base
            _ease(cam.data, "lens", 0, [f for f, _k in frames], 'EASE_IN' if cam is cam_a else 'EASE_OUT')
            rec.append({"rest": {"lens": base}})
            _record(cam, rec)
    elif kind == 'SPIN':
        for cam, frames in ((cam_a, ((cut - length, 0.0), (cut - 1, 90.0))),
                            (cam_b, ((cut, -90.0), (cut + length, 0.0)))):
            rec = []
            r0 = cam.rotation_euler[2]
            for f, deg in frames:
                _key(cam, "rotation_euler", 2, f, r0 + math.radians(deg), rec, cam)
            cam.rotation_euler[2] = r0
            _ease(cam, "rotation_euler", 2, [f for f, _d in frames], 'EASE_IN' if cam is cam_a else 'EASE_OUT')
            rec.append({"rest": {"roll": r0}})
            _record(cam, rec)
    else:
        color = {'FADE_BLACK': (0.0, 0.0, 0.0), 'FADE_WHITE': (1.0, 1.0, 1.0)}.get(kind, tuple(st.brand_color_main))
        for cam, frames in ((cam_a, ((cut - length, 0.0), (cut - 1, 1.0))),
                            (cam_b, ((cut - 1, 1.0), (cut + length - 1, 0.0)))):
            mat = fade_material("CCA_TransitionCard", 'TRANSITION_MATERIAL', color)
            key_fade(mat, frames)
            depth = card_depth(cam)
            fw, fh, _c = frame_size_at(scene, cam, depth)
            card = card_plane(scene, cam, "CCA_TransitionCard", TRANSITION_CARD_ROLE, mat, fw * 1.05, fh * 1.05,
                              order=3)
            card["cca_transition_cut"] = cut
    return cut


def _ease(idd, path, index, frames, easing):
    fc = compat.find_fcurve(idd, path, index)
    if fc is None:
        return
    for kp in fc.keyframe_points:
        if any(abs(kp.co.x - f) < 1e-3 for f in frames):
            kp.interpolation = 'EXPO' if easing == 'EASE_IN' else 'QUAD'
            kp.easing = easing


def remove_transitions(scene, only=None):
    """Remove the transition keys of every camera and the cards; with ``only`` just that camera's keys."""
    n = 0
    for cam in [o for o in scene.objects if o.type == 'CAMERA' and TRANSITION_KEY in o and only in (None, o)]:
        try:
            entries = json.loads(cam[TRANSITION_KEY])
        except (TypeError, ValueError):
            entries = []
        rests = {}
        for e in entries:
            if "rest" in e:
                rests.update(e["rest"])
                continue
            idd = cam.data if e.get("id") == "data" else cam
            fc = compat.find_fcurve(idd, e["path"], e["index"] or 0)
            if fc is None:
                continue
            for kp in list(fc.keyframe_points):
                if abs(kp.co.x - e["frame"]) < 1e-3:
                    fc.keyframe_points.remove(kp)
                    n += 1
                    break
            if len(fc.keyframe_points) == 0:
                compat.remove_fcurve(idd, fc)
        if "lens" in rests and compat.find_fcurve(cam.data, "lens", 0) is None:
            cam.data.lens = rests["lens"]
        if "roll" in rests and compat.find_fcurve(cam, "rotation_euler", 2) is None:
            cam.rotation_euler[2] = rests["roll"]
        del cam[TRANSITION_KEY]
    if only is not None:
        return n
    cards = _remove_role(scene, TRANSITION_CARD_ROLE)
    for mat in list(bpy.data.materials):
        if mat.get(scene_org.ROLE_KEY) == 'TRANSITION_MATERIAL' and mat.users == 0:
            bpy.data.materials.remove(mat)
    return n + cards
