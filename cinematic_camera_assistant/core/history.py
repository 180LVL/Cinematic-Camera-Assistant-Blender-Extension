"""Change journal, history and "Reset Everything".

Every add-on operator is wrapped (see ``instrument``): the scene settings the add-on may touch are captured
before and after it runs, and the *first* original value of anything that changed is kept in the scene's
journal. ``reset_all`` puts those values back and removes everything the add-on created (all of it is
tagged), so the file returns to its state before the add-on was used. User data is never deleted.
"""

import contextlib
import functools
import json
import re

import bpy
from mathutils import Matrix

from . import scene_org

JOURNAL_KEY = "cca_journal"
HISTORY_KEY = "cca_history"
CONVERTED_KEY = "cca_converted"
HISTORY_MAX = 12
ACTION_ROLE = 'ACTION'
MARKER_RE = re.compile(r"^(CCA|CUT) \d{2} ")

# scene settings the add-on can change (missing ones are skipped per Blender version)
SCENE_PATHS = (
    "camera", "world", "frame_start", "frame_end", "use_preview_range", "frame_preview_start",
    "frame_preview_end", "use_nodes", "compositing_node_group",
    "render.fps", "render.fps_base", "render.resolution_x", "render.resolution_y",
    "render.resolution_percentage", "render.pixel_aspect_x", "render.pixel_aspect_y", "render.engine",
    "render.use_motion_blur", "render.motion_blur_shutter", "render.motion_blur_position",
    "render.film_transparent", "render.use_compositing", "render.filepath",
    "render.use_stamp", "render.use_stamp_note", "render.stamp_note_text",
    "render.image_settings.media_type", "render.image_settings.file_format",
    "render.image_settings.color_mode",
    "view_settings.view_transform", "view_settings.look", "view_settings.exposure", "view_settings.gamma",
    "cycles.samples", "cycles.use_denoising", "cycles.max_bounces", "cycles.use_adaptive_sampling",
    "cycles.adaptive_threshold", "eevee.taa_render_samples", "eevee.use_raytracing", "eevee.use_ssr",
    "eevee.use_gtao", "eevee.use_volumetric_lights",
)
_ID_POINTERS = {"camera": "objects", "world": "worlds", "compositing_node_group": "node_groups"}

_DEPTH = [0]


# ---------------------------------------------------------------------------
# capture / journal
# ---------------------------------------------------------------------------

def _resolve(scene, path):
    parts = path.split(".")
    obj = scene
    for p in parts[:-1]:
        obj = getattr(obj, p, None)
        if obj is None:
            return None, None
    if not hasattr(obj, parts[-1]):
        return None, None
    return obj, parts[-1]


def _plain(value):
    if isinstance(value, bpy.types.ID):
        return {"id": value.name}
    if isinstance(value, float):
        return round(value, 6)
    return value


def capture(scene):
    """Snapshot of everything the journal can restore (cheap: scalars and object visibility)."""
    snap = {}
    for path in SCENE_PATHS:
        owner, attr = _resolve(scene, path)
        if owner is None:
            continue
        try:
            value = getattr(owner, attr)
        except (AttributeError, RuntimeError):
            continue
        if value is None and path in _ID_POINTERS:
            snap["s:" + path] = None
        elif isinstance(value, (bool, int, float, str, bpy.types.ID)):
            snap["s:" + path] = _plain(value)
    for obj in scene.objects:
        if scene_org.role_of(obj) is not None:
            continue
        snap[f"o:{obj.name}:hide_render"] = bool(obj.hide_render)
        snap[f"o:{obj.name}:hide_viewport"] = bool(obj.hide_viewport)
        if obj.type == 'CAMERA' and not obj.get(CONVERTED_KEY):   # wrapped cameras keep their own record
            d = obj.data
            for attr in _CAM_DATA:
                if hasattr(d, attr):
                    snap[f"c:{obj.name}:{attr}"] = _plain(getattr(d, attr))
            for attr in _DOF:
                if hasattr(d.dof, attr):
                    snap[f"d:{obj.name}:{attr}"] = _plain(getattr(d.dof, attr))
            focus = d.dof.focus_object
            snap[f"d:{obj.name}:focus_object"] = focus.name if focus is not None else None
    return snap


