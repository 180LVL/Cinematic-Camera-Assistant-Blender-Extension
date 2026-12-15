"""Phase 2/3 operators: animation, shake, lens & focus, lighting, composition,
compositor FX and the Product / Film production modes."""

import math

import bpy
from mathutils import Vector

from .core import (analysis, animation, shake as shakemod, focus, lighting, composition,
                   compositor, rig as rigmod, framing, production_io, compat)
from .core.presets_data import SHOTS, LENSES, LENS_KITS, CAMERA_BODIES, COMMERCIAL_STYLES
from . import operators_camera as opcam


def settings(context):
    return context.scene.cca


def _active_cca(context):
    cam = context.scene.camera
    return cam if rigmod.is_cca_camera(cam) else None


class _NeedsCamera:
    @classmethod
    def poll(cls, context):
        cam = context.scene.camera
        return cam is not None and cam.type == 'CAMERA'


class _NeedsRig:
    @classmethod
    def poll(cls, context):
        return rigmod.parts_for_camera(context.scene.camera) is not None if context.scene.camera else False


# ---------------------------------------------------------------------------
# Animation
# ---------------------------------------------------------------------------

class CCA_OT_apply_movement(_NeedsRig, bpy.types.Operator):
    """Animate the active camera rig with the selected cinematic movement"""
    bl_idname = "cca.apply_movement"
    bl_label = "Apply Movement"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = settings(context)
        cam = context.scene.camera
        try:
            start, end = animation.apply_movement(context, cam, st)
        except animation.MoveError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        label = st.bl_rna.properties['movement'].enum_items[st.movement].name
        for shot in context.scene.cca_shots:
            if shot.camera == cam:
                shot.animation_profile = label
        self.report({'INFO'}, f"{label}: frames {start}-{end} on '{cam.name}'")
        return {'FINISHED'}


class CCA_OT_clear_movement(_NeedsRig, bpy.types.Operator):
    """Remove the rig's movement animation (the camera's own action is untouched)"""
    bl_idname = "cca.clear_movement"
    bl_label = "Clear Rig Animation"
    bl_options = {'REGISTER', 'UNDO'}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        n = animation.clear_rig_animation(context.scene.camera)
        self.report({'INFO'}, f"Cleared animation from {n} rig control(s).")
        return {'FINISHED'}


class CCA_OT_apply_shake(_NeedsCamera, bpy.types.Operator):
    """Add reproducible procedural shake on the camera's delta channels (removable)"""
    bl_idname = "cca.apply_shake"
    bl_label = "Apply Camera Shake"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = settings(context)
        cam = context.scene.camera
        warn = shakemod.apply_shake(context, cam, st.shake_profile, st)
        if warn:
            self.report({'WARNING'}, warn)
        self.report({'INFO'}, f"Shake '{st.shake_profile}' (seed {st.shake_seed}) applied to '{cam.name}'.")
        return {'FINISHED'}


class CCA_OT_remove_shake(_NeedsCamera, bpy.types.Operator):
    """Remove the add-on's shake layers and restore the camera's delta transforms"""
    bl_idname = "cca.remove_shake"
    bl_label = "Remove Shake"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        n = shakemod.remove_shake(context.scene.camera)
        self.report({'INFO'}, f"Removed {n} shake modifier(s).")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Lens & focus
# ---------------------------------------------------------------------------

def _change_lens(context, cam, new_lens, keep_framing):
    old = cam.data.lens
    cam.data.lens = new_lens
    parts = rigmod.parts_for_camera(cam)
    if keep_framing and parts is not None and old > 0:
        base, aim = parts['BASE'], parts['AIM']
        offset = base.location - aim.location
        base.location = aim.location + offset * (new_lens / old)
        meta = rigmod.read_meta(cam)
        if meta:
            meta["distance"] = meta.get("distance", offset.length) * (new_lens / old)
            meta.setdefault("params", {})["lens"] = new_lens
            rigmod.write_meta(cam, meta)


