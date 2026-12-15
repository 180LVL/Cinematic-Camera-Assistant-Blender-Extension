"""Studio backdrop, render queue, storyboard, live director, beat cuts,
curve paths, A->B poses, 360° spin sets and collision guard."""

import os

import bpy

from .core import (analysis, backdrop, render_jobs, director, history, camera_paths as cpaths, rig as rigmod,
                   production_io as pio)


def _st(context):
    return context.scene.cca


def _rig_cam(context):
    cam = context.scene.camera
    return cam if rigmod.parts_for_camera(cam) is not None else None


class _NeedsRig:
    @classmethod
    def poll(cls, context):
        cam = context.scene.camera
        return cam is not None and rigmod.parts_for_camera(cam) is not None


# ---------------------------------------------------------------------------
# Backdrop
# ---------------------------------------------------------------------------

class CCA_OT_backdrop_add(bpy.types.Operator):
    """Put a seamless studio backdrop behind the subject, opening towards the active camera"""
    bl_idname = "cca.backdrop_add"
    bl_label = "Add Backdrop"
    bl_options = {'REGISTER', 'UNDO'}

    style: bpy.props.StringProperty(default="", options={'SKIP_SAVE'})

    def execute(self, context):
        st = _st(context)
        if self.style:
            st.backdrop_style = self.style
        try:
            info = analysis.analyze_or_cached(context, st, force=True)
        except analysis.AnalysisError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        try:
            obj = backdrop.build(context, info, st, context.scene.camera)
        except backdrop.BackdropError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        name = dict((k, n) for k, n, _d in backdrop.STYLES)[st.backdrop_style]
        tip = "" if context.scene.camera else " (no active camera: it faces the subject's front)"
        self.report({'INFO'}, f"{name} backdrop added{tip}.")
        return {'FINISHED'}


class CCA_OT_backdrop_remove(bpy.types.Operator):
    """Remove the add-on's backdrop (nothing else is touched)"""
    bl_idname = "cca.backdrop_remove"
    bl_label = "Remove Backdrop"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(backdrop.find_backdrops(context.scene))

    def execute(self, context):
        n = backdrop.remove_backdrops(context.scene)
        self.report({'INFO'}, f"Removed {n} backdrop(s).")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Render queue / storyboard
# ---------------------------------------------------------------------------

def _run_steps(op, context, steps, mark_done):
    scene = context.scene
    if bpy.app.background or context.window is None:
        done = render_jobs.run_blocking(scene, steps, mark_done)
        op.report({'INFO'}, f"Rendered {len(done)} item(s) to {os.path.dirname(os.path.dirname(steps[0]['filepath']))}")
        return {'FINISHED'}
    render_jobs.start_async(scene, steps, mark_done)
    op.report({'INFO'}, f"Render queue started: {len(steps)} item(s). Esc in the render window stops it.")
    return {'FINISHED'}


class CCA_OT_render_shots(bpy.types.Operator):
    """Render the shots one after another, each with its own camera, frame range and output folder"""
    bl_idname = "cca.render_shots"
    bl_label = "Render Shots"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return len(context.scene.cca_shots) > 0 and render_jobs.queue_status() is None

    def execute(self, context):
        st = _st(context)
        steps = render_jobs.shot_steps(context.scene, st, st.render_which)
        if not steps:
            self.report({'WARNING'}, "No shots match the chosen filter.")
            return {'CANCELLED'}
        try:
            return _run_steps(self, context, steps, st.render_mark_done)
        except (render_jobs.RenderJobError, RuntimeError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}


class CCA_OT_render_stop(bpy.types.Operator):
    """Stop the render queue after the current render (press Esc to cancel the running render)"""
    bl_idname = "cca.render_stop"
    bl_label = "Stop Queue"

    @classmethod
    def poll(cls, context):
        return render_jobs.queue_status() is not None

    def execute(self, context):
        render_jobs.stop_async()
        self.report({'INFO'}, "The queue stops after the current render.")
        return {'FINISHED'}


class CCA_OT_storyboard(bpy.types.Operator):
    """Render one preview per shot and write a storyboard page (HTML, printable to PDF) and a contact sheet PNG"""
    bl_idname = "cca.storyboard"
    bl_label = "Create Storyboard"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return len(context.scene.cca_shots) > 0 and render_jobs.queue_status() is None

    def execute(self, context):
        st = _st(context)
        try:
            html_path, sheet, n = render_jobs.render_storyboard(context.scene, st)
        except (render_jobs.RenderJobError, RuntimeError, OSError) as exc:
            self.report({'ERROR'}, f"Storyboard failed: {exc}")
            return {'CANCELLED'}
        st["cca_last_storyboard"] = html_path
        if n == 0:
            self.report({'WARNING'}, f"No previews could be rendered; text-only storyboard written: {html_path}")
        else:
            self.report({'INFO'}, f"Storyboard with {n} frame(s): {html_path}")
        return {'FINISHED'}


