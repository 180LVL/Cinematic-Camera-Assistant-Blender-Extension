"""Product commercial operators: exploded view, end card, brand kit, reflective floor, atmosphere,
dolly zoom, speed ramp, transitions, loop export, After Effects / Unreal export, quality, thumbnail
and studio templates."""

import os

import bpy
from bpy.app.translations import pgettext_iface as iface_

from .core import (analysis, camfx, commercial, delivery, production_io as pio, render_jobs, rig as rigmod,
                   templates)
from .operators_extras import _run


def _st(context):
    return context.scene.cca


def _info(op, context):
    try:
        return analysis.analyze_or_cached(context, _st(context), force=True)
    except analysis.AnalysisError as exc:
        op.report({'ERROR'}, str(exc))
        return None


class _NeedsCamera:
    @classmethod
    def poll(cls, context):
        return context.scene.camera is not None


class _NeedsRig:
    @classmethod
    def poll(cls, context):
        cam = context.scene.camera
        return cam is not None and rigmod.parts_for_camera(cam) is not None


# ---------------------------------------------------------------------------
# Exploded view
# ---------------------------------------------------------------------------

class CCA_OT_explode_add(bpy.types.Operator):
    """Animate the product's parts apart and back together (assemble - explode - hold - reassemble).
Uses the selected parts, or the subject and its child parts. Only delta location is keyed"""
    bl_idname = "cca.explode_add"
    bl_label = "Exploded View"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        info = _info(self, context)
        if info is None:
            return {'CANCELLED'}
        try:
            parts = commercial.apply_exploded_view(context, info, _st(context))
        except commercial.CommercialError as exc:
            self.report({'ERROR'}, iface_(str(exc)))
            return {'CANCELLED'}
        self.report({'INFO'}, iface_("Exploded view on {n} part(s).").format(n=len(parts)))
        return {'FINISHED'}


class CCA_OT_explode_remove(bpy.types.Operator):
    """Remove the exploded-view animation; every part returns exactly to where it was"""
    bl_idname = "cca.explode_remove"
    bl_label = "Remove Exploded View"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        n = commercial.remove_exploded_view()
        self.report({'INFO'}, iface_("Exploded view removed from {n} part(s).").format(n=n))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Brand kit / end card
# ---------------------------------------------------------------------------

class CCA_OT_brand_apply(bpy.types.Operator):
    """Use the brand colours for the backdrop (gradient) and the podium"""
    bl_idname = "cca.brand_apply"
    bl_label = "Apply Brand Colours"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        commercial.apply_brand_kit(_st(context))
        self.report({'INFO'}, iface_("Brand colours applied to the backdrop and podium."))
        return {'FINISHED'}


class CCA_OT_endcard_add(_NeedsCamera, bpy.types.Operator):
    """Fade in the logo and slogan over the last frames of the active camera (brand-colour plate behind)"""
    bl_idname = "cca.endcard_add"
    bl_label = "Add End Card"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            made, start = commercial.build_end_card(context, context.scene.camera, _st(context))
        except commercial.CommercialError as exc:
            self.report({'ERROR'}, iface_(str(exc)))
            return {'CANCELLED'}
        self.report({'INFO'}, iface_("End card from frame {f} ({n} layer(s)).").format(f=start, n=len(made)))
        return {'FINISHED'}


class CCA_OT_endcard_remove(bpy.types.Operator):
    """Remove the end card"""
    bl_idname = "cca.endcard_remove"
    bl_label = "Remove End Card"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        n = commercial.remove_end_card(context.scene)
        self.report({'INFO'}, iface_("End card removed.") if n else iface_("No end card found."))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Reflective floor / atmosphere
# ---------------------------------------------------------------------------