class CCA_OT_apply_camera_body(_NeedsCamera, bpy.types.Operator):
    """Apply the camera format (sensor size and fit) to the active camera"""
    bl_idname = "cca.apply_camera_body"
    bl_label = "Apply Camera Format"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = settings(context)
        data = context.scene.camera.data
        if st.camera_body == 'CUSTOM':
            w, h, fit = st.custom_sensor_width, st.custom_sensor_height, st.custom_sensor_fit
        else:
            _n, w, h, fit, _d = CAMERA_BODIES[st.camera_body]
        data.sensor_width, data.sensor_height, data.sensor_fit = w, h, fit
        meta = rigmod.read_meta(context.scene.camera)
        if meta:
            meta.setdefault("params", {}).update({"sensor_width": w, "sensor_height": h, "sensor_fit": fit})
            rigmod.write_meta(context.scene.camera, meta)
        self.report({'INFO'}, f"Sensor {w:.2f} x {h:.2f} mm ({fit.lower()} fit). "
                              "Use Reframe to re-solve the framing for the new format.")
        return {'FINISHED'}


class CCA_OT_apply_lens(_NeedsCamera, bpy.types.Operator):
    """Apply a focal length from the lens library to the active camera"""
    bl_idname = "cca.apply_lens"
    bl_label = "Apply Lens"
    bl_options = {'REGISTER', 'UNDO'}

    lens_key: bpy.props.StringProperty(default="", options={'SKIP_SAVE'})

    def execute(self, context):
        st = settings(context)
        key = self.lens_key or st.lens_choice
        mm = st.lens_custom_mm if key == 'CUSTOM' else LENSES[key][0]
        _change_lens(context, context.scene.camera, mm, st.keep_framing)
        self.report({'INFO'}, f"{mm:.0f} mm" + (" (distance compensated)" if st.keep_framing else ""))
        return {'FINISHED'}


class CCA_OT_apply_lens_kit(_NeedsCamera, bpy.types.Operator):
    """Apply a practical lens preset (focal length, aperture, bokeh) to the active camera"""
    bl_idname = "cca.apply_lens_kit"
    bl_label = "Apply Lens Preset"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = settings(context)
        name, mm, n, blades, ratio = LENS_KITS[st.lens_kit]
        cam = context.scene.camera
        _change_lens(context, cam, mm, st.keep_framing)
        dof = cam.data.dof
        dof.use_dof = True
        dof.aperture_fstop = n
        dof.aperture_blades = blades
        dof.aperture_ratio = ratio
        if dof.focus_object is None:
            parts = rigmod.parts_for_camera(cam)
            if parts:
                dof.focus_object = parts['AIM']
        st.f_stop = n
        context.view_layer.update()
        rep = focus.report(context.scene, cam)
        for w in rep["warnings"]:
            self.report({'WARNING'}, w)
        self.report({'INFO'}, f"{name} applied.")
        return {'FINISHED'}


class CCA_OT_apply_focus(_NeedsCamera, bpy.types.Operator):
    """Configure depth of field on the active camera from the chosen focus mode and preset"""
    bl_idname = "cca.apply_focus"
    bl_label = "Apply Focus Settings"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = settings(context)
        if st.focus_mode == 'OBJECT' and st.focus_object is None:
            self.report({'ERROR'}, "Choose a focus object.")
            return {'CANCELLED'}
        rep = focus.apply_preset(context.scene, context.scene.camera, st.dof_preset, st)
        for w in rep["warnings"]:
            self.report({'WARNING'}, w)
        far = "∞" if not math.isfinite(rep["far_m"]) else f"{rep['far_m']:.3g} m"
        self.report({'INFO'}, f"f/{context.scene.camera.data.dof.aperture_fstop:.1f}: sharp from "
                              f"{rep['near_m']:.3g} m to {far}")
        return {'FINISHED'}


