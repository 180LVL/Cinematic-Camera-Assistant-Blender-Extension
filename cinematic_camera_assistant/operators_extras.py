"""History / reset, product studio extras, delivery formats, camera tools and the demo scene."""

import math
import os

import bpy
from bpy.app.translations import pgettext_iface as iface_
from mathutils import Vector

from .core import (analysis, backdrop, history, render_jobs, rig as rigmod, scene_org,
                   studio_extras as sx, edit_export, production_io as pio, animation, compositor)


def _st(context):
    return context.scene.cca


def _run(op, context, steps, mark_done=False):
    if not steps:
        op.report({'WARNING'}, iface_("Nothing to render."))
        return {'CANCELLED'}
    try:
        if bpy.app.background or context.window is None:
            render_jobs.run_blocking(context.scene, steps, mark_done)
            folder = os.path.dirname(steps[-1]["filepath"])
            op.report({'INFO'}, iface_("Rendered {n} item(s) to {folder}").format(n=len(steps), folder=folder))
        else:
            render_jobs.start_async(context.scene, steps, mark_done)
            op.report({'INFO'}, iface_("Render started: {n} item(s).").format(n=len(steps)))
    except (render_jobs.RenderJobError, RuntimeError) as exc:
        op.report({'ERROR'}, str(exc))
        return {'CANCELLED'}
    return {'FINISHED'}


def _wrapped_lines(layout, text, width=58):
    import textwrap
    col = layout.column(align=True)
    for para in iface_(text).split("\n"):
        for line in textwrap.wrap(para, width) or [""]:
            col.label(text=line, translate=False)
    return col


# ---------------------------------------------------------------------------
# History, undo and reset
# ---------------------------------------------------------------------------

class CCA_OT_undo(bpy.types.Operator):
    """Undo the last step (same as Ctrl+Z)"""
    bl_idname = "cca.undo"
    bl_label = "Undo"

    @classmethod
    def poll(cls, context):
        return context.window is not None

    def execute(self, context):
        try:
            bpy.ops.ed.undo()
        except RuntimeError:
            self.report({'WARNING'}, iface_("Nothing to undo."))
            return {'CANCELLED'}
        return {'FINISHED'}


class CCA_OT_redo(bpy.types.Operator):
    """Redo the step that was undone (same as Ctrl+Shift+Z)"""
    bl_idname = "cca.redo"
    bl_label = "Redo"

    @classmethod
    def poll(cls, context):
        return context.window is not None

    def execute(self, context):
        try:
            bpy.ops.ed.redo()
        except RuntimeError:
            self.report({'WARNING'}, iface_("Nothing to redo."))
            return {'CANCELLED'}
        return {'FINISHED'}


class CCA_OT_noop(bpy.types.Operator):
    """Close this window without changing anything"""
    bl_idname = "cca.noop"
    bl_label = "No"

    def execute(self, context):
        return {'CANCELLED'}


RESET_MESSAGE = ("Are you sure? All changes made with Cinematic Camera Pro in this Blender project will be "
                 "reset and deleted, and the project will return to how it was before.")
RESET_DETAILS = ("Removed: cameras and rigs, lights, backdrops, podiums, cards, shots, timeline cuts, music "
                 "strips and Cinematic FX. Restored: render, frame and colour settings the add-on changed, and "
                 "your own cameras.\nYour own objects, materials and animation are kept. Ctrl+Z still brings "
                 "everything back.")


class CCA_OT_reset_all(bpy.types.Operator):
    """Remove everything the add-on created in this project and restore what it changed"""
    bl_idname = "cca.reset_all"
    bl_label = "Reset Everything"
    bl_options = {'REGISTER', 'UNDO'}

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=420)

    def draw(self, context):
        layout = self.layout
        layout.label(text="Reset Everything?", icon='ERROR')
        _wrapped_lines(layout, RESET_MESSAGE)
        layout.separator()
        box = layout.box()
        _wrapped_lines(box, RESET_DETAILS, 64)
        layout.separator()
        row = layout.row(align=True)
        row.scale_y = 1.5
        row.operator_context = 'EXEC_DEFAULT'
        row.alert = True
        row.operator("cca.reset_all", text="Yes", icon='CHECKMARK')
        sub = row.row(align=True)
        sub.alert = False
        sub.operator("cca.noop", text="No", icon='CANCEL')

    def execute(self, context):
        s = history.reset_all(context)
        analysis.clear_cache()
        self.report({'INFO'}, iface_("Project reset: {objects} add-on object(s) removed, {settings} setting(s) "
                                     "restored, {cams} camera(s) given back.").format(
            objects=s["objects"], settings=s["settings"], cams=s["cameras_restored"]))
        return {'FINISHED'}