def journal(scene):
    raw = scene.get(JOURNAL_KEY)
    try:
        return json.loads(raw) if raw else {}
    except (TypeError, ValueError):
        return {}


def _save_journal(scene, data):
    scene[JOURNAL_KEY] = json.dumps(data)


def commit(scene, before, label=None):
    """Keep the original value of everything that changed since ``before``."""
    try:
        after = capture(scene)
    except ReferenceError:
        return
    data = journal(scene)
    changed = False
    for key, old in before.items():
        if key not in data and after.get(key, old) != old:
            data[key] = old
            changed = True
    if changed:
        _save_journal(scene, data)
    if label:
        push_history(scene, label)


def push_history(scene, label):
    items = list(scene.get(HISTORY_KEY, []))
    items.append(str(label)[:60])
    scene[HISTORY_KEY] = items[-HISTORY_MAX:]


def history(scene):
    return [str(x) for x in scene.get(HISTORY_KEY, [])]


@contextlib.contextmanager
def recorded(scene):
    """Journal changes made outside an operator (panel settings that act on the scene right away)."""
    if _DEPTH[0] > 0:
        yield
        return
    before = capture(scene)
    yield
    commit(scene, before)


def _tag_new_actions(known):
    """Animation data created while an add-on operator ran belongs to the add-on."""
    for act in bpy.data.actions:
        if act.name not in known and scene_org.role_of(act) is None:
            scene_org.tag(act, ACTION_ROLE)


# operators that place or move cameras: afterwards a round studio must still enclose them
_MOVES_CAMERAS = {"generate_camera", "reframe", "multi_camera", "pro_angle_set", "one_click", "apply_movement",
                  "dolly_zoom", "apply_lens", "apply_lens_kit", "apply_camera_body", "apply_composition",
                  "apply_output", "podium_add", "podium_remove", "product_production", "follow_camera",
                  "action_preset", "path_apply", "pose_apply", "pose_go", "view_to_camera", "template_apply",
                  "convert_camera"}


def _keep_cameras_inside(context, idname):
    if idname not in _MOVES_CAMERAS:
        return
    from . import backdrop
    try:
        backdrop.ensure_encloses(context, context.scene.cca)
    except Exception as exc:  # a convenience, never a reason to fail the operator
        print("Cinematic Camera: backdrop size check skipped:", exc)


def _run_journaled(fn, label, self, context, args, idname=""):
    scene = getattr(context, "scene", None)
    if _DEPTH[0] > 0 or scene is None:
        return fn(self, context, *args)
    _DEPTH[0] += 1
    try:
        before = capture(scene)
    except Exception:  # never block an operator because of the journal
        before = None
    known_actions = {a.name for a in bpy.data.actions}
    try:
        result = fn(self, context, *args)
        if isinstance(result, set) and 'FINISHED' in result:
            _keep_cameras_inside(context, idname)
    finally:
        _DEPTH[0] -= 1
    _tag_new_actions(known_actions)
    if before is not None:
        try:
            commit(scene, before, label if isinstance(result, set) and 'FINISHED' in result else None)
        except Exception as exc:
            print("Cinematic Camera: journal update failed:", exc)
    return result


def _wrap(fn, label, name, idname=""):
    # Blender checks the argument count, so the wrappers keep the exact signatures
    if name == "invoke":
        def wrapper(self, context, event):
            return _run_journaled(fn, label, self, context, (event,), idname)
    else:
        def wrapper(self, context):
            return _run_journaled(fn, label, self, context, (), idname)
    functools.update_wrapper(wrapper, fn)
    wrapper._cca_wrapped = True
    return wrapper


def instrument(cls, skip=()):
    """Wrap execute / invoke of an add-on operator so its changes are journaled."""
    if getattr(cls, "bl_idname", "").split(".")[-1] in skip:
        return cls
    for name in ("execute", "invoke"):
        fn = cls.__dict__.get(name)
        if fn is not None and not getattr(fn, "_cca_wrapped", False):
            setattr(cls, name, _wrap(fn, getattr(cls, "bl_label", cls.__name__), name,
                                     getattr(cls, "bl_idname", "").split(".")[-1]))
    return cls