class CCA_OT_disable_dof(_NeedsCamera, bpy.types.Operator):
    """Turn depth of field off on the active camera"""
    bl_idname = "cca.disable_dof"
    bl_label = "Disable DoF"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        context.scene.camera.data.dof.use_dof = False
        return {'FINISHED'}


class CCA_OT_rack_focus(_NeedsRig, bpy.types.Operator):
    """Animate a rack focus from the subject to the 'Rack To' object using the rig's focus empty"""
    bl_idname = "cca.rack_focus"
    bl_label = "Create Rack Focus"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = settings(context)
        if st.rack_object_b is None:
            self.report({'ERROR'}, "Choose the object to rack focus to.")
            return {'CANCELLED'}
        cam = context.scene.camera
        parts = rigmod.parts_for_camera(cam)
        f = rigmod.ensure_focus_empty(context, parts)
        pivot = parts['PIVOT']
        context.view_layer.update()
        inv = pivot.matrix_world.inverted()
        a = parts['AIM'].location.copy()
        b = inv @ st.rack_object_b.matrix_world.translation
        opts = {"ease_in": 0.9, "ease_out": 0.9, "acceleration": 0.6, "deceleration": 0.6,
                "smoothness": 1.0, "reverse": False, "pingpong": False}
        for i in range(3):
            fc = compat.find_fcurve(f, "location", i)
            if fc is not None:
                compat.remove_fcurve(f, fc)
        animation.key_vector(f, "location", [a, b], st.rack_start, st.rack_start + st.rack_duration, opts)
        dof = cam.data.dof
        dof.use_dof = True
        dof.focus_object = f
        self.report({'INFO'}, f"Rack focus to '{st.rack_object_b.name}' over {st.rack_duration} frames.")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Lighting
# ---------------------------------------------------------------------------

class CCA_OT_build_lighting(bpy.types.Operator):
    """Build the chosen lighting setup around the analysed subject"""
    bl_idname = "cca.build_lighting"
    bl_label = "Build Lighting"
    bl_options = {'REGISTER', 'UNDO'}

    preset: bpy.props.StringProperty(default="", options={'SKIP_SAVE'})

    def execute(self, context):
        st = settings(context)
        try:
            info = analysis.analyze_or_cached(context, st, force=True)
        except analysis.AnalysisError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        key = self.preset or st.lighting_preset
        coll, lights = lighting.build(context, info, key, st, context.scene.camera)
        self.report({'INFO'}, f"{len(lights)} light(s) in '{coll.name}'. Existing lights were not touched.")
        return {'FINISHED'}


class CCA_OT_remove_lighting(bpy.types.Operator):
    """Remove lights created by this add-on (your own lights are never touched)"""
    bl_idname = "cca.remove_lighting"
    bl_label = "Remove CCA Lights"
    bl_options = {'REGISTER', 'UNDO'}

    all_subjects: bpy.props.BoolProperty(name="All Subjects", default=False)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        key = None
        if not self.all_subjects:
            info = analysis.cached(context)
            if info is None:
                self.report({'ERROR'}, "Analyse the subject first or enable 'All Subjects'.")
                return {'CANCELLED'}
            key = rigmod.subject_key(info)
        n = lighting.remove_light_rigs(key)
        self.report({'INFO'}, f"Removed {n} add-on light object(s).")
        return {'FINISHED'}


class CCA_OT_toggle_scene_lights(bpy.types.Operator):
    """Hide or restore the scene's other (non-add-on) lights. Nothing is deleted"""
    bl_idname = "cca.toggle_scene_lights"
    bl_label = "Isolate Studio Lights"
    bl_options = {'REGISTER', 'UNDO'}

    hide: bpy.props.BoolProperty(default=True)

    def invoke(self, context, event):
        if self.hide:
            return context.window_manager.invoke_confirm(self, event)
        return self.execute(context)

    def execute(self, context):
        n = lighting.set_other_lights_hidden(context.scene, self.hide)
        self.report({'INFO'}, f"{'Hid' if self.hide else 'Restored'} {n} scene light(s).")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Composition