class CCA_OT_open_export_folder(bpy.types.Operator):
    """Open a folder inside the export folder in the system file browser"""
    bl_idname = "cca.open_export_folder"
    bl_label = "Open Folder"

    sub: bpy.props.StringProperty(default="")

    def execute(self, context):
        path = os.path.join(pio.export_dir(_st(context)), self.sub)
        os.makedirs(path, exist_ok=True)
        bpy.ops.wm.path_open(filepath=path)
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Live director
# ---------------------------------------------------------------------------

_NUMBER_KEYS = {
    'ONE': 0, 'TWO': 1, 'THREE': 2, 'FOUR': 3, 'FIVE': 4, 'SIX': 5, 'SEVEN': 6, 'EIGHT': 7, 'NINE': 8,
    'NUMPAD_1': 0, 'NUMPAD_2': 1, 'NUMPAD_3': 2, 'NUMPAD_4': 3, 'NUMPAD_5': 4, 'NUMPAD_6': 5,
    'NUMPAD_7': 6, 'NUMPAD_8': 7, 'NUMPAD_9': 8,
}


def _status(context, text):
    ws = getattr(context, "workspace", None)
    if ws is not None and hasattr(ws, "status_text_set"):
        ws.status_text_set(text)


class CCA_OT_director_live(bpy.types.Operator):
    """Cut between cameras live: playback runs, keys 1-9 cut to a camera, Esc or right-click finishes"""
    bl_idname = "cca.director_live"
    bl_label = "Live Director"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.window is not None and len(director.cut_cameras(context.scene)) >= 2

    def invoke(self, context, event):
        scene = context.scene
        st = _st(context)
        self.before = history.capture(scene)
        self.cams = director.cut_cameras(scene)
        if st.director_clear_cuts:
            director.clear_cuts(scene)
        if st.director_clear_shot_markers:
            director.clear_shot_markers(scene)
        first = scene.camera if scene.camera in self.cams else self.cams[0]
        director.add_cut(scene, first, scene.frame_current)
        self.cuts = 1
        self.started_playback = False
        if not context.screen.is_animation_playing:
            bpy.ops.screen.animation_play()
            self.started_playback = True
        names = "  ".join(f"{i + 1}:{c.name[:14]}" for i, c in enumerate(self.cams))
        _status(context, f"LIVE DIRECTOR  {names}   |  Esc / right-click: finish")
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def cut(self, context, index):
        if 0 <= index < len(self.cams):
            director.add_cut(context.scene, self.cams[index], context.scene.frame_current)
            self.cuts += 1
            return True
        return False

    def modal(self, context, event):
        if event.value == 'PRESS' and event.type in _NUMBER_KEYS:
            self.cut(context, _NUMBER_KEYS[event.type])
            return {'RUNNING_MODAL'}
        if event.value == 'PRESS' and event.type in {'ESC', 'RIGHTMOUSE'}:
            return self.finish(context)
        return {'PASS_THROUGH'}

    def finish(self, context):
        if context.screen is not None and context.screen.is_animation_playing:
            bpy.ops.screen.animation_cancel(restore_frame=False)
        _status(context, None)
        history.commit(context.scene, self.before, self.bl_label)
        self.report({'INFO'}, f"Live take finished: {self.cuts} cut(s) on the timeline (markers 'CUT ...').")
        return {'FINISHED'}

    def cancel(self, context):
        _status(context, None)


class CCA_OT_cut_here(bpy.types.Operator):
    """Cut to the given camera at the current frame (same as a live cut)"""
    bl_idname = "cca.cut_here"
    bl_label = "Cut Here"
    bl_options = {'REGISTER', 'UNDO'}

    camera_name: bpy.props.StringProperty()

    def execute(self, context):
        cam = context.scene.objects.get(self.camera_name)
        if cam is None or cam.type != 'CAMERA':
            self.report({'ERROR'}, "Camera not found.")
            return {'CANCELLED'}
        director.add_cut(context.scene, cam, context.scene.frame_current)
        return {'FINISHED'}


class CCA_OT_cuts_clear(bpy.types.Operator):
    """Remove the live / music cut markers (only markers named 'CUT ...')"""
    bl_idname = "cca.cuts_clear"
    bl_label = "Clear Cuts"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        n = director.clear_cuts(context.scene)
        self.report({'INFO'}, f"Removed {n} cut marker(s).")
        return {'FINISHED'}


