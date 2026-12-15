"""Output formats, real exports (verified on disk) and the preset library."""

import json
import os
import re

import bpy

from . import scene_org, rig as rigmod
from .presets_data import RESOLUTIONS, PLATFORMS, BUILTIN_LIBRARY


class ExportError(Exception):
    pass


# ---------------------------------------------------------------------------
# Output formats
# ---------------------------------------------------------------------------

def apply_resolution(scene, width, height, fps=None):
    """Change only resolution (and optionally frame rate); keep everything else."""
    r = scene.render
    r.resolution_x = int(width)
    r.resolution_y = int(height)
    r.resolution_percentage = 100
    r.pixel_aspect_x = 1.0
    r.pixel_aspect_y = 1.0
    if fps is not None:
        r.fps = int(fps)
        r.fps_base = 1.0


def apply_output_preset(scene, st):
    if st.output_mode == 'PLATFORM':
        _n, w, h, fps, _d = PLATFORMS[st.platform]
        apply_resolution(scene, w, h, fps if st.output_set_fps else None)
        return f"{w} x {h}" + (f" @ {fps} fps" if st.output_set_fps else "")
    if st.resolution_preset == 'CUSTOM':
        w, h = st.custom_res_x, st.custom_res_y
    else:
        _n, w, h = RESOLUTIONS[st.resolution_preset]
    apply_resolution(scene, w, h)
    return f"{w} x {h}"


def apply_motion_blur(scene, st):
    r = scene.render
    r.use_motion_blur = st.motion_blur
    r.motion_blur_shutter = st.motion_blur_shutter
    if hasattr(r, "motion_blur_position"):
        r.motion_blur_position = st.motion_blur_position


# ---------------------------------------------------------------------------
# Export helpers
# ---------------------------------------------------------------------------

def resolve_export_dir(st):
    """Absolute export folder without creating it.

    A blend-relative path ("//...") in an unsaved file has no base folder; Blender would resolve it
    against the process working directory (often the install folder), so it falls back to the home folder."""
    raw = (st.export_dir or "").strip()
    if raw.startswith("//") and not bpy.data.filepath:
        rel = raw[2:].strip("/\\") or "cinematic_export"
        return os.path.join(os.path.expanduser("~"), rel)
    path = bpy.path.abspath(raw) if raw else ""
    if not path:
        if bpy.data.filepath:
            path = os.path.join(os.path.dirname(bpy.data.filepath), "cinematic_export")
        else:
            path = os.path.join(os.path.expanduser("~"), "cinematic_export")
    return os.path.normpath(path)


def export_dir(st):
    path = resolve_export_dir(st)
    os.makedirs(path, exist_ok=True)
    return path


def safe_filename(name):
    name = re.sub(r'[^\w\-. ]+', "_", name).strip().strip(".")
    return name or "untitled"


def _verify(path):
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        raise ExportError(f"Export reported no error but no file was written: {path}")
    return path


def fbx_available():
    if not hasattr(bpy.ops.export_scene, "fbx"):
        return False
    try:
        bpy.ops.export_scene.fbx.get_rna_type()
        return True
    except (KeyError, AttributeError, RuntimeError):
        return False


def export_fbx(context, filepath, objects, bake=True, object_types=None, extra=None):
    if not fbx_available():
        raise ExportError("The FBX exporter is not available. Enable the bundled "
                          "'FBX format' add-on in Preferences > Add-ons.")
    objects = [o for o in objects if o is not None]
    if not objects:
        raise ExportError("Nothing to export.")
    view_layer = context.view_layer
    selectable = [o for o in objects if o.name in view_layer.objects and o.visible_get(view_layer=view_layer)]
    skipped = [o.name for o in objects if o not in selectable]
    if not selectable:
        raise ExportError("All objects to export are hidden or excluded from the view layer.")
    prev_sel = [o for o in view_layer.objects if o.select_get()]
    prev_active = view_layer.objects.active
    try:
        for o in prev_sel:
            o.select_set(False)
        for o in selectable:
            o.select_set(True)
        view_layer.objects.active = selectable[0]
        kwargs = dict(filepath=filepath, use_selection=True, bake_anim=bake,
                      bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False,
                      add_leaf_bones=False, apply_unit_scale=True)
        if object_types:
            kwargs["object_types"] = set(object_types)
        if extra:
            kwargs.update(extra)
        if os.path.exists(filepath):
            os.remove(filepath)
        result = bpy.ops.export_scene.fbx(**kwargs)
        if 'FINISHED' not in result:
            raise ExportError(f"FBX exporter returned {result}.")
    finally:
        for o in view_layer.objects:
            if o.select_get():
                o.select_set(False)
        for o in prev_sel:
            try:
                o.select_set(True)
            except RuntimeError:
                pass
        view_layer.objects.active = prev_active
    _verify(filepath)
    return filepath, skipped