# ---------------------------------------------------------------------------

class CCA_OT_apply_composition(_NeedsRig, bpy.types.Operator):
    """Re-frame the active Cinematic camera following the selected composition rule"""
    bl_idname = "cca.apply_composition"
    bl_label = "Apply Composition"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = settings(context)
        cam = context.scene.camera
        meta = rigmod.read_meta(cam)
        if not meta or not meta.get("params"):
            self.report({'ERROR'}, "This rig has no shot data; generate it with Smart Camera first.")
            return {'CANCELLED'}
        params = dict(meta["params"])
        params["region"] = meta.get("region")
        params = composition.params_for_rule(st.composition_rule, params, cam, meta)
        info = analysis.cached(context)
        if info is None or rigmod.subject_key(info) != meta.get("subject_key"):
            info = analysis.subject_info_from_dict(meta["subject"])
        fr = rigmod.solve(info, params, context.scene)
        rigmod.apply_frame(context, cam, rigmod.parts_for_camera(cam), fr, info, params, meta["shot"],
                           meta.get("label"))
        composition.rule_guides(st.composition_rule, st)
        composition.sync_native_guides(cam.data, st)
        for w in fr.warnings:
            self.report({'WARNING'}, w)
        self.report({'INFO'}, f"{st.bl_rna.properties['composition_rule'].enum_items[st.composition_rule].name} applied.")
        return {'FINISHED'}


class CCA_OT_sync_guides(_NeedsCamera, bpy.types.Operator):
    """Apply the guide toggles to the active camera"""
    bl_idname = "cca.sync_guides"
    bl_label = "Apply Guides"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        composition.sync_native_guides(context.scene.camera.data, settings(context))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Compositor FX
# ---------------------------------------------------------------------------

class CCA_OT_fx_insert(bpy.types.Operator):
    """Add the Cinematic FX node group in front of the compositor output (existing nodes are kept)"""
    bl_idname = "cca.fx_insert"
    bl_label = "Enable Cinematic FX"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            compositor.insert(context.scene, settings(context))
        except RuntimeError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, "Cinematic FX node inserted; your compositor nodes were preserved.")
        return {'FINISHED'}


class CCA_OT_fx_remove(bpy.types.Operator):
    """Remove the add-on's FX node and reconnect the original compositor link"""
    bl_idname = "cca.fx_remove"
    bl_label = "Remove Plugin Nodes"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        ok = compositor.remove(context.scene)
        self.report({'INFO'} if ok else {'WARNING'},
                    "FX node removed, original link restored." if ok else "No Cinematic FX node found.")
        return {'FINISHED'}


class CCA_OT_fx_reset(bpy.types.Operator):
    """Reset all plugin effects to their defaults (only the add-on's node group is rebuilt)"""
    bl_idname = "cca.fx_reset"
    bl_label = "Reset Plugin Effects"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            compositor.reset(context.scene, settings(context))
        except RuntimeError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}


class CCA_OT_motion_blur(bpy.types.Operator):
    """Apply the motion blur settings to the scene's render settings"""
    bl_idname = "cca.motion_blur"
    bl_label = "Apply Motion Blur"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        production_io.apply_motion_blur(context.scene, settings(context))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Product Production Mode
# ---------------------------------------------------------------------------

