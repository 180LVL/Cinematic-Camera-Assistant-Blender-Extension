"""Studio templates: a complete look (settings + which studio pieces to build) saved as JSON and rebuilt
around any product in one click."""

import json
import os

import bpy

from . import production_io as pio

TEMPLATE_VERSION = 1

# settings that describe the session, the file or the UI - never part of a look
_SKIP = {
    "rna_type", "name", "ui_section", "show_tour", "presets", "preset_index", "preset_new_name",
    "preset_category", "template_name", "template_choice", "quality_estimate", "export_dir", "beat_file",
    "batch_collection", "subject_object", "subject_collection", "path_curve", "follow_target",
    "brand_logo", "brand_font", "use_selection", "last_analysis",
}

BUILD_STEPS = ("backdrop", "podium", "lighting", "reflect", "atmosphere", "cameras", "movement", "grade")

BUILTIN = {
    'LUXURY_DARK': {
        "name": "Luxury Dark (watches, jewellery, perfume)",
        "settings": {"lighting_preset": 'LUXURY_PRODUCT', "backdrop_style": 'ROUND',
                     "backdrop_color": [0.05, 0.048, 0.05], "backdrop_gradient": True,
                     "backdrop_color2": [0.13, 0.115, 0.1], "backdrop_halo": 0.75,
                     "podium_style": 'STEPS', "podium_color": [0.06, 0.06, 0.065], "podium_roughness": 0.25,
                     "reflect_color": [0.01, 0.01, 0.012], "reflect_roughness": 0.06,
                     "atmos_haze": 0.6, "atmos_beam": 1.0, "atmos_dust": 120,
                     "movement": 'SLOW_ROTATION', "fx_grade_enabled": True, "fx_grade": 'WARM_LUXE', "f_stop": 2.8},
        "build": {"backdrop": True, "podium": True, "lighting": True, "reflect": True, "atmosphere": True,
                  "cameras": 'PRO', "movement": True, "grade": True},
    },
    'CLEAN_WHITE': {
        "name": "Clean White Catalogue (e-commerce)",
        "settings": {"lighting_preset": 'HIGH_KEY', "backdrop_style": 'ROUND',
                     "backdrop_color": [0.95, 0.95, 0.95], "backdrop_gradient": False, "backdrop_halo": 0.0,
                     "backdrop_glow": 1.1,
                     "podium_style": 'CYLINDER', "podium_color": [0.96, 0.96, 0.96], "podium_roughness": 0.5,
                     "movement": 'TURNTABLE', "fx_grade_enabled": True, "fx_grade": 'NEUTRAL', "f_stop": 8.0},
        "build": {"backdrop": True, "podium": True, "lighting": True, "reflect": False, "atmosphere": False,
                  "cameras": 'PRO', "movement": True, "grade": True},
    },
    'TECH_LAUNCH': {
        "name": "Tech Launch (phones, headphones, gadgets)",
        "settings": {"lighting_preset": 'PRO_PRODUCT', "backdrop_style": 'ROUND',
                     "backdrop_color": [0.05, 0.06, 0.08], "backdrop_gradient": True,
                     "backdrop_color2": [0.12, 0.16, 0.24], "backdrop_halo": 0.8,
                     "podium_style": 'BOX', "podium_color": [0.08, 0.09, 0.11], "podium_roughness": 0.3,
                     "reflect_color": [0.02, 0.025, 0.035], "reflect_roughness": 0.04,
                     "atmos_haze": 0.4, "atmos_beam": 0.8, "atmos_dust": 0,
                     "movement": 'ARC', "fx_grade_enabled": True, "fx_grade": 'COOL_TECH', "f_stop": 4.0},
        "build": {"backdrop": True, "podium": True, "lighting": True, "reflect": True, "atmosphere": True,
                  "cameras": 'PRO', "movement": True, "grade": True},
    },
    'SOFT_BEAUTY': {
        "name": "Soft Beauty (cosmetics, skincare)",
        "settings": {"lighting_preset": 'SOFTBOX_COMMERCIAL', "backdrop_style": 'ROUND', "backdrop_glow": 0.35,
                     "backdrop_color": [0.93, 0.84, 0.82], "backdrop_gradient": True,
                     "backdrop_color2": [0.98, 0.93, 0.9], "backdrop_halo": 0.25,
                     "podium_style": 'CYLINDER', "podium_color": [0.98, 0.95, 0.93], "podium_roughness": 0.4,
                     "movement": 'PUSH_IN', "fx_grade_enabled": True, "fx_grade": 'SOFT_PASTEL', "f_stop": 4.0},
        "build": {"backdrop": True, "podium": True, "lighting": True, "reflect": False, "atmosphere": False,
                  "cameras": 'PRO', "movement": True, "grade": True},
    },
    'BOLD_SPORT': {
        "name": "Bold Sport (sneakers, drinks)",
        "settings": {"lighting_preset": 'PRO_PRODUCT', "backdrop_style": 'ROUND',
                     "backdrop_color": [0.09, 0.02, 0.008], "backdrop_gradient": True,
                     "backdrop_color2": [0.02, 0.008, 0.006], "backdrop_halo": 0.5,
                     "podium_style": 'HEX', "podium_color": [0.04, 0.04, 0.04], "podium_roughness": 0.2,
                     "reflect_color": [0.005, 0.005, 0.005], "reflect_roughness": 0.03,
                     "atmos_haze": 0.3, "atmos_beam": 1.4, "atmos_dust": 60,
                     "movement": 'ORBIT_180', "fx_grade_enabled": True, "fx_grade": 'CINEMATIC_CONTRAST', "f_stop": 2.8},
        "build": {"backdrop": True, "podium": True, "lighting": True, "reflect": True, "atmosphere": True,
                  "cameras": 'PRO', "movement": True, "grade": True},
    },
}


