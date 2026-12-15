"""Cinematic lighting studio.

Lights are placed in the subject frame relative to the camera direction (a
key at -45° is always 45° off the lens axis, whatever the subject
orientation) and are rotated to point at the actual subject or background.
Existing scene lights are never deleted; regenerating only replaces lights the
add-on created for the same subject.
"""

import math

import bpy
from mathutils import Vector

from . import scene_org, rig as rigmod
from .presets_data import LIGHTING

LIGHT_RIG_ROLE = "LIGHT_RIG"

# Exposure calibration. Measured in Cycles (white Lambert surface, Standard view): a point / spot light
# of power P gives a pixel value of P / (4 pi^2 d^2); an area light gives P / (pi^2 (d^2 + X)), where X grows
# with the light's size (X = 0.15 (sx^2 + sy^2) for squares and strips, D^2 / 4 for disks).
# Every light is therefore set from the *pixel value* it should produce on a white surface:
# the key gives EXPOSURE_KEY (a white product reads bright but keeps its detail, an 80 % grey product about
# 0.72), and every other light is a ratio of the key taken from the preset (fill 1:4, rim, top ...).
EXPOSURE_KEY = 0.9
BACKGROUND_LEVEL = 0.8


def calibrated_energy(ltype, value, dist_m, size_x=0.0, size_y=0.0, shape='SQUARE'):
    """Light power (W) that lights a white surface ``dist_m`` away to the pixel value ``value``."""
    d2 = max(dist_m, 1e-3) ** 2
    if ltype == 'AREA':
        if shape in {'DISK', 'ELLIPSE'}:
            x = (size_x * size_y) / 4.0
        else:
            x = 0.15 * (size_x ** 2 + size_y ** 2)
        return max(0.0, value * math.pi ** 2 * (d2 + x))
    if ltype == 'SUN':
        return max(0.0, value * math.pi)
    return max(0.0, value * 4.0 * math.pi ** 2 * d2)


def _scene_scale(scene):
    us = scene.unit_settings
    return us.scale_length if us.system != 'NONE' else 1.0


def _camera_azimuth(info, cam):
    """Camera azimuth in the subject frame (degrees), 0 = subject front."""
    if cam is None:
        return 0.0
    d = cam.matrix_world.translation - info.center
    d.z = 0.0
    if d.length < 1e-6:
        return 0.0
    d.normalize()
    return math.degrees(math.atan2(d.dot(info.right), d.dot(info.front)))


def _rig_collections(subject_key):
    for coll in bpy.data.collections:
        if coll.get(scene_org.ROLE_KEY) == LIGHT_RIG_ROLE and coll.get(scene_org.SUBJECT_KEY) == subject_key:
            yield coll


def remove_light_rigs(subject_key=None):
    """Remove CCA light rigs (all, or only those of one subject)."""
    n = 0
    for coll in list(bpy.data.collections):
        if coll.get(scene_org.ROLE_KEY) != LIGHT_RIG_ROLE:
            continue
        if subject_key is not None and coll.get(scene_org.SUBJECT_KEY) != subject_key:
            continue
        for obj in list(coll.objects):
            if scene_org.role_of(obj) in {'LIGHT', 'LIGHT_TARGET'}:
                scene_org.remove_object_safely(obj)
                n += 1
        if len(coll.objects) == 0 and len(coll.children) == 0:
            bpy.data.collections.remove(coll)
    return n