class CCA_OT_cuts_to_shots(bpy.types.Operator):
    """Append one shot per cut to the shot list"""
    bl_idname = "cca.cuts_to_shots"
    bl_label = "Cuts to Shots"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(director.cut_markers(context.scene))

    def execute(self, context):
        n = director.cuts_to_shots(context.scene)
        self.report({'INFO'}, f"Added {n} shot(s) from the cuts.")
        return {'FINISHED'}


class CCA_OT_beat_cuts(bpy.types.Operator):
    """Detect the beat of a music file and cut between the cameras on the beat"""
    bl_idname = "cca.beat_cuts"
    bl_label = "Cut to the Beat"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        st = _st(context)
        if not st.beat_file:
            self.report({'ERROR'}, "Choose a music file first.")
            return {'CANCELLED'}
        try:
            samples, rate = director.load_audio(st.beat_file)
            bpm, beats = director.analyse_beats(samples, rate)
            fps = scene.render.fps / scene.render.fps_base
            frames = director.beat_cut_frames(beats, fps, st.beat_start_frame, int(st.beat_every), st.beat_offset)
            cams = director.all_cut_cameras(scene)
            n = director.apply_beat_cuts(scene, frames, cams)
        except director.BeatError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        st.beat_bpm = bpm
        st.beat_count = len(beats)
        if st.beat_set_range:
            scene.frame_start = st.beat_start_frame
            scene.frame_end = st.beat_start_frame + director.music_length_frames(samples, rate, fps) - 1
        if st.beat_add_sound:
            try:
                director.add_sound_strip(scene, st.beat_file, st.beat_start_frame)
            except (RuntimeError, AttributeError, TypeError) as exc:
                self.report({'WARNING'}, f"Music could not be added to the sequencer: {exc}")
        self.report({'INFO'}, f"{bpm:.1f} BPM, {len(beats)} beats: {n} cut(s) across {len(cams)} camera(s).")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Curve path / A->B / collision / spin
# ---------------------------------------------------------------------------

class CCA_OT_path_create(_NeedsRig, bpy.types.Operator):
    """Create an editable curve that starts at the camera and arcs around the subject"""
    bl_idname = "cca.path_create"
    bl_label = "New Path Curve"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = _st(context)
        try:
            info = analysis.analyze_or_cached(context, st)
            obj = cpaths.create_path_curve(context, context.scene.camera, info)
        except (analysis.AnalysisError, cpaths.PathError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        st.path_curve = obj
        self.report({'INFO'}, f"Created '{obj.name}'. Edit it (Tab), then press 'Follow Curve'.")
        return {'FINISHED'}


class CCA_OT_path_apply(_NeedsRig, bpy.types.Operator):
    """Move the camera along the chosen curve while it keeps looking at the subject"""
    bl_idname = "cca.path_apply"
    bl_label = "Follow Curve"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = _st(context)
        try:
            start, end, length = cpaths.apply_curve_path(context, context.scene.camera, st.path_curve, st)
        except cpaths.PathError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, f"Curve path: frames {start}-{end}, {length:.3g} m.")
        return {'FINISHED'}


class CCA_OT_pose_set(_NeedsRig, bpy.types.Operator):
    """Store the current camera position, aim, lens and roll as pose A or B"""
    bl_idname = "cca.pose_set"
    bl_label = "Set Pose"
    bl_options = {'REGISTER', 'UNDO'}

    slot: bpy.props.EnumProperty(items=[('a', "A", ""), ('b', "B", "")])

    def execute(self, context):
        context.view_layer.update()
        cpaths.store_pose(_st(context), self.slot, cpaths.capture_pose(context.scene.camera))
        self.report({'INFO'}, f"Pose {self.slot.upper()} stored.")
        return {'FINISHED'}


class CCA_OT_pose_go(_NeedsRig, bpy.types.Operator):
    """Move the camera to the stored pose (to check or adjust it)"""
    bl_idname = "cca.pose_go"
    bl_label = "Go to Pose"
    bl_options = {'REGISTER', 'UNDO'}

    slot: bpy.props.EnumProperty(items=[('a', "A", ""), ('b', "B", "")])

    def execute(self, context):
        pose = cpaths.stored_pose(_st(context), self.slot)
        if pose is None:
            self.report({'ERROR'}, f"Pose {self.slot.upper()} is not set.")
            return {'CANCELLED'}
        cpaths.go_to_pose(context, context.scene.camera, pose)
        return {'FINISHED'}


