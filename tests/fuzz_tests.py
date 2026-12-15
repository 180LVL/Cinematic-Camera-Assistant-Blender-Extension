"""Robustness tests - run inside Blender:

    blender -b --factory-startup --python tests/fuzz_tests.py -- [seed] [rounds]

1. Every operator runs in unusual scenes. A clean refusal is fine, a Python traceback is a bug.
2. Every choice of the main drop-downs is used once.
3. Random sequences of operators are followed by Reset Everything; the user's scene must come back exactly.

CCA_FUZZ=random runs only part 3. Set BLENDER_USER_CONFIG to a scratch folder first. Exits with code 1 on any failure.
"""

import math
import os
import random
import sys
import tempfile
import traceback

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import cinematic_camera_assistant as cca  # noqa: E402

TMP = tempfile.mkdtemp(prefix="cca_fuzz_")
# need a window or a person, or write outside the temporary folder
SKIP = {"quick_menu", "open_export_folder", "save_project", "create_workspace", "compare_split", "director_live",
        "record_camera", "noop", "undo", "redo", "preset_import", "demo_scene", "reset_all"}
SLOW = {"transparent_render", "batch_render", "render_formats", "animatic", "quality_estimate", "thumbnail",
        "render_shots", "storyboard", "spin_render", "spin_loop"}
FAILS, COUNT = [], [0]


def ops():
    out = []
    for mod in cca._MODULE_CLASSES:
        for c in mod:
            idn = getattr(c, "bl_idname", "")
            if idn.startswith("cca."):
                out.append(idn[4:])
    return sorted(set(out) - SKIP)


def call(name, where, **kw):
    COUNT[0] += 1
    try:
        return getattr(bpy.ops.cca, name)('EXEC_DEFAULT', **kw)
    except RuntimeError as e:
        msg = str(e)
        if "Traceback" in msg:
            fail(f"{name} @ {where}", msg)
        return {'REFUSED'}
    except Exception:
        fail(f"{name} @ {where}", traceback.format_exc())
        return {'ERROR'}


def fail(name, msg):
    FAILS.append(name)
    print("FAIL", name, "\n   ", msg.strip().replace("\n", "\n    ")[-1200:])


def check(name, ok, detail=""):
    COUNT[0] += 1
    if not ok:
        fail(name, str(detail))


# --- scenes ------------------------------------------------------------------

def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 64, 36, 100
    r.filepath = os.path.join(TMP, "user_")
    sc.frame_start, sc.frame_end = 1, 8
    sc.cca.export_dir = TMP
    if hasattr(sc, "eevee") and hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = 1
    r.engine = 'CYCLES'
    sc.cycles.samples = 1
    sc.cycles.use_denoising = False
    return sc


def mesh_obj(name, verts, faces=()):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], list(faces))
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return activate(o)


def activate(o):
    for x in bpy.context.view_layer.objects:
        x.select_set(False)
    if o is not None:
        o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.context.view_layer.update()
    return o


def cube(size=1.0, loc=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=size, location=loc)
    return bpy.context.active_object


def s_light():
    d = bpy.data.lights.new("L", 'POINT')
    o = bpy.data.objects.new("L", d)
    bpy.context.scene.collection.objects.link(o)
    activate(o)


def s_empty():
    o = bpy.data.objects.new("E", None)
    bpy.context.scene.collection.objects.link(o)
    activate(o)


def s_camera():
    d = bpy.data.cameras.new("UserCam")
    o = bpy.data.objects.new("UserCam", d)
    bpy.context.scene.collection.objects.link(o)
    o.location = (0, -5, 1)
    bpy.context.scene.camera = activate(o)


def s_ortho():
    cube()
    ob = bpy.context.active_object
    s_camera()
    bpy.context.scene.camera.data.type = 'ORTHO'
    activate(ob)


def s_text():
    bpy.ops.object.text_add()