class CCA_OT_product_production(bpy.types.Operator):
    """Run the full product commercial pipeline for the chosen style, validating each step"""
    bl_idname = "cca.product_production"
    bl_label = "Build Product Commercial"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = settings(context)
        scene = context.scene
        style = COMMERCIAL_STYLES[st.commercial_style]
        log = []
        try:
            info = analysis.analyze(context, st)
            log.append("analysis")
        except analysis.AnalysisError as exc:
            self.report({'ERROR'}, f"Step 1-2 (analysis) failed: {exc}")
            return {'CANCELLED'}

        # 3-4 camera + coverage
        name, mm, n, blades, ratio = LENS_KITS[style["lens_kit"]]
        shot = style["shot"]
        cam, fr, _c = opcam.generate_shot(context, st, shot, reanalyze=False)
        cam.data.dof.aperture_blades = blades
        cam.data.dof.aperture_ratio = ratio
        log.append(f"hero camera '{cam.name}'")
        for w in fr.warnings:
            self.report({'WARNING'}, w)
        if st.prod_add_coverage:
            from . import operators_shots
            start = scene.frame_start
            dur = style["duration"]
            operators_shots.add_or_update_shot(scene, cam, start, start + dur - 1)
            for key in ('FRONT', 'THREE_QUARTER', 'SIDE'):
                if key == shot:
                    continue
                c2, _f2, _ = opcam.generate_shot(context, st, key, activate=False, reanalyze=False)
                start += dur
                operators_shots.add_or_update_shot(scene, c2, start, start + 47)
            log.append("coverage")
        scene.camera = cam

        # 5 lighting
        if st.prod_lighting:
            lighting.build(context, info, style["lighting"], st, cam)
            log.append(f"lighting '{style['lighting']}'")


        # 7 animation
        if st.prod_animate:
            st.movement = style["movement"]
            st.duration = style["duration"]
            st.start_frame = scene.frame_start
            try:
                animation.apply_movement(context, cam, st)
                log.append(f"movement '{style['movement']}'")
            except animation.MoveError as exc:
                self.report({'WARNING'}, str(exc))

        # post look
        if st.prod_apply_fx:
            fx = style.get("fx", {})
            for key in ("bloom", "vignette", "halation", "streaks", "glow"):
                amount = fx.get(key, 0.0)
                if compositor.effect_available(key):
                    setattr(st, f"fx_{key}", amount > 0)
                    if amount > 0:
                        setattr(st, f"fx_{key}_amount", amount)
            st.fx_grade_enabled = True
            st.fx_grade = style["grade"]
            st.fx_enabled = True
            try:
                compositor.insert(scene, st)
                log.append("compositor look")
            except RuntimeError as exc:
                self.report({'WARNING'}, f"Compositor skipped: {exc}")

        # output
        if st.prod_apply_output:
            st.output_mode = 'PLATFORM'
            st.platform = style["output"]
            res = production_io.apply_output_preset(scene, st)
            log.append(f"output {res}")
            # resolution change alters aspect: re-solve framing of every generated camera
            for shot_item in scene.cca_shots:
                if rigmod.is_cca_camera(shot_item.camera):
                    try:
                        opcam.reframe_from_settings(context, shot_item.camera, st, use_current_shot=True)
                    except RuntimeError:
                        pass
        # lens & focus last: framing (output re-solve) and movement change the focus distance,
        # so the aperture is chosen for the closest distance the camera reaches.
        st.dof_preset = ('MACRO' if shot == 'MACRO' else
                         'SEPARATION' if shot in {'BEAUTY', 'HERO_DRAMATIC_CU'} else 'PRODUCT')
        st.focus_mode = 'AUTO'
        focus.apply_preset(scene, cam, st.dof_preset, st)  # binds the focus object
        near = focus.nearest_focus_distance(scene, cam)
        rep = focus.apply_preset(scene, cam, st.dof_preset, st, focus_override=near)
        for w in rep["warnings"]:
            self.report({'WARNING'}, w)
        log.append(f"focus f/{cam.data.dof.aperture_fstop:.1f}")
        self.report({'INFO'}, f"{style['name']}: " + ", ".join(log))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Film & Animation Production Mode
# ---------------------------------------------------------------------------

