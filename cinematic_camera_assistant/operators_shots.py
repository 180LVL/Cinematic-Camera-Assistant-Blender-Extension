"""Shot Manager: shot list, timeline markers, camera switching and preview."""

import bpy

from .core import rig as rigmod, scene_org, compat
from .core.presets_data import SHOTS

MARKER_PREFIX = "CCA "


def _shot_type(cam):
    meta = rigmod.read_meta(cam)
    if meta and meta.get("shot") in SHOTS:
        t = SHOTS[meta["shot"]]["name"]
        if meta.get("label"):
            t += f" ({meta['label']})"
        return t
    return "Custom"


def add_or_update_shot(scene, cam, start, end, name=None):
    for shot in scene.cca_shots:
        if shot.camera == cam:
            shot.frame_start, shot.frame_end = start, end
            return shot
    shot = scene.cca_shots.add()
    shot.name = name or cam.name.replace("CAM_", "")
    shot.camera = cam
    shot.shot_type = _shot_type(cam)
    shot.frame_start, shot.frame_end = start, max(start, end)
    mv = cam.get("cca_movement")
    if mv:
        shot.animation_profile = mv.replace("_", " ").title()
    return shot


def rebuild_markers(scene):
    """Replace only the add-on's markers (prefixed 'CCA ') with one per shot."""
    for m in list(scene.timeline_markers):
        if m.name.startswith(MARKER_PREFIX):
            scene.timeline_markers.remove(m)
    n = 0
    for i, shot in enumerate(scene.cca_shots):
        if shot.camera is None:
            continue
        m = scene.timeline_markers.new(f"{MARKER_PREFIX}{i + 1:02d} {shot.name}"[:63], frame=shot.frame_start)
        m.camera = shot.camera
        n += 1
    return n


def _selected(context):
    scene = context.scene
    i = scene.cca.shot_index
    if 0 <= i < len(scene.cca_shots):
        return scene.cca_shots[i]
    return None


class _ShotSelected:
    @classmethod
    def poll(cls, context):
        return _selected(context) is not None


class CCA_OT_shot_add(bpy.types.Operator):
    """Create a shot from the active scene camera"""
    bl_idname = "cca.shot_add"
    bl_label = "Create Shot"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.scene.camera is not None

    def execute(self, context):
        scene = context.scene
        cam = scene.camera
        last = max((s.frame_end for s in scene.cca_shots), default=scene.frame_start - 1)
        shot = add_or_update_shot(scene, cam, last + 1, last + 72) if all(
            s.camera != cam for s in scene.cca_shots) else None
        if shot is None:
            self.report({'INFO'}, f"'{cam.name}' already has a shot.")
            return {'CANCELLED'}
        scene.cca.shot_index = len(scene.cca_shots) - 1
        return {'FINISHED'}


class CCA_OT_shot_duplicate(_ShotSelected, bpy.types.Operator):
    """Duplicate the selected shot together with a copy of its camera (same rig parent)"""
    bl_idname = "cca.shot_duplicate"
    bl_label = "Duplicate Shot"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        src = _selected(context)
        cam = src.camera
        new_cam = None
        if cam is not None and rigmod.parts_for_camera(cam) is not None:
            new_cam = rigmod.duplicate_rig(context, cam)
        elif cam is not None:
            new_cam = cam.copy()
            new_cam.data = cam.data.copy()
            new_cam.name = scene_org.unique_name(cam.name)
            for coll in cam.users_collection:
                coll.objects.link(new_cam)
            ad = new_cam.animation_data
            if ad is not None and ad.action is not None:     # independent of the original
                ad.action = ad.action.copy()
            new_cam["cca_duplicate_of"] = cam.name
            scene_org.tag(new_cam, 'SHOT_CAMERA')            # the copy is ours: reset removes it
        shot = scene.cca_shots.add()
        for attr in ("shot_type", "frame_start", "frame_end", "animation_profile", "notes"):
            setattr(shot, attr, getattr(src, attr))
        shot.name = src.name + " copy"
        shot.camera = new_cam
        scene.cca_shots.move(len(scene.cca_shots) - 1, scene.cca.shot_index + 1)
        scene.cca.shot_index += 1
        return {'FINISHED'}