class CCA_OT_reset_settings(bpy.types.Operator):
    """Set every panel option back to its default (nothing in the scene changes)"""
    bl_idname = "cca.reset_settings"
    bl_label = "Reset Panel Settings"
    bl_options = {'REGISTER', 'UNDO'}

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=360)

    def draw(self, context):
        layout = self.layout
        layout.label(text="Reset Panel Settings?", icon='QUESTION')
        _wrapped_lines(layout, "All options in the panels go back to their defaults. Cameras, lights and "
                               "everything else in the scene stay as they are.", 54)
        row = layout.row(align=True)
        row.scale_y = 1.4
        row.operator_context = 'EXEC_DEFAULT'
        row.operator("cca.reset_settings", text="Yes", icon='CHECKMARK')
        row.operator("cca.noop", text="No", icon='CANCEL')

    def execute(self, context):
        section = _st(context).ui_section
        n = history.reset_settings(context.scene)
        _st(context).ui_section = section
        self.report({'INFO'}, iface_("{n} setting(s) back to default.").format(n=n))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Podium, cards, shadow floor
# ---------------------------------------------------------------------------

def _rebuild_backdrop(context, info, st):
    if backdrop.find_backdrops(context.scene):
        backdrop.build(context, info, st, context.scene.camera)


def _reframe_active(context, st):
    """Re-solve the active Cinematic camera (e.g. so a new podium edge is in frame). Silent if not possible."""
    cam = context.scene.camera
    if cam is None or rigmod.read_meta(cam) is None or rigmod.parts_for_camera(cam) is None:
        return False
    from . import operators_camera
    try:
        operators_camera.reframe_from_settings(context, cam, st, use_current_shot=True)
        return True
    except Exception as exc:  # reframing is a convenience, never a reason to fail the operator
        print("Cinematic Camera: reframe skipped:", exc)
        return False


class CCA_OT_podium_add(bpy.types.Operator):
    """Put a podium under the subject (an existing backdrop is lowered to stand under it)"""
    bl_idname = "cca.podium_add"
    bl_label = "Add Podium"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = _st(context)
        try:
            info = analysis.analyze_or_cached(context, st, force=True)
        except analysis.AnalysisError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        obj = sx.build_podium(context, info, st)
        if st.podium_reframe:
            _reframe_active(context, st)
        _rebuild_backdrop(context, info, st)
        self.report({'INFO'}, iface_("Podium '{name}' added under the subject.").format(name=obj.name))
        return {'FINISHED'}


class CCA_OT_pro_angle_set(bpy.types.Operator):
    """Create the professional product angle set: hero, front, both three-quarters, profile, catalogue,
    top, low, detail and rear - each with its own lens - and add them to the shots"""
    bl_idname = "cca.pro_angle_set"
    bl_label = "Pro Angle Set"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = _st(context)
        keep = (st.coverage, st.multi_add_shots)
        st.coverage, st.multi_add_shots = 'PRO', True
        try:
            res = bpy.ops.cca.multi_camera()
        except RuntimeError as exc:
            self.report({'ERROR'}, str(exc).replace("Error: ", ""))
            return {'CANCELLED'}
        finally:
            st.coverage, st.multi_add_shots = keep
        if 'FINISHED' not in res:
            return {'CANCELLED'}
        # angles all around the product need a backdrop all around it
        if backdrop.find_backdrops(context.scene) and st.backdrop_style != 'ROUND':
            st.backdrop_style = 'ROUND'
            try:
                info = analysis.analyze_or_cached(context, st)
                _rebuild_backdrop(context, info, st)
                self.report({'INFO'}, iface_("Backdrop switched to Round Studio (360°) so every angle sees it."))
            except (analysis.AnalysisError, backdrop.BackdropError):
                pass
        # no camera-binding markers here: they would take over the active camera whenever the frame
        # changes, and the point of the set is to flip freely between angles (Shots > Timeline Markers)
        n = sum(1 for o in context.scene.objects if o.type == 'CAMERA' and rigmod.read_meta(o))
        self.report({'INFO'}, iface_("{n} camera angles ready. Switch with the arrows in F7 or the shot list.")
                    .format(n=n))
        return {'FINISHED'}