def cca_cameras(scene):
    return [o for o in scene.objects if rigmod.is_cca_camera(o)]


def rig_objects(scene, cams):
    out = []
    for cam in cams:
        rig_id = scene_org.rig_of(cam)
        if rig_id:
            out += list(scene_org.iter_tagged(rig=rig_id, scene=scene))
        else:
            out.append(cam)
        parts = rigmod.parts_for_camera(cam)
        if parts:
            con = parts['PIVOT'].constraints.get("CCA Follow Target")
            if con and con.target and con.target not in out:
                out.append(con.target)
    return list(dict.fromkeys(out))


def shot_metadata(scene):
    shots = []
    for i, shot in enumerate(scene.cca_shots):
        cam = shot.camera
        entry = {
            "index": i + 1, "name": shot.name, "shot_type": shot.shot_type,
            "frame_start": shot.frame_start, "frame_end": shot.frame_end,
            "animation_profile": shot.animation_profile, "notes": shot.notes,
            "render_status": shot.render_status, "camera": cam.name if cam else None,
        }
        if cam is not None and cam.type == 'CAMERA':
            d = cam.data
            entry.update({
                "focal_length_mm": d.lens, "sensor_mm": [d.sensor_width, d.sensor_height],
                "sensor_fit": d.sensor_fit, "shift": [d.shift_x, d.shift_y],
                "dof": {"enabled": d.dof.use_dof, "f_stop": d.dof.aperture_fstop,
                        "focus_object": d.dof.focus_object.name if d.dof.focus_object else None,
                        "focus_distance": d.dof.focus_distance},
                "world_location": list(cam.matrix_world.translation),
            })
        shots.append(entry)
    r = scene.render
    return {
        "format": "CCA_SHOT_LIST", "version": 1, "scene": scene.name,
        "blender": ".".join(map(str, bpy.app.version)),
        "resolution": [r.resolution_x, r.resolution_y], "fps": r.fps / r.fps_base,
        "frame_range": [scene.frame_start, scene.frame_end], "shots": shots,
    }


def write_json(path, data):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    return _verify(path)


# ---------------------------------------------------------------------------
# Preset library
# ---------------------------------------------------------------------------

PRESET_FORMAT = "CCA_PRESET"
PRESET_VERSION = 1

# settings that a preset may store
PRESET_PROPS = (
    "shot_category", "shot_product", "shot_film", "shot_hero", "camera_body",
    "use_custom_lens", "custom_lens", "adj_azimuth", "adj_elevation", "adj_roll", "adj_aim_height",
    "use_custom_margins", "margin_x", "margin_y", "use_custom_placement", "place_x", "place_y",
    "distance_scale", "fit_mode", "fixed_distance",
    "movement", "duration", "move_amount", "speed", "ease_in", "ease_out", "acceleration",
    "deceleration", "smoothness", "motion_intensity", "loop_animation", "reverse_animation", "direction",
    "shake_profile", "shake_intensity", "shake_frequency", "shake_translation", "shake_rotation",
    "shake_randomness", "shake_decay", "shake_seed",
    "focus_mode", "dof_preset", "f_stop", "aperture_blades", "aperture_rotation", "aperture_ratio",
    "lighting_preset", "light_intensity", "light_distance", "light_softness", "light_tint",
    "fx_grade", "fx_grade_strength", "fx_bloom", "fx_bloom_amount", "fx_vignette", "fx_vignette_amount",
    "fx_streaks", "fx_streaks_amount", "fx_glow", "fx_glow_amount", "fx_contrast", "fx_contrast_amount",
    "composition_rule", "platform", "output_mode", "resolution_preset",
)
_ALIASES = {"grade": "fx_grade"}


def preset_dir():
    path = bpy.utils.user_resource('CONFIG', path=os.path.join("cinematic_camera_assistant", "presets"),
                                   create=True)
    os.makedirs(path, exist_ok=True)
    return path


def preset_path(name):
    return os.path.join(preset_dir(), safe_filename(name) + ".json")


def list_user_presets():
    out = []
    for fn in sorted(os.listdir(preset_dir())):
        if fn.lower().endswith(".json"):
            path = os.path.join(preset_dir(), fn)
            try:
                with open(path, encoding="utf-8") as fh:
                    data = json.load(fh)
                out.append((data.get("name") or fn[:-5], data.get("category", 'CUSTOM'), fn[:-5]))
            except (OSError, ValueError):
                out.append((fn[:-5] + " (unreadable)", 'INVALID', fn[:-5]))
    return out


def snapshot(st):
    data = {}
    for prop in PRESET_PROPS:
        v = getattr(st, prop)
        if hasattr(v, "__len__") and not isinstance(v, str):
            v = list(v)
        data[prop] = v
    return data