class CCA_OT_shot_rename(_ShotSelected, bpy.types.Operator):
    """Rename the selected shot"""
    bl_idname = "cca.shot_rename"
    bl_label = "Rename Shot"
    bl_options = {'REGISTER', 'UNDO'}

    new_name: bpy.props.StringProperty(name="Name")

    def invoke(self, context, event):
        self.new_name = _selected(context).name
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        if not self.new_name.strip():
            self.report({'ERROR'}, "Name cannot be empty.")
            return {'CANCELLED'}
        _selected(context).name = self.new_name.strip()
        return {'FINISHED'}


class CCA_OT_shot_delete(_ShotSelected, bpy.types.Operator):
    """Delete the selected shot (optionally also its Cinematic camera rig)"""
    bl_idname = "cca.shot_delete"
    bl_label = "Delete Shot"
    bl_options = {'REGISTER', 'UNDO'}

    delete_camera: bpy.props.BoolProperty(name="Also Delete Camera Rig", default=False,
                                          description="Only cameras created by this add-on can be deleted")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        scene = context.scene
        shot = _selected(context)
        cam = shot.camera
        scene.cca_shots.remove(scene.cca.shot_index)
        scene.cca.shot_index = max(0, scene.cca.shot_index - 1)
        if self.delete_camera and cam is not None:
            ours = rigmod.is_cca_camera(cam) or bool(cam.get("cca_duplicate_of"))
            if ours and scene.camera == cam:
                scene.camera = None
            if rigmod.is_cca_camera(cam):
                rigmod.delete_rig(cam)
            elif cam.get("cca_duplicate_of"):
                scene_org.remove_object_safely(cam)
            else:
                self.report({'WARNING'}, "Camera was not created by the add-on and was kept.")
        return {'FINISHED'}


class CCA_OT_shot_move(_ShotSelected, bpy.types.Operator):
    """Reorder the selected shot"""
    bl_idname = "cca.shot_move"
    bl_label = "Move Shot"
    bl_options = {'REGISTER', 'UNDO'}

    direction: bpy.props.EnumProperty(items=[('UP', "Up", ""), ('DOWN', "Down", "")])

    def execute(self, context):
        scene = context.scene
        i = scene.cca.shot_index
        j = i - 1 if self.direction == 'UP' else i + 1
        if 0 <= j < len(scene.cca_shots):
            scene.cca_shots.move(i, j)
            scene.cca.shot_index = j
        return {'FINISHED'}


class CCA_OT_shot_activate(_ShotSelected, bpy.types.Operator):
    """Make the selected shot's camera the active scene camera"""
    bl_idname = "cca.shot_activate"
    bl_label = "Switch Active Camera"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        shot = _selected(context)
        if shot.camera is None:
            self.report({'ERROR'}, "This shot has no camera.")
            return {'CANCELLED'}
        from .operators_camera import look_through
        look_through(context, shot.camera)
        return {'FINISHED'}


class CCA_OT_shot_preview(_ShotSelected, bpy.types.Operator):
    """Preview the shot: its camera, its frame range as preview range, camera view"""
    bl_idname = "cca.shot_preview"
    bl_label = "Preview Shot"
    bl_options = {'REGISTER', 'UNDO'}

    play: bpy.props.BoolProperty(name="Play", default=False)

    def execute(self, context):
        scene = context.scene
        shot = _selected(context)
        if shot.camera is None:
            self.report({'ERROR'}, "This shot has no camera.")
            return {'CANCELLED'}
        from .operators_camera import look_through
        look_through(context, shot.camera)
        scene.use_preview_range = True
        scene.frame_preview_start = shot.frame_start
        scene.frame_preview_end = shot.frame_end
        scene.frame_set(shot.frame_start)
        if self.play and not bpy.app.background:
            win, area, region, _sp = compat.find_view3d(context)
            if area is not None:
                with context.temp_override(window=win, area=area, region=region):
                    bpy.ops.screen.animation_play()
        return {'FINISHED'}