def s_curve():
    bpy.ops.curve.primitive_bezier_curve_add()


def s_hidden():
    o = cube()
    o.hide_viewport = True
    o.hide_render = True


def s_edit():
    cube()
    bpy.ops.object.mode_set(mode='EDIT')


def s_no_active():
    cube()
    activate(None)


def s_negative():
    o = cube()
    o.scale = (-1, 2, 0.5)
    o.rotation_euler = (0.5, 1.2, 2.0)
    bpy.context.view_layer.update()


def s_parented():
    p = cube(2.0, (3, 0, 0))
    p.scale = (2, 0.3, 1)
    c = cube(0.5)
    c.parent = p
    activate(c)


def s_animated():
    o = cube()
    o.keyframe_insert("location", frame=1)
    o.location.x = 3
    o.keyframe_insert("location", frame=8)


def s_unicode():
    cube().name = "Ürün: 香水 / \"Şişe\" *?<>|"


def s_locked():
    o = cube()
    o.lock_location = (True, True, True)
    o.hide_select = True


def s_multi():
    a = cube(1, (0, 0, 0))
    b = cube(0.4, (2, 1, 0))
    a.select_set(True)
    b.select_set(True)
    bpy.context.scene.cca.target_mode = 'SELECTED'


SCENES = {
    "empty scene": lambda: None,
    "nothing active": s_no_active,
    "light active": s_light,
    "empty active": s_empty,
    "camera active": s_camera,
    "ortho camera": s_ortho,
    "text active": s_text,
    "curve active": s_curve,
    "mesh without vertices": lambda: mesh_obj("Nothing", []),
    "single vertex": lambda: mesh_obj("Dot", [(0, 0, 0)]),
    "flat plane": lambda: mesh_obj("Plane", [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)]),
    "line": lambda: mesh_obj("Line", [(0, 0, 0), (0, 0, 1)]),
    "hidden object": s_hidden,
    "edit mode": s_edit,
    "negative scale": s_negative,
    "parented, sheared": s_parented,
    "animated subject": s_animated,
    "unicode name": s_unicode,
    "locked object": s_locked,
    "two selected": s_multi,
    "1 mm object": lambda: cube(0.001),
    "500 m object": lambda: cube(500.0),
    "far from origin": lambda: cube(1.0, (5000, -3000, 900)),
}


def test_scenes(names):
    for where, build in SCENES.items():
        for name in names:
            fresh()
            try:
                if where != "empty scene":
                    build()
            except Exception:
                fail("scene " + where, traceback.format_exc())
                break
            call(name, where)
            if bpy.context.object and bpy.context.object.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
        print("scene done:", where, flush=True)


def test_studio_twice(names):
    """Every operator on a finished studio, twice in a row."""
    for tpl in ('LUXURY_DARK', 'CLEAN_WHITE'):
        for name in names:
            fresh()
            cube(0.2)
            bpy.context.scene.cca.template_choice = tpl
            call("template_apply", "studio")
            if name in SLOW and tpl != 'CLEAN_WHITE':
                continue
            call(name, "studio " + tpl)
            if name not in SLOW:
                call(name, "studio again " + tpl)
    print("studio done", flush=True)


ENUMS = [("shot_product", "generate_camera"), ("shot_film", "generate_camera"), ("shot_hero", "generate_camera"),
         ("subject_front_axis", "generate_camera"), ("analysis_precision", "analyze"), ("fit_mode", "reframe"),
         ("target_mode", "analyze"), ("movement", "apply_movement"), ("direction", "apply_movement"),
         ("anim_mode", "apply_movement"), ("lighting_preset", "build_lighting"), ("backdrop_style", "backdrop_add"),
         ("podium_style", "podium_add"), ("shake_profile", "apply_shake"), ("coverage", "multi_camera"),
         ("fx_grade", "fx_insert"), ("camera_body", "apply_camera_body"), ("lens_choice", "apply_lens"),
         ("lens_kit", "apply_lens_kit"), ("focus_mode", "apply_focus"), ("dof_preset", "apply_focus"),
         ("composition_rule", "apply_composition"), ("quality_level", "quality_apply"),
         ("commercial_style", "product_production"), ("film_action_preset", "action_preset"),
         ("template_choice", "template_apply"), ("platform", "apply_output"), ("resolution_preset", "apply_output"),
         ("card_mode", "cards_add"), ("card_side", "cards_add"), ("spin_frames", "spin_create"),
         ("export_scope", "export_ae"), ("aspect_guide", "reframe"), ("transition_type", "transitions_add"),
         ("explode_mode", "explode_add")]