class CCA_OT_reflect_add(bpy.types.Operator):
    """Glossy floor under the product with a soft fading edge - the 'piano black' commercial reflection"""
    bl_idname = "cca.reflect_add"
    bl_label = "Add Reflective Floor"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        info = _info(self, context)
        if info is None:
            return {'CANCELLED'}
        obj = commercial.build_reflect_floor(context, info, _st(context))
        self.report({'INFO'}, iface_("Reflective floor '{name}' added.").format(name=obj.name))
        return {'FINISHED'}


class CCA_OT_reflect_remove(bpy.types.Operator):
    """Remove the reflective floor"""
    bl_idname = "cca.reflect_remove"
    bl_label = "Remove Reflective Floor"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        n = commercial.remove_reflect_floor(context.scene)
        self.report({'INFO'}, iface_("Reflective floor removed.") if n else iface_("No reflective floor found."))
        return {'FINISHED'}


class CCA_OT_atmosphere_add(bpy.types.Operator):
    """Volumetric haze, a light beam that shows through it and floating dust around the product"""
    bl_idname = "cca.atmosphere_add"
    bl_label = "Add Atmosphere"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        info = _info(self, context)
        if info is None:
            return {'CANCELLED'}
        st = _st(context)
        if st.atmos_haze <= 0 and st.atmos_beam <= 0 and st.atmos_dust <= 0:
            self.report({'ERROR'}, iface_("Haze, light beam and dust are all off."))
            return {'CANCELLED'}
        made = commercial.build_atmosphere(context, info, st, context.scene.camera)
        msg = iface_("Atmosphere added ({n} object(s)).").format(n=len(made))
        if context.scene.render.engine != 'CYCLES' and st.atmos_haze > 0:
            msg += " " + iface_("Light shafts look best in Cycles.")
        self.report({'INFO'}, msg)
        return {'FINISHED'}


class CCA_OT_atmosphere_remove(bpy.types.Operator):
    """Remove haze, light beam and dust"""
    bl_idname = "cca.atmosphere_remove"
    bl_label = "Remove Atmosphere"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        n = commercial.remove_atmosphere(context.scene)
        self.report({'INFO'}, iface_("Atmosphere removed.") if n else iface_("No atmosphere found."))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Camera effects
# ---------------------------------------------------------------------------

class CCA_OT_dolly_zoom(_NeedsRig, bpy.types.Operator):
    """Vertigo effect: the camera dollies while the lens zooms the other way, so the product keeps its
size and the background stretches or rushes in"""
    bl_idname = "cca.dolly_zoom"
    bl_label = "Dolly Zoom"
    bl_options = {'REGISTER', 'UNDO'}

    direction: bpy.props.EnumProperty(items=[('IN', "In", ""), ('OUT', "Out", "")], default='IN')

    def execute(self, context):
        st = _st(context)
        st.movement = 'DOLLY_ZOOM_IN' if self.direction == 'IN' else 'DOLLY_ZOOM_OUT'
        return bpy.ops.cca.apply_movement()


class CCA_OT_speed_ramp(_NeedsCamera, bpy.types.Operator):
    """Speed ramp: the camera move plays fast, slows right down at the hero moment, then speeds up again.
The total length stays the same; the original animation is kept and can be restored"""
    bl_idname = "cca.speed_ramp"
    bl_label = "Speed Ramp"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            a, b = camfx.apply_speed_ramp(context.scene.camera, _st(context))
        except camfx.CamFXError as exc:
            self.report({'ERROR'}, iface_(str(exc)))
            return {'CANCELLED'}
        self.report({'INFO'}, iface_("Speed ramp on frames {a}-{b}.").format(a=a, b=b))
        return {'FINISHED'}


class CCA_OT_speed_ramp_remove(_NeedsCamera, bpy.types.Operator):
    """Put the camera move back to its original timing"""
    bl_idname = "cca.speed_ramp_remove"
    bl_label = "Remove Speed Ramp"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        n = camfx.remove_speed_ramp(context.scene.camera)
        self.report({'INFO'}, iface_("Original timing restored.") if n else iface_("No speed ramp found."))
        return {'FINISHED'}


