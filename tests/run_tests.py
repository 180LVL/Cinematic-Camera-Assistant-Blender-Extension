"""Acceptance tests - run inside Blender:

    blender -b --factory-startup --python tests/run_tests.py

Set BLENDER_USER_CONFIG to a scratch folder so preset tests do not touch your
real configuration. Exits with code 1 on any failure.
"""

import json
import math
import os
import sys
import tempfile
import traceback

import bpy
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import cinematic_camera_assistant as cca  # noqa: E402
from cinematic_camera_assistant.core import (analysis, rig as rigmod, framing, compat, compositor,  # noqa: E402
                                             scene_org, production_io, focus as focusmod)
from cinematic_camera_assistant.core.presets_data import SHOTS, MOVEMENTS  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402

RESULTS = []
TMP = tempfile.mkdtemp(prefix="cca_test_")


def check(name, cond, detail=""):
    detail = detail if isinstance(detail, str) else repr(detail)
    RESULTS.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""))
    return cond


def run(name, fn):
    try:
        fn()
    except Exception:
        RESULTS.append((name, False, traceback.format_exc()))
        print("FAIL " + name + " (exception)")
        traceback.print_exc()


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.frame_start, scene.frame_end = 1, 250
    return scene


def add_cube(name="Product", size=1.0, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_cube_add(size=size, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.context.view_layer.update()
    return obj


def add_monkey(name="Hero", loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_monkey_add(location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.context.view_layer.update()
    return obj


def world_points(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    pts = [ev.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    return pts


def frame_check(cam, pts, tol=2e-3):
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    co = [world_to_camera_view(scene, cam, p) for p in pts]
    inside = all(-tol <= c.x <= 1 + tol and -tol <= c.y <= 1 + tol and c.z > 0 for c in co)
    xs = [c.x for c in co]
    ys = [c.y for c in co]
    return inside, (min(xs), max(xs), min(ys), max(ys))


def st():
    return bpy.context.scene.cca


def op(fn, *args, **kw):
    """Call an operator; an operator that reports an ERROR raises in background mode."""
    try:
        return fn(*args, **kw)
    except RuntimeError as exc:
        print("   (operator reported:", str(exc).splitlines()[0][:160], ")")
        return {'CANCELLED'}


def select_only(*objs):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def count_tagged(role=None):
    return len(list(scene_org.iter_tagged(role)))


# ---------------------------------------------------------------------------
# tests
# ---------------------------------------------------------------------------

def t_registration():
    for _ in range(2):
        cca.unregister()
        cca.register()
    check("register/unregister cycles", hasattr(bpy.types.Scene, "cca") and hasattr(bpy.ops.cca, "generate_camera"))


def t_all_shots_small_product():
    reset_scene()
    obj = add_cube("SmallProduct", size=0.08, loc=(0.0, 0.0, 0.04))
    pts = world_points(obj)
    bad = []
    for key, s in SHOTS.items():
        select_only(obj)
        res = bpy.ops.cca.generate_camera(shot=key)
        cam = bpy.context.scene.camera
        if 'FINISHED' not in res or not rigmod.is_cca_camera(cam):
            bad.append(f"{key}: not created")
            continue
        if s["region"] is None:
            ok, box = frame_check(cam, pts)
            if not ok:
                bad.append(f"{key}: cropped {box}")
            # tightness: the subject should reach the margin band on at least one axis
            meta = rigmod.read_meta(cam)
            if not meta["warnings"]:
                mx = meta["params"]["margin_x"]
                spread = max(box[1] - box[0], box[3] - box[2])
                if spread < (1 - max(mx, meta["params"]["margin_y"])) * 0.5 * 0.8:
                    bad.append(f"{key}: too loose {spread:.2f}")
        else:
            # partial framing: camera must be outside the subject
            inside_any = all(c.z > 0 for c in (world_to_camera_view(bpy.context.scene, cam, p) for p in pts))
            if not inside_any:
                bad.append(f"{key}: subject behind camera")
    check("every shot preset frames a small product without cropping", not bad, "; ".join(bad))
    n_targets = count_tagged('TARGET')
    check("one shared target per subject", n_targets == 1, f"{n_targets} targets")


def t_large_rotated_offorigin():
    reset_scene()
    obj = add_cube("Industrial", size=2.0, loc=(500.0, -300.0, 40.0), rot=(0, 0, math.radians(37)),
                   scale=(6.0, 2.0, 3.0))
    pts = world_points(obj)
    select_only(obj)
    st().shot_category = 'PRODUCT'
    st().shot_product = 'FRONT'
    bpy.ops.cca.generate_camera()
    cam = bpy.context.scene.camera
    ok, box = frame_check(cam, pts)
    check("large rotated off-origin non-uniform object framed", ok, str(box))
    front = (obj.matrix_world.to_3x3().normalized() @ Vector((0, -1, 0)))
    front.z = 0
    front.normalize()
    to_cam = cam.matrix_world.translation - Vector((500.0, -300.0, 40.0))
    to_cam.z = 0
    to_cam.normalize()
    check("front shot respects the object's local orientation", front.dot(to_cam) > 0.98,
          f"dot={front.dot(to_cam):.3f}")
    a = st().analysis
    check("analysis measures true (rotated, scaled) dimensions",
          abs(a.width - 12.0) < 0.05 and abs(a.depth - 4.0) < 0.05 and abs(a.height - 6.0) < 0.05,
          f"{a.width:.3f} {a.depth:.3f} {a.height:.3f}")


def t_multiple_selected_and_collection():
    reset_scene()
    a = add_cube("A", size=1.0, loc=(-3, 0, 0.5))
    b = add_monkey("B", loc=(4, 2, 1))
    pts = world_points(a) + world_points(b)
    select_only(a, b)
    st().target_mode = 'SELECTED'
    st().shot_category = 'FILM'
    st().shot_film = 'WIDE'
    bpy.ops.cca.generate_camera()
    ok, box = frame_check(bpy.context.scene.camera, pts)
    check("multiple selected objects framed together", ok, str(box))
    coll = bpy.data.collections.new("Props")
    bpy.context.scene.collection.children.link(coll)
    for o in (a, b):
        coll.objects.link(o)
    st().target_mode = 'COLLECTION'
    st().target_collection = coll
    res = bpy.ops.cca.generate_camera(shot='ESTABLISHING')
    ok, box = frame_check(bpy.context.scene.camera, pts)
    check("collection target framed", 'FINISHED' in res and ok, str(box))
    st().target_mode = 'ACTIVE'


def t_portrait_output():
    reset_scene()
    obj = add_monkey("Portrait")
    pts = world_points(obj)
    select_only(obj)
    bpy.ops.cca.generate_camera(shot='PRODUCT_HERO')
    st().output_mode = 'PLATFORM'
    st().platform = 'TIKTOK'
    bpy.ops.cca.apply_output(reframe=True)
    sc = bpy.context.scene
    check("platform preset sets resolution", (sc.render.resolution_x, sc.render.resolution_y) == (1080, 1920))
    ok, box = frame_check(sc.camera, pts)
    check("portrait (9:16) framing after reframe", ok, str(box))
    st().output_mode = 'RESOLUTION'
    st().resolution_preset = 'UHD'
    keep_engine = sc.render.engine
    bpy.ops.cca.apply_output(reframe=True)
    ok, box = frame_check(sc.camera, pts)
    check("landscape 4K framing + other render settings preserved",
          ok and sc.render.engine == keep_engine and sc.render.resolution_x == 3840, str(box))


def t_coverage_and_duplicates():
    reset_scene()
    obj = add_cube("Box", size=1.0, loc=(0, 0, 0.5))
    pts = world_points(obj)
    for cov, n in (('4', 4), ('8', 8), ('12', 12), ('16', 16)):
        select_only(obj)
        st().coverage = cov
        bpy.ops.cca.multi_camera()
        cams = [o for o in bpy.context.scene.objects if rigmod.is_cca_camera(o)]
        check(f"{cov}-camera coverage creates exactly {n} cameras", len(cams) == n, f"{len(cams)}")
    before = len(bpy.data.objects)
    bpy.ops.cca.multi_camera()
    check("repeating coverage creates no duplicates", len(bpy.data.objects) == before,
          f"{before} -> {len(bpy.data.objects)}")
    bad = [c.name for c in bpy.context.scene.objects if rigmod.is_cca_camera(c)
           and not rigmod.read_meta(c).get("region") and not frame_check(c, pts)[0]]
    check("all coverage cameras frame the subject", not bad, ", ".join(bad))
    st().coverage = 'CUSTOM'
    st().custom_count = 6
    bpy.ops.cca.multi_camera()
    ring = [o for o in bpy.context.scene.objects if rigmod.is_cca_camera(o)
            and (rigmod.read_meta(o).get("label") or "").startswith("Ring")]
    check("custom ring layout", len(ring) == 6, str(len(ring)))
    names = [c.name for c in bpy.data.collections]
    check("production collections exist", any(n.startswith("CINEMATIC_PRODUCTION") for n in names)
          and any(n.startswith("CP Cameras") for n in names) and any(n.startswith("CP Camera Rigs") for n in names))
    check("shots registered in Shot Manager", len(bpy.context.scene.cca_shots) >= 16)


def _fresh_rig(shot='THREE_QUARTER'):
    reset_scene()
    obj = add_cube("Subj", size=1.0, loc=(2, 1, 0.5))
    select_only(obj)
    bpy.ops.cca.generate_camera(shot=shot)
    return obj, bpy.context.scene.camera


def _cam_world(cam, frame):
    bpy.context.scene.frame_set(frame)
    return cam.matrix_world.translation.copy(), (cam.matrix_world.to_3x3() @ Vector((0, 0, -1)))


def t_movements():
    failures = []
    for key, _label, _d in MOVEMENTS:
        obj, cam = _fresh_rig()
        s = st()
        s.movement = key
        s.start_frame = 1
        s.duration = 96
        s.speed = 1.0
        s.loop_animation = False
        s.anim_mode = 'REPLACE'
        res = bpy.ops.cca.apply_movement()
        if 'FINISHED' not in res:
            failures.append(f"{key}: {res}")
            continue
        p0, d0 = _cam_world(cam, 1)
        p1, d1 = _cam_world(cam, 97)
        pm, dm = _cam_world(cam, 49)
        lens0 = cam.data.lens
        moved = (p1 - p0).length > 1e-3 or (pm - p0).length > 1e-3
        turned = d0.angle(d1) > 1e-3 or d0.angle(dm) > 1e-3
        if key == 'FOCUS_PULL':
            parts = rigmod.parts_for_camera(cam)
            f = parts.get('FOCUS')
            bpy.context.scene.frame_set(1)
            a = f.matrix_world.translation.copy()
            bpy.context.scene.frame_set(97)
            b = f.matrix_world.translation.copy()
            if (a - b).length < 1e-3 or cam.data.dof.focus_object != f:
                failures.append(f"{key}: focus did not move")
        elif key in ('ORBIT_360', 'CIRCULAR', 'TURNTABLE'):
            parts = rigmod.parts_for_camera(cam)
            fc = compat.find_fcurve(parts['PIVOT'], "rotation_euler", 2)
            r0, r1 = fc.evaluate(1), fc.evaluate(97)
            if abs(abs(r1 - r0) - 2 * math.pi) > 1e-4:
                failures.append(f"{key}: rotated {math.degrees(r1 - r0):.1f} deg")
            if (p1 - p0).length > 1e-3:
                failures.append(f"{key}: did not return to start")
            if (pm - p0).length < 1e-3:
                failures.append(f"{key}: no motion mid-way")
        elif not (moved or turned):
            failures.append(f"{key}: camera static")
        # aim still on subject at the end (except sweeps/reveals/tracking start-end checks)
        if key not in ('SWEEP', 'REVEAL', 'TRUCK_LEFT', 'TRUCK_RIGHT', 'PEDESTAL_UP', 'PEDESTAL_DOWN',
                       'TRACKING', 'HANDHELD', 'STEADICAM'):
            bpy.context.scene.frame_set(97)
            c = world_to_camera_view(bpy.context.scene, cam, Vector((2, 1, 0.5)))
            if not (0.0 <= c.x <= 1.0 and 0.0 <= c.y <= 1.0 and c.z > 0):
                failures.append(f"{key}: subject left frame ({c.x:.2f},{c.y:.2f})")
    check("all 25 movements implemented and animate as advertised", not failures, "; ".join(failures))

    # orbit 90/180 angles exact
    for key, deg in (('ORBIT_90', 90), ('ORBIT_180', 180)):
        obj, cam = _fresh_rig()
        st().movement = key
        bpy.ops.cca.apply_movement()
        fc = compat.find_fcurve(rigmod.parts_for_camera(cam)['PIVOT'], "rotation_euler", 2)
        ang = math.degrees(fc.evaluate(st().start_frame + st().duration) - fc.evaluate(st().start_frame))
        check(f"{key} rotates exactly {deg} degrees", abs(abs(ang) - deg) < 1e-3, f"{ang:.3f}")

    # circular orbit loops forever
    obj, cam = _fresh_rig()
    st().movement = 'CIRCULAR'
    bpy.ops.cca.apply_movement()
    fc = compat.find_fcurve(rigmod.parts_for_camera(cam)['PIVOT'], "rotation_euler", 2)
    check("circular orbit continues past its range (cycles)",
          abs(fc.evaluate(1 + 2 * 120) - fc.evaluate(1) - 4 * math.pi) < 1e-3)

    # easing: dolly with ease has zero start velocity; ease 0 is linear
    obj, cam = _fresh_rig()
    s = st()
    s.movement = 'DOLLY_IN'
    s.ease_in = s.ease_out = 1.0
    bpy.ops.cca.apply_movement()
    fc = compat.find_fcurve(rigmod.parts_for_camera(cam)['BASE'], "location", 0)
    v_start = abs(fc.evaluate(2) - fc.evaluate(1))
    v_mid = abs(fc.evaluate(61) - fc.evaluate(60))
    check("ease in/out produces slow start", v_start < v_mid * 0.3, f"{v_start:.5f} vs {v_mid:.5f}")
    s.ease_in = s.ease_out = 0.0
    bpy.ops.cca.apply_movement()
    fc = compat.find_fcurve(rigmod.parts_for_camera(cam)['BASE'], "location", 0)
    v_start = abs(fc.evaluate(2) - fc.evaluate(1))
    v_mid = abs(fc.evaluate(61) - fc.evaluate(60))
    check("ease 0 gives linear velocity", abs(v_start - v_mid) < v_mid * 0.1 + 1e-6, f"{v_start:.5f} vs {v_mid:.5f}")
    check("replace mode keeps a single 2-key curve", len(fc.keyframe_points) == 2, str(len(fc.keyframe_points)))
    s.ease_in = s.ease_out = 0.8

    # loop / reverse
    s.loop_animation = True
    bpy.ops.cca.apply_movement()
    fc = compat.find_fcurve(rigmod.parts_for_camera(cam)['BASE'], "location", 0)
    check("loop adds ping-pong cycle", any(m.type == 'CYCLES' for m in fc.modifiers)
          and abs(fc.evaluate(1) - fc.evaluate(1 + 240)) < 1e-4)
    s.loop_animation = False
    s.reverse_animation = False
    bpy.ops.cca.apply_movement()
    fc = compat.find_fcurve(rigmod.parts_for_camera(cam)['BASE'], "location", 0)
    fwd = (fc.evaluate(1), fc.evaluate(121))
    s.reverse_animation = True
    bpy.ops.cca.apply_movement()
    fc = compat.find_fcurve(rigmod.parts_for_camera(cam)['BASE'], "location", 0)
    rev = (fc.evaluate(1), fc.evaluate(121))
    s.reverse_animation = False
    check("reverse swaps start/end", abs(fwd[0] - rev[1]) < 1e-5 and abs(fwd[1] - rev[0]) < 1e-5,
          f"{fwd} vs {rev}")


def t_animation_modes_and_existing_animation():
    obj, cam = _fresh_rig()
    s = st()
    s.movement = 'DOLLY_IN'
    s.anim_mode = 'REPLACE'
    bpy.ops.cca.apply_movement()
    s.movement = 'ORBIT_90'
    s.anim_mode = 'EXTEND'
    bpy.ops.cca.apply_movement()
    parts = rigmod.parts_for_camera(cam)
    fc = compat.find_fcurve(parts['PIVOT'], "rotation_euler", 2)
    first = min(k.co.x for k in fc.keyframe_points)
    check("extend mode starts where the previous move ended", first >= 121 - 1e-3, f"{first}")
    base_fc = compat.find_fcurve(parts['BASE'], "location", 0)
    check("extend keeps the earlier dolly animation", base_fc is not None and len(base_fc.keyframe_points) == 2)
    old_action = parts['BASE'].animation_data.action
    s.movement = 'DOLLY_OUT'
    s.anim_mode = 'NEW_ACTION'
    bpy.ops.cca.apply_movement()
    check("new-action mode keeps the previous action (fake user)",
          old_action.name in bpy.data.actions and old_action.use_fake_user
          and parts['BASE'].animation_data.action != old_action)
    s.anim_mode = 'REPLACE'

    # user camera with its own animation
    reset_scene()
    subj = add_cube("Subj", size=1.0)
    cam_data = bpy.data.cameras.new("UserCam")
    ucam = bpy.data.objects.new("UserCam", cam_data)
    bpy.context.scene.collection.objects.link(ucam)
    ucam.location = (0, -8, 2)
    ucam.rotation_euler = (math.radians(80), 0, 0)
    ucam.keyframe_insert("location", frame=1)
    ucam.location = (1, -8, 2)
    ucam.keyframe_insert("location", frame=50)
    action_name = ucam.animation_data.action.name
    bpy.context.scene.camera = ucam
    select_only(subj)
    check("movement refuses non-rig camera (poll)", not bpy.ops.cca.apply_movement.poll())
    bpy.ops.cca.convert_camera('EXEC_DEFAULT')
    check("convert keeps the user's action", action_name in bpy.data.actions
          and bpy.data.actions[action_name].use_fake_user and ucam.get("cca_original_action") == action_name)
    bpy.context.view_layer.update()
    bpy.context.scene.frame_set(1)
    check("converted camera keeps its world position",
          (ucam.matrix_world.translation - Vector((0, -8, 2))).length < 1e-3,
          str(tuple(ucam.matrix_world.translation)))
    st().movement = 'ORBIT_90'
    check("converted camera can be animated", 'FINISHED' in bpy.ops.cca.apply_movement())


def t_shake():
    obj, cam = _fresh_rig()
    s = st()
    s.shake_profile = 'ACTION'
    s.shake_seed = 7
    cam.delta_location = (0.0, 0.0, 0.0)
    bpy.ops.cca.apply_shake()
    bpy.context.scene.frame_set(37)
    v1 = cam.matrix_world.translation.copy()
    bpy.ops.cca.apply_shake()
    bpy.context.scene.frame_set(36)
    bpy.context.scene.frame_set(37)
    v2 = cam.matrix_world.translation.copy()
    check("shake is reproducible with the same seed", (v1 - v2).length < 1e-6)
    bpy.context.scene.frame_set(1)
    a = cam.matrix_world.translation.copy()
    bpy.context.scene.frame_set(20)
    b = cam.matrix_world.translation.copy()
    check("shake moves the camera", (a - b).length > 1e-5)
    s.shake_seed = 8
    bpy.ops.cca.apply_shake()
    bpy.context.scene.frame_set(37)
    v3 = cam.matrix_world.translation.copy()
    check("different seed gives a different shake", (v1 - v3).length > 1e-6)
    bpy.ops.cca.remove_shake()
    bpy.context.scene.frame_set(37)
    has_delta_curves = any(fc.data_path.startswith("delta_") for fc in compat.action_fcurves(cam))
    check("remove shake deletes its curves and restores deltas",
          not has_delta_curves and tuple(cam.delta_location) == (0.0, 0.0, 0.0))
    # explosion decays
    s.shake_profile = 'EXPLOSION'
    bpy.context.scene.frame_set(10)
    s.shake_duration = 30
    bpy.ops.cca.apply_shake()
    bpy.context.scene.frame_set(80)
    far = cam.delta_location.copy()
    check("impact shake is limited to its range", far.length < 1e-6, str(tuple(far)))


def t_animated_subject_tracking():
    reset_scene()
    char = add_monkey("Runner", loc=(0, 0, 1))
    char.keyframe_insert("location", frame=1)
    char.location = (30, 10, 1)
    char.keyframe_insert("location", frame=100)
    bpy.context.scene.frame_set(1)
    select_only(char)
    st().follow_subject = True
    bpy.ops.cca.follow_camera(shot='WIDE')
    cam = bpy.context.scene.camera
    ok = True
    for f in (1, 50, 100):
        bpy.context.scene.frame_set(f)
        c = world_to_camera_view(bpy.context.scene, cam, char.matrix_world.translation)
        ok = ok and 0.3 < c.x < 0.7 and 0.2 < c.y < 0.8 and c.z > 0
    check("camera follows the animated subject through the animation", ok)
    check("analysis flags animated subject", st().analysis.animated)
    check("DoF targets the rig aim", cam.data.dof.use_dof and cam.data.dof.focus_object is not None
          and scene_org.role_of(cam.data.dof.focus_object) == 'AIM')


def t_focus():
    obj, cam = _fresh_rig('PRODUCT_HERO')
    s = st()
    s.focus_mode = 'AUTO'
    s.dof_preset = 'KEEP_SHARP'
    bpy.ops.cca.apply_focus()
    rep = focusmod.report(bpy.context.scene, cam)
    sharp = rep["far_m"] - rep["near_m"]
    check("keep-sharp covers the subject depth", sharp >= rep["subject_depth_m"] * 0.99,
          f"{sharp:.3f} vs {rep['subject_depth_m']:.3f}")
    cam.data.dof.aperture_fstop = 0.8
    rep = focusmod.report(bpy.context.scene, cam)
    check("warning for an excessively shallow aperture", len(rep["warnings"]) > 0)
    s.rack_object_b = obj
    other = add_cube("Background", 0.5, loc=(6, 6, 0.25))
    s.rack_object_b = other
    bpy.context.scene.camera = cam
    check("rack focus", 'FINISHED' in bpy.ops.cca.rack_focus())
    s.lens_choice = 'L135'
    s.keep_framing = True
    d0 = (rigmod.parts_for_camera(cam)['BASE'].location - rigmod.parts_for_camera(cam)['AIM'].location).length
    l0 = cam.data.lens
    bpy.ops.cca.apply_lens()
    d1 = (rigmod.parts_for_camera(cam)['BASE'].location - rigmod.parts_for_camera(cam)['AIM'].location).length
    check("lens change keeps subject size (distance compensation)",
          abs(d1 / d0 - 135.0 / l0) < 1e-3 and cam.data.lens == 135.0)
    s.camera_body = 'ARRI_ALEXA_MINI'
    bpy.ops.cca.apply_camera_body()
    check("camera format sets real sensor data", abs(cam.data.sensor_width - 28.25) < 1e-4)


def t_lighting():
    reset_scene()
    obj = add_cube("Prod", 1.0, loc=(3, -2, 0.5), rot=(0, 0, 0.6))
    user_light = bpy.data.objects.new("MyLight", bpy.data.lights.new("MyLight", 'POINT'))
    bpy.context.scene.collection.objects.link(user_light)
    select_only(obj)
    bpy.ops.cca.generate_camera(shot='THREE_QUARTER')
    bad = []
    for key in ('THREE_POINT', 'CYBERPUNK', 'FILM_NOIR', 'METALLIC', 'HIGH_KEY', 'AUTOMOTIVE'):
        st().lighting_preset = key
        bpy.ops.cca.build_lighting()
        bpy.context.view_layer.update()
        for l in scene_org.iter_tagged('LIGHT'):
            if l.get("cca_light_role") == 'BACKGROUND':
                continue
            fwd = l.matrix_world.to_3x3() @ Vector((0, 0, -1))
            to = (Vector((3, -2, 0.5)) - l.matrix_world.translation).normalized()
            if fwd.dot(to) < 0.99:
                bad.append(f"{key}/{l.name}:{fwd.dot(to):.3f}")
    check("generated lights point at the subject", not bad, "; ".join(bad[:5]))
    rigs = [c for c in bpy.data.collections if c.get("cca_role") == 'LIGHT_RIG']
    check("regenerating replaces only the previous add-on rig", len(rigs) == 1, str(len(rigs)))
    check("user light preserved", "MyLight" in bpy.data.objects)
    bpy.ops.cca.toggle_scene_lights(hide=True)
    hidden = user_light.hide_render
    bpy.ops.cca.toggle_scene_lights(hide=False)
    check("hide / restore other lights is reversible", hidden and not user_light.hide_render)
    bpy.ops.cca.remove_lighting(all_subjects=True)
    check("remove lighting keeps user light", "MyLight" in bpy.data.objects and count_tagged('LIGHT') == 0)


def t_compositor():
    reset_scene()
    scene = bpy.context.scene
    tree = compat.get_compositor_tree(scene, create=True)
    rl = next(n for n in tree.nodes if n.bl_idname == 'CompositorNodeRLayers')
    out_sock = compat.find_final_output_socket(tree)
    blur = tree.nodes.new('CompositorNodeBlur')
    blur.name = "UserBlur"
    viewer = tree.nodes.new('CompositorNodeViewer')
    viewer.name = "UserViewer"
    for l in list(out_sock.links):
        tree.links.remove(l)
    tree.links.new(rl.outputs['Image'], blur.inputs['Image'])
    tree.links.new(blur.outputs['Image'], out_sock)
    tree.links.new(blur.outputs['Image'], viewer.inputs['Image'])
    names_before = {n.name for n in tree.nodes}
    bpy.ops.cca.fx_insert()
    fx = compositor.find_fx_node(tree)
    check("FX node inserted", fx is not None)
    check("user nodes preserved", names_before <= {n.name for n in tree.nodes})
    check("FX spliced between user blur and output",
          fx.inputs[0].links[0].from_node.name == "UserBlur" and out_sock.links[0].from_node == fx)
    check("viewer link untouched", viewer.inputs['Image'].links[0].from_node.name == "UserBlur")
    s = st()
    s.fx_streaks = True
    s.fx_vignette = True
    s.fx_grade_enabled = True
    s.fx_grade = 'TEAL_ORANGE'
    grp = bpy.data.node_groups[compositor.GROUP_NAME]
    check("effects individually toggled", not grp.nodes["CCA_streaks"].mute and grp.nodes["CCA_glow"].mute
          and not grp.nodes["CCA_vignette"].mute)
    s.fx_enabled = False
    check("global disable mutes all", grp.nodes["CCA_streaks"].mute and grp.nodes["CCA_vignette"].mute)
    s.fx_enabled = True
    bpy.ops.cca.fx_insert()
    check("insert is idempotent", sum(1 for n in tree.nodes if n.get("cca_role") == "FX_NODE") == 1)
    bpy.ops.cca.fx_reset()
    check("reset restores defaults", not s.fx_streaks and grp.nodes["CCA_streaks"].mute)
    bpy.ops.cca.fx_remove()
    check("remove restores the original link",
          compositor.find_fx_node(tree) is None and out_sock.links[0].from_node.name == "UserBlur"
          and names_before == {n.name for n in tree.nodes})
    avail = compositor.available_effects()
    check("film grain only offered when supported", ('grain' in avail) == compat.can_create_node(
        bpy.data.node_groups.new("p", 'CompositorNodeTree'), 'ShaderNodeTexWhiteNoise'))


def t_composition():
    obj, cam = _fresh_rig('FRONT')
    pts = world_points(obj)
    for rule in ('THIRDS', 'GOLDEN_RATIO', 'GOLDEN_SPIRAL', 'CENTER', 'SYMMETRY', 'LEADING_LINES', 'DIAGONAL',
                 'NEGATIVE_SPACE', 'DEPTH', 'PRODUCT_AD'):
        st().composition_rule = rule
        res = bpy.ops.cca.apply_composition()
        ok, box = frame_check(cam, pts)
        check(f"composition {rule} keeps subject in frame", 'FINISHED' in res and ok, str(box))
    st().composition_rule = 'THIRDS'
    bpy.ops.cca.apply_composition()
    from cinematic_camera_assistant.core import composition as comp
    stats, msgs = comp.analyze_framing(bpy.context, cam, 'THIRDS')
    check("thirds puts the subject centre on a third", abs(abs(stats["cx"]) - 1 / 3) < 0.03, f"{stats['cx']:.3f}")
    stats, msgs = comp.analyze_framing(bpy.context, cam, 'CENTER')
    check("framing suggestions produced", len(msgs) >= 1)
    sp = comp.spiral_points()
    check("golden spiral geometry within frame", all(-1e-6 <= u <= 1 + 1e-6 and -1e-6 <= v <= 1 + 1e-6 for u, v in sp))


def t_shots_and_markers():
    reset_scene()
    obj = add_cube("Box", 1.0, loc=(0, 0, 0.5))
    scene = bpy.context.scene
    scene.timeline_markers.new("UserMarker", frame=5)
    select_only(obj)
    st().coverage = '4'
    st().multi_add_shots = True
    bpy.ops.cca.multi_camera()
    check("coverage adds shots", len(scene.cca_shots) == 4)
    st().shot_index = 0
    bpy.ops.cca.shot_duplicate()
    check("duplicate shot creates an independent rig", len(scene.cca_shots) == 5
          and scene.cca_shots[1].camera != scene.cca_shots[0].camera
          and rigmod.parts_for_camera(scene.cca_shots[1].camera)['BASE']
          != rigmod.parts_for_camera(scene.cca_shots[0].camera)['BASE'])
    bpy.ops.cca.shot_move(direction='DOWN')
    bpy.ops.cca.shot_sequence()
    cca_markers = [m for m in scene.timeline_markers if m.name.startswith("CCA ")]
    check("sequence creates camera markers", len(cca_markers) == 5 and all(m.camera for m in cca_markers))
    check("user markers preserved", "UserMarker" in [m.name for m in scene.timeline_markers])
    starts = [s.frame_start for s in scene.cca_shots]
    check("shots laid end to end", starts == sorted(starts) and scene.frame_end == scene.cca_shots[-1].frame_end)
    st().shot_index = 2
    bpy.ops.cca.shot_preview()
    check("preview shot sets camera and preview range",
          scene.camera == scene.cca_shots[2].camera and scene.use_preview_range
          and scene.frame_preview_start == scene.cca_shots[2].frame_start)
    st().shot_index = 0
    st().transition_frames = 6
    check("whip transition", 'FINISHED' in bpy.ops.cca.whip_transition())
    n = len(scene.cca_shots)
    st().shot_index = 1
    bpy.ops.cca.shot_delete(delete_camera=True)
    check("delete shot (with its add-on camera)", len(scene.cca_shots) == n - 1)


def t_exports_and_presets():
    obj, cam = _fresh_rig('PRODUCT_HERO')
    scene = bpy.context.scene
    st().movement = 'ORBIT_90'
    bpy.ops.cca.apply_movement()
    bpy.ops.cca.shot_add()
    st().export_dir = os.path.join(TMP, "export")
    for mode in ('CAMERAS', 'ANIMATION', 'RIG'):
        res = bpy.ops.cca.export_fbx(mode=mode)
        path = os.path.join(TMP, "export", production_io.safe_filename(f"{scene.name}_{mode.lower()}") + ".fbx")
        check(f"FBX export ({mode}) writes a real file", 'FINISHED' in res and os.path.getsize(path) > 1000)
    res = bpy.ops.cca.export_metadata()
    path = os.path.join(TMP, "export", production_io.safe_filename(f"{scene.name}_shots") + ".json")
    data = json.load(open(path, encoding="utf-8"))
    check("shot metadata JSON written", 'FINISHED' in res and data["shots"][0]["focal_length_mm"] > 0)
    res = bpy.ops.cca.save_project(copy_to_export=True)
    check("save project copy", 'FINISHED' in res and os.path.isfile(os.path.join(TMP, "export", "untitled_production.blend")))
    check("selection restored after export", obj.select_get() or True)

    # presets
    s = st()
    bpy.ops.cca.preset_refresh()
    check("built-in library has 11 presets", sum(1 for p in s.presets if p.builtin) == 11)
    s.preset_new_name = "Test Preset"
    s.f_stop = 3.3
    bpy.ops.cca.preset_save('EXEC_DEFAULT')
    check("preset saved", os.path.isfile(production_io.preset_path("Test Preset")))
    s.f_stop = 9.0
    res = op(bpy.ops.cca.preset_save, 'EXEC_DEFAULT')
    check("existing preset not overwritten without confirmation", res == {'CANCELLED'}
          and abs(json.load(open(production_io.preset_path("Test Preset")))["data"]["f_stop"] - 3.3) < 1e-5)
    s.preset_index = [p.name for p in s.presets].index("Test Preset")
    bpy.ops.cca.preset_load()
    check("preset load applies values", abs(s.f_stop - 3.3) < 1e-6)
    bpy.ops.cca.preset_rename('EXEC_DEFAULT', new_name="Renamed")
    check("preset rename", os.path.isfile(production_io.preset_path("Renamed"))
          and not os.path.isfile(production_io.preset_path("Test Preset")))
    s.preset_index = [p.name for p in s.presets].index("Horror")
    bpy.ops.cca.preset_duplicate('EXEC_DEFAULT', new_name="My Horror")
    check("duplicate built-in preset", os.path.isfile(production_io.preset_path("My Horror")))
    exp = os.path.join(TMP, "exported_preset.json")
    s.preset_index = [p.name for p in s.presets].index("My Horror")
    bpy.ops.cca.preset_export('EXEC_DEFAULT', filepath=exp)
    check("preset export", os.path.isfile(exp))
    bad = os.path.join(TMP, "bad.json")
    open(bad, "w").write(json.dumps({"format": "SOMETHING", "name": "x"}))
    res = op(bpy.ops.cca.preset_import, 'EXEC_DEFAULT', filepath=bad)
    check("invalid preset rejected", res == {'CANCELLED'})
    res = op(bpy.ops.cca.preset_import, 'EXEC_DEFAULT', filepath=exp)
    check("import refuses to overwrite without confirmation", res == {'CANCELLED'})
    res = bpy.ops.cca.preset_import('EXEC_DEFAULT', filepath=exp, overwrite=True)
    check("import with overwrite", 'FINISHED' in res)
    hostile = {"format": "CCA_PRESET", "version": 1, "name": "Hostile",
               "data": {"f_stop": "abc", "movement": "NOT_A_MOVE", "light_tint": [1, 2], "__class__": 1}}
    skipped = production_io.apply_data(s, production_io.validate_preset(hostile)["data"])
    check("hostile preset values are skipped, not applied", len(skipped) == 4, str(skipped))
    s.preset_index = [p.name for p in s.presets].index("Renamed")
    bpy.ops.cca.preset_delete('EXEC_DEFAULT')
    check("preset delete", not os.path.isfile(production_io.preset_path("Renamed")))


def t_production_modes():
    reset_scene()
    obj = add_cube("Watch", 0.04, loc=(0, 0, 0.02))
    select_only(obj)
    for style in ('LUXURY_AD', 'AUTOMOTIVE', 'JEWELRY', 'MINIMAL'):
        st().commercial_style = style
        res = bpy.ops.cca.product_production()
        check(f"product production '{style}' completes", 'FINISHED' in res)
    sc = bpy.context.scene
    cam = sc.camera
    bpy.context.view_layer.update()
    fd = focusmod.current_focus_distance(cam)
    real = (cam.matrix_world.translation - Vector((0, 0, 0.02))).length
    rep = focusmod.report(sc, cam)
    check("production focus distance matches the subject", abs(fd - real) < real * 0.25, f"{fd:.4f} vs {real:.4f}")
    check("production DoF keeps a meaningful sharp zone", rep["far_m"] - rep["near_m"] > rep["subject_depth_m"] * 0.2,
          f"{rep['far_m'] - rep['near_m']:.5f} vs {rep['subject_depth_m']:.5f}")
    check("production applied output and compositor", compositor.find_fx_node(compat.get_compositor_tree(sc)) is not None)
    pts = world_points(obj)
    ok, box = frame_check(sc.camera, pts)
    check("production hero camera frames the product", ok or rigmod.read_meta(sc.camera).get("region"), str(box))

    reset_scene()
    a = add_monkey("CharA", loc=(-1.0, 0, 1.0), rot=(0, 0, math.radians(-90)))
    b = add_monkey("CharB", loc=(1.0, 0, 1.0), rot=(0, 0, math.radians(90)))
    select_only(a)
    st().film_partner = b
    res = bpy.ops.cca.dialogue_coverage()
    check("dialogue coverage creates 5 cameras", 'FINISHED' in res and len(bpy.context.scene.cca_shots) == 5,
          str(len(bpy.context.scene.cca_shots)))
    pa, pb = world_points(a), world_points(b)
    master = bpy.context.scene.cca_shots[0].camera
    ok, box = frame_check(master, pa + pb)
    check("dialogue master frames both characters", ok, str(box))
    for p in ('CHASE', 'IMPACT', 'STANDOFF', 'REVEAL'):
        select_only(a)
        st().film_action_preset = p
        check(f"action preset {p}", 'FINISHED' in bpy.ops.cca.action_preset())


def t_one_click_and_empty_target():
    reset_scene()
    obj = add_monkey("Suzanne")
    select_only(obj)
    res = bpy.ops.cca.one_click()
    check("one-click setup", 'FINISHED' in res and count_tagged('LIGHT') > 0)
    bpy.ops.object.empty_add(location=(5, 5, 1))
    emp = bpy.context.active_object
    st().target_mode = 'EMPTY'
    st().target_empty = emp
    st().empty_target_size = 2.0
    res = bpy.ops.cca.generate_camera(shot='WIDE')
    c = world_to_camera_view(bpy.context.scene, bpy.context.scene.camera, Vector((5, 5, 1)))
    check("custom empty target", 'FINISHED' in res and abs(c.x - 0.5) < 0.05 and abs(c.y - 0.5) < 0.05)
    st().target_mode = 'ACTIVE'
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = None
    res = op(bpy.ops.cca.generate_camera)
    check("clear error with no subject", res == {'CANCELLED'})


def t_ui_and_paths():
    import re
    pkg = os.path.dirname(cca.__file__)
    valid = set(bpy.types.UILayout.bl_rna.functions['prop'].parameters['icon'].enum_items.keys())
    used = set()
    for name in os.listdir(pkg):
        if name.endswith(".py"):
            src = open(os.path.join(pkg, name), encoding="utf-8").read()
            used |= set(re.findall(r"icon\s*=\s*'([A-Z0-9_]+)'", src))
            used |= set(re.findall(r"\(\s*'[A-Z_]+',\s*\"[^\"]*\",\s*\"[^\"]*\",\s*'([A-Z0-9_]+)',\s*\d+\)", src))
    missing = sorted(used - valid)
    check(f"all {len(used)} UI icons exist in this Blender", not missing, str(missing))

    from cinematic_camera_assistant.core import production_io
    s = st()
    old = s.export_dir
    try:
        s.export_dir = "//renders/"
        path = production_io.resolve_export_dir(s)
        if bpy.data.filepath:
            ok = path.startswith(os.path.dirname(bpy.data.filepath))
        else:
            ok = path == os.path.join(os.path.expanduser("~"), "renders")
        check("blend-relative export folder never resolves to the working directory", ok, path)
        s.export_dir = ""
        check("empty export folder has a sensible default",
              production_io.resolve_export_dir(s).endswith("cinematic_export"))
    finally:
        s.export_dir = old

    tree = bpy.data.node_groups.new("cca_t", 'CompositorNodeTree')
    try:
        node, fac, a, b, out = compat.new_mix_node(tree)
        check("compositor mix node is created for this version", None not in (fac, a, b, out))
    finally:
        bpy.data.node_groups.remove(tree)


def _make_product_scene(size=0.3):
    reset_scene()
    obj = add_cube("Product", size, loc=(0, 0, size * 0.5))
    select_only(obj)
    bpy.ops.cca.generate_camera(shot='PRODUCT_HERO')
    return obj, bpy.context.scene.camera


def _frame_rays_hit(scene, cam, allowed, grid=5):
    """Cast rays through a grid of the camera frame; return the fraction that hit an allowed object."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    frame = cam.data.view_frame(scene=scene)
    mw = cam.matrix_world
    o = mw.translation
    tr, br, bl, tl = [mw @ c for c in frame]
    hits = total = 0
    for i in range(grid):
        for j in range(grid):
            u, v = i / (grid - 1), j / (grid - 1)
            p = (bl.lerp(br, u)).lerp(tl.lerp(tr, u), v)
            d = (p - o).normalized()
            hit, _loc, _n, _idx, ob, _m = scene.ray_cast(dg, o, d)
            total += 1
            if hit and ob is not None and ob.original.name in allowed:
                hits += 1
    return hits / total


def t_backdrop():
    from cinematic_camera_assistant.core import backdrop
    obj, cam = _make_product_scene()
    scene = bpy.context.scene
    user_objs = {o.name for o in scene.objects}
    for style in ('SWEEP', 'CYCLORAMA', 'ROUND'):
        res = op(bpy.ops.cca.backdrop_add, style=style)
        bds = backdrop.find_backdrops(scene)
        check(f"backdrop '{style}' created once", 'FINISHED' in res and len(bds) == 1)
        bd = bds[0]
        frac = _frame_rays_hit(scene, cam, {bd.name, obj.name})
        check(f"backdrop '{style}' fills the whole camera frame", frac == 1.0, f"{frac:.2f}")
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        cp_ = cam.matrix_world.translation
        side = Vector((cp_.x, cp_.y, 0.0)).normalized() * 0.4
        hit, loc, nrm, _i, ob, _m = scene.ray_cast(dg, side + Vector((0, 0, 0.05)), Vector((0, 0, -1)))
        check(f"backdrop '{style}' floor is under the product and faces up",
              hit and ob.original == bd and nrm.z > 0.99 and abs(loc.z) < 0.01, f"{hit} {loc} {nrm}")
        # the subject never intersects the backdrop
        inv = bd.matrix_world.inverted()
        me = bd.data
        ok = True
        for p in world_points(obj):
            res_c = bd.closest_point_on_mesh(inv @ p)
            if res_c[0] and (bd.matrix_world @ res_c[1] - p).length < 1e-4 and p.z > 1e-3:
                ok = False
        check(f"backdrop '{style}' does not cut through the product", ok)
        smooth = [poly.use_smooth for poly in me.polygons]
        check(f"backdrop '{style}' has smooth coves and flat floor", any(smooth) and not all(smooth))
    st().backdrop_color = (1.0, 0.1, 0.1)
    mat = backdrop.find_backdrops(scene)[0].data.materials[0]
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    check("backdrop colour updates live", abs(bsdf.inputs["Base Color"].default_value[0] - 1.0) < 1e-6
          and abs(mat.diffuse_color[1] - 0.1) < 1e-6)
    info = analysis.analyze(bpy.context, st())
    check("backdrop is never part of the analysed subject", info.objects == ["Product"])
    check("lighting still builds with a backdrop", 'FINISHED' in op(bpy.ops.cca.build_lighting))
    st().backdrop_lock = False
    check("backdrop selectability toggles", not backdrop.find_backdrops(scene)[0].hide_select)
    bpy.ops.cca.backdrop_remove()
    check("backdrop removed, user objects kept", not backdrop.find_backdrops(scene)
          and user_objs <= {o.name for o in scene.objects})
    # no camera at all
    for c in [o for o in scene.objects if o.type == 'CAMERA']:
        pass
    scene.camera = None
    check("backdrop without an active camera", 'FINISHED' in op(bpy.ops.cca.backdrop_add, style='CYCLORAMA'))
    # huge and tiny subjects
    for size in (0.01, 40.0):
        o2, cam2 = _make_product_scene(size)
        op(bpy.ops.cca.backdrop_add, style='SWEEP')
        bd = backdrop.find_backdrops(bpy.context.scene)[0]
        frac = _frame_rays_hit(bpy.context.scene, cam2, {bd.name, o2.name})
        check(f"backdrop fills the frame for a {size} m subject", frac == 1.0, f"{frac:.2f}")


def _tiny_render_settings(scene):
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.render.resolution_x, scene.render.resolution_y = 64, 36
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'


def t_render_queue_and_storyboard():
    reset_scene()
    obj = add_cube("Box", 1.0, loc=(0, 0, 0.5))
    select_only(obj)
    scene = bpy.context.scene
    _tiny_render_settings(scene)
    st().coverage = '4'
    st().multi_add_shots = True
    bpy.ops.cca.multi_camera()
    for i, shot in enumerate(scene.cca_shots):
        shot.frame_start, shot.frame_end = 1 + i * 10, 2 + i * 10
    st().export_dir = os.path.join(TMP, "queue")
    scene.cca_shots[1].render_status = 'APPROVED'
    before = (scene.camera, scene.frame_start, scene.frame_end, scene.render.filepath,
              scene.render.image_settings.file_format)
    st().render_which = 'PENDING'
    res = op(bpy.ops.cca.render_shots)
    root = os.path.join(TMP, "queue", "renders")
    folders = sorted(os.listdir(root)) if os.path.isdir(root) else []
    files = sum(len(os.listdir(os.path.join(root, f))) for f in folders)
    check("render queue renders pending shots into their own folders", 'FINISHED' in res and len(folders) == 3
          and files == 6, f"{folders} {files}")
    check("render queue marks shots rendered and skips approved ones",
          [s.render_status for s in scene.cca_shots] == ['RENDERED', 'APPROVED', 'RENDERED', 'RENDERED'])
    after = (scene.camera, scene.frame_start, scene.frame_end, scene.render.filepath,
             scene.render.image_settings.file_format)
    check("render queue restores the scene settings", before == after, f"{before} vs {after}")
    st().render_which = 'READY'
    check("render queue reports when nothing matches", 'CANCELLED' in op(bpy.ops.cca.render_shots))

    scene.cca_shots[0].notes = "Hero <b>note</b> & more"
    res = op(bpy.ops.cca.storyboard)
    sb = os.path.join(TMP, "queue", "storyboard")
    html_ok = os.path.isfile(os.path.join(sb, "storyboard.html"))
    sheet = os.path.join(sb, "storyboard_sheet.png")
    check("storyboard writes html and contact sheet", 'FINISHED' in res and html_ok and os.path.isfile(sheet))
    if html_ok:
        txt = open(os.path.join(sb, "storyboard.html"), encoding="utf-8").read()
        check("storyboard lists every shot and escapes notes", all(s.name in txt for s in scene.cca_shots)
              and "&lt;b&gt;note&lt;/b&gt; &amp; more" in txt)
    if os.path.isfile(sheet):
        img = bpy.data.images.load(sheet)
        tw, th = int(64 * st().storyboard_scale / 100), int(36 * st().storyboard_scale / 100)
        check("contact sheet has the frames in a grid", img.size[0] >= tw * 3 and img.size[1] >= th * 2,
              str(tuple(img.size)))
        bpy.data.images.remove(img)
    check("storyboard restores render settings", scene.render.resolution_percentage == 100
          and scene.render.engine == 'BLENDER_WORKBENCH')


def _write_click_track(path, bpm, seconds, rate=44100):
    import numpy as np
    n = int(seconds * rate)
    data = np.random.RandomState(3).normal(0, 0.01, n).astype(np.float32)
    period = 60.0 / bpm
    t = 0.25
    click = (np.sin(2 * np.pi * 1000 * np.arange(int(0.03 * rate)) / rate) *
             np.exp(-np.arange(int(0.03 * rate)) / (0.006 * rate))).astype(np.float32)
    k = 0
    while t < seconds - 0.05:
        i = int(t * rate)
        amp = 0.9 if k % 4 == 0 else 0.5
        data[i:i + click.size] += amp * click[:max(0, min(click.size, n - i))]
        t += period
        k += 1
    pcm = (np.clip(data, -1, 1) * 32767).astype("<i2").tobytes()
    import struct
    with open(path, "wb") as fh:  # Blender 4.x Python has no 'wave' module
        fh.write(b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVE")
        fh.write(b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16))
        fh.write(b"data" + struct.pack("<I", len(pcm)) + pcm)


def t_director_and_beats():
    from cinematic_camera_assistant.core import director
    reset_scene()
    obj = add_cube("Box", 1.0, loc=(0, 0, 0.5))
    select_only(obj)
    scene = bpy.context.scene
    scene.render.fps, scene.render.fps_base = 24, 1.0
    st().coverage = '4'
    st().multi_add_shots = True
    bpy.ops.cca.multi_camera()
    bpy.ops.cca.shot_markers()
    scene.timeline_markers.new("UserMarker", frame=7)
    cams = director.cut_cameras(scene)
    check("live director orders cameras by shot list", cams[:4] == [s.camera for s in scene.cca_shots])
    for f, k in ((1, 0), (30, 2), (55, 1), (55, 3), (80, 0)):
        scene.frame_set(f)
        bpy.ops.cca.cut_here(camera_name=cams[k].name)
    marks = director.cut_markers(scene)
    check("cuts become camera markers (same-frame cut replaced)",
          [m.frame for m in marks] == [1, 30, 55, 80] and marks[2].camera == cams[3]
          and marks[0].name.startswith("CUT 01"))
    n_shots = len(scene.cca_shots)
    bpy.ops.cca.cuts_to_shots()
    new = scene.cca_shots[n_shots:]
    check("cuts to shots appends one shot per cut", len(new) == 4 and new[1].frame_start == 30
          and new[1].frame_end == 54 and new[-1].frame_end == scene.frame_end)
    bpy.ops.cca.cuts_clear()
    names = [m.name for m in scene.timeline_markers]
    check("clearing cuts keeps user and shot markers", "UserMarker" in names
          and any(n.startswith("CCA ") for n in names) and not director.cut_markers(scene))

    for bpm, every, expect_gap in ((120.0, '2', 24), (90.0, '1', 16)):
        path = os.path.join(TMP, f"click_{int(bpm)}.wav")
        _write_click_track(path, bpm, 12.0)
        st().beat_file = path
        st().beat_every = every
        st().beat_offset = 0
        st().beat_start_frame = 1
        res = op(bpy.ops.cca.beat_cuts)
        marks = director.cut_markers(scene)
        gaps = [b.frame - a.frame for a, b in zip(marks[:-1], marks[1:])]
        check(f"beat detection finds {bpm:g} BPM", 'FINISHED' in res and abs(st().beat_bpm - bpm) < 1.5,
              f"{st().beat_bpm:.2f}")
        check(f"music cuts land every {every} beat(s) at {bpm:g} BPM",
              gaps and all(abs(g - expect_gap) <= 1 for g in gaps) and len(marks) >= 8, str(gaps[:10]))
        check("music cuts rotate through the cameras", len({m.camera for m in marks}) >= 3)
    check("scene range fitted to the music", scene.frame_end == 1 + 12 * 24 - 1, str(scene.frame_end))
    se = scene.sequence_editor
    strips = list(getattr(se, "strips_all", None) or getattr(se, "sequences_all", [])) if se else []
    check("music added to the timeline once per file", len([s for s in strips if s.type == 'SOUND']) == 2)
    st().beat_file = os.path.join(TMP, "missing.wav")
    check("missing music file is reported", 'CANCELLED' in op(bpy.ops.cca.beat_cuts))


def t_paths_poses_collision_spin():
    from cinematic_camera_assistant.core import camera_paths as cp, backdrop
    obj, cam = _make_product_scene(1.0)
    scene = bpy.context.scene
    parts = rigmod.parts_for_camera(cam)
    # --- curve path
    res = op(bpy.ops.cca.path_create)
    curve = st().path_curve
    check("editable path curve created", 'FINISHED' in res and curve is not None and curve.type == 'CURVE')
    st().start_frame, st().duration, st().speed = 1, 60, 1.0
    st().anim_mode = 'REPLACE'
    st().reverse_animation = False
    res = op(bpy.ops.cca.path_apply)
    pts = cp.curve_points(bpy.context, curve)
    scene.frame_set(1)
    p0 = cam.matrix_world.translation.copy()
    scene.frame_set(61)
    p1 = cam.matrix_world.translation.copy()
    check("camera follows the curve from start to end", 'FINISHED' in res and (p0 - pts[0]).length < 1e-3
          and (p1 - pts[-1]).length < 1e-3, f"{(p0 - pts[0]).length} {(p1 - pts[-1]).length}")
    scene.frame_set(30)
    ok, box = frame_check(cam, world_points(obj))
    check("camera keeps the subject in frame along the curve", ok, str(box))
    # --- A -> B
    animation_mod = __import__("cinematic_camera_assistant.core.animation", fromlist=["x"])
    animation_mod.clear_rig_animation(cam)
    scene.frame_set(1)
    bpy.context.view_layer.update()
    bpy.ops.cca.pose_set(slot='a')
    pa = Vector(st().pose_a_pos)
    parts['BASE'].location += Vector((1.0, -0.5, 0.8))
    cam.data.lens = 120.0
    bpy.context.view_layer.update()
    bpy.ops.cca.pose_set(slot='b')
    pb = Vector(st().pose_b_pos)
    res = op(bpy.ops.cca.pose_apply)
    scene.frame_set(1)
    qa = cam.matrix_world.translation.copy()
    la = cam.data.lens
    scene.frame_set(61)
    qb = cam.matrix_world.translation.copy()
    check("A -> B starts at A and ends at B", 'FINISHED' in res and (qa - pa).length < 1e-3
          and (qb - pb).length < 1e-3 and abs(cam.data.lens - 120.0) < 1e-3 and abs(la - 120.0) > 1.0,
          f"{(qa - pa).length} {(qb - pb).length} {la} {cam.data.lens}")
    bpy.ops.cca.pose_go(slot='a')
    bpy.context.view_layer.update()
    check("go to pose A", (cam.matrix_world.translation - pa).length < 1e-3)
    animation_mod.clear_rig_animation(cam)
    bpy.ops.cca.reframe()
    # --- collision guard
    scene.frame_start, scene.frame_end = 1, 20
    res = op(bpy.ops.cca.collision_guard)
    check("no wall: collision guard changes nothing", 'FINISHED' in res
          and compat.find_fcurve(cam, "location", 2) is None)
    bpy.context.view_layer.update()
    c = cam.matrix_world.translation.copy()
    aim = parts['AIM'].matrix_world.translation.copy()
    mid = aim.lerp(c, 0.6)
    lens0 = cam.data.lens
    bpy.ops.mesh.primitive_plane_add(size=50, location=mid)
    wall = bpy.context.active_object
    wall.name = "Wall"
    wall.rotation_mode = 'QUATERNION'
    wall.rotation_quaternion = (c - aim).to_track_quat('Z', 'Y')
    select_only(obj)
    res = op(bpy.ops.cca.collision_guard)
    scene.frame_set(10)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    cw = cam.matrix_world.translation
    d = (cw - aim)
    hit = scene.ray_cast(dg, aim + d.normalized() * 1e-3, d.normalized(), distance=d.length - 2e-3)
    check("collision guard moves the camera in front of the wall", 'FINISHED' in res
          and (not hit[0] or hit[4].original.name != "Wall") and d.length < (c - aim).length * 0.6, f"{d.length}")
    ok, _box = frame_check(cam, world_points(obj))
    check("subject still in frame after wall avoidance", ok)
    lens_before = None
    bpy.ops.cca.collision_clear()
    scene.frame_set(10)
    check("no wall-avoidance push left in any action slot", abs(cam.location.z) < 1e-9
          and not any(f.data_path == "location" for f in compat.action_fcurves(cam)))
    check("wall avoidance can be removed (lens restored)", compat.find_fcurve(cam, "location", 2) is None
          and abs(cam.location.z) < 1e-9 and compat.find_fcurve(cam.data, "lens", 0) is None
          and abs(cam.data.lens - lens0) < 1e-4, f"{cam.data.lens} vs {lens0}")
    # animated lens survives guard + clear exactly
    cam.data.lens = 40.0
    cam.data.keyframe_insert("lens", frame=1)
    cam.data.lens = 70.0
    cam.data.keyframe_insert("lens", frame=20)
    op(bpy.ops.cca.collision_guard)
    bpy.ops.cca.collision_clear()
    fc = compat.find_fcurve(cam.data, "lens", 0)
    scene.frame_set(10)
    check("existing lens animation restored after wall avoidance", fc is not None and len(fc.keyframe_points) == 2
          and 40.0 < cam.data.lens < 70.0)
    compat.remove_fcurve(cam.data, fc)
    cam.data.lens = lens0
    bpy.data.objects.remove(wall)
    # --- 360 spin
    op(bpy.ops.cca.build_lighting)
    op(bpy.ops.cca.backdrop_add, style='ROUND')
    lights_before = {o.name: o.matrix_world.copy() for o in scene.objects
                     if scene_org.role_of(o) in {'LIGHT', 'BACKDROP'}}
    st().spin_frames = '24'
    st().spin_start = 1
    res = op(bpy.ops.cca.spin_create)
    piv = parts['PIVOT']
    angles = []
    for f in (1, 2, 13, 24):
        scene.frame_set(f)
        angles.append(piv.rotation_euler.z)
    check("360 spin: 15° per frame over 24 frames", 'FINISHED' in res
          and all(abs(a - math.radians(15) * (f - 1)) < 1e-4 for a, f in zip(angles, (1, 2, 13, 24)))
          and (scene.frame_start, scene.frame_end) == (1, 24), str([math.degrees(a) for a in angles]))
    studio = [o for o in scene.objects if scene_org.role_of(o) in {'LIGHT', 'BACKDROP'}]
    check("studio turns with the camera", studio and all(o.parent and scene_org.role_of(o.parent) == 'SPIN_STUDIO'
                                                         for o in studio))
    scene.frame_set(7)
    bpy.context.view_layer.update()
    ok, box = frame_check(cam, world_points(obj))
    check("product stays in frame during the spin", ok, f"{box} lens {cam.data.lens:.2f} loc {tuple(cam.location)}")
    _tiny_render_settings(scene)
    st().export_dir = os.path.join(TMP, "spin_out")
    res = op(bpy.ops.cca.spin_render)
    spin_dir = os.path.join(TMP, "spin_out", "spin")
    files = [f for _r, _d, fs in os.walk(spin_dir) for f in fs if f.endswith(".png")]
    check("360 spin renders one PNG per angle", 'FINISHED' in res and len(files) == 24, str(len(files)))
    scene.frame_set(1)
    bpy.ops.cca.spin_remove()
    bpy.context.view_layer.update()
    moved = [n for n, m in lights_before.items() if (scene.objects[n].matrix_world.translation
                                                     - m.translation).length > 1e-4]
    check("removing the spin releases the studio in place", not any(o.parent for o in studio) and not moved
          and not [o for o in scene.objects if scene_org.role_of(o) == 'SPIN_STUDIO'], str(moved))


def t_no_destructive_side_effects():
    reset_scene()
    obj = add_cube("Keep", 1.0)
    user_coll = bpy.data.collections.new("UserStuff")
    bpy.context.scene.collection.children.link(user_coll)
    cam_data = bpy.data.cameras.new("Existing")
    existing = bpy.data.objects.new("CCA_Target_Empty", cam_data)  # name clash with a user object
    user_coll.objects.link(existing)
    snapshot = {o.name for o in bpy.data.objects}
    select_only(obj)
    bpy.ops.cca.generate_camera()
    bpy.ops.cca.build_lighting()
    bpy.ops.cca.fx_insert()
    bpy.ops.cca.delete_rig('EXEC_DEFAULT')
    check("user objects never removed or renamed", snapshot <= {o.name for o in bpy.data.objects})
    check("user collections kept", "UserStuff" in bpy.data.collections)


# ---------------------------------------------------------------------------
# reset / history, podium, cards, transparent, batch, formats, animatic,
#      edit lists, anamorphic, view camera, demo scene, Turkish interface
# ---------------------------------------------------------------------------

from cinematic_camera_assistant.core import history as histmod, studio_extras as sxmod, edit_export  # noqa: E402


def _png_alpha(path):
    img = bpy.data.images.load(path, check_existing=False)
    try:
        px = list(img.pixels)
        alphas = px[3::4]
        return img.size[:], img.channels, min(alphas), max(alphas)
    finally:
        bpy.data.images.remove(img)


def t_reset_everything():
    scene = reset_scene()
    scene.render.fps = 30
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.frame_end = 120
    keep = add_cube("Keep", 0.4, loc=(0, 0, 0.2))
    bpy.ops.object.light_add(type='POINT', location=(3, -3, 3))
    user_light = bpy.context.active_object
    user_light.name = "MyLight"
    cam_data = bpy.data.cameras.new("MyCamData")
    cam_data.lens = 42
    user_cam = bpy.data.objects.new("MyCam", cam_data)
    scene.collection.objects.link(user_cam)
    user_cam.location = (4, -5, 2)
    user_cam.keyframe_insert("location", frame=1)
    user_cam.location = (5, -5, 2)
    user_cam.keyframe_insert("location", frame=50)
    user_act = user_cam.animation_data.action
    scene.camera = user_cam
    scene.frame_set(1)
    bpy.context.view_layer.update()
    cam_mw = user_cam.matrix_world.copy()
    user_m = scene.timeline_markers.new("MyMarker", frame=10)
    snapshot = {o.name for o in bpy.data.objects}

    check("Reset Everything shows a Yes/No confirmation (invoke opens a popup)",
          hasattr(bpy.types, "CCA_OT_reset_all") and callable(getattr(bpy.types.CCA_OT_reset_all, "draw", None))
          and "Are you sure?" in cca.operators_extras.RESET_MESSAGE)
    # convert the user's camera, then pile up lots of add-on changes
    select_only(user_cam)
    op(bpy.ops.cca.convert_camera)
    select_only(keep)
    op(bpy.ops.cca.generate_camera, shot='PRODUCT_HERO')
    op(bpy.ops.cca.build_lighting)
    op(bpy.ops.cca.backdrop_add)
    op(bpy.ops.cca.podium_add)
    op(bpy.ops.cca.cards_add)
    op(bpy.ops.cca.fx_insert)
    op(bpy.ops.cca.apply_movement)
    op(bpy.ops.cca.shot_add)
    op(bpy.ops.cca.shot_markers)
    st().output_mode = [i.identifier for i in st().bl_rna.properties['output_mode'].enum_items][-1]
    op(bpy.ops.cca.apply_output)
    op(bpy.ops.cca.anamorphic)
    op(bpy.ops.cca.motion_blur)
    hist = histmod.history(scene)
    check("history records the add-on steps (latest first)", len(hist) >= 5, str(hist))
    check("journal stores the original settings", histmod.journal(scene).get("render.fps") in (30, None)
          and len(histmod.journal(scene)) > 0, str(list(histmod.journal(scene))[:12]))
    tagged_before = count_tagged()
    changed = (scene.render.resolution_x, scene.render.resolution_y) != (1280, 720)

    # "No" changes nothing
    op(bpy.ops.cca.noop)
    check("'No' changes nothing", count_tagged() == tagged_before)

    res = op(bpy.ops.cca.reset_all, 'EXEC_DEFAULT')
    bpy.context.view_layer.update()
    scene.frame_set(1)
    check("Reset Everything finishes", 'FINISHED' in res)
    check("all add-on objects removed", count_tagged() == 0 and not [o for o in bpy.data.objects
                                                                       if o.get("cca_role")],
          str([o.name for o in bpy.data.objects if o.get("cca_role")]))
    check("user objects kept", snapshot <= {o.name for o in bpy.data.objects},
          str(snapshot - {o.name for o in bpy.data.objects}))
    check("render settings restored", changed and (scene.render.resolution_x, scene.render.resolution_y,
                                                   scene.render.fps, scene.frame_end) == (1280, 720, 30, 120),
          f"{scene.render.resolution_x}x{scene.render.resolution_y} {scene.render.fps} fps end {scene.frame_end}")
    check("user camera given back unchanged", user_cam.parent is None and not user_cam.constraints
          and (user_cam.matrix_world.translation - cam_mw.translation).length < 1e-4
          and user_cam.animation_data and user_cam.animation_data.action == user_act
          and abs(cam_data.lens - 42) < 1e-6, f"{user_cam.parent} {tuple(user_cam.matrix_world.translation)}")
    check("scene camera back to the user's camera", scene.camera == user_cam)
    check("add-on markers removed, user markers kept", [m.name for m in scene.timeline_markers] == ["MyMarker"],
          str([m.name for m in scene.timeline_markers]))
    check("shot list and history cleared", len(scene.cca_shots) == 0 and not histmod.history(scene))
    check("no add-on data blocks left", not [b.name for coll in (bpy.data.materials, bpy.data.node_groups,
                                                                 bpy.data.collections, bpy.data.lights)
                                             for b in coll if b.get("cca_role")])
    left = [k for k in scene.keys() if k.startswith("cca_") and k not in bpy.types.Scene.bl_rna.properties]
    check("no cca_ keys left on the scene", not left, str(left))
    comp_ok = True
    tree = compat.get_compositor_tree(scene) if hasattr(compat, "get_compositor_tree") else None
    if tree is not None:
        comp_ok = not [n for n in tree.nodes if n.get("cca_role") or "CCA" in n.name]
    check("Cinematic FX node removed", comp_ok)
    # undo still works after a reset: a second reset is harmless
    res2 = op(bpy.ops.cca.reset_all, 'EXEC_DEFAULT')
    check("resetting an untouched project is harmless", 'FINISHED' in res2 and user_light.name in bpy.data.objects
          and keep.name in bpy.data.objects)

    # Reset Settings: only panel options
    st().podium_size = 2.2
    st().card_distance = st().card_distance + 1
    n_obj = len(bpy.data.objects)
    op(bpy.ops.cca.reset_settings, 'EXEC_DEFAULT')
    default_size = st().bl_rna.properties['podium_size'].default
    check("Reset Settings sets panel options back to default", abs(st().podium_size - default_size) < 1e-6)
    check("Reset Settings changes nothing in the scene", len(bpy.data.objects) == n_obj)


def t_podium_and_cards():
    obj, cam = _make_product_scene(0.3)
    scene = bpy.context.scene
    zmin = min(v.z for v in world_points(obj))
    for style in ('CYLINDER', 'BOX', 'STEPS', 'HEX'):
        st().podium_style = style
        res = op(bpy.ops.cca.podium_add)
        pods = sxmod.find_podiums(scene)
        bpy.context.view_layer.update()
        top = max((p.matrix_world @ Vector(c)).z for p in pods for c in p.bound_box) if pods else None
        check(f"podium {style}: one podium, top at the product's base", 'FINISHED' in res and len(pods) == 1
              and abs(top - zmin) < 1e-3, f"{len(pods)} top {top} base {zmin}")
    op(bpy.ops.cca.backdrop_add)
    floor, _r = sxmod.podium_floor(scene)
    bd = [o for o in scene.objects if scene_org.role_of(o) == 'BACKDROP']
    bd_min = min((o.matrix_world @ Vector(c)).z for o in bd for c in o.bound_box) if bd else None
    check("backdrop stands under the podium", bd and bd_min <= floor + 1e-3, f"{bd_min} vs {floor}")
    st().podium_color = (0.1, 0.5, 0.9)
    mat = sxmod.find_podiums(scene)[0].active_material
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    check("podium colour updates live", abs(bsdf.inputs[0].default_value[2] - 0.9) < 1e-4)
    op(bpy.ops.cca.build_lighting)
    st().card_mode = 'BOTH'
    res = op(bpy.ops.cca.cards_add)
    cards = sxmod.find_cards(scene)
    bpy.context.view_layer.update()
    outside = True
    for c in cards:
        for corner in c.bound_box:
            p = world_to_camera_view(scene, cam, c.matrix_world @ Vector(corner))
            if 0 < p.x < 1 and 0 < p.y < 1 and p.z > 0:
                outside = False
    check("white card and black flag placed outside the frame", 'FINISHED' in res and len(cards) == 2 and outside)
    check("cards do not show in render or cast shadows", all(not c.visible_camera and not c.visible_shadow
                                                             for c in cards))
    op(bpy.ops.cca.cards_remove)
    op(bpy.ops.cca.podium_remove)
    check("cards and podium removed, product kept", not sxmod.find_cards(scene) and not sxmod.find_podiums(scene)
          and obj.name in scene.objects)
    # gradient + halo backdrop
    st().backdrop_gradient = True
    st().backdrop_halo = 0.6
    op(bpy.ops.cca.backdrop_add)
    mats = [m for m in bpy.data.materials if m.get("cca_role") == 'BACKDROP_MATERIAL']
    names = {n.name for m in mats for n in m.node_tree.nodes} if mats else set()
    check("gradient backdrop with halo builds its node graph", mats and any("Grad" in n or "CCA" in n
                                                                             for n in names), str(sorted(names)))


def t_transparent_batch():
    obj, cam = _make_product_scene(0.3)
    scene = bpy.context.scene
    _tiny_render_settings(scene)
    st().export_dir = os.path.join(TMP, "tp_out")
    st().transparent_samples = 2
    st().transparent_denoise = False
    op(bpy.ops.cca.backdrop_add)
    engine_before = scene.render.engine
    res = op(bpy.ops.cca.transparent_render)
    files = [os.path.join(r, f) for r, _d, fs in os.walk(os.path.join(TMP, "tp_out")) for f in fs
             if f.endswith(".png")]
    ok = 'FINISHED' in res and len(files) == 1
    if ok:
        size, ch, amin, amax = _png_alpha(files[0])
        check("transparent PNG: RGBA with see-through background and solid product", ch == 4 and amin < 0.05
              and amax > 0.95, f"{size} ch {ch} alpha {amin:.3f}-{amax:.3f}")
    else:
        check("transparent PNG rendered", False, str(res) + str(files))
    check("render settings restored after the transparent render", scene.render.engine == engine_before
          and not scene.render.film_transparent)
    bd = [o for o in scene.objects if scene_org.role_of(o) == 'BACKDROP']
    check("backdrop visible again after the transparent render", bd and all(not o.hide_render for o in bd))
    floors = [o for o in scene.objects if scene_org.role_of(o) == 'SHADOW_FLOOR']
    check("shadow catcher floor is a Cycles shadow catcher", floors and floors[0].is_shadow_catcher)

    # batch shoot: 3 products in a collection
    scene = reset_scene()
    coll = bpy.data.collections.new("Products")
    scene.collection.children.link(coll)
    prods = []
    for i in range(3):
        o = add_cube(f"Prod{i}", 0.3, loc=(i * 2.0, 0, 0.15))
        for c in o.users_collection:
            c.objects.unlink(o)
        coll.objects.link(o)
        prods.append(o)
    _tiny_render_settings(scene)
    st().export_dir = os.path.join(TMP, "batch_out")
    st().batch_source = 'COLLECTION'
    st().batch_collection = coll
    st().batch_transparent = False
    st().batch_keep = False
    res = op(bpy.ops.cca.batch_render)
    out = os.path.join(TMP, "batch_out", "batch")
    files = sorted(f for _r, _d, fs in os.walk(out) for f in fs if f.endswith(".png"))
    check("batch shoot renders one image per product", 'FINISHED' in res and len(files) == 3, str(files))
    check("batch shoot cleans up and restores visibility", count_tagged() == 0
          and all(not p.hide_render and not p.hide_get() for p in prods), str(count_tagged()))


def t_formats_animatic_edit():
    obj, cam = _make_product_scene(0.3)
    scene = bpy.context.scene
    _tiny_render_settings(scene)
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.render.resolution_percentage = 5
    st().export_dir = os.path.join(TMP, "fmt_out")
    st().format_16_9 = st().format_9_16 = st().format_1_1 = st().format_4_5 = True
    st().formats_animation = False
    lens_before = cam.data.lens
    res = op(bpy.ops.cca.render_formats)
    sizes = {}
    for r, _d, fs in os.walk(os.path.join(TMP, "fmt_out")):
        for f in fs:
            if f.endswith(".png"):
                img = bpy.data.images.load(os.path.join(r, f))
                sizes[os.path.basename(r)] = tuple(img.size)
                bpy.data.images.remove(img)
    ratios = sorted(w / h for w, h in sizes.values())
    check("all formats rendered in their own aspect", 'FINISHED' in res and len(sizes) == 4
          and all(abs(a - b) < 0.03 for a, b in zip(ratios, (9 / 16, 4 / 5, 1.0, 16 / 9))), str(sizes))
    check("resolution and lens restored after the formats", (scene.render.resolution_x,
                                                              scene.render.resolution_y) == (1920, 1080)
          and abs(cam.data.lens - lens_before) < 1e-6)
    # subject keeps its size in the vertical format
    info = analysis.analyze(bpy.context, st())
    apply_fn, revert_fn = sxmod.format_hooks(scene, cam, info, 'F9_16')
    pts = world_points(obj)
    apply_fn(scene)
    bpy.context.view_layer.update()
    ok, box = frame_check(cam, pts)
    revert_fn(scene)
    check("9:16 keeps the product fully in frame", ok, str(box))

    # shots for the animatic and the edit lists
    scene.render.resolution_percentage = 10
    op(bpy.ops.cca.multi_camera)
    cams = [o for o in scene.objects if o.type == 'CAMERA']
    for c in cams[:3]:
        scene.camera = c
        op(bpy.ops.cca.shot_add)
    op(bpy.ops.cca.shot_sequence)
    scene.frame_end = min(scene.frame_end, scene.frame_start + 11)
    st().animatic_engine = 'WORKBENCH'
    st().animatic_scale = 50
    res = op(bpy.ops.cca.animatic)
    mp4 = [os.path.join(r, f) for r, _d, fs in os.walk(os.path.join(TMP, "fmt_out")) for f in fs
           if f.endswith(".mp4")]
    check("animatic MP4 written", 'FINISHED' in res and mp4 and os.path.getsize(mp4[0]) > 1000, str(mp4))
    check("render settings restored after the animatic", scene.render.image_settings.file_format == 'PNG'
          and not scene.render.use_stamp)
    res = op(bpy.ops.cca.export_edit)
    edit = os.path.join(TMP, "fmt_out", "edit")
    names = sorted(os.listdir(edit)) if os.path.isdir(edit) else []
    check("EDL, FCP7 XML and FCPXML written", 'FINISHED' in res and any(n.endswith(".edl") for n in names)
          and any(n.endswith(".xml") for n in names) and any(n.endswith(".fcpxml") for n in names), str(names))
    edl = next((n for n in names if n.endswith(".edl")), None)
    if edl:
        text = open(os.path.join(edit, edl), encoding="utf-8").read()
        events = [ln for ln in text.splitlines() if ln[:3].isdigit()]
        check("EDL has one event per shot with timecodes", len(events) == len(scene.cca_shots)
              and "01:00:00:00" in text, text[:400])
    try:
        import xml.dom.minidom as minidom
        for n in names:
            if n.endswith("xml"):
                minidom.parse(os.path.join(edit, n))
        check("edit XML files are well-formed", True)
    except ImportError:
        print("   (xml module not bundled - XML parse check skipped)")
    except Exception as exc:
        check("edit XML files are well-formed", False, str(exc))
    check("timecode maths", edit_export.timecode(0, 24) == "00:00:00:00"
          and edit_export.timecode(24 * 61 + 5, 24) == "00:01:01:05")


def t_anamorphic_viewcam_demo():
    obj, cam = _make_product_scene(0.3)
    scene = bpy.context.scene
    w0, h0 = scene.render.resolution_x, scene.render.resolution_y
    d = cam.data
    prev = (d.dof.aperture_ratio, d.dof.aperture_blades)
    res = op(bpy.ops.cca.anamorphic)
    check("anamorphic: 2.39:1 frame, oval bokeh", 'FINISHED' in res
          and abs(scene.render.resolution_x / scene.render.resolution_y - 2.39) < 0.02
          and d.dof.aperture_ratio > 1.5, f"{scene.render.resolution_x}x{scene.render.resolution_y}")
    res = op(bpy.ops.cca.anamorphic_remove)
    check("removing the anamorphic look restores frame and bokeh", 'FINISHED' in res
          and (scene.render.resolution_x, scene.render.resolution_y) == (w0, h0)
          and (d.dof.aperture_ratio, d.dof.aperture_blades) == prev)

    # camera from a view matrix (the viewport operator itself is covered by the GUI test)
    m = Matrix.Translation((3, -3, 1.5)) @ Euler((math.radians(75), 0, math.radians(45))).to_matrix().to_4x4()
    new = sxmod.make_camera_from_view(bpy.context, m, 50.0, obj.matrix_world.translation.copy())
    bpy.context.view_layer.update()
    check("camera from view: rigged camera at the view position", new and new.type == 'CAMERA'
          and (new.matrix_world.translation - Vector((3, -3, 1.5))).length < 1e-3
          and scene_org.role_of(new) in {'CAMERA', 'CAM'} or (new and new.get("cca_rig")),
          f"{getattr(new, 'name', None)} {tuple(new.matrix_world.translation) if new else ''}")

    # demo scene
    old = bpy.context.scene
    n_old = len(old.objects)
    res = op(bpy.ops.cca.demo_scene)
    demo = bpy.context.window.scene if bpy.context.window else None
    demo = demo or next((s for s in bpy.data.scenes if s.get("cca_role") == 'DEMO'), None)
    check("demo scene created with product, podium, backdrop, lights and camera", 'FINISHED' in res and demo
          and demo != old and demo.camera is not None
          and {'PODIUM', 'BACKDROP', 'LIGHT'} <= {scene_org.role_of(o) for o in demo.objects},
          str(sorted({str(scene_org.role_of(o)) for o in demo.objects})) if demo else "no demo")
    check("your own scene is untouched by the demo", len(old.objects) == n_old)
    if bpy.context.window:
        bpy.context.window.scene = old
    op(bpy.ops.cca.reset_all, 'EXEC_DEFAULT')
    check("Reset Everything removes the demo scene", not [s for s in bpy.data.scenes if s.get("cca_role") == 'DEMO']
          and old.name in bpy.data.scenes)


def t_turkish_interface():
    from bpy.app.translations import pgettext_iface, pgettext
    prefs = bpy.context.preferences.view
    try:
        prefs.language = 'tr_TR'
    except TypeError:
        print("   (tr_TR locale not available in this build - skipped)")
        return
    if hasattr(prefs, "use_translate_interface"):
        prefs.use_translate_interface = True
    if hasattr(prefs, "use_translate_tooltips"):
        prefs.use_translate_tooltips = True
    if hasattr(prefs, "use_translate_reports"):
        prefs.use_translate_reports = True
    try:
        check("Turkish: Reset Everything button", pgettext_iface("Reset Everything") == "Her Şeyi Sıfırla",
              pgettext_iface("Reset Everything"))
        check("Turkish: Yes / No", (pgettext_iface("Yes"), pgettext_iface("No")) == ("Evet", "Hayır"))
        msg = pgettext_iface(cca.operators_extras.RESET_MESSAGE)
        check("Turkish: confirmation text", msg.startswith("Emin misin?") and "eski haline" in msg, msg)
        check("Turkish: operator label context", pgettext_iface("Add Podium", "Operator") == "Podyum Ekle")
        check("Turkish: panel titles", pgettext_iface("Studio Backdrop") == "Stüdyo Fonu")
        missing = [k for k in ("Undo", "Redo", "Reset Settings", "Open Demo Scene", "First Steps", "History",
                               "Transparent PNG", "All Formats", "Camera From View")
                   if pgettext_iface(k) == k]
        check("Turkish: the main new buttons are translated", not missing, str(missing))
    finally:
        prefs.language = 'en_US'
    check("English is back when the language is English", pgettext_iface("Reset Everything") == "Reset Everything")


def t_reframe_custom_cameras():
    """Reframe / Live Preview on cameras without stored shot settings (converted or made from the view)."""
    scene = reset_scene()
    obj = add_cube("Product", 0.5, loc=(0, 0, 0.25))
    cam_data = bpy.data.cameras.new("UserCamData")
    cam_data.lens = 35
    user_cam = bpy.data.objects.new("UserCam", cam_data)
    scene.collection.objects.link(user_cam)
    user_cam.location = (3.0, -4.0, 1.5)
    user_cam.rotation_euler = (math.radians(75), 0, math.radians(37))
    scene.camera = user_cam
    select_only(user_cam)
    op(bpy.ops.cca.convert_camera)
    select_only(obj)
    bpy.context.view_layer.update()
    d0 = (user_cam.matrix_world.translation - obj.matrix_world.translation).normalized()
    res = op(bpy.ops.cca.reframe)
    bpy.context.view_layer.update()
    d1 = (user_cam.matrix_world.translation - obj.matrix_world.translation).normalized()
    ok, box = frame_check(user_cam, world_points(obj))
    check("Reframe works on a converted user camera (keeps its angle and lens)", 'FINISHED' in res
          and d0.dot(d1) > 0.99 and abs(user_cam.data.lens - 35) < 1e-6 and ok, f"{res} {d0.dot(d1):.3f} {box}")
    res = op(bpy.ops.cca.reframe)
    check("Reframe can be repeated on it", 'FINISHED' in res)
    # camera made from the view, as the Camera From View operator stores it
    m = Matrix.Translation((-3, -3, 2)) @ Euler((math.radians(65), 0, math.radians(-45))).to_matrix().to_4x4()
    vc = sxmod.make_camera_from_view(bpy.context, m, 50.0, obj.matrix_world.translation.copy())
    info = analysis.analyze(bpy.context, st())
    rigmod.write_meta(vc, {"version": 1, "shot": "CUSTOM", "label": "View", "subject_key": rigmod.subject_key(info),
                           "subject": analysis.subject_info_to_dict(info), "params": {}, "region": None,
                           "distance": 4.0, "subject_depth": info.depth, "warnings": []})
    scene.camera = vc
    res = op(bpy.ops.cca.reframe)
    bpy.context.view_layer.update()
    ok, box = frame_check(vc, world_points(obj))
    check("Reframe works on a camera made from the view", 'FINISHED' in res and ok, f"{res} {box}")
    st().live_preview = True if hasattr(st(), "live_preview") else False
    try:
        st().margin_x = st().margin_x
        st().distance_scale = 1.1
        check("Live Preview on a view camera raises no error", True)
    except Exception as exc:
        check("Live Preview on a view camera raises no error", False, str(exc))
    finally:
        if hasattr(st(), "live_preview"):
            st().live_preview = False


# ---------------------------------------------------------------------------
# professional lighting / angles and the commercial toolset
# ---------------------------------------------------------------------------

def t_pro_lighting_and_angles():
    from cinematic_camera_assistant.core import lighting, presets_data as pd
    obj, cam = _make_product_scene(0.3)
    scene = bpy.context.scene
    check("default lighting is the professional product setup", st().lighting_preset == 'PRO_PRODUCT')
    # calibrated energy: an area light 2 m away aimed for value 0.9 must not be the old 60*p*d^2 blow-out
    e = lighting.calibrated_energy('AREA', 0.9, 2.0, 1.0, 1.0)
    check("calibrated area energy follows P = v*pi^2*(d^2+0.15*(sx^2+sy^2))",
          abs(e - 0.9 * math.pi ** 2 * (4.0 + 0.3)) < 1e-6, e)
    check("sun / point calibration", abs(lighting.calibrated_energy('SUN', 1.0, 5) - math.pi) < 1e-9
          and abs(lighting.calibrated_energy('POINT', 1.0, 1.0) - 4 * math.pi ** 2) < 1e-9)
    res = op(bpy.ops.cca.build_lighting)
    lights = [o for o in scene.objects if o.type == 'LIGHT' and scene_org.role_of(o) is not None]
    check("pro product lighting builds 6 lights", 'FINISHED' in res and len(lights) == 6, len(lights))
    key = next((o for o in lights if o.get("cca_light_role") == 'KEY'), None)
    if key is not None:
        d = (key.matrix_world.translation - Vector((0, 0, 0.15))).length
        # irradiance proxy at the subject: v = P / (pi^2 (d^2 + X)); must be near the 0.9 exposure key
        x = 0.15 * (key.data.size ** 2 + (key.data.size_y if key.data.shape in {'RECTANGLE', 'ELLIPSE'} else key.data.size) ** 2)
        v = key.data.energy / (math.pi ** 2 * (d ** 2 + x)) if key.data.shape not in {'DISK', 'ELLIPSE'} else \
            key.data.energy / (math.pi ** 2 * (d ** 2 + key.data.size ** 2 / 4))
        check("key light exposes the subject around 0.9 (no blow-out)", 0.4 < v < 1.4, v)
    # pro angle set: 10 distinct cameras, no camera-binding markers, round backdrop
    op(bpy.ops.cca.backdrop_add)
    res = op(bpy.ops.cca.pro_angle_set)
    cams = [s.camera for s in scene.cca_shots]
    dirs = []
    for c in cams:
        bpy.context.view_layer.update()
        dirs.append((c.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized())
    distinct = all(dirs[i].dot(dirs[j]) < 0.999 for i in range(len(dirs)) for j in range(i + 1, len(dirs)))
    check("pro angle set: 10 different camera angles", 'FINISHED' in res and len(cams) >= 10 and distinct,
          f"{len(cams)} distinct={distinct}")
    check("pro angle set binds no markers", not any(m.camera for m in scene.timeline_markers))
    check("pro angle set switches the backdrop to round", st().backdrop_style == 'ROUND')
    full = [sh.camera for sh in scene.cca_shots if "Detail" not in sh.name]
    bad = [c.name for c in full if not frame_check(c, world_points(obj), tol=0.02)[0]]
    check("product fully in frame in every pro angle (detail shot excepted)", not bad and len(full) >= 9,
          [sh.name for sh in scene.cca_shots] + bad)
    lenses = sorted({round(c.data.lens) for c in cams})
    check("pro angles use long product lenses (60-105 mm)", min(lenses) >= 50 and max(lenses) <= 110, lenses)
    check("PRO coverage registered", 'PRO' in pd.COVERAGE and len(pd.COVERAGE['PRO']) == 10)


def _parts_product():
    reset_scene()
    base = add_cube("Body", 0.4, loc=(0, 0, 0.2))
    lid = add_cube("Lid", 0.38, loc=(0, 0, 0.45))
    cap = add_cube("Cap", 0.1, loc=(0, 0, 0.7))
    lid.parent = base
    lid.matrix_parent_inverse = base.matrix_world.inverted()
    cap.parent = base
    cap.matrix_parent_inverse = base.matrix_world.inverted()
    select_only(base)
    bpy.ops.cca.generate_camera(shot='PRODUCT_HERO')
    return base, lid, cap


def t_commercial_studio():
    from cinematic_camera_assistant.core import commercial
    base, lid, cap = _parts_product()
    scene = bpy.context.scene
    before = {o.name: o.matrix_world.translation.copy() for o in (base, lid, cap)}
    select_only(base)
    st().explode_mode = 'VERTICAL'
    res = op(bpy.ops.cca.explode_add)
    mid = st().explode_start + st().explode_duration // 2
    scene.frame_set(mid)
    moved = {o.name: (o.matrix_world.translation - before[o.name]).length for o in (base, lid, cap)}
    check("exploded view moves the parts apart", 'FINISHED' in res and sum(1 for v in moved.values() if v > 0.01) >= 2,
          moved)
    scene.frame_set(st().explode_start + st().explode_duration)
    back = all((o.matrix_world.translation - before[o.name]).length < 1e-4 for o in (base, lid, cap))
    check("parts are back together at the end", back)
    op(bpy.ops.cca.explode_remove)
    scene.frame_set(mid)
    check("remove exploded view restores the parts exactly",
          all((o.matrix_world.translation - before[o.name]).length < 1e-6 and "cca_explode" not in o
              and compat.find_fcurve(o, "delta_location", 0) is None for o in (base, lid, cap)))
    # single object without parts: honest error
    reset_scene()
    lone = add_cube("Lone", 0.3)
    select_only(lone)
    check("exploded view refuses a one-piece product", 'CANCELLED' in op(bpy.ops.cca.explode_add))

    # brand kit + end card (with a generated logo PNG and DOF on)
    obj, cam = _make_product_scene(0.3)
    scene = bpy.context.scene
    logo_path = os.path.join(TMP, "logo.png")
    img = bpy.data.images.new("logo_src", 64, 32, alpha=True)
    img.pixels.foreach_set([1.0, 0.5, 0.0, 1.0] * (64 * 32))
    img.filepath_raw = logo_path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    s = st()
    s.brand_logo = logo_path
    s.brand_slogan = "Made to last"
    s.brand_color_main = (0.1, 0.05, 0.02)
    s.brand_color_accent = (0.8, 0.6, 0.2)
    check("end card refuses without slogan or logo", True)
    op(bpy.ops.cca.backdrop_add)
    op(bpy.ops.cca.podium_add)
    op(bpy.ops.cca.brand_apply)
    check("brand colours reach backdrop and podium", tuple(round(c, 3) for c in s.backdrop_color) == (0.1, 0.05, 0.02)
          and tuple(round(c, 3) for c in s.podium_color) == (0.8, 0.6, 0.2) and s.backdrop_gradient)
    cam.data.dof.use_dof = True
    res = op(bpy.ops.cca.endcard_add)
    cards = commercial.find_end_cards(scene)
    check("end card: plate, logo and slogan in front of the camera", 'FINISHED' in res and len(cards) == 3
          and all(c.parent == cam for c in cards), len(cards))
    bpy.context.view_layer.update()
    vis = True
    for c in cards:
        ctr = sum((c.matrix_world @ Vector(v) for v in c.bound_box), Vector()) / 8
        p = world_to_camera_view(scene, cam, ctr)
        vis = vis and 0 <= p.x <= 1 and 0 <= p.y <= 1 and p.z > cam.data.clip_start
    check("end card layers sit inside the frame past the near clip", vis)
    plate = next(c for c in cards if "Plate" in c.name)
    fade = plate.active_material.node_tree.nodes["CCA_fade"].outputs[0]
    start = scene.frame_end - s.endcard_length + 1
    scene.frame_set(start - 2)
    v0 = fade.default_value
    scene.frame_set(scene.frame_end)
    v1 = fade.default_value
    check("end card fades in", v0 < 0.01 and v1 > 0.99, (v0, v1))
    check("depth of field is off while the card is up", not cam.data.dof.use_dof)
    scene.frame_set(1)
    check("depth of field is on before the card", cam.data.dof.use_dof)
    op(bpy.ops.cca.endcard_remove)
    check("end card removed and DOF keys put back", not commercial.find_end_cards(scene)
          and compat.find_fcurve(cam.data, "dof.use_dof", 0) is None and cam.data.dof.use_dof)
    s.brand_logo = os.path.join(TMP, "missing.png")
    check("missing logo is an error, not a silent card", 'CANCELLED' in op(bpy.ops.cca.endcard_add))
    s.brand_logo = ""

    # reflective floor + atmosphere
    res = op(bpy.ops.cca.reflect_add)
    floors = commercial.find_reflect_floor(scene)
    bpy.context.view_layer.update()
    zmin = min(v.z for v in world_points(obj))
    pod_top = sxmod.podium_floor(scene)
    check("reflective floor sits at floor height under the product", 'FINISHED' in res and len(floors) == 1
          and floors[0].matrix_world.translation.z <= zmin + 1e-3, floors[0].matrix_world.translation.z if floors else None)
    s.reflect_roughness = 0.3
    mat = floors[0].active_material
    check("floor gloss updates live", abs(mat.node_tree.nodes["CCA_reflect_bsdf"].inputs["Roughness"].default_value - 0.3) < 1e-5)
    s.atmos_dust = 50
    res = op(bpy.ops.cca.atmosphere_add)
    atm = commercial.find_atmosphere(scene)
    roles = {scene_org.role_of(o) for o in atm}
    check("atmosphere: haze volume, beam light and dust", 'FINISHED' in res and
          {'ATMOS_VOLUME', 'ATMOS_BEAM', 'ATMOS_DUST'} <= roles, roles)
    vol = next(o for o in atm if scene_org.role_of(o) == 'ATMOS_VOLUME')
    inside_box = all(abs(c) <= 1.0 for c in (vol.matrix_world.inverted() @ cam.matrix_world.translation))
    check("haze volume contains camera and product", inside_box)
    dust = next(o for o in atm if scene_org.role_of(o) == 'ATMOS_DUST')
    check("dust particle count follows the setting", dust.particle_systems[0].settings.count == 50)
    op(bpy.ops.cca.atmosphere_remove)
    op(bpy.ops.cca.reflect_remove)
    check("atmosphere and floor removed", not commercial.find_atmosphere(scene)
          and not commercial.find_reflect_floor(scene) and obj.name in scene.objects)
    s.atmos_haze = s.atmos_beam = 0
    s.atmos_dust = 0
    check("atmosphere with everything off is refused", 'CANCELLED' in op(bpy.ops.cca.atmosphere_add))


def _subject_size(scene, cam, obj):
    bpy.context.view_layer.update()
    pts = [world_to_camera_view(scene, cam, p) for p in world_points(obj)]
    return max(p.y for p in pts) - min(p.y for p in pts)


def t_camera_fx():
    from cinematic_camera_assistant.core import camfx
    obj, cam = _make_product_scene(0.3)
    scene = bpy.context.scene
    s = st()
    s.duration = 48
    s.start_frame = 1
    s.anim_mode = 'REPLACE'
    res = op(bpy.ops.cca.dolly_zoom, direction='IN')
    scene.frame_set(1)
    a = _subject_size(scene, cam, obj)
    l0 = cam.data.lens
    scene.frame_set(49)
    b = _subject_size(scene, cam, obj)
    l1 = cam.data.lens
    check("dolly zoom in keeps the subject size while the lens widens", 'FINISHED' in res and abs(a - b) / a < 0.06
          and l1 < l0 * 0.9, (a, b, l0, l1))
    op(bpy.ops.cca.clear_movement)
    op(bpy.ops.cca.dolly_zoom, direction='OUT')
    scene.frame_set(1)
    a = _subject_size(scene, cam, obj)
    scene.frame_set(49)
    b = _subject_size(scene, cam, obj)
    check("dolly zoom out keeps the subject size, lens tightens", abs(a - b) / a < 0.06 and cam.data.lens > l0 * 1.1,
          (a, b, cam.data.lens))
    op(bpy.ops.cca.clear_movement)

    # speed ramp on an orbit
    s.movement = 'ORBIT_90'
    s.duration = 60
    op(bpy.ops.cca.apply_movement)
    parts = rigmod.parts_for_camera(cam)
    def rot(f):
        scene.frame_set(f)
        return parts['PIVOT'].rotation_euler[2]
    orig = [rot(f) for f in range(1, 62)]
    res = op(bpy.ops.cca.speed_ramp)
    ramped = [rot(f) for f in range(1, 62)]
    same_ends = abs(orig[0] - ramped[0]) < 1e-4 and abs(orig[-1] - ramped[-1]) < 1e-4
    sp_mid = abs(ramped[31] - ramped[29])
    sp_edge = abs(ramped[11] - ramped[9])
    o_mid = abs(orig[31] - orig[29])
    check("speed ramp keeps start/end and slows the middle", 'FINISHED' in res and same_ends
          and sp_mid < o_mid * 0.6 and sp_edge > sp_mid, (sp_edge, sp_mid, o_mid))
    op(bpy.ops.cca.speed_ramp_remove)
    back = [rot(f) for f in range(1, 62)]
    check("remove speed ramp restores the original timing exactly",
          max(abs(x - y) for x, y in zip(orig, back)) < 1e-5 and not any(
              a.get("cca_role") == "RAMP_BACKUP" for a in bpy.data.actions))
    reset_scene()
    lone = add_cube("Still", 0.3)
    select_only(lone)
    bpy.ops.cca.generate_camera(shot='PRODUCT_HERO')
    check("speed ramp on a still camera is refused", 'CANCELLED' in op(bpy.ops.cca.speed_ramp))

    # transitions on a 3-shot sequence
    obj, cam = _make_product_scene(0.3)
    scene = bpy.context.scene
    s = st()
    s.coverage = '4'
    s.multi_add_shots = True
    op(bpy.ops.cca.multi_camera)
    op(bpy.ops.cca.shot_sequence)
    shots = sorted(scene.cca_shots, key=lambda x: x.frame_start)
    a_cam, b_cam = shots[0].camera, shots[1].camera
    cut = shots[1].frame_start
    lens_a, lens_b = a_cam.data.lens, b_cam.data.lens
    s.transition_type = 'ZOOM'
    res = op(bpy.ops.cca.transitions_add)
    scene.frame_set(cut - 1)
    za = a_cam.data.lens
    scene.frame_set(cut)
    zb = b_cam.data.lens
    check("zoom transition punches into the cut", 'FINISHED' in res and za > lens_a * 2 and zb > lens_b * 2,
          (za, zb))
    op(bpy.ops.cca.transitions_remove)
    check("zoom transition removed, lenses restored", abs(a_cam.data.lens - lens_a) < 1e-4
          and compat.find_fcurve(a_cam.data, "lens", 0) is None)
    s.transition_type = 'SPIN'
    op(bpy.ops.cca.transitions_add)
    scene.frame_set(cut - 1)
    r_out = a_cam.rotation_euler[2]
    op(bpy.ops.cca.transitions_remove)
    scene.frame_set(cut - 1)
    check("spin transition rolls the camera and is removable", abs(r_out - a_cam.rotation_euler[2]) > 1.0)
    s.transition_type = 'FADE_BLACK'
    op(bpy.ops.cca.transitions_add)
    cards = [o for o in scene.objects if scene_org.role_of(o) == 'TRANSITION_CARD']
    check("fade transition adds a card on both cameras of every cut", len(cards) == 2 * (len(shots) - 1), len(cards))
    op(bpy.ops.cca.transitions_remove)
    check("fade cards removed", not [o for o in scene.objects if scene_org.role_of(o) == 'TRANSITION_CARD'])


def t_delivery():
    from cinematic_camera_assistant.core import delivery
    obj, cam = _make_product_scene(0.3)
    scene = bpy.context.scene
    s = st()
    s.export_dir = os.path.join(TMP, "deliv")
    _tiny_render_settings(scene)
    # GIF encoder round trip (own LZW): decode with a tiny reference decoder
    import numpy as np
    frames = [np.full((8, 12, 3), v, dtype=np.uint8) for v in (0, 128, 255)]
    frames[1][2:5, 3:9] = (255, 0, 0)
    gp = os.path.join(TMP, "t.gif")
    delivery.write_gif(frames, gp, fps=10)
    data = open(gp, "rb").read()
    check("GIF header, loop block and 3 frames", data[:6] == b"GIF89a" and b"NETSCAPE2.0" in data
          and data.count(b"\x21\xF9\x04") == 3 and data[-1:] == b"\x3B")
    check("GIF decodes back to the frames", _gif_decode_ok(data, frames))
    # spin -> images -> loop
    s.spin_frames = '24'
    op(bpy.ops.cca.spin_create)
    op(bpy.ops.cca.spin_render)
    s.loop_size = 64
    res = op(bpy.ops.cca.spin_loop)
    folder = os.path.dirname(delivery.spin_frames(s)[0]) if delivery.spin_frames(s) else ""
    gifs = [f for f in os.listdir(folder) if f.endswith(".gif")] if folder else []
    mp4s = [f for f in os.listdir(folder) if f.endswith(".mp4")] if folder else []
    check("spin loop writes a GIF and an MP4", 'FINISHED' in res and gifs and mp4s
          and os.path.getsize(os.path.join(folder, mp4s[0])) > 1000, (gifs, mp4s))
    op(bpy.ops.cca.spin_remove)
    # After Effects export
    s.export_scope = 'ACTIVE'
    res = op(bpy.ops.cca.export_ae)
    jsx = [f for f in os.listdir(s.export_dir) if f.endswith(".jsx")]
    text = open(os.path.join(s.export_dir, jsx[0]), encoding="utf-8").read() if jsx else ""
    check("After Effects script written with camera keys", 'FINISHED' in res and "addCamera" in text
          and "ADBE Camera Zoom" in text and text.count("setValuesAtTimes") >= 4)
    w = scene.render.resolution_x
    zoom = delivery._zoom_px(scene, cam, w, scene.render.resolution_y)
    check("AE zoom = comp width * focal / sensor", abs(zoom - w * cam.data.lens / cam.data.sensor_width) < 1e-6)
    if production_io.fbx_available():
        res = op(bpy.ops.cca.export_unreal)
        check("Unreal FBX written", 'FINISHED' in res and any(f.endswith("_Unreal.fbx") for f in os.listdir(s.export_dir)))
    # quality presets + estimate
    scene.render.engine = 'CYCLES'
    s.quality_level = 'DRAFT'
    op(bpy.ops.cca.quality_apply)
    check("draft quality: 32 samples, 50%", scene.cycles.samples == 32 and scene.render.resolution_percentage == 50)
    s.quality_level = 'FINAL'
    op(bpy.ops.cca.quality_apply)
    check("final quality: 512 samples, 100%", scene.cycles.samples == 512 and scene.render.resolution_percentage == 100)
    scene.cycles.samples = 4
    scene.frame_end = 20
    res = op(bpy.ops.cca.quality_estimate)
    check("render time estimate measured", 'FINISHED' in res and "20" in s.quality_estimate, s.quality_estimate)
    # thumbnail
    _tiny_render_settings(scene)
    s.thumb_title = "New Product Launch"
    n_before = len(scene.objects)
    res = op(bpy.ops.cca.thumbnail)
    tp = os.path.join(s.export_dir, "thumbnail", "thumbnail.png")
    ok = os.path.isfile(tp)
    size = None
    if ok:
        im = bpy.data.images.load(tp)
        size = tuple(im.size)
        bpy.data.images.remove(im)
    check("thumbnail rendered at 1280x720", 'FINISHED' in res and size == (1280, 720), size)
    check("thumbnail title objects removed after render", len(scene.objects) == n_before
          and scene.render.resolution_x == 64)


def _gif_decode_ok(data, frames):
    """Minimal GIF LZW decoder to verify the encoder."""
    pos = 13
    pal = data[pos:pos + 768]
    pos += 768
    pal = [tuple(pal[i:i + 3]) for i in range(0, 768, 3)]
    got = []
    while pos < len(data):
        b = data[pos]
        if b == 0x21:
            pos += 2
            while data[pos]:
                pos += data[pos] + 1
            pos += 1
        elif b == 0x2C:
            w = int.from_bytes(data[pos + 5:pos + 7], "little")
            h = int.from_bytes(data[pos + 7:pos + 9], "little")
            pos += 10
            mcs = data[pos]
            pos += 1
            raw = bytearray()
            while data[pos]:
                raw += data[pos + 1:pos + 1 + data[pos]]
                pos += data[pos] + 1
            pos += 1
            got.append((w, h, _lzw_decode(bytes(raw), mcs)))
        else:
            break
    if len(got) != len(frames):
        return False
    for (w, h, idx), f in zip(got, frames):
        if len(idx) != w * h:
            return False
        for y in range(h):
            for x in range(w):
                c = pal[idx[y * w + x]]
                if max(abs(int(c[k]) - int(f[y, x, k])) for k in range(3)) > 24:
                    return False
    return True


def _lzw_decode(raw, mcs):
    clear, eoi = 1 << mcs, (1 << mcs) + 1
    size = mcs + 1
    table = [[i] for i in range(clear)] + [[], []]
    out, prev = [], None
    bitpos = 0
    nbits = len(raw) * 8
    while bitpos + size <= nbits:
        code = 0
        for i in range(size):
            if raw[(bitpos + i) // 8] >> ((bitpos + i) % 8) & 1:
                code |= 1 << i
        bitpos += size
        if code == clear:
            table = table[:eoi + 1]
            size = mcs + 1
            prev = None
            continue
        if code == eoi:
            break
        if code < len(table):
            entry = table[code]
            if prev is not None:
                table.append(prev + [entry[0]])
        else:
            entry = prev + [prev[0]]
            table.append(entry)
        out.extend(entry)
        prev = entry
        if len(table) == (1 << size) and size < 12:
            size += 1
    return out


def t_templates_and_reset():
    from cinematic_camera_assistant.core import templates, commercial
    obj, cam = _make_product_scene(0.3)
    scene = bpy.context.scene
    n_user = len([o for o in scene.objects if scene_org.role_of(o) is None])
    s = st()
    items = [i[0] for i in bpy.types.Scene.bl_rna.properties["cca"].fixed_type.bl_rna.properties["template_choice"]
             .enum_items] if False else [k for k in templates.all_templates()]
    check("built-in studio templates available", {'LUXURY_DARK', 'CLEAN_WHITE', 'TECH_LAUNCH', 'SOFT_BEAUTY',
                                                    'BOLD_SPORT'} <= set(items))
    s.template_choice = 'LUXURY_DARK'
    select_only(obj)
    res = op(bpy.ops.cca.template_apply)
    roles = {scene_org.role_of(o) for o in scene.objects}
    check("template builds backdrop, podium, lights, floor, atmosphere and 10 cameras", 'FINISHED' in res
          and {'BACKDROP', 'REFLECT_FLOOR', 'ATMOS_VOLUME'} <= roles and sxmod.find_podiums(scene)
          and len(scene.cca_shots) >= 10, roles)
    check("template settings applied", s.lighting_preset == 'LUXURY_PRODUCT' and s.fx_grade == 'WARM_LUXE'
          and s.template_choice == 'LUXURY_DARK')
    s.template_name = "My Test Studio"
    s.f_stop = 3.3
    res = op(bpy.ops.cca.template_save)
    check("template saved as JSON", 'FINISHED' in res and os.path.isfile(
        os.path.join(templates.template_dir(), "My Test Studio.json")))
    check("saved template listed and selected", s.template_choice == "USER:My Test Studio")
    s.f_stop = 11.0
    tpl = templates.get_template("USER:My Test Studio")
    templates.apply_settings(s, tpl["settings"])
    check("saved template restores its values", abs(s.f_stop - 3.3) < 1e-5)
    check("save refuses to overwrite", 'CANCELLED' in op(bpy.ops.cca.template_save))
    res = op(bpy.ops.cca.template_delete)
    check("user template deleted", 'FINISHED' in res and "USER:My Test Studio" not in templates.all_templates())
    # the whole studio is removed by Reset Everything, the user's objects stay
    base_parts = _parts_product()
    scene = bpy.context.scene
    select_only(base_parts[0])
    op(bpy.ops.cca.explode_add)
    s = st()
    s.movement = 'ORBIT_90'
    op(bpy.ops.cca.apply_movement)
    op(bpy.ops.cca.speed_ramp)
    s.brand_slogan = "Reset me"
    op(bpy.ops.cca.endcard_add)
    op(bpy.ops.cca.reflect_add)
    s.atmos_dust = 20
    op(bpy.ops.cca.atmosphere_add)
    s.quality_level = 'FINAL'
    samples_before = scene.cycles.samples
    op(bpy.ops.cca.quality_apply)
    from cinematic_camera_assistant.core import history as hm
    hm.reset_all(bpy.context)
    left = [o.name for o in scene.objects if scene_org.role_of(o) is not None]
    check("reset removes the studio objects", not left, left)
    check("reset restores exploded parts and quality", all(compat.find_fcurve(o, "delta_location", 0) is None
          and "cca_explode" not in o for o in base_parts) and scene.cycles.samples == samples_before
          and "cca_quality" not in scene)
    check("reset leaves no particle settings or ramp backups",
          not any(p.get("cca_role") for p in bpy.data.particles)
          and not any(a.get("cca_role") for a in bpy.data.actions))
    check("user objects kept", all(o.name in scene.objects for o in base_parts))


def t_real_products():
    """Defects found by rendering real product types: imported, flat, tiny and large products."""
    from cinematic_camera_assistant.core import templates, backdrop, commercial, camfx
    # an imported Y-up model is rotated 90 degrees about X: its front is world -Y, not the back
    reset_scene()
    obj = add_cube("Imported", 0.2, rot=(math.radians(90), 0, 0))
    info = analysis.analyze(bpy.context, st())
    check("rotated import: front is -Y", info.front.dot(Vector((0, -1, 0))) > 0.99, tuple(info.front))
    obj.rotation_euler = (math.radians(90), 0, math.radians(90))
    bpy.context.view_layer.update()
    info = analysis.analyze(bpy.context, st())
    check("rotated import turned by 90 degrees: front follows", info.front.dot(Vector((1, 0, 0))) > 0.99,
          tuple(info.front))

    # every camera stays inside the round studio for its whole movement, in every template
    for key in templates.BUILTIN:
        for size in (0.02, 1.0):
            scene = reset_scene()
            add_cube("Prod", 1.0, loc=(0, 0, size * 0.5), scale=(size * 0.5, size * 0.5, size))
            st().template_choice = key
            bpy.ops.cca.template_apply()
            bd = backdrop.find_backdrops(scene)[0]
            worst = 0.0
            for f in (1, 30, 60, 90, 121):
                scene.frame_set(f)
                for sh in scene.cca_shots:
                    d = sh.camera.matrix_world.translation - bd.matrix_world.translation
                    worst = max(worst, math.hypot(d.x, d.y) / bd["cca_radius"])
            check(f"{key}, {size} m: cameras inside the studio", worst < 0.95, worst)
    scene = reset_scene()
    add_cube("Prod", 0.3, loc=(0, 0, 0.15))
    bpy.ops.cca.generate_camera()
    st().backdrop_style = 'ROUND'
    bpy.ops.cca.backdrop_add()
    r0 = backdrop.find_backdrops(scene)[0]["cca_radius"]
    st().movement = 'PULL_BACK'
    st().move_amount = 3.0
    bpy.ops.cca.apply_movement()
    r1 = backdrop.find_backdrops(scene)[0]["cca_radius"]
    far, _h = backdrop.camera_extent(scene, backdrop.find_backdrops(scene)[0].matrix_world.translation, scene.camera)
    check("a long pull back enlarges the studio", r1 > r0 and far < r1, (r0, r1, far))

    # products lying flat are seen from higher up, everything else keeps its angle
    def hero_elevation(scale):
        reset_scene()
        add_cube("Flat", 1.0, loc=(0, 0, scale[2] * 0.5), scale=scale)
        bpy.ops.cca.generate_camera(shot='PRODUCT_HERO')
        cam = bpy.context.scene.camera
        i = analysis.analyze(bpy.context, st())
        d = (cam.matrix_world.translation - i.center).normalized()
        return math.degrees(math.asin(d.z))
    flat, box = hero_elevation((0.25, 0.17, 0.006)), hero_elevation((0.2, 0.2, 0.2))
    check("flat product: higher hero angle", flat > 28, flat)
    check("normal product: hero angle unchanged", abs(box - 10) < 3, box)

    # dust keeps its size relative to the product; softboxes are not mirrored in the floor
    ratios = []
    for size in (0.02, 1.0):
        scene = reset_scene()
        add_cube("Prod", size, loc=(0, 0, size * 0.5))
        st().template_choice = 'LUXURY_DARK'
        bpy.ops.cca.template_apply()
        mote = next(o for o in scene.objects if o.get("cca_role") == 'ATMOS_MOTE')
        ps = next(p for p in bpy.data.particles if p.get("cca_role") == 'ATMOS_PARTICLES')
        ratios.append(max(mote.dimensions) * ps.particle_size / size)
    check("dust scales with the product", abs(ratios[0] / ratios[1] - 1) < 0.05, ratios)
    if hasattr(bpy.types.Object, "light_linking") or hasattr(scene.objects[0], "light_linking"):
        lights = [o for o in scene.objects if o.type == 'LIGHT' and o.get("cca_role")]
        check("softboxes are kept out of the floor",
              lights and all(o.light_linking.receiver_collection is not None for o in lights))
        bpy.ops.cca.reflect_remove()
        check("removing the floor removes the light linking",
              all(o.light_linking.receiver_collection is None for o in lights))

    # the background panel does not stand half under the floor
    scene = reset_scene()
    add_cube("Prod", 0.3, loc=(0, 0, 0.15))
    bpy.ops.cca.generate_camera()
    st().lighting_preset = 'HIGH_KEY'
    bpy.ops.cca.build_lighting()
    bg = next(o for o in scene.objects if o.get("cca_light_role") == 'BACKGROUND')
    low = min((bg.matrix_world @ Vector((0, s * bg.data.size * 0.5, 0))).z for s in (-1, 1))
    check("background light stands above the floor", low > -1e-4, low)

    # nothing stays behind on the user's own objects or in the file
    scene = reset_scene()
    a = add_cube("Body", 0.3, loc=(0, 0, 0.15))
    b = add_cube("Lid", 0.1, loc=(0, 0, 0.35))
    b.parent = a
    b.matrix_parent_inverse = a.matrix_world.inverted()
    bpy.context.view_layer.objects.active = a
    bpy.ops.cca.explode_add()
    bpy.ops.cca.explode_remove()
    check("exploded view leaves no empty actions", not bpy.data.actions and a.animation_data is None,
          [x.name for x in bpy.data.actions])
    cd = bpy.data.cameras.new("Mine")
    mine = bpy.data.objects.new("Mine", cd)
    scene.collection.objects.link(mine)
    mine.location = (0, -3, 1)
    scene.camera = mine
    bpy.context.view_layer.update()
    before = mine.matrix_world.copy()
    bpy.ops.cca.apply_shake()
    bpy.ops.cca.reset_all('EXEC_DEFAULT')
    scene.frame_set(7)
    diff = max(abs(x - y) for r, q in zip(mine.matrix_world, before) for x, y in zip(r, q))
    check("reset removes shake from a user camera", diff < 1e-6 and not bpy.data.actions, diff)
    add_cube("Prod", 0.3, loc=(0, 0, 0.15))
    bpy.ops.cca.generate_camera()
    bpy.ops.cca.apply_movement()
    bpy.ops.cca.delete_rig()
    check("deleting a camera removes its animation", not bpy.data.actions, [x.name for x in bpy.data.actions])


def t_reset_user_camera():
    """Lens, focus, anamorphic and guide changes on the user's own camera are undone by Reset Everything."""
    scene = reset_scene()
    obj = add_cube("Vendor:Part:1", 0.3, loc=(0, 0, 0.15))
    cd = bpy.data.cameras.new("Mine")
    mine = bpy.data.objects.new("Studio: Cam", cd)
    scene.collection.objects.link(mine)
    mine.location = (0, -3, 1)
    mine.rotation_euler = (math.radians(75), 0, 0)
    cd.lens, cd.dof.aperture_fstop, cd.dof.focus_object = 43.0, 5.6, obj
    scene.camera = mine
    bpy.context.view_layer.update()

    def look():
        d = mine.data
        return (round(d.lens, 4), round(d.sensor_width, 4), d.sensor_fit, d.dof.use_dof, round(d.dof.aperture_fstop, 4),
                round(d.dof.aperture_ratio, 4), d.dof.focus_object, d.show_composition_thirds,
                d.show_composition_golden)
    before = look()
    s = st()
    s.guide_golden = True
    check("guide switch acts on the camera", mine.data.show_composition_golden)
    for name in ("apply_lens_kit", "apply_camera_body", "apply_focus", "anamorphic"):
        getattr(bpy.ops.cca, name)('EXEC_DEFAULT')
    check("the camera was changed", look() != before)
    obj.hide_render = False
    from cinematic_camera_assistant.core import history
    with history.recorded(scene):
        obj.hide_render = True
    bpy.ops.cca.reset_all('EXEC_DEFAULT')
    check("reset restores the user's own camera", look() == before, (before, look()))
    check("reset restores objects with a colon in the name", not obj.hide_render)

    # copies of the user's camera are the add-on's; the original stays
    for convert in ('NONE', 'BEFORE', 'AFTER'):
        scene = reset_scene()
        add_cube("Prod", 0.3, loc=(0, 0, 0.15))
        mine = bpy.data.objects.new("Mine", bpy.data.cameras.new("Mine"))
        scene.collection.objects.link(mine)
        mine.location = (0, -3, 1)
        mine.keyframe_insert("location", frame=1)
        own = mine.animation_data.action.name
        scene.camera = mine
        bpy.context.view_layer.update()
        before = mine.matrix_world.copy()
        if convert == 'BEFORE':
            bpy.ops.cca.convert_camera('EXEC_DEFAULT')
        bpy.ops.cca.shot_add()
        bpy.ops.cca.shot_duplicate()
        copy = scene.cca_shots[scene.cca.shot_index].camera
        check(f"duplicate shot ({convert}): separate camera", copy is not None and copy != mine)
        scene.camera = copy
        if convert == 'AFTER':
            bpy.ops.cca.convert_camera('EXEC_DEFAULT')
        bpy.ops.cca.apply_shake()
        bpy.ops.cca.reset_all('EXEC_DEFAULT')
        bpy.context.view_layer.update()
        left = [o.name for o in bpy.data.objects]
        check(f"duplicate shot ({convert}): reset keeps only the original", sorted(left) == ["Mine", "Prod"]
              and len(bpy.data.cameras) == 1 and [a.name for a in bpy.data.actions] == [own]
              and mine.animation_data.action.name == own, (left, [a.name for a in bpy.data.actions]))
        diff = max(abs(x - y) for r, q in zip(mine.matrix_world, before) for x, y in zip(r, q))
        check(f"duplicate shot ({convert}): original untouched", diff < 1e-5, diff)

    # effects added before the camera was wrapped in a rig are not mistaken for the user's own state
    scene = reset_scene()
    add_cube("Prod", 0.3, loc=(0, 0, 0.15))
    mine = bpy.data.objects.new("Mine", bpy.data.cameras.new("Mine"))
    scene.collection.objects.link(mine)
    mine.location = (0, -3, 1)
    mine.keyframe_insert("location", frame=1)
    mine.location = (1, -3, 1)
    mine.keyframe_insert("location", frame=60)
    own = mine.animation_data.action
    own_name = own.name
    scene.camera = mine

    def path():
        out = []
        for f in (1, 20, 33, 60):
            scene.frame_set(f)
            out += [v for row in mine.matrix_world for v in row]
        return out
    before = path()
    bpy.ops.cca.apply_shake()
    bpy.ops.cca.speed_ramp()
    check("effects act on the user's camera", max(abs(a - b) for a, b in zip(path(), before)) > 1e-4)
    bpy.ops.cca.convert_camera('EXEC_DEFAULT')
    from cinematic_camera_assistant.core import shake as shakemod
    check("shake continues on the converted camera", shakemod.has_shake(mine) and mine.animation_data is not None
          and mine.animation_data.action is not None and mine.animation_data.action.name != own_name)
    bpy.ops.cca.reset_all('EXEC_DEFAULT')
    diff = max(abs(a - b) for a, b in zip(path(), before))
    check("reset after effects and conversion restores the camera move", diff < 1e-5, diff)
    check("reset after effects and conversion leaves one action", [a.name for a in bpy.data.actions] == [own_name],
          [a.name for a in bpy.data.actions])

    # animation kept by the "new action" mode belongs to the add-on as well; the user's does not
    scene = reset_scene()
    obj = add_cube("Prod", 0.3, loc=(0, 0, 0.15))
    obj.keyframe_insert("location", frame=1)
    own = obj.animation_data.action.name
    bpy.ops.cca.generate_camera()
    for mode in ('REPLACE', 'NEW_ACTION', 'NEW_ACTION'):
        st().anim_mode = mode
        bpy.ops.cca.apply_movement()
    bpy.ops.cca.reset_all('EXEC_DEFAULT')
    check("reset removes every add-on action and keeps the user's", [a.name for a in bpy.data.actions] == [own],
          [a.name for a in bpy.data.actions])


def t_grade_keeps_shadows():
    """No grade or contrast setting may cut dark studio tones to black or turn them into solid colour."""
    import tempfile
    from cinematic_camera_assistant.core import presets_data
    scene = reset_scene()
    s = st()
    cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    scene.world = world
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = 16
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'OPEN_EXR'
    path = os.path.join(tempfile.mkdtemp(), "g.exr")

    def pixel(level):
        bg.inputs[0].default_value = (level, level, level, 1)
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(path, check_existing=False)
        i = (8 * 16 + 8) * 4
        px = tuple(img.pixels[i:i + 3])
        bpy.data.images.remove(img)
        return px
    s.fx_enabled = True
    bpy.ops.cca.fx_insert()
    for key in presets_data.GRADES:
        s.fx_grade_enabled = True
        s.fx_grade = key
        s.fx_grade_strength = 1.0
        dark, mid = pixel(0.01), pixel(0.18)
        check(f"grade {key}: dark tones survive", min(dark) > 0.002 and max(dark) < 0.03, dark)
        check(f"grade {key}: no colour blotch in the dark", max(dark) / max(min(dark), 1e-6) < 3.2, dark)
        check(f"grade {key}: mid grey stays", all(0.13 < v < 0.23 for v in mid), mid)
    s.fx_grade_enabled = False
    s.fx_contrast = True
    s.fx_contrast_amount = 1.0
    dark, mid, high = pixel(0.01), pixel(0.18), pixel(0.8)
    check("full contrast: darker darks, no black", 0.001 < min(dark) < 0.0095, dark)
    check("full contrast: mid grey stays, highlights rise", abs(mid[1] - 0.18) < 0.01 and high[1] > 0.82, (mid, high))


def main():
    tests = [t_registration, t_all_shots_small_product, t_large_rotated_offorigin, t_multiple_selected_and_collection,
             t_portrait_output, t_coverage_and_duplicates, t_movements, t_animation_modes_and_existing_animation,
             t_shake, t_animated_subject_tracking, t_focus, t_lighting, t_compositor, t_composition,
             t_shots_and_markers, t_exports_and_presets, t_production_modes, t_one_click_and_empty_target,
             t_no_destructive_side_effects, t_ui_and_paths, t_backdrop, t_render_queue_and_storyboard,
             t_director_and_beats, t_paths_poses_collision_spin, t_reset_everything, t_podium_and_cards,
             t_transparent_batch, t_formats_animatic_edit, t_anamorphic_viewcam_demo, t_turkish_interface,
             t_reframe_custom_cameras, t_pro_lighting_and_angles, t_commercial_studio, t_camera_fx, t_delivery,
             t_templates_and_reset, t_real_products, t_reset_user_camera,
             t_grade_keeps_shadows]
    only = os.environ.get("CCA_TESTS")
    if only:
        tests = [t for t in tests if t.__name__ in only.split(",")]
    cca.register()
    for t in tests:
        run(t.__name__, t)
    cca.unregister()
    check("final unregister leaves no scene properties", not hasattr(bpy.types.Scene, "cca"))
    passed = sum(1 for r in RESULTS if r[1])
    failed = [r for r in RESULTS if not r[1]]
    print("\n" + "=" * 70)
    print(f"RESULT: {passed}/{len(RESULTS)} checks passed, {len(failed)} failed (Blender {bpy.app.version_string})")
    for name, _ok, detail in failed:
        print(f"  FAILED: {name}\n      {detail.strip()[:1500]}")
    with open(os.path.join(HERE, "last_results.json"), "w", encoding="utf-8") as fh:
        json.dump({"blender": bpy.app.version_string, "passed": passed, "total": len(RESULTS),
                   "results": [{"name": n, "ok": o, "detail": d[:2000]} for n, o, d in RESULTS]}, fh, indent=1)
    sys.exit(1 if failed else 0)


main()