class CCA_OT_podium_remove(bpy.types.Operator):
    """Remove the add-on podium"""
    bl_idname = "cca.podium_remove"
    bl_label = "Remove Podium"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(sx.find_podiums(context.scene))

    def execute(self, context):
        st = _st(context)
        n = sx._remove_role(context.scene, sx.PODIUM_ROLE)
        if st.podium_reframe:
            _reframe_active(context, st)
        try:
            info = analysis.analyze_or_cached(context, st)
            _rebuild_backdrop(context, info, st)
        except (analysis.AnalysisError, backdrop.BackdropError):
            pass
        self.report({'INFO'}, iface_("Removed {n} podium(s).").format(n=n))
        return {'FINISHED'}


class CCA_OT_cards_add(bpy.types.Operator):
    """Place a white bounce card and/or a black flag beside the subject, outside the camera's view"""
    bl_idname = "cca.cards_add"
    bl_label = "Add Cards"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.scene.camera is not None

    def execute(self, context):
        st = _st(context)
        try:
            info = analysis.analyze_or_cached(context, st)
            made = sx.build_cards(context, info, context.scene.camera, st)
        except (analysis.AnalysisError, sx.StudioError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, iface_("{n} card(s) placed.").format(n=len(made)))
        return {'FINISHED'}


class CCA_OT_cards_remove(bpy.types.Operator):
    """Remove the add-on bounce cards and flags"""
    bl_idname = "cca.cards_remove"
    bl_label = "Remove Cards"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(sx.find_cards(context.scene))

    def execute(self, context):
        n = sx._remove_role(context.scene, sx.CARD_ROLE)
        self.report({'INFO'}, iface_("Removed {n} card(s).").format(n=n))
        return {'FINISHED'}


class CCA_OT_transparent_render(bpy.types.Operator):
    """Render the active camera as a PNG with a transparent background and the product's soft shadow"""
    bl_idname = "cca.transparent_render"
    bl_label = "Render Transparent PNG"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.scene.camera is not None and render_jobs.queue_status() is None

    def execute(self, context):
        st = _st(context)
        scene = context.scene
        try:
            info = analysis.analyze_or_cached(context, st)
        except analysis.AnalysisError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        if st.transparent_shadow and not [o for o in scene.objects if scene_org.role_of(o) == sx.FLOOR_ROLE]:
            sx.ensure_shadow_floor(context, info)
        label = info.primary or scene.camera.name
        result = _run(self, context, sx.transparent_steps(scene, st, scene.camera, label))
        if 'FINISHED' in result:
            scene["cca_tour_rendered"] = True
        return result


class CCA_OT_shadow_floor_remove(bpy.types.Operator):
    """Remove the invisible shadow-catcher floor"""
    bl_idname = "cca.shadow_floor_remove"
    bl_label = "Remove Shadow Floor"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return any(scene_org.role_of(o) == sx.FLOOR_ROLE for o in context.scene.objects)

    def execute(self, context):
        sx._remove_role(context.scene, sx.FLOOR_ROLE)
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Batch product shoot
# ---------------------------------------------------------------------------

def batch_products(context, st):
    if st.batch_source == 'COLLECTION':
        if st.batch_collection is None:
            return []
        pool = [o for o in st.batch_collection.all_objects if scene_org.role_of(o) is None]
    else:
        pool = [o for o in context.selected_objects if scene_org.role_of(o) is None]
    pool = [o for o in pool if o.name in context.scene.objects and o.type in {'MESH', 'CURVE', 'SURFACE', 'META',
                                                                               'FONT', 'EMPTY'}]
    names = {o.name for o in pool}
    tops = [o for o in pool if o.parent is None or o.parent.name not in names]
    tops = [o for o in tops if o.type != 'EMPTY' or o.children]
    return sorted(tops, key=lambda o: o.name)