class CCA_OT_shot_clear_preview(bpy.types.Operator):
    """Turn off the preview frame range"""
    bl_idname = "cca.shot_clear_preview"
    bl_label = "Clear Preview Range"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        context.scene.use_preview_range = False
        return {'FINISHED'}


class CCA_OT_shot_sequence(bpy.types.Operator):
    """Lay the shots end to end in list order, set the scene range and create camera-switch markers"""
    bl_idname = "cca.shot_sequence"
    bl_label = "Generate Shot Sequence"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return len(context.scene.cca_shots) > 0

    def execute(self, context):
        scene = context.scene
        cur = scene.frame_start
        for shot in scene.cca_shots:
            length = max(1, shot.frame_end - shot.frame_start + 1)
            shot.frame_start = cur
            shot.frame_end = cur + length - 1
            cur += length
        scene.frame_end = cur - 1
        n = rebuild_markers(scene)
        self.report({'INFO'}, f"Sequence of {len(scene.cca_shots)} shots, {n} camera markers, "
                              f"frames {scene.frame_start}-{scene.frame_end}.")
        return {'FINISHED'}


class CCA_OT_shot_markers(bpy.types.Operator):
    """Create camera-binding timeline markers for every shot (your own markers are kept)"""
    bl_idname = "cca.shot_markers"
    bl_label = "Create Timeline Markers"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return len(context.scene.cca_shots) > 0

    def execute(self, context):
        n = rebuild_markers(context.scene)
        self.report({'INFO'}, f"{n} camera markers created.")
        return {'FINISHED'}


class CCA_OT_shot_save_preset(_ShotSelected, bpy.types.Operator):
    """Save the selected shot's camera settings as a preset in the user library"""
    bl_idname = "cca.shot_save_preset"
    bl_label = "Save Shot Preset"
    bl_options = {'REGISTER'}

    name: bpy.props.StringProperty(name="Preset Name")
    overwrite: bpy.props.BoolProperty(name="Overwrite Existing", default=False)

    def invoke(self, context, event):
        self.name = _selected(context).name
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        from .core import production_io
        st = context.scene.cca
        shot = _selected(context)
        cam = shot.camera
        meta = rigmod.read_meta(cam) if cam else None
        # copy the shot's real values into the panel settings, then snapshot
        if meta and meta.get("shot") in SHOTS:
            cat = SHOTS[meta["shot"]]["category"]
            st.shot_category = cat
            setattr(st, {"PRODUCT": "shot_product", "FILM": "shot_film", "HERO": "shot_hero"}[cat], meta["shot"])
        if cam is not None:
            st.use_custom_lens = True
            st.custom_lens = cam.data.lens
            st.f_stop = cam.data.dof.aperture_fstop
        try:
            path = production_io.save_preset(self.name, "SHOT", st, overwrite=self.overwrite)
        except FileExistsError:
            self.report({'ERROR'}, f"Preset '{self.name}' exists. Enable 'Overwrite Existing' to replace it.")
            return {'CANCELLED'}
        bpy.ops.cca.preset_refresh()
        self.report({'INFO'}, f"Saved preset to {path}")
        return {'FINISHED'}


class CCA_UL_shots(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        status_icon = item.bl_rna.properties['render_status'].enum_items[item.render_status].icon
        row = layout.row(align=True)
        is_active = item.camera is not None and context.scene.camera == item.camera
        row.label(text="", icon='VIEW_CAMERA' if is_active else 'CAMERA_DATA')
        row.prop(item, "name", text="", emboss=False)
        if item.camera is not None and item.camera.type == 'CAMERA':
            row.label(text=f"{item.camera.data.lens:.0f}mm")
        row.label(text=f"{item.frame_start}-{item.frame_end}")
        row.label(text="", icon=status_icon)


classes = (
    CCA_OT_shot_add, CCA_OT_shot_duplicate, CCA_OT_shot_rename, CCA_OT_shot_delete, CCA_OT_shot_move,
    CCA_OT_shot_activate, CCA_OT_shot_preview, CCA_OT_shot_clear_preview, CCA_OT_shot_sequence,
    CCA_OT_shot_markers, CCA_OT_shot_save_preset, CCA_UL_shots,
)