# ---------------------------------------------------------------------------
# converted user cameras
# ---------------------------------------------------------------------------

_CAM_DATA = ("lens", "lens_unit", "sensor_width", "sensor_height", "sensor_fit", "shift_x", "shift_y",
             "clip_start", "clip_end", "display_size", "show_passepartout", "passepartout_alpha",
             "show_composition_thirds", "show_composition_center", "show_composition_center_diagonal",
             "show_composition_golden", "show_composition_golden_tria_a", "show_composition_golden_tria_b",
             "show_composition_harmony_tri_a", "show_composition_harmony_tri_b")
_DOF = ("use_dof", "focus_distance", "aperture_fstop", "aperture_blades", "aperture_ratio", "aperture_rotation")


def _flat(m):
    return [v for row in m for v in row]


def remember_user_camera(cam):
    """Store how a user camera looked before it was wrapped in a rig (called once)."""
    if cam.get(CONVERTED_KEY):
        return
    d = cam.data
    ad = cam.animation_data
    dad = d.animation_data
    state = {
        "parent": cam.parent.name if cam.parent else None,
        "parent_type": cam.parent_type,
        "parent_inverse": _flat(cam.matrix_parent_inverse),
        "location": list(cam.location), "rotation_mode": cam.rotation_mode,
        "rotation_euler": list(cam.rotation_euler), "rotation_quaternion": list(cam.rotation_quaternion),
        "scale": list(cam.scale),
        "action": ad.action.name if ad and ad.action else None,
        "action_fake_user": bool(ad.action.use_fake_user) if ad and ad.action else False,
        "data_action": dad.action.name if dad and dad.action else None,
        "data": {k: _plain(getattr(d, k)) for k in _CAM_DATA if hasattr(d, k)},
        "dof": {k: _plain(getattr(d.dof, k)) for k in _DOF if hasattr(d.dof, k)},
        "focus_object": d.dof.focus_object.name if d.dof.focus_object else None,
        "constraints": [c.name for c in cam.constraints],
    }
    cam[CONVERTED_KEY] = json.dumps(state)


def _drop_action(id_data, keep_name):
    ad = id_data.animation_data
    if ad is None or ad.action is None or ad.action.name == keep_name:
        return
    act = ad.action
    ad.action = None
    if act.users == 0 and not act.use_fake_user:
        bpy.data.actions.remove(act)


def _strip_cca_keys(id_data):
    for key in [k for k in id_data.keys() if k.startswith("cca_")]:
        del id_data[key]


def restore_user_camera(cam):
    """Give a converted camera back exactly as it was and make it a plain user camera again."""
    raw = cam.get(CONVERTED_KEY)
    if not raw:
        return False
    s = json.loads(raw)
    world = cam.matrix_world.copy()
    _drop_action(cam, s["action"])
    if s["action"]:
        act = bpy.data.actions.get(s["action"])
        if act is not None:
            if cam.animation_data is None:
                cam.animation_data_create()
            cam.animation_data.action = act
            act.use_fake_user = s.get("action_fake_user", False)
    d = cam.data
    _drop_action(d, s["data_action"])
    if s["data_action"]:
        act = bpy.data.actions.get(s["data_action"])
        if act is not None:
            if d.animation_data is None:
                d.animation_data_create()
            d.animation_data.action = act
    for k, v in s["data"].items():
        try:
            setattr(d, k, v)
        except (AttributeError, TypeError, ValueError):
            pass
    for k, v in s["dof"].items():
        try:
            setattr(d.dof, k, v)
        except (AttributeError, TypeError, ValueError):
            pass
    d.dof.focus_object = bpy.data.objects.get(s["focus_object"]) if s["focus_object"] else None
    for con in list(cam.constraints):
        if con.name not in s["constraints"]:
            cam.constraints.remove(con)
    parent = bpy.data.objects.get(s["parent"]) if s["parent"] else None
    cam.parent = parent
    if parent is not None:
        cam.parent_type = s["parent_type"]
    cam.matrix_parent_inverse = Matrix([s["parent_inverse"][i:i + 4] for i in range(0, 16, 4)])
    cam.rotation_mode = s["rotation_mode"]
    cam.location = s["location"]
    cam.rotation_euler = s["rotation_euler"]
    cam.rotation_quaternion = s["rotation_quaternion"]
    cam.scale = s["scale"]
    if s["parent"] and parent is None:  # original parent vanished: keep the camera where it is
        cam.matrix_world = world
    _strip_cca_keys(cam)
    _strip_cca_keys(d)
    return True