class CCA_OT_batch_render(bpy.types.Operator):
    """Shoot every product one by one with the same camera style, lighting and backdrop and render each"""
    bl_idname = "cca.batch_render"
    bl_label = "Shoot All Products"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return render_jobs.queue_status() is None

    def execute(self, context):
        scene = context.scene
        st = _st(context)
        products = batch_products(context, st)
        if not products:
            self.report({'ERROR'}, iface_("No products found: choose a collection (or select the products)."))
            return {'CANCELLED'}
        folder = os.path.join(pio.export_dir(st), "batch")
        os.makedirs(folder, exist_ok=True)
        saved_target = (st.target_mode, st.target_object, st.include_children)
        saved_cam = scene.camera
        hidden = {o.name: o.hide_render for o in products}
        done, failed = [], []
        wm = context.window_manager
        wm.progress_begin(0, len(products))
        try:
            for i, prod in enumerate(products):
                wm.progress_update(i)
                before = {o.name for o in scene.objects if scene_org.role_of(o) is not None}
                for o in products:
                    o.hide_render = o != prod
                st.target_mode, st.target_object, st.include_children = 'OBJECT', prod, True
                try:
                    analysis.analyze(context, st)
                    bpy.ops.cca.generate_camera()
                    if st.batch_podium:
                        bpy.ops.cca.podium_add()
                    if st.batch_lighting:
                        bpy.ops.cca.build_lighting()
                    if st.batch_backdrop and not st.batch_transparent:
                        bpy.ops.cca.backdrop_add()
                    path = os.path.join(folder, pio.safe_filename(prod.name) + ".png")
                    if st.batch_transparent:
                        info = analysis.cached(context)
                        sx.ensure_shadow_floor(context, info)
                        steps = sx.transparent_steps(scene, st, scene.camera, prod.name)
                        steps[0]["filepath"] = path
                    else:
                        steps = [{"label": prod.name, "shot_index": -1, "camera": scene.camera.name,
                                  "start": None, "end": None, "still": True, "frame": scene.frame_current,
                                  "filepath": path, "still_format": 'PNG'}]
                    render_jobs.run_blocking(scene, steps, False)
                    done.append(path)
                except (RuntimeError, analysis.AnalysisError, backdrop.BackdropError) as exc:
                    failed.append(f"{prod.name}: {str(exc).splitlines()[0]}")
                finally:
                    if not st.batch_keep:
                        for o in [o for o in scene.objects if scene_org.role_of(o) is not None
                                  and o.name not in before]:
                            if o.name in scene.objects:
                                o.parent = None
                        for o in [o for o in scene.objects if scene_org.role_of(o) is not None
                                  and o.name not in before]:
                            scene_org.remove_object_safely(o)
        finally:
            wm.progress_end()
            for o in products:
                if o.name in scene.objects:
                    o.hide_render = hidden[o.name]
            st.target_mode, st.target_object, st.include_children = saved_target
            if saved_cam is not None and saved_cam.name in scene.objects:
                scene.camera = saved_cam
            analysis.clear_cache()
        if failed:
            self.report({'WARNING'}, iface_("{ok} of {n} product(s) rendered to {folder}. Failed: {failed}").format(
                ok=len(done), n=len(products), folder=folder, failed="; ".join(failed)))
        else:
            self.report({'INFO'}, iface_("{n} product(s) rendered to {folder}").format(n=len(done), folder=folder))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Delivery: multi-format, animatic, edit lists
# ---------------------------------------------------------------------------