class CCA_OT_transitions_add(bpy.types.Operator):
    """Add the chosen transition at every cut of the shot sequence"""
    bl_idname = "cca.transitions_add"
    bl_label = "Add Transitions"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return len(context.scene.cca_shots) >= 2

    def execute(self, context):
        scene = context.scene
        st = _st(context)
        shots = sorted([s for s in scene.cca_shots if s.camera is not None], key=lambda s: s.frame_start)
        pairs = [(a, b) for a, b in zip(shots, shots[1:]) if b.frame_start == a.frame_end + 1
                 and a.camera != b.camera]
        if not pairs:
            self.report({'ERROR'}, iface_("No cuts found. Press 'Generate Shot Sequence' first."))
            return {'CANCELLED'}
        camfx.remove_transitions(scene)
        for a, b in pairs:
            camfx.add_transition(scene, a, b, st.transition_type, st.transition_length, st)
        self.report({'INFO'}, iface_("{n} transition(s) added.").format(n=len(pairs)))
        return {'FINISHED'}


class CCA_OT_transitions_remove(bpy.types.Operator):
    """Remove every transition (only the keys they added)"""
    bl_idname = "cca.transitions_remove"
    bl_label = "Remove Transitions"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        n = camfx.remove_transitions(context.scene)
        self.report({'INFO'}, iface_("Transitions removed.") if n else iface_("No transitions found."))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Delivery
# ---------------------------------------------------------------------------

class CCA_OT_spin_loop(bpy.types.Operator):
    """Turn the rendered 360° spin images into a looping GIF and/or MP4"""
    bl_idname = "cca.spin_loop"
    bl_label = "Make Loop (GIF / MP4)"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return render_jobs.queue_status() is None

    def execute(self, context):
        try:
            files = delivery.export_spin_loop(context.scene, _st(context))
        except (delivery.DeliveryError, RuntimeError) as exc:
            self.report({'ERROR'}, iface_(str(exc)))
            return {'CANCELLED'}
        self.report({'INFO'}, iface_("Written: {files}").format(files=", ".join(os.path.basename(f) for f in files)))
        return {'FINISHED'}


def _export_cameras(context, st):
    scene = context.scene
    if st.export_scope == 'ACTIVE':
        cams = [scene.camera] if scene.camera else []
    elif st.export_scope == 'SHOTS':
        cams = [s.camera for s in scene.cca_shots if s.camera is not None]
    else:
        cams = [o for o in scene.objects if o.type == 'CAMERA' and rigmod.parts_for_camera(o) is not None]
    seen = []
    for c in cams:
        if c not in seen:
            seen.append(c)
    return seen


class CCA_OT_export_ae(bpy.types.Operator):
    """Write an After Effects script (.jsx) that rebuilds the cameras with their animation, zoom and focus"""
    bl_idname = "cca.export_ae"
    bl_label = "Export to After Effects"
    bl_options = {'REGISTER'}

    def execute(self, context):
        st = _st(context)
        cams = _export_cameras(context, st)
        if not cams:
            self.report({'ERROR'}, iface_("No cameras to export."))
            return {'CANCELLED'}
        name = pio.safe_filename(bpy.path.display_name_from_filepath(bpy.data.filepath) or context.scene.name)
        path = os.path.join(pio.export_dir(st), f"{name}_cameras_AE.jsx")
        delivery.write_ae_jsx(context.scene, cams, path)
        self.report({'INFO'}, iface_("After Effects script written: {path}").format(path=path))
        return {'FINISHED'}