class CCA_OT_dialogue_coverage(bpy.types.Operator):
    """Generate classic two-person dialogue coverage: master, two over-the-shoulders and two singles"""
    bl_idname = "cca.dialogue_coverage"
    bl_label = "Dialogue Coverage"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = settings(context)
        scene = context.scene
        a = context.view_layer.objects.active
        b = st.film_partner
        if a is None or b is None or a == b:
            self.report({'ERROR'}, "Make character A active and choose character B as 'Second Character'.")
            return {'CANCELLED'}
        keep = (st.target_mode, st.target_object, st.subject_front_axis)
        try:
            st.target_mode = 'OBJECT'
            cams = []
            info = {}
            for who in (a, b):
                st.target_object = who
                info[who] = analysis.analyze(context, st)
            # Master: both characters, viewed side-on to the line of action
            axis = info[b].center - info[a].center
            axis.z = 0.0
            if axis.length < 1e-6:
                self.report({'ERROR'}, "Characters are at the same position.")
                return {'CANCELLED'}
            st.target_mode = 'SELECTED'
            sel_before = [o for o in context.selected_objects]
            for o in sel_before:
                o.select_set(False)
            a.select_set(True)
            b.select_set(True)
            st.subject_front_axis = 'WORLD'
            both = analysis.analyze(context, st)
            perp = Vector((-axis.y, axis.x, 0.0)).normalized()
            master_az = math.degrees(math.atan2(perp.dot(both.right), perp.dot(both.front)))
            cam, _fr, _ = opcam.generate_shot(context, st, 'WIDE',
                                              coverage={"azimuth": master_az, "elevation": 4},
                                              label="Dialogue Master", activate=False, reanalyze=False)
            cams.append(cam)
            for o in (a, b):
                o.select_set(False)
            for o in sel_before:
                o.select_set(True)

            # Singles and OTS: each character framed from beyond the other's shoulder
            st.target_mode = 'OBJECT'
            st.subject_front_axis = keep[2]
            for who, other in ((a, b), (b, a)):
                st.target_object = who
                inf = analysis.analyze(context, st)
                to_other = info[other].center - inf.center
                to_other.z = 0.0
                to_other.normalize()
                az = math.degrees(math.atan2(to_other.dot(inf.right), to_other.dot(inf.front)))
                for shot, side, lab in (('OVER_SHOULDER', 12.0, "OTS"), ('MEDIUM_CLOSE', 4.0, "Single")):
                    c, _f, _ = opcam.generate_shot(
                        context, st, shot, coverage={"azimuth": az + side},
                        label=f"{lab} {who.name}", activate=False, reanalyze=False)
                    cams.append(c)
        finally:
            st.target_mode, st.target_object, st.subject_front_axis = keep
        from . import operators_shots
        start = scene.frame_start
        for c in cams:
            operators_shots.add_or_update_shot(scene, c, start, start + 71)
            start += 72
        scene.camera = cams[0]
        self.report({'INFO'}, f"Dialogue coverage: {len(cams)} cameras added to the Shot Manager.")
        return {'FINISHED'}


class CCA_OT_follow_camera(bpy.types.Operator):
    """Create a camera that follows an animated subject (tracking rig parented to the subject)"""
    bl_idname = "cca.follow_camera"
    bl_label = "Follow Camera"
    bl_options = {'REGISTER', 'UNDO'}

    shot: bpy.props.EnumProperty(items=[('TRACKING_COMP', "Side Tracking", ""), ('WIDE', "Wide Follow", ""),
                                        ('MEDIUM', "Medium Follow", ""), ('LOW_ANGLE', "Low Hero Follow", "")],
                                 default='TRACKING_COMP')

    def execute(self, context):
        st = settings(context)
        keep = st.follow_subject
        st.follow_subject = True
        try:
            cam, fr, _ = opcam.generate_shot(context, st, self.shot, label="Follow")
        except analysis.AnalysisError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        finally:
            st.follow_subject = keep
        if not st.analysis.animated:
            self.report({'WARNING'}, "Subject has no animation yet; the camera will follow it once animated.")
        self.report({'INFO'}, f"'{cam.name}' follows the subject throughout its animation.")
        return {'FINISHED'}