class CCA_OT_render_formats(bpy.types.Operator):
    """Render the active camera in several aspect ratios at once; the subject keeps its size in each"""
    bl_idname = "cca.render_formats"
    bl_label = "Render All Formats"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.scene.camera is not None and render_jobs.queue_status() is None

    def execute(self, context):
        st = _st(context)
        keys = [k for k, on in (('F16_9', st.format_16_9), ('F9_16', st.format_9_16), ('F1_1', st.format_1_1),
                                ('F4_5', st.format_4_5)) if on]
        if not keys:
            self.report({'ERROR'}, iface_("Tick at least one format."))
            return {'CANCELLED'}
        try:
            info = analysis.analyze_or_cached(context, st)
        except analysis.AnalysisError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        return _run(self, context, sx.format_steps(context.scene, st, context.scene.camera, info, keys))


class CCA_OT_animatic(bpy.types.Operator):
    """Render a quick MP4 preview of the timeline with shot names, camera and frame burned in (music included)"""
    bl_idname = "cca.animatic"
    bl_label = "Render Animatic"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.scene.camera is not None and render_jobs.queue_status() is None

    def execute(self, context):
        scene = context.scene
        st = _st(context)
        has_markers = any(m.camera is not None for m in scene.timeline_markers)
        if len(scene.cca_shots) > 1 and not has_markers:
            self.report({'WARNING'}, "Shots have no timeline markers yet: press 'Timeline Markers' in Shots "
                                     "so the animatic switches cameras. Rendering with the active camera.")
        return _run(self, context, sx.animatic_steps(scene, st))


class CCA_OT_export_edit(bpy.types.Operator):
    """Write the shot list as EDL, FCP7 XML and FCPXML for Premiere, DaVinci Resolve and Final Cut Pro"""
    bl_idname = "cca.export_edit"
    bl_label = "Export Edit (EDL / XML)"

    @classmethod
    def poll(cls, context):
        return len(context.scene.cca_shots) > 0

    def execute(self, context):
        try:
            files = edit_export.export_all(context.scene, _st(context))
        except (edit_export.EditExportError, OSError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, iface_("Edit lists written: {files}").format(files=", ".join(files)))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Camera look and tools
# ---------------------------------------------------------------------------

class CCA_OT_anamorphic(bpy.types.Operator):
    """Anamorphic look: 2.39:1 frame, oval bokeh and horizontal flares in one step"""
    bl_idname = "cca.anamorphic"
    bl_label = "Anamorphic Look"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        cam = context.scene.camera
        return cam is not None and cam.type == 'CAMERA'

    def execute(self, context):
        scene = context.scene
        st = _st(context)
        cam = scene.camera
        w, h = sx.apply_anamorphic(scene, cam, st)
        if st.anamorphic_streaks:
            st.fx_streaks = True
            st.fx_streaks_amount = max(st.fx_streaks_amount, 0.35)
            try:
                compositor.insert(scene, st)
            except RuntimeError as exc:
                self.report({'WARNING'}, iface_("Flares skipped: {err}").format(err=exc))
        if rigmod.parts_for_camera(cam) is not None:
            try:
                bpy.ops.cca.reframe()
            except RuntimeError:
                pass
        self.report({'INFO'}, iface_("Anamorphic look on '{cam}': {w} x {h}.").format(cam=cam.name, w=w, h=h))
        return {'FINISHED'}


class CCA_OT_anamorphic_remove(bpy.types.Operator):
    """Undo the anamorphic look on the active camera (frame size, bokeh and flares as before)"""
    bl_idname = "cca.anamorphic_remove"
    bl_label = "Remove Anamorphic Look"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        cam = context.scene.camera
        return cam is not None and bool(cam.get(sx.ANAMORPHIC_KEY))

    def execute(self, context):
        scene = context.scene
        st = _st(context)
        sx.remove_anamorphic(scene, scene.camera, st)
        if rigmod.parts_for_camera(scene.camera) is not None:
            try:
                bpy.ops.cca.reframe()
            except RuntimeError:
                pass
        return {'FINISHED'}