class TemplateError(Exception):
    pass


def template_dir():
    path = bpy.utils.user_resource('CONFIG', path=os.path.join("cinematic_camera_assistant", "templates"))
    try:
        os.makedirs(path, exist_ok=True)
    except FileExistsError:  # created at the same moment by another Blender instance
        pass
    return path


def user_templates():
    out = {}
    folder = template_dir()
    for fn in sorted(os.listdir(folder)):
        if not fn.lower().endswith(".json"):
            continue
        try:
            with open(os.path.join(folder, fn), encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get("type") == "cca_template":
            out["USER:" + os.path.splitext(fn)[0]] = data
    return out


def all_templates():
    out = dict(BUILTIN)
    out.update(user_templates())
    return out


def _settable(st):
    for prop in st.bl_rna.properties:
        if prop.identifier in _SKIP or prop.is_readonly or prop.type in {'POINTER', 'COLLECTION'}:
            continue
        yield prop


def capture_settings(st):
    data = {}
    for prop in _settable(st):
        v = getattr(st, prop.identifier)
        if prop.type == 'ENUM' and getattr(prop, "is_enum_flag", False):
            v = sorted(v)
        elif hasattr(v, "__len__") and not isinstance(v, str):
            v = list(v)
        data[prop.identifier] = v
    return data


def apply_settings(st, data):
    """Set every known value; enum values that no longer exist are skipped, never guessed."""
    props = {p.identifier: p for p in _settable(st)}
    skipped = []
    for key, value in data.items():
        prop = props.get(key)
        if prop is None:
            skipped.append(key)
            continue
        try:
            if prop.type == 'ENUM' and getattr(prop, "is_enum_flag", False):
                value = set(value)
            setattr(st, key, value)
        except (TypeError, ValueError, AttributeError):
            skipped.append(key)
    return skipped


def current_build(scene):
    from . import scene_org, studio_extras, commercial
    roles = {scene_org.role_of(o) for o in scene.objects}
    return {
        "backdrop": 'BACKDROP' in roles,
        "podium": bool(studio_extras.find_podiums(scene)),
        "lighting": any(o.type == 'LIGHT' and scene_org.role_of(o) is not None for o in scene.objects),
        "reflect": bool(commercial.find_reflect_floor(scene)),
        "atmosphere": bool(commercial.find_atmosphere(scene)),
        "cameras": 'PRO' if len(scene.cca_shots) >= 4 else 'HERO',
        "movement": True,
        "grade": True,
    }


def save_template(scene, st, name, overwrite=False):
    name = name.strip()
    if not name:
        raise TemplateError("Enter a template name.")
    path = os.path.join(template_dir(), pio.safe_filename(name) + ".json")
    if os.path.exists(path) and not overwrite:
        raise TemplateError(f"A template called '{name}' already exists.")
    data = {"type": "cca_template", "version": TEMPLATE_VERSION, "name": name,
            "settings": capture_settings(st), "build": current_build(scene)}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    return path


def delete_template(key):
    if not key.startswith("USER:"):
        raise TemplateError("Built-in templates cannot be deleted.")
    path = os.path.join(template_dir(), key[5:] + ".json")
    if os.path.isfile(path):
        os.remove(path)
        return True
    return False


def get_template(key):
    tpl = all_templates().get(key)
    if tpl is None:
        raise TemplateError("Template not found.")
    return tpl
