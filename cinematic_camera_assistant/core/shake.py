"""Procedural, reproducible and removable camera shake.

Shake is written to the camera's *delta* transform channels with additive
Noise F-Modifiers. Delta channels are separate from the regular location /
rotation channels, so user animation and rig animation are never modified;
removing the shake restores the exact previous delta values.
"""

import json
import math
import random

from . import compat
from .presets_data import SHAKE

SHAKE_TAG = "cca_shake"
MOD_NAME = "CCA Shake"
LOC = "delta_location"
ROT = "delta_rotation_euler"


def _subject_radius(cam):
    from . import rig as rigmod
    meta = rigmod.read_meta(cam)
    if meta:
        return float(meta.get("subject", {}).get("radius", 1.0))
    return max(0.25, cam.data.dof.focus_distance * 0.2 if cam.data.dof.focus_distance else 1.0)


def has_shake(cam):
    return bool(cam.get(SHAKE_TAG))


def remove_shake(cam):
    """Remove every CCA shake modifier and restore the original delta values."""
    raw = cam.get(SHAKE_TAG)
    rest = None
    if raw:
        try:
            rest = json.loads(raw).get("rest")
        except (TypeError, ValueError):
            rest = None
    removed = 0
    for path in (LOC, ROT):
        for idx in range(3):
            fc = compat.find_fcurve(cam, path, idx)
            if fc is None:
                continue
            for mod in list(fc.modifiers):
                ours = mod.name.startswith("CCA") if hasattr(mod, "name") else bool(raw)
                if mod.type == 'NOISE' and ours:
                    fc.modifiers.remove(mod)
                    removed += 1
            created = rest is not None and rest.get(f"{path}{idx}_created")
            if created and len(fc.modifiers) == 0 and len(fc.keyframe_points) <= 1:
                compat.remove_fcurve(cam, fc)
    if rest is not None:
        if not rest.get("had_action", True):
            compat.drop_empty_action(cam)
        cam.delta_location = rest.get("loc", (0.0, 0.0, 0.0))
        cam.delta_rotation_euler = rest.get("rot", (0.0, 0.0, 0.0))
    if SHAKE_TAG in cam:
        del cam[SHAKE_TAG]
    return removed


def apply_shake(context, cam, profile_key, st, frame_range=None, intensity_scale=1.0):
    """Add a shake layer. ``st`` is the add-on settings (seed, intensity...)."""
    if has_shake(cam):
        remove_shake(cam)
    name, loc_pct, rot_deg, scale, depth, loc_axes, rot_axes, decay_kind = SHAKE[profile_key]
    rng = random.Random(int(st.shake_seed))
    radius = _subject_radius(cam)
    intensity = st.shake_intensity * intensity_scale
    freq = max(0.01, st.shake_frequency)

    if frame_range is None and st.shake_use_range:
        frame_range = (st.shake_start, st.shake_start + st.shake_duration)
    decay = st.shake_decay
    if decay_kind == 'IMPACT':
        decay = max(decay, 0.85)
        if frame_range is None:
            frame_range = (context.scene.frame_current, context.scene.frame_current + st.shake_duration)

    rest = {"loc": list(cam.delta_location), "rot": list(cam.delta_rotation_euler),
            "had_action": compat.has_action(cam)}
    start_frame = context.scene.frame_start
    for path, weights, base_strength in (
            (LOC, loc_axes, radius * loc_pct / 100.0 * st.shake_translation),
            (ROT, rot_axes, math.radians(rot_deg) * st.shake_rotation)):
        for idx in range(3):
            existed = compat.find_fcurve(cam, path, idx) is not None
            fc = compat.ensure_fcurve(cam, path, idx, getattr(cam, path)[idx], start_frame)
            rest[f"{path}{idx}_created"] = not existed
            if fc is None:
                continue
            mod = fc.modifiers.new('NOISE')
            if hasattr(mod, "name"):
                mod.name = MOD_NAME
            mod.blend_type = 'ADD'
            mod.scale = max(0.05, scale / freq)
            mod.strength = base_strength * weights[idx] * intensity * 2.0
            mod.phase = rng.uniform(0.0, 1000.0)
            mod.offset = rng.uniform(-500.0, 500.0)
            mod.depth = int(min(6, depth + round(st.shake_randomness * 2)))
            if hasattr(mod, "roughness"):
                mod.roughness = 0.35 + 0.5 * st.shake_randomness
            if frame_range is not None:
                f0, f1 = frame_range
                length = max(1.0, f1 - f0)
                mod.use_restricted_range = True
                mod.frame_start = f0
                mod.frame_end = f1
                mod.blend_in = 1.0 if decay_kind == 'IMPACT' else min(length * 0.15, 12.0)
                mod.blend_out = length * max(0.05, min(0.95, decay)) if decay > 0 else min(length * 0.15, 12.0)
    cam[SHAKE_TAG] = json.dumps({
        "profile": profile_key, "seed": int(st.shake_seed), "intensity": intensity,
        "frequency": freq, "range": list(frame_range) if frame_range else None, "rest": rest,
    })
    warn = None
    if any(c.type in {'TRACK_TO', 'DAMPED_TRACK', 'LOCKED_TRACK'} and c.enabled for c in cam.constraints):
        warn = ("The camera has its own tracking constraint, which overrides rotation shake. "
                "Convert it to a Cinematic rig for full shake control.")
    return warn