class CCA_OT_view_to_camera(bpy.types.Operator):
    """Turn the current viewport angle into a Cinematic camera with a rig (and add it to the shots)"""
    bl_idname = "cca.view_to_camera"
    bl_label = "Camera From View"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == 'VIEW_3D' and context.region_data is not None

    def execute(self, context):
        st = _st(context)
        rv3d = context.region_data
        v3d = context.space_data
        if rv3d.view_perspective == 'CAMERA' and context.scene.camera is not None:
            src = context.scene.camera
            matrix, lens = src.matrix_world.copy(), src.data.lens
        else:
            matrix, lens = sx.view_camera_matrix(rv3d), sx.viewport_lens(v3d)
        aim = rv3d.view_location.copy()
        try:
            info = analysis.analyze_or_cached(context, st)
            # aim at the subject when it is in front of the view
            fwd = matrix.to_3x3() @ Vector((0, 0, -1))
            if (info.center - matrix.translation).dot(fwd) > 0:
                aim = matrix.translation + fwd * (info.center - matrix.translation).dot(fwd)
        except analysis.AnalysisError:
            info = None
        cam = sx.make_camera_from_view(context, matrix, lens, aim)
        if info is not None:
            meta = {"version": 1, "shot": "CUSTOM", "label": "View", "subject_key": rigmod.subject_key(info),
                    "subject": analysis.subject_info_to_dict(info), "params": {}, "region": None,
                    "distance": (matrix.translation - aim).length, "subject_depth": info.depth, "warnings": []}
            rigmod.write_meta(cam, meta)
        if st.view_cam_add_shot:
            bpy.ops.cca.shot_add()
        rv3d.view_perspective = 'CAMERA'
        self.report({'INFO'}, iface_("Camera '{cam}' created from the view ({lens:.0f} mm).").format(
            cam=cam.name, lens=cam.data.lens))
        return {'FINISHED'}