# ---------------------------------------------------------------------------
# reset
# ---------------------------------------------------------------------------

def _restore_journal(scene, data):
    restored = 0
    for key, value in data.items():
        try:
            if key.startswith("s:"):
                path = key[2:]
                owner, attr = _resolve(scene, path)
                if owner is None:
                    continue
                if isinstance(value, dict) and "id" in value:
                    coll = getattr(bpy.data, _ID_POINTERS.get(path, "objects"))
                    value = coll.get(value["id"])
                setattr(owner, attr, value)
                restored += 1
            elif key.startswith("o:"):
                name, attr = key[2:].rsplit(":", 1)      # object names may contain colons
                obj = scene.objects.get(name)
                if obj is not None and scene_org.role_of(obj) is None:
                    setattr(obj, attr, value)
                    restored += 1
            elif key.startswith(("c:", "d:")):
                name, attr = key[2:].rsplit(":", 1)
                obj = scene.objects.get(name)
                if obj is not None and obj.type == 'CAMERA' and scene_org.role_of(obj) is None:
                    if attr == "focus_object":
                        value = bpy.data.objects.get(value) if value else None
                    setattr(obj.data if key.startswith("c:") else obj.data.dof, attr, value)
                    restored += 1
        except (AttributeError, TypeError, ValueError, RuntimeError):
            pass
    return restored


def _remove_scene_parts(scene):
    from . import compositor, compat, render_jobs
    counts = {"markers": 0, "strips": 0, "shots": len(scene.cca_shots)}
    if render_jobs.queue_status() is not None:
        render_jobs.stop_async()
    try:
        compositor.remove(scene)
    except (RuntimeError, AttributeError, ReferenceError):
        pass
    if compat.USES_GROUP_COMPOSITOR:
        tree = scene.compositing_node_group
        if tree is not None and scene_org.role_of(tree) is not None:
            scene.compositing_node_group = None
    for m in list(scene.timeline_markers):
        if MARKER_RE.match(m.name):
            scene.timeline_markers.remove(m)
            counts["markers"] += 1
    se = scene.sequence_editor
    if se is not None:
        strips = getattr(se, "strips_all", None)
        if strips is None:
            strips = getattr(se, "sequences_all", [])
        top = getattr(se, "strips", None)
        if top is None:
            top = se.sequences
        for s in [s for s in strips if s.get("cca_music")]:
            top.remove(s)
            counts["strips"] += 1
    scene.cca_shots.clear()
    st = scene.cca
    for prop in st.bl_rna.properties:
        if prop.identifier == "rna_type" or prop.is_readonly:
            continue
        try:
            st.property_unset(prop.identifier)
        except (TypeError, AttributeError):
            pass
    for key in [k for k in st.keys() if k.startswith("cca_")]:
        del st[key]
    return counts