def build(context, info, preset_key, st, cam=None):
    scene = context.scene
    label, _desc, specs = LIGHTING[preset_key]
    key = rigmod.subject_key(info)
    if st.light_replace_previous:
        remove_light_rigs(key)

    parent = scene_org.production_collection(scene, 'LIGHTING')
    coll = bpy.data.collections.new(scene_org.unique_name(f"CCA Lights - {label}", bpy.data.collections))
    scene_org.tag(coll, LIGHT_RIG_ROLE)
    coll[scene_org.SUBJECT_KEY] = key
    coll["cca_preset"] = preset_key
    parent.children.link(coll)

    cam_az = _camera_azimuth(info, cam)
    radius = max(info.radius, 1e-3)
    k = _scene_scale(scene)
    cam_dir = info.direction(cam_az, 0.0)
    bg_point = info.center - cam_dir * radius * 2.5
    tint = Vector(st.light_tint)

    from . import commercial
    floor_z = commercial.floor_height(scene, info)

    subject_target = None
    bg_target = None
    if st.light_use_constraints:
        subject_target = bpy.data.objects.new(scene_org.unique_name(f"CCA_LightTarget_{label}"), None)
        subject_target.empty_display_type = 'SPHERE'
        subject_target.empty_display_size = radius * 0.05
        subject_target.location = info.center
        scene_org.tag(subject_target, 'LIGHT_TARGET')
        coll.objects.link(subject_target)
        primary = bpy.data.objects.get(info.primary) if info.primary else None
        if st.follow_subject and primary is not None:
            subject_target.parent = primary
            subject_target.matrix_parent_inverse = primary.matrix_world.inverted()

    created = []
    counts = {}
    for spec in specs:
        role = spec["role"]
        counts[role] = counts.get(role, 0) + 1
        suffix = f"{role.title()}{'' if counts[role] == 1 else counts[role]}"
        name = scene_org.unique_name(f"CCA_{preset_key.title().replace('_', '')}_{suffix}")

        if spec["aim"] == 'BACKGROUND':
            loc = info.center - cam_dir * radius * 1.3 + info.up * (radius * 0.15) \
                + info.right * (radius * 0.4 * math.sin(math.radians(spec["az"])))
            # a big panel standing half under the floor draws a hard line across it: lift it clear
            half = radius * (spec["size_y"] or spec["size"]) * st.light_softness * 0.5
            lift = max(0.0, floor_z + half * 1.1 - loc.z) if spec["type"] == 'AREA' else 0.0
            loc = loc + info.up * lift
            aim_at = bg_point + info.up * lift
        else:
            dist = radius * spec["dist"] * st.light_distance
            d = info.direction(cam_az + spec["az"], spec["el"])
            loc = info.center + d * dist
            aim_at = info.center

        ltype = spec["type"]
        data = bpy.data.lights.new(name, ltype)
        data.color = tuple(max(0.0, min(1.0, c * t)) for c, t in zip(spec["color"], tint))
        size = radius * spec["size"] * st.light_softness
        size_y = radius * spec["size_y"] * st.light_softness if spec["size_y"] else None
        if ltype == 'AREA':
            if size_y:
                data.shape = 'RECTANGLE'
                data.size = max(0.001, size)
                data.size_y = max(0.001, size_y)
            else:
                data.shape = 'DISK' if preset_key in {'HOLLYWOOD', 'LUXURY_PRODUCT', 'PRO_PRODUCT'} else 'SQUARE'
                data.size = max(0.001, size)
        elif ltype == 'SPOT':
            data.spot_size = math.radians(spec["spot"])
            data.spot_blend = spec["blend"]
            data.shadow_soft_size = max(0.0, size)
        else:
            data.shadow_soft_size = max(0.0, size)
        # distance to the lit surface (the near side of the subject, or the backdrop)
        if spec["aim"] == 'BACKGROUND':
            surf = (loc - aim_at).length
        else:
            surf = max((loc - aim_at).length - radius * 0.6, radius * 0.25)
        target = EXPOSURE_KEY * spec["power"] * (BACKGROUND_LEVEL if spec["aim"] == 'BACKGROUND' else 1.0)
        data.energy = calibrated_energy(ltype, target * st.light_intensity, surf * k,
                                        size * k, (size_y or size) * k, getattr(data, "shape", 'SQUARE'))

        obj = bpy.data.objects.new(name, data)
        obj.location = loc
        obj.rotation_mode = 'QUATERNION'
        obj.rotation_quaternion = (aim_at - loc).to_track_quat('-Z', 'Y')
        obj.rotation_mode = 'XYZ'
        scene_org.tag(obj, 'LIGHT')
        obj["cca_light_role"] = role
        coll.objects.link(obj)

        if st.light_use_constraints:
            if spec["aim"] == 'BACKGROUND':
                if bg_target is None:
                    bg_target = bpy.data.objects.new(scene_org.unique_name(f"CCA_BackgroundTarget_{label}"), None)
                    bg_target.empty_display_type = 'PLAIN_AXES'
                    bg_target.empty_display_size = radius * 0.1
                    bg_target.location = aim_at
                    scene_org.tag(bg_target, 'LIGHT_TARGET')
                    coll.objects.link(bg_target)
                tgt = bg_target
            else:
                tgt = subject_target
            con = obj.constraints.new('TRACK_TO')
            con.name = "CCA Aim Light"
            con.target = tgt
            con.track_axis = 'TRACK_NEGATIVE_Z'
            con.up_axis = 'UP_Y'
        created.append(obj)
    commercial.link_floor_lights(scene)
    return coll, created


def set_other_lights_hidden(scene, hide):
    """Hide / restore non-CCA lights (reversible, never deletes)."""
    n = 0
    for obj in scene.objects:
        if obj.type != 'LIGHT' or scene_org.role_of(obj) == 'LIGHT':
            continue
        if hide:
            if "cca_prev_hide" not in obj:
                obj["cca_prev_hide"] = [int(obj.hide_render), int(obj.hide_viewport)]
            obj.hide_render = True
            obj.hide_viewport = True
            n += 1
        elif "cca_prev_hide" in obj:
            prev = list(obj["cca_prev_hide"])
            obj.hide_render = bool(prev[0])
            obj.hide_viewport = bool(prev[1])
            del obj["cca_prev_hide"]
            n += 1
    return n