# choices that need more than one object, a collection or a shot list: refusing is correct
MAY_REFUSE = {"transitions_add", "explode_add"}
MAY_REFUSE_ITEM = {"target_mode", "focus_mode", "export_scope"}


def test_enums():
    used = 0
    props = bpy.types.Scene.bl_rna.properties["cca"].fixed_type.properties
    for prop in props:
        if prop.type != 'ENUM' or prop.is_readonly:
            continue
        op = dict(ENUMS).get(prop.identifier)
        if op is None or op not in ops():
            continue
        items = [i.identifier for i in prop.enum_items]
        if prop.identifier == "template_choice":  # filled by a callback
            from cinematic_camera_assistant.core import templates
            items = list(templates.BUILTIN)
        check("drop-down has choices: " + prop.identifier, items)
        for item in items:
            fresh()
            cube(0.3)
            call("generate_camera", "enum setup")
            try:
                st = bpy.context.scene.cca
                setattr(st, prop.identifier, item)
                if prop.identifier.startswith("shot_"):
                    st.shot_category = prop.identifier[5:].upper()
                if prop.identifier == "resolution_preset":
                    st.output_mode = [i.identifier for i in st.bl_rna.properties["output_mode"].enum_items][1]
            except Exception:
                fail(f"set {prop.identifier}={item}", traceback.format_exc())
                continue
            r = call(op, f"{prop.identifier}={item}")
            used += 1
            if r != {'FINISHED'} and op not in MAY_REFUSE and prop.identifier not in MAY_REFUSE_ITEM:
                fail(f"{op} refused {prop.identifier}={item}", str(r))
    print("enum choices used:", used, flush=True)


# --- random sequences + exact reset -----------------------------------------

def snapshot():
    sc = bpy.context.scene
    s = {}
    for o in bpy.data.objects:
        ad = o.animation_data
        s["obj " + o.name] = (o.type, [round(v, 5) for row in o.matrix_world for v in row],
                              [round(v, 6) for v in o.delta_location], o.hide_viewport, o.hide_render, o.hide_get(),
                              o.parent.name if o.parent else None, [m.name for m in o.modifiers],
                              [sl.material.name if sl.material else None for sl in o.material_slots],
                              sorted(c.name for c in o.users_collection), ad.action.name if ad and ad.action else None,
                              len(o.constraints), o.hide_select)
    cam = bpy.data.objects.get("UserCam")
    if cam is not None:
        d = cam.data
        s["camera data"] = [round(float(v), 4) for v in (d.lens, d.sensor_width, d.sensor_height, d.shift_x, d.shift_y,
                                                          d.clip_start, d.clip_end, d.dof.use_dof,
                                                          d.dof.aperture_fstop, d.dof.aperture_ratio)]
        s["camera look"] = (d.sensor_fit, d.lens_unit, d.dof.focus_object.name if d.dof.focus_object else None,
                            d.dof.aperture_blades, round(d.dof.focus_distance, 4), d.show_composition_thirds,
                            d.show_composition_golden, d.show_composition_center, d.show_passepartout,
                            sorted(d.keys()))
    s["light data"] = [(x.name, round(x.energy, 4), tuple(round(c, 4) for c in x.color)) for x in bpy.data.lights]
    r = sc.render
    s["render"] = (r.resolution_x, r.resolution_y, r.resolution_percentage, r.fps, r.engine, r.film_transparent,
                   r.use_motion_blur, r.filepath, r.image_settings.file_format, r.image_settings.color_mode,
                   sc.cycles.samples, sc.cycles.use_denoising)
    s["frames"] = (sc.frame_start, sc.frame_end)
    s["camera"] = sc.camera.name if sc.camera else None
    s["world"] = sc.world.name if sc.world else None
    s["view"] = (sc.view_settings.view_transform, sc.view_settings.look, round(sc.view_settings.exposure, 5))
    s["markers"] = sorted((m.name, m.frame) for m in sc.timeline_markers)
    for coll in ("meshes", "materials", "lights", "cameras", "curves", "collections", "particles", "actions", "images",
                 "sounds", "scenes", "worlds"):
        s["data " + coll] = sorted(x.name for x in getattr(bpy.data, coll) if x.name not in {"Render Result",
                                                                                              "Viewer Node"})
    return s