def reset_all(context):
    """Undo everything the add-on did in this file. Returns a summary dict."""
    summary = {"objects": 0, "cameras_restored": 0, "settings": 0, "markers": 0, "strips": 0, "shots": 0,
               "data": 0, "scenes": 0}
    scenes = list(bpy.data.scenes)
    demo = [s for s in scenes if scene_org.role_of(s) is not None]
    keep = [s for s in scenes if s not in demo]

    # changes on the user's own objects (exploded view, speed ramp, transitions, end-card focus keys)
    from . import commercial, camfx, shake
    commercial.remove_exploded_view()
    for scene in keep:
        try:
            camfx.remove_transitions(scene)
            commercial.remove_end_card(scene)
        except (RuntimeError, ReferenceError, KeyError):
            pass
    for obj in [o for o in bpy.data.objects if o.type == 'CAMERA']:
        try:
            camfx.remove_speed_ramp(obj)
            if shake.has_shake(obj):      # also on cameras that were never wrapped in a rig
                shake.remove_shake(obj)
        except (RuntimeError, ReferenceError):
            pass

    for scene in keep:
        c = _remove_scene_parts(scene)
        for k in ("markers", "strips", "shots"):
            summary[k] += c[k]

    # user cameras that were wrapped in rigs go back to their own transform and animation
    for obj in list(bpy.data.objects):
        if obj.get(CONVERTED_KEY):
            if restore_user_camera(obj):
                summary["cameras_restored"] += 1

    # everything the add-on created is tagged
    actions = set()
    for obj in list(bpy.data.objects):
        if scene_org.role_of(obj) is None:
            continue
        for idd in (obj, obj.data):
            ad = getattr(idd, "animation_data", None) if idd is not None else None
            if ad is not None and ad.action is not None:
                actions.add(ad.action.name)
    for obj in list(bpy.data.objects):
        if scene_org.role_of(obj) is not None:
            obj.parent = None
    for obj in list(bpy.data.objects):
        if scene_org.role_of(obj) is not None:
            scene_org.remove_object_safely(obj)
            summary["objects"] += 1
    for name in actions:
        act = bpy.data.actions.get(name)
        if act is not None and act.users == 0 and not act.use_fake_user:
            bpy.data.actions.remove(act)
            summary["data"] += 1

    # scenes created by the add-on (demo): move windows off them first
    if demo and keep:
        for win in context.window_manager.windows:
            if win.scene in demo:
                win.scene = keep[0]
        for s in demo:
            bpy.data.scenes.remove(s)
            summary["scenes"] += 1
    # demo product parts (marked, not tagged, so they can be analysed) once nothing uses them
    for pool_name in ("objects", "meshes", "materials"):
        pool = getattr(bpy.data, pool_name)
        for item in [i for i in pool if i.get("cca_demo") and i.users == 0]:
            pool.remove(item)
            summary["data"] += 1

    for coll_name in ("collections", "materials", "node_groups", "worlds", "images", "sounds", "meshes",
                      "curves", "lights", "cameras", "texts", "particles"):
        pool = getattr(bpy.data, coll_name)
        tagged = [i for i in pool if scene_org.role_of(i) is not None]
        if coll_name == "collections":
            tagged.sort(key=lambda c: len(c.children_recursive), reverse=False)
        for item in tagged:
            try:
                pool.remove(item)
                summary["data"] += 1
            except (RuntimeError, ReferenceError):
                pass

    for scene in [s for s in keep if s.name in bpy.data.scenes]:
        summary["settings"] += _restore_journal(scene, journal(scene))
        if scene.camera is not None and scene.camera.name not in scene.objects:
            scene.camera = None
        for key in (JOURNAL_KEY, HISTORY_KEY, "cca_tour_rendered", "cca_quality"):
            if key in scene:
                del scene[key]
        for obj in scene.objects:
            if "cca_prev_hide" in obj:
                prev = list(obj["cca_prev_hide"])
                obj.hide_render, obj.hide_viewport = bool(prev[0]), bool(prev[1])
            _strip_cca_keys(obj)
            if obj.data is not None and hasattr(obj.data, "keys"):
                _strip_cca_keys(obj.data)

    # animation the add-on made, once nothing uses it (a kept "fake user" is ours as well)
    for act in [a for a in bpy.data.actions if scene_org.role_of(a) is not None]:
        if act.users - int(act.use_fake_user) <= 0:
            bpy.data.actions.remove(act)
            summary["data"] += 1
        else:
            _strip_cca_keys(act)
    return summary


def reset_settings(scene):
    """Panel settings back to defaults; nothing in the scene is changed."""
    st = scene.cca
    n = 0
    keep = {"ui_section", "analysis"}
    for prop in st.bl_rna.properties:
        ident = prop.identifier
        if ident == "rna_type" or prop.is_readonly or ident in keep:
            continue
        try:
            st.property_unset(ident)
            n += 1
        except (TypeError, AttributeError):
            pass
    return n