class CCA_OT_record_camera(bpy.types.Operator):
    """Record the camera live with the mouse during playback (left/right/up/down and wheel). Esc stops"""
    bl_idname = "cca.record_camera"
    bl_label = "Record Camera Live"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        cam = context.scene.camera
        return context.window is not None and cam is not None and rigmod.parts_for_camera(cam) is not None

    def invoke(self, context, event):
        scene = context.scene
        st = _st(context)
        self.cam = scene.camera
        self.parts = rigmod.parts_for_camera(self.cam)
        self.before = history.capture(scene)
        self.start = scene.frame_current
        self.last_frame = None
        self.recorded = 0
        self.mx, self.my = event.mouse_x, event.mouse_y
        pivot, base, aim = self.parts['PIVOT'], self.parts['BASE'], self.parts['AIM']
        self.channels = [(pivot, "rotation_euler", 2)] + [(base, "location", i) for i in range(3)] + \
                        [(aim, "location", i) for i in range(3)]
        for obj in (pivot, base, aim):
            animation._prepare_channels(obj, [(p, i) for o, p, i in self.channels if o == obj], 'REPLACE',
                                        "Record")
        self.state = {"rot": pivot.rotation_euler.z, "base": base.location.copy(), "aim": aim.location.copy()}
        self.dist = max(1e-3, (base.location - aim.location).length)
        self.sens = st.record_sensitivity
        self.mode = st.record_mode
        self.smooth = st.record_smooth
        self.started_playback = False
        if not context.screen.is_animation_playing:
            bpy.ops.screen.animation_play()
            self.started_playback = True
        self.timer = context.window_manager.event_timer_add(1.0 / 60.0, window=context.window)
        ws = getattr(context, "workspace", None)
        if ws is not None:
            ws.status_text_set(iface_("RECORDING  mouse: move the camera  |  wheel: dolly  |  Esc / right-click: stop"))
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _apply_state(self):
        p = self.parts
        p['PIVOT'].rotation_euler.z = self.state["rot"]
        p['BASE'].location = self.state["base"]
        p['AIM'].location = self.state["aim"]

    def _key(self, frame):
        self._apply_state()
        for obj, path, idx in self.channels:
            obj.keyframe_insert(data_path=path, index=idx, frame=frame)
        self.recorded += 1

    def modal(self, context, event):
        scene = context.scene
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            return self.finish(context)
        if event.type == 'MOUSEMOVE':
            dx, dy = event.mouse_x - self.mx, event.mouse_y - self.my
            self.mx, self.my = event.mouse_x, event.mouse_y
            k = self.sens * 0.004
            if self.mode == 'ORBIT':
                self.state["rot"] -= dx * k
                up = Vector((0, 0, 1))
                self.state["base"] = self.state["base"] + up * (dy * k * self.dist * 0.5)
            else:
                right = (self.parts['BASE'].matrix_world.to_3x3() @ Vector((1, 0, 0))).normalized()
                up = (self.parts['BASE'].matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
                inv = self.parts['PIVOT'].matrix_world.to_3x3().inverted()
                self.state["aim"] = self.state["aim"] + inv @ (right * dx + up * dy) * (k * self.dist * 0.5)
            self._apply_state()
            return {'RUNNING_MODAL'}
        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:
            f = 0.94 if event.type == 'WHEELUPMOUSE' else 1.0 / 0.94
            off = self.state["base"] - self.state["aim"]
            self.state["base"] = self.state["aim"] + off * f
            self.dist = max(1e-3, off.length * f)
            self._apply_state()
            return {'RUNNING_MODAL'}
        if event.type == 'TIMER':
            f = scene.frame_current
            if self.last_frame is not None and f < self.last_frame:
                return self.finish(context)  # playback wrapped around: one pass recorded
            if f != self.last_frame:
                self._key(f)
                self.last_frame = f
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}

    def _smooth(self):
        from .core import compat
        n = int(self.smooth)
        if n <= 0:
            return
        for obj, path, idx in self.channels:
            fc = compat.find_fcurve(obj, path, idx)
            if fc is None or len(fc.keyframe_points) < 3:
                continue
            vals = [kp.co.y for kp in fc.keyframe_points]
            out = []
            for i in range(len(vals)):
                lo, hi = max(0, i - n), min(len(vals), i + n + 1)
                out.append(sum(vals[lo:hi]) / (hi - lo))
            for kp, v in zip(fc.keyframe_points, out):
                kp.co.y = v
                kp.handle_left.y = v
                kp.handle_right.y = v
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
            fc.update()

    def finish(self, context):
        wm = context.window_manager
        if self.timer is not None:
            wm.event_timer_remove(self.timer)
            self.timer = None
        if context.screen is not None and context.screen.is_animation_playing:
            bpy.ops.screen.animation_cancel(restore_frame=False)
        ws = getattr(context, "workspace", None)
        if ws is not None:
            ws.status_text_set(None)
        self._smooth()
        self.cam["cca_movement"] = "RECORDED"
        history.commit(context.scene, self.before, self.bl_label)
        self.report({'INFO'}, iface_("Recorded {n} frame(s) of live camera movement.").format(n=self.recorded))
        return {'FINISHED'}

    def cancel(self, context):
        if getattr(self, "timer", None) is not None:
            context.window_manager.event_timer_remove(self.timer)
        ws = getattr(context, "workspace", None)
        if ws is not None:
            ws.status_text_set(None)


# ---------------------------------------------------------------------------
# Demo scene
# ---------------------------------------------------------------------------

def _demo_material(name, color, metallic=0.0, rough=0.4, transmission=0.0):
    mat = bpy.data.materials.new(name)
    mat["cca_demo"] = True
    mat.use_nodes = True
    mat.diffuse_color = tuple(color) + (1.0,)
    bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = tuple(color) + (1.0,)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = rough
        sock = bsdf.inputs.get("Transmission Weight") or bsdf.inputs.get("Transmission")
        if sock is not None:
            sock.default_value = transmission
    return mat