def validate_preset(obj):
    """Return a cleaned preset dict or raise ValueError."""
    if not isinstance(obj, dict):
        raise ValueError("Preset file must contain a JSON object.")
    if obj.get("format") != PRESET_FORMAT:
        raise ValueError("Not a Cinematic Camera Assistant preset (missing format tag).")
    if not isinstance(obj.get("version"), int) or obj["version"] > PRESET_VERSION:
        raise ValueError("Unsupported preset version.")
    name = obj.get("name")
    if not isinstance(name, str) or not name.strip() or len(name) > 64:
        raise ValueError("Preset name is missing or invalid.")
    data = obj.get("data")
    if not isinstance(data, dict):
        raise ValueError("Preset has no data section.")
    return {"format": PRESET_FORMAT, "version": PRESET_VERSION, "name": name.strip(),
            "category": str(obj.get("category", 'CUSTOM'))[:32], "data": data}


def apply_data(st, data):
    """Apply validated values; returns list of keys that were skipped."""
    skipped = []
    rna = st.bl_rna.properties
    for key, value in data.items():
        key = _ALIASES.get(key, key)
        if key not in PRESET_PROPS and key not in ("platform",):
            skipped.append(key)
            continue
        prop = rna.get(key)
        if prop is None:
            skipped.append(key)
            continue
        try:
            if prop.type == 'ENUM':
                if value not in prop.enum_items.keys():
                    skipped.append(key)
                    continue
            elif prop.type == 'BOOLEAN':
                value = bool(value)
            elif prop.type in {'INT', 'FLOAT'}:
                if getattr(prop, "array_length", 0):
                    if not isinstance(value, (list, tuple)) or len(value) != prop.array_length:
                        skipped.append(key)
                        continue
                    value = [max(prop.hard_min, min(prop.hard_max, float(v))) for v in value]
                else:
                    if isinstance(value, bool) or not isinstance(value, (int, float)):
                        skipped.append(key)
                        continue
                    value = max(prop.hard_min, min(prop.hard_max, value))
                    if prop.type == 'INT':
                        value = int(value)
            elif prop.type == 'STRING':
                value = str(value)[:256]
            setattr(st, key, value)
        except (TypeError, ValueError, AttributeError):
            skipped.append(key)
    return skipped


def save_preset(name, category, st, overwrite=False):
    path = preset_path(name)
    if os.path.exists(path) and not overwrite:
        raise FileExistsError(name)
    data = {"format": PRESET_FORMAT, "version": PRESET_VERSION, "name": name,
            "category": category, "data": snapshot(st)}
    write_json(path, data)
    return path


def load_preset(file_stem):
    path = os.path.join(preset_dir(), file_stem + ".json")
    with open(path, encoding="utf-8") as fh:
        return validate_preset(json.load(fh))


def builtin_preset(name):
    entry = BUILTIN_LIBRARY[name]
    return {"format": PRESET_FORMAT, "version": PRESET_VERSION, "name": name,
            "category": entry["category"], "data": dict(entry["data"])}


def rename_preset(file_stem, new_name, overwrite=False):
    data = load_preset(file_stem)
    new_path = preset_path(new_name)
    old_path = os.path.join(preset_dir(), file_stem + ".json")
    if os.path.exists(new_path) and os.path.normcase(new_path) != os.path.normcase(old_path) and not overwrite:
        raise FileExistsError(new_name)
    data["name"] = new_name
    write_json(new_path, data)
    if os.path.normcase(new_path) != os.path.normcase(old_path):
        os.remove(old_path)
    return new_path


def duplicate_preset(source, new_name, builtin=False, overwrite=False):
    data = builtin_preset(source) if builtin else load_preset(source)
    path = preset_path(new_name)
    if os.path.exists(path) and not overwrite:
        raise FileExistsError(new_name)
    data["name"] = new_name
    return write_json(path, data)


def delete_preset(file_stem):
    path = os.path.join(preset_dir(), file_stem + ".json")
    if os.path.exists(path):
        os.remove(path)
        return True
    return False


def import_preset(filepath, overwrite=False):
    with open(filepath, encoding="utf-8") as fh:
        raw = json.load(fh)
    data = validate_preset(raw)
    rna_keys = set(PRESET_PROPS) | set(_ALIASES)
    unknown = [k for k in data["data"] if k not in rna_keys]
    path = preset_path(data["name"])
    if os.path.exists(path) and not overwrite:
        raise FileExistsError(data["name"])
    write_json(path, data)
    return data["name"], unknown


def export_preset(file_stem, filepath, builtin=False):
    data = builtin_preset(file_stem) if builtin else load_preset(file_stem)
    return write_json(filepath, data)