class CCA_OT_action_preset(bpy.types.Operator):
    """Generate an action-scene camera (shot, movement and shake) for the active subject"""
    bl_idname = "cca.action_preset"
    bl_label = "Create Action Shot"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = settings(context)
        p = st.film_action_preset
        plan = {
            'CHASE': ('TRACKING_COMP', 'TRACKING', 'RUNNING'),
            'IMPACT': ('LOW_ANGLE', 'PUSH_IN', 'EXPLOSION'),
            'STANDOFF': ('SYMMETRICAL', 'PUSH_IN', None),
            'REVEAL': ('LOW_ANGLE', 'CRANE_UP', None),
        }[p]
        try:
            cam, _fr, _ = opcam.generate_shot(context, st, plan[0], label=f"Action {p.title()}")
        except analysis.AnalysisError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        keep_move = st.movement
        st.movement = plan[1]
        try:
            animation.apply_movement(context, cam, st)
        finally:
            st.movement = keep_move
        if plan[2]:
            keep = st.shake_profile
            st.shake_profile = plan[2]
            shakemod.apply_shake(context, cam, plan[2], st)
            st.shake_profile = keep
        self.report({'INFO'}, f"Action shot '{cam.name}' created.")
        return {'FINISHED'}


class CCA_OT_whip_transition(bpy.types.Operator):
    """Add a whip-pan transition between the selected shot and the next one in the Shot Manager"""
    bl_idname = "cca.whip_transition"
    bl_label = "Whip-Pan Transition"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        scene = context.scene
        i = scene.cca.shot_index
        return 0 <= i < len(scene.cca_shots) - 1

    def execute(self, context):
        st = settings(context)
        scene = context.scene
        a = scene.cca_shots[st.shot_index]
        b = scene.cca_shots[st.shot_index + 1]
        n = st.transition_frames
        done = 0
        for shot, f0, f1, out in ((a, a.frame_end - n, a.frame_end, True), (b, b.frame_start, b.frame_start + n, False)):
            parts = rigmod.parts_for_camera(shot.camera) if shot.camera else None
            if parts is None:
                continue
            aim = parts['AIM']
            context.view_layer.update()
            dist = (parts['BASE'].matrix_world.translation - aim.matrix_world.translation).length
            side = Vector((dist * 0.8, 0.0, 0.0)) * (1 if out else -1)
            rest = aim.location.copy()
            off = parts['PIVOT'].matrix_world.to_3x3().inverted() @ (
                parts['BASE'].matrix_world.to_3x3() @ side)
            vals = [rest, rest + off] if out else [rest + off, rest]
            opts = {"ease_in": 1.0 if out else 0.0, "ease_out": 0.0 if out else 1.0, "acceleration": 0.8,
                    "deceleration": 0.8, "smoothness": 1.0, "reverse": False, "pingpong": False}
            animation.key_vector(aim, "location", vals, f0, f1, opts)
            done += 1
        if done == 0:
            self.report({'ERROR'}, "Neither shot uses a Cinematic rig.")
            return {'CANCELLED'}
        if st.motion_blur is False:
            self.report({'INFO'}, "Tip: enable Motion Blur for a convincing whip.")
        self.report({'INFO'}, f"Whip transition between '{a.name}' and '{b.name}'.")
        return {'FINISHED'}


classes = (
    CCA_OT_apply_movement, CCA_OT_clear_movement, CCA_OT_apply_shake, CCA_OT_remove_shake,
    CCA_OT_apply_camera_body, CCA_OT_apply_lens, CCA_OT_apply_lens_kit, CCA_OT_apply_focus,
    CCA_OT_disable_dof, CCA_OT_rack_focus, CCA_OT_build_lighting, CCA_OT_remove_lighting,
    CCA_OT_toggle_scene_lights, CCA_OT_apply_composition, CCA_OT_sync_guides, CCA_OT_fx_insert,
    CCA_OT_fx_remove, CCA_OT_fx_reset, CCA_OT_motion_blur, CCA_OT_product_production,
    CCA_OT_dialogue_coverage, CCA_OT_follow_camera, CCA_OT_action_preset, CCA_OT_whip_transition,
)