def build_demo_product(scene):
    """A perfume bottle made of simple shapes (body, shoulder, neck, cap)."""
    import bmesh
    coll = scene.collection
    parts = []

    def cyl(name, r1, r2, depth, z, mat, seg=64, bevel=0.0):
        bm = bmesh.new()
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=depth)
        bmesh.ops.translate(bm, verts=res["verts"], vec=Vector((0, 0, z + depth * 0.5)))
        if bevel > 0:
            ring = [e for e in bm.edges if not e.is_boundary and all(abs(abs(v.co.z - (z + depth * 0.5))
                                                                        - depth * 0.5) < 1e-6 for v in e.verts)]
            caps = [e for e in ring if e.calc_face_angle(0) > 0.5]
            if caps:
                bmesh.ops.bevel(bm, geom=caps, offset=bevel, segments=4, profile=0.5, affect='EDGES',
                                clamp_overlap=True)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = abs(p.normal.z) < 0.9
        if hasattr(me, "use_auto_smooth"):
            me.use_auto_smooth = True
        me.materials.append(mat)
        me["cca_demo"] = True
        ob = bpy.data.objects.new(name, me)
        ob["cca_demo"] = True
        coll.objects.link(ob)
        parts.append(ob)
        return ob

    glass = _demo_material("Demo Glass", (0.85, 0.55, 0.62), 0.0, 0.05, 0.8)
    gold = _demo_material("Demo Gold", (0.95, 0.72, 0.35), 1.0, 0.25)
    body = cyl("Perfume_Body", 0.32, 0.32, 0.6, 0.0, glass, 8, bevel=0.06)
    cyl("Perfume_Shoulder", 0.30, 0.12, 0.1, 0.6, glass, 64)
    cyl("Perfume_Neck", 0.09, 0.09, 0.06, 0.7, gold, 48)
    cyl("Perfume_Cap", 0.16, 0.16, 0.28, 0.76, gold, 48, bevel=0.02)
    for ob in parts[1:]:
        ob.parent = body
    return body


class CCA_OT_demo_scene(bpy.types.Operator):
    """Open a ready-made demo in a new scene: product, podium, backdrop, lighting, camera and movement"""
    bl_idname = "cca.demo_scene"
    bl_label = "Open Demo Scene"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        old = context.scene
        scene = bpy.data.scenes.new(scene_org.unique_name("CCA Demo", bpy.data.scenes))
        scene["cca_role"] = "DEMO"
        scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
        scene.frame_start, scene.frame_end = 1, 120
        world = bpy.data.worlds.new("CCA Demo World")
        scene_org.tag(world, "DEMO_WORLD")
        world.color = (0.05, 0.05, 0.055)
        scene.world = world
        body = build_demo_product(scene)
        layer = scene.view_layers[0]
        win = context.window
        if win is not None:
            win.scene = scene
        override = {"scene": scene, "view_layer": layer}
        with context.temp_override(**override):
            for o in layer.objects:
                o.select_set(False)
            body.select_set(True)
            layer.objects.active = body
            st = scene.cca
            st.target_mode = 'ACTIVE'
            st.include_children = True
            st.backdrop_style = 'SWEEP'
            st.backdrop_color = (0.93, 0.78, 0.8)
            st.backdrop_gradient = True
            st.backdrop_color2 = (0.75, 0.55, 0.6)
            st.backdrop_halo = 0.4
            st.podium_color = (0.97, 0.95, 0.93)
            bpy.ops.cca.generate_camera(shot='PRODUCT_HERO')
            bpy.ops.cca.podium_add()
            bpy.ops.cca.build_lighting()
            bpy.ops.cca.backdrop_add()
            st.movement = 'SLOW_ROTATION' if 'SLOW_ROTATION' in {i.identifier for i in
                                                                 st.bl_rna.properties['movement'].enum_items} \
                else st.movement
            st.duration = 120
            bpy.ops.cca.apply_movement()
            st.ui_section = 'HOME'
        self.report({'INFO'}, iface_("Demo scene '{scene}' ready. Your scene '{old}' was not changed.").format(
            scene=scene.name, old=old.name))
        return {'FINISHED'}


classes = (
    CCA_OT_undo, CCA_OT_redo, CCA_OT_noop, CCA_OT_reset_all, CCA_OT_reset_settings,
    CCA_OT_podium_add, CCA_OT_podium_remove, CCA_OT_pro_angle_set, CCA_OT_cards_add, CCA_OT_cards_remove,
    CCA_OT_transparent_render, CCA_OT_shadow_floor_remove, CCA_OT_batch_render,
    CCA_OT_render_formats, CCA_OT_animatic, CCA_OT_export_edit,
    CCA_OT_anamorphic, CCA_OT_anamorphic_remove, CCA_OT_view_to_camera, CCA_OT_record_camera,
    CCA_OT_demo_scene,
)