class CCA_OT_pose_apply(_NeedsRig, bpy.types.Operator):
    """Animate the camera from pose A to pose B with the easing from the Animation panel"""
    bl_idname = "cca.pose_apply"
    bl_label = "Animate A → B"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            start, end = cpaths.apply_ab(context, context.scene.camera, _st(context))
        except cpaths.PathError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, f"A → B: frames {start}-{end}.")
        return {'FINISHED'}


class CCA_OT_collision_guard(_NeedsRig, bpy.types.Operator):
    """Check every frame for walls between subject and camera and move the camera in front of them"""
    bl_idname = "cca.collision_guard"
    bl_label = "Avoid Walls"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        st = _st(context)
        try:
            info = analysis.analyze_or_cached(context, st)
            names = list(info.objects)
        except analysis.AnalysisError:
            names = []
        checked, fixed, impossible = cpaths.collision_guard(
            context, scene.camera, names, scene.frame_start, scene.frame_end, st.collision_clearance,
            st.collision_step, st.collision_keep_framing)
        if fixed == 0:
            self.report({'INFO'}, f"No obstruction in {checked} checked frame(s); nothing changed.")
        elif impossible:
            self.report({'WARNING'}, f"Camera moved in front of walls on {fixed} frame(s); "
                                     f"{impossible} frame(s) are blocked even right next to the subject.")
        else:
            self.report({'INFO'}, f"Camera moved in front of walls on {fixed} of {checked} frame(s).")
        return {'FINISHED'}


class CCA_OT_collision_clear(_NeedsRig, bpy.types.Operator):
    """Remove the wall-avoidance keys from the camera"""
    bl_idname = "cca.collision_clear"
    bl_label = "Clear Wall Avoidance"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        removed = cpaths.clear_guard(context.scene.camera)
        self.report({'INFO'}, "Wall avoidance removed." if removed else "There was no wall avoidance to remove.")
        return {'FINISHED'}


class CCA_OT_spin_create(_NeedsRig, bpy.types.Operator):
    """Make a 360° spin: one frame per angle (24/36/72), optionally with the studio turning along"""
    bl_idname = "cca.spin_create"
    bl_label = "Create 360° Spin"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        st = _st(context)
        try:
            info = analysis.analyze_or_cached(context, st)
            step, moved = cpaths.create_spin(context, context.scene.camera, info, int(st.spin_frames),
                                             st.spin_start, st.spin_follow_studio)
        except (analysis.AnalysisError, cpaths.PathError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        extra = f", {moved} studio object(s) turn along" if moved else ""
        self.report({'INFO'}, f"360° spin: {st.spin_frames} frames ({360 / int(st.spin_frames):g}° steps){extra}.")
        return {'FINISHED'}


class CCA_OT_spin_render(_NeedsRig, bpy.types.Operator):
    """Create the 360° spin and render it as numbered PNG images"""
    bl_idname = "cca.spin_render"
    bl_label = "Render 360° Images"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return _NeedsRig.poll(context) and render_jobs.queue_status() is None

    def execute(self, context):
        st = _st(context)
        cam = context.scene.camera
        if cam.get("cca_movement") != "SPIN_360":
            bpy.ops.cca.spin_create()
        info = analysis.cached(context)
        label = (info.primary if info is not None and info.primary else cam.name)
        steps = render_jobs.spin_steps(context.scene, st, cam, st.spin_start, int(st.spin_frames), label)
        try:
            return _run_steps(self, context, steps, False)
        except (render_jobs.RenderJobError, RuntimeError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}


class CCA_OT_spin_remove(bpy.types.Operator):
    """Remove the 360° spin (the studio is released in place)"""
    bl_idname = "cca.spin_remove"
    bl_label = "Remove Spin"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        n = cpaths.remove_spin(context, context.scene.camera)
        self.report({'INFO'}, "Spin removed." if n or context.scene.camera else "No spin found.")
        return {'FINISHED'}


classes = (
    CCA_OT_backdrop_add, CCA_OT_backdrop_remove,
    CCA_OT_render_shots, CCA_OT_render_stop, CCA_OT_storyboard, CCA_OT_open_export_folder,
    CCA_OT_director_live, CCA_OT_cut_here, CCA_OT_cuts_clear, CCA_OT_cuts_to_shots, CCA_OT_beat_cuts,
    CCA_OT_path_create, CCA_OT_path_apply, CCA_OT_pose_set, CCA_OT_pose_go, CCA_OT_pose_apply,
    CCA_OT_collision_guard, CCA_OT_collision_clear,
    CCA_OT_spin_create, CCA_OT_spin_render, CCA_OT_spin_remove,
)