class CCA_OT_export_unreal(bpy.types.Operator):
    """FBX with the cameras for Unreal Engine (Z up, cm scale, baked animation)"""
    bl_idname = "cca.export_unreal"
    bl_label = "Export to Unreal (FBX)"
    bl_options = {'REGISTER'}

    def execute(self, context):
        st = _st(context)
        cams = _export_cameras(context, st)
        if not cams:
            self.report({'ERROR'}, iface_("No cameras to export."))
            return {'CANCELLED'}
        name = pio.safe_filename(bpy.path.display_name_from_filepath(bpy.data.filepath) or context.scene.name)
        path = os.path.join(pio.export_dir(st), f"{name}_cameras_Unreal.fbx")
        try:
            pio.export_fbx(context, path, cams, bake=True, object_types={'CAMERA'},
                           extra={"apply_scale_options": 'FBX_SCALE_UNITS', "bake_anim_simplify_factor": 0.0,
                                  "bake_anim_step": 1.0})
        except (pio.ExportError, RuntimeError, TypeError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, iface_("Unreal FBX written: {path}").format(path=path))
        return {'FINISHED'}


class CCA_OT_quality_apply(bpy.types.Operator):
    """Set samples, denoising, bounces and resolution for the chosen quality"""
    bl_idname = "cca.quality_apply"
    bl_label = "Apply Quality"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = _st(context)
        delivery.apply_quality(context.scene, st.quality_level)
        st.quality_estimate = ""
        self.report({'INFO'}, iface_("Render quality: {q}.").format(q=iface_(
            {'DRAFT': "Draft", 'STANDARD': "Normal", 'FINAL': "Final"}[st.quality_level])))
        return {'FINISHED'}


class CCA_OT_quality_estimate(_NeedsCamera, bpy.types.Operator):
    """Render two tiny test frames and estimate how long the full render will take on this computer"""
    bl_idname = "cca.quality_estimate"
    bl_label = "Estimate Render Time"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.scene.camera is not None and render_jobs.queue_status() is None

    def execute(self, context):
        st = _st(context)
        try:
            per, total, frames = delivery.estimate_render_time(context.scene)
        except (delivery.DeliveryError, RuntimeError) as exc:
            self.report({'ERROR'}, iface_(str(exc)))
            return {'CANCELLED'}
        st.quality_estimate = iface_("~{per} per frame, ~{total} for {n} frames").format(
            per=delivery.format_duration(per), total=delivery.format_duration(total), n=frames)
        self.report({'INFO'}, st.quality_estimate)
        return {'FINISHED'}


class CCA_OT_thumbnail(bpy.types.Operator):
    """Find the frame where the product is biggest and fully in view, and render a 1280x720 thumbnail
with the title on a brand-colour panel"""
    bl_idname = "cca.thumbnail"
    bl_label = "YouTube Thumbnail"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.scene.camera is not None and render_jobs.queue_status() is None

    def execute(self, context):
        info = _info(self, context)
        if info is None:
            return {'CANCELLED'}
        try:
            steps, cam, frame = delivery.thumbnail_steps(context, context.scene, _st(context), info)
        except (delivery.DeliveryError, Exception) as exc:
            self.report({'ERROR'}, iface_(str(exc)))
            return {'CANCELLED'}
        self.report({'INFO'}, iface_("Best frame: {f} on '{cam}'.").format(f=frame, cam=cam.name))
        return _run(self, context, steps)


# ---------------------------------------------------------------------------
# Studio templates
# ---------------------------------------------------------------------------