def user_scene():
    sc = fresh()
    sc.world = bpy.data.worlds.new("UserWorld")
    a = cube(0.4, (0, 0, 0.2))
    a.name = "Product"
    m = bpy.data.materials.new("UserMat")
    a.data.materials.append(m)
    b = cube(0.1, (0, 0, 0.45))
    b.name = "Lid"
    b.parent = a
    b.matrix_parent_inverse = a.matrix_world.inverted()
    d = bpy.data.lights.new("UserLight", 'SUN')
    lo = bpy.data.objects.new("UserLight", d)
    sc.collection.objects.link(lo)
    t = cube(0.2, (2, 2, 0.1))
    t.name = "Bystander"
    t.keyframe_insert("location", frame=1)
    t.animation_data.action.name = "UserAction"
    sc.timeline_markers.new("user marker", frame=4)
    sc.view_settings.exposure = 0.25
    s_camera()
    activate(a)


def test_random(seed, rounds, names):
    rng = random.Random(seed)
    names = [n for n in names if n not in SLOW and not n.startswith("preset_") and n not in
             {"template_save", "template_delete", "reset_settings"}]
    for k in range(rounds):
        user_scene()
        before = snapshot()
        seq = [rng.choice(names) for _ in range(14)]
        st = bpy.context.scene.cca
        for n in seq:
            for p in rng.sample(list(st.bl_rna.properties), 3):
                if p.type == 'ENUM' and not p.is_readonly and not getattr(p, "is_enum_flag", False) and \
                        p.identifier in dict(ENUMS) and len(p.enum_items):
                    setattr(st, p.identifier, rng.choice([i.identifier for i in p.enum_items]))
            call(n, f"random {seed}/{k} {seq}")
        call("reset_all", f"random {k}")
        after = snapshot()
        diff = {key: (before.get(key), after.get(key)) for key in set(before) | set(after)
                if before.get(key) != after.get(key)}
        check(f"reset restores the scene, round {seed}/{k}", not diff, f"{seq}\n{diff}")
    print("random rounds:", rounds, flush=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    seed = int(args[0]) if args else 1
    rounds = int(args[1]) if len(args) > 1 else 60
    cca.register()
    names = ops()
    quick = [n for n in names if n not in SLOW]
    print("operators:", len(names))
    if os.environ.get("CCA_FUZZ") != "random":
        test_scenes(quick)
        for n in sorted(SLOW & set(names)):  # rendering operators: the scenes most likely to break them
            for where in ("empty scene", "nothing active", "light active", "flat plane", "unicode name"):
                fresh()
                SCENES[where]()
                call(n, where)
        test_studio_twice(names)
        test_enums()
    test_random(seed, rounds, names)
    print(f"FUZZ RESULT: {COUNT[0]} calls and checks, {len(FAILS)} failed (Blender {bpy.app.version_string})")
    sys.stdout.flush()
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