class CCA_OT_template_apply(bpy.types.Operator):
    """Build the whole studio from the template around the product: backdrop, podium, lighting,
reflective floor, atmosphere, cameras, movement and grade"""
    bl_idname = "cca.template_apply"
    bl_label = "Build Studio From Template"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = _st(context)
        try:
            tpl = templates.get_template(st.template_choice)
        except templates.TemplateError as exc:
            self.report({'ERROR'}, iface_(str(exc)))
            return {'CANCELLED'}
        if _info(self, context) is None:
            return {'CANCELLED'}
        choice = st.template_choice
        skipped = templates.apply_settings(st, tpl.get("settings", {}))
        st.template_choice = choice
        build = tpl.get("build", {})
        done, failed = [], []

        def step(label, fn):
            try:
                res = fn()
                if isinstance(res, set) and 'FINISHED' not in res:
                    failed.append(label)
                else:
                    done.append(label)
            except Exception as exc:  # one failing piece must not stop the rest
                failed.append(f"{label} ({exc})")

        cams = build.get("cameras")
        if cams == 'PRO':
            step("cameras", lambda: bpy.ops.cca.pro_angle_set())
        elif cams:
            step("camera", lambda: bpy.ops.cca.generate_camera())
        if build.get("backdrop"):
            step("backdrop", lambda: bpy.ops.cca.backdrop_add())
        if build.get("podium"):
            step("podium", lambda: bpy.ops.cca.podium_add())
        if build.get("lighting"):
            step("lighting", lambda: bpy.ops.cca.build_lighting())
        if build.get("reflect"):
            step("reflective floor", lambda: bpy.ops.cca.reflect_add())
        if build.get("atmosphere"):
            step("atmosphere", lambda: bpy.ops.cca.atmosphere_add())
        if build.get("movement") and context.scene.camera is not None \
                and rigmod.parts_for_camera(context.scene.camera) is not None:
            step("movement", lambda: bpy.ops.cca.apply_movement())
        if build.get("grade"):
            step("grade", lambda: bpy.ops.cca.fx_insert())
        msg = iface_("Studio '{name}' built: {done}.").format(name=tpl.get("name", choice), done=", ".join(done))
        if failed:
            self.report({'WARNING'}, msg + " " + iface_("Skipped: {items}").format(items=", ".join(failed)))
        else:
            self.report({'INFO'}, msg)
        return {'FINISHED'}


class CCA_OT_template_save(bpy.types.Operator):
    """Save the current settings and studio pieces as your own template"""
    bl_idname = "cca.template_save"
    bl_label = "Save as Template"
    bl_options = {'REGISTER'}

    overwrite: bpy.props.BoolProperty(default=False, options={'SKIP_SAVE'})

    def execute(self, context):
        st = _st(context)
        try:
            path = templates.save_template(context.scene, st, st.template_name, overwrite=self.overwrite)
        except (templates.TemplateError, OSError) as exc:
            self.report({'ERROR'}, iface_(str(exc)))
            return {'CANCELLED'}
        key = "USER:" + os.path.splitext(os.path.basename(path))[0]
        try:
            st.template_choice = key
        except TypeError:
            pass
        self.report({'INFO'}, iface_("Template saved: {path}").format(path=path))
        return {'FINISHED'}


class CCA_OT_template_delete(bpy.types.Operator):
    """Delete your selected template file"""
    bl_idname = "cca.template_delete"
    bl_label = "Delete Template"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.scene.cca.template_choice.startswith("USER:")

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        try:
            ok = templates.delete_template(_st(context).template_choice)
        except templates.TemplateError as exc:
            self.report({'ERROR'}, iface_(str(exc)))
            return {'CANCELLED'}
        self.report({'INFO'}, iface_("Template deleted.") if ok else iface_("Template not found."))
        return {'FINISHED'}


classes = (
    CCA_OT_explode_add, CCA_OT_explode_remove, CCA_OT_brand_apply, CCA_OT_endcard_add, CCA_OT_endcard_remove,
    CCA_OT_reflect_add, CCA_OT_reflect_remove, CCA_OT_atmosphere_add, CCA_OT_atmosphere_remove,
    CCA_OT_dolly_zoom, CCA_OT_speed_ramp, CCA_OT_speed_ramp_remove, CCA_OT_transitions_add,
    CCA_OT_transitions_remove, CCA_OT_spin_loop, CCA_OT_export_ae, CCA_OT_export_unreal,
    CCA_OT_quality_apply, CCA_OT_quality_estimate, CCA_OT_thumbnail,
    CCA_OT_template_apply, CCA_OT_template_save, CCA_OT_template_delete,
)
