"""Phase 4/5 operators: preset library, output formats, exports and the
Cinematic Studio workspace."""

import os

import bpy
from bpy_extras.io_utils import ExportHelper, ImportHelper

from .core import production_io as pio, rig as rigmod, compat
from .core.presets_data import BUILTIN_LIBRARY


def settings(context):
    return context.scene.cca


def _selected_preset(context):
    st = settings(context)
    if 0 <= st.preset_index < len(st.presets):
        return st.presets[st.preset_index]
    return None


def refresh_presets(st):
    st.presets.clear()
    for name, entry in BUILTIN_LIBRARY.items():
        p = st.presets.add()
        p.name, p.file_stem, p.category, p.builtin = name, name, entry["category"], True
    for name, cat, stem in pio.list_user_presets():
        p = st.presets.add()
        p.name, p.file_stem, p.category, p.builtin = name, stem, cat, False
    st.preset_index = min(st.preset_index, max(0, len(st.presets) - 1))


# ---------------------------------------------------------------------------
# Preset library
# ---------------------------------------------------------------------------

class CCA_OT_preset_refresh(bpy.types.Operator):
    """Reload the preset library from disk"""
    bl_idname = "cca.preset_refresh"
    bl_label = "Refresh Presets"

    def execute(self, context):
        refresh_presets(settings(context))
        return {'FINISHED'}


class CCA_OT_preset_save(bpy.types.Operator):
    """Save the current settings as a user preset"""
    bl_idname = "cca.preset_save"
    bl_label = "Save Custom Preset"

    overwrite: bpy.props.BoolProperty(name="Overwrite", default=False, options={'SKIP_SAVE'})

    def invoke(self, context, event):
        st = settings(context)
        if os.path.exists(pio.preset_path(st.preset_new_name)):
            return context.window_manager.invoke_props_dialog(self, title="Preset exists - overwrite?")
        return self.execute(context)

    def draw(self, context):
        self.layout.label(text=f"'{settings(context).preset_new_name}' already exists.", icon='ERROR')
        self.layout.prop(self, "overwrite")

    def execute(self, context):
        st = settings(context)
        name = st.preset_new_name.strip()
        if not name:
            self.report({'ERROR'}, "Enter a preset name.")
            return {'CANCELLED'}
        try:
            path = pio.save_preset(name, st.preset_category or "CUSTOM", st, overwrite=self.overwrite)
        except FileExistsError:
            self.report({'WARNING'}, "Preset not saved (exists, overwrite not confirmed).")
            return {'CANCELLED'}
        refresh_presets(st)
        self.report({'INFO'}, f"Saved '{name}' to {path}")
        return {'FINISHED'}


class CCA_OT_preset_load(bpy.types.Operator):
    """Load the selected preset into the panel settings"""
    bl_idname = "cca.preset_load"
    bl_label = "Load Preset"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _selected_preset(context) is not None

    def execute(self, context):
        st = settings(context)
        p = _selected_preset(context)
        try:
            data = pio.builtin_preset(p.file_stem) if p.builtin else pio.load_preset(p.file_stem)
        except (OSError, ValueError) as exc:
            self.report({'ERROR'}, f"Cannot load preset: {exc}")
            return {'CANCELLED'}
        skipped = pio.apply_data(st, data["data"])
        if skipped:
            self.report({'WARNING'}, f"Ignored invalid/unknown keys: {', '.join(skipped[:8])}")
        self.report({'INFO'}, f"Loaded '{p.name}'. Generate a camera or apply settings to use it.")
        return {'FINISHED'}


class CCA_OT_preset_rename(bpy.types.Operator):
    """Rename the selected user preset"""
    bl_idname = "cca.preset_rename"
    bl_label = "Rename Preset"

    new_name: bpy.props.StringProperty(name="New Name")
    overwrite: bpy.props.BoolProperty(name="Overwrite if Exists", default=False)

    @classmethod
    def poll(cls, context):
        p = _selected_preset(context)
        return p is not None and not p.builtin

    def invoke(self, context, event):
        self.new_name = _selected_preset(context).name
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        p = _selected_preset(context)
        if not self.new_name.strip():
            return {'CANCELLED'}
        try:
            pio.rename_preset(p.file_stem, self.new_name.strip(), overwrite=self.overwrite)
        except FileExistsError:
            self.report({'ERROR'}, "A preset with that name exists. Enable 'Overwrite if Exists'.")
            return {'CANCELLED'}
        except (OSError, ValueError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        refresh_presets(settings(context))
        return {'FINISHED'}


class CCA_OT_preset_duplicate(bpy.types.Operator):
    """Duplicate the selected preset (built-in presets become editable user copies)"""
    bl_idname = "cca.preset_duplicate"
    bl_label = "Duplicate Preset"

    new_name: bpy.props.StringProperty(name="New Name")
    overwrite: bpy.props.BoolProperty(name="Overwrite if Exists", default=False)

    @classmethod
    def poll(cls, context):
        return _selected_preset(context) is not None

    def invoke(self, context, event):
        self.new_name = _selected_preset(context).name + " Copy"
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        p = _selected_preset(context)
        try:
            pio.duplicate_preset(p.file_stem, self.new_name.strip(), builtin=p.builtin, overwrite=self.overwrite)
        except FileExistsError:
            self.report({'ERROR'}, "A preset with that name exists. Enable 'Overwrite if Exists'.")
            return {'CANCELLED'}
        except (OSError, ValueError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        refresh_presets(settings(context))
        return {'FINISHED'}


class CCA_OT_preset_delete(bpy.types.Operator):
    """Delete the selected user preset file"""
    bl_idname = "cca.preset_delete"
    bl_label = "Delete Preset"

    @classmethod
    def poll(cls, context):
        p = _selected_preset(context)
        return p is not None and not p.builtin

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        p = _selected_preset(context)
        pio.delete_preset(p.file_stem)
        refresh_presets(settings(context))
        return {'FINISHED'}


class CCA_OT_preset_import(bpy.types.Operator, ImportHelper):
    """Import a preset JSON file (validated; existing presets are not overwritten unless asked)"""
    bl_idname = "cca.preset_import"
    bl_label = "Import Preset"

    filename_ext = ".json"
    filter_glob: bpy.props.StringProperty(default="*.json", options={'HIDDEN'})
    overwrite: bpy.props.BoolProperty(name="Overwrite Existing", default=False)

    def execute(self, context):
        try:
            name, unknown = pio.import_preset(self.filepath, overwrite=self.overwrite)
        except FileExistsError as exc:
            self.report({'ERROR'}, f"Preset '{exc}' already exists. Enable 'Overwrite Existing'.")
            return {'CANCELLED'}
        except (OSError, ValueError) as exc:
            self.report({'ERROR'}, f"Invalid preset file: {exc}")
            return {'CANCELLED'}
        refresh_presets(settings(context))
        if unknown:
            self.report({'WARNING'}, f"Unknown keys will be ignored when loading: {', '.join(unknown[:8])}")
        self.report({'INFO'}, f"Imported '{name}'.")
        return {'FINISHED'}


class CCA_OT_preset_export(bpy.types.Operator, ExportHelper):
    """Export the selected preset to a JSON file"""
    bl_idname = "cca.preset_export"
    bl_label = "Export Preset"

    filename_ext = ".json"
    filter_glob: bpy.props.StringProperty(default="*.json", options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return _selected_preset(context) is not None

    def invoke(self, context, event):
        self.filepath = pio.safe_filename(_selected_preset(context).name) + ".json"
        return super().invoke(context, event)

    def execute(self, context):
        p = _selected_preset(context)
        try:
            path = pio.export_preset(p.file_stem, self.filepath, builtin=p.builtin)
        except (OSError, ValueError, pio.ExportError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, f"Preset written to {path}")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

class CCA_OT_apply_output(bpy.types.Operator):
    """Set the render resolution (and optionally frame rate) - other render settings are preserved"""
    bl_idname = "cca.apply_output"
    bl_label = "Apply Output Format"
    bl_options = {'REGISTER', 'UNDO'}

    reframe: bpy.props.BoolProperty(name="Reframe Cinematic Cameras", default=True,
                                    description="Re-solve generated cameras for the new aspect ratio")

    def execute(self, context):
        st = settings(context)
        res = pio.apply_output_preset(context.scene, st)
        n = 0
        if self.reframe:
            from . import operators_camera
            for obj in context.scene.objects:
                if rigmod.is_cca_camera(obj) and rigmod.read_meta(obj) and rigmod.read_meta(obj).get("params"):
                    try:
                        operators_camera.reframe_from_settings(context, obj, st, use_current_shot=True)
                        n += 1
                    except RuntimeError:
                        pass
        self.report({'INFO'}, f"Output set to {res}" + (f"; reframed {n} camera(s)." if n else "."))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def _scope_cameras(context, st):
    scene = context.scene
    if st.export_scope == 'ACTIVE':
        return [scene.camera] if scene.camera else []
    if st.export_scope == 'SHOTS':
        return [s.camera for s in scene.cca_shots if s.camera is not None]
    return pio.cca_cameras(scene)


class CCA_OT_export_fbx(bpy.types.Operator):
    """Export cameras to FBX using Blender's FBX exporter (file existence is verified)"""
    bl_idname = "cca.export_fbx"
    bl_label = "Export FBX"
    bl_options = {'REGISTER'}

    mode: bpy.props.EnumProperty(items=[
        ('CAMERAS', "Cameras", "Camera objects only (baked world animation)"),
        ('ANIMATION', "Camera Animation", "Active camera with baked animation"),
        ('RIG', "Camera Rig", "Cameras with their rig controls and targets"),
    ], default='CAMERAS')
    filepath: bpy.props.StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE'})

    def execute(self, context):
        st = settings(context)
        scene = context.scene
        if self.mode == 'ANIMATION':
            cams = [scene.camera] if scene.camera else []
        else:
            cams = _scope_cameras(context, st)
        if not cams:
            self.report({'ERROR'}, "No cameras to export.")
            return {'CANCELLED'}
        objs = pio.rig_objects(scene, cams) if self.mode == 'RIG' else cams
        types = {'CAMERA', 'EMPTY'} if self.mode == 'RIG' else {'CAMERA'}
        path = self.filepath or os.path.join(
            pio.export_dir(st), pio.safe_filename(f"{scene.name}_{self.mode.lower()}") + ".fbx")
        try:
            path, skipped = pio.export_fbx(context, path, objs, bake=True, object_types=types)
        except (pio.ExportError, OSError, RuntimeError) as exc:
            self.report({'ERROR'}, f"FBX export failed: {exc}")
            return {'CANCELLED'}
        if skipped:
            self.report({'WARNING'}, f"Skipped hidden objects: {', '.join(skipped[:6])}")
        self.report({'INFO'}, f"FBX written: {path} ({os.path.getsize(path) // 1024} KB)")
        return {'FINISHED'}


class CCA_OT_export_metadata(bpy.types.Operator):
    """Write the shot list with camera, lens, focus and frame data as JSON"""
    bl_idname = "cca.export_metadata"
    bl_label = "Export Shot Metadata"
    bl_options = {'REGISTER'}

    def execute(self, context):
        st = settings(context)
        scene = context.scene
        if len(scene.cca_shots) == 0:
            self.report({'ERROR'}, "The Shot Manager is empty.")
            return {'CANCELLED'}
        path = os.path.join(pio.export_dir(st), pio.safe_filename(f"{scene.name}_shots") + ".json")
        try:
            pio.write_json(path, pio.shot_metadata(scene))
        except (OSError, pio.ExportError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, f"Shot metadata written: {path}")
        return {'FINISHED'}


class CCA_OT_export_presets(bpy.types.Operator):
    """Copy all user presets and the current settings into the export folder"""
    bl_idname = "cca.export_presets"
    bl_label = "Export Production Presets"
    bl_options = {'REGISTER'}

    def execute(self, context):
        st = settings(context)
        folder = os.path.join(pio.export_dir(st), "presets")
        os.makedirs(folder, exist_ok=True)
        written = []
        try:
            for name, _cat, stem in pio.list_user_presets():
                written.append(pio.export_preset(stem, os.path.join(folder, stem + ".json")))
            current = {"format": pio.PRESET_FORMAT, "version": pio.PRESET_VERSION,
                       "name": f"{context.scene.name} Current Settings", "category": "CUSTOM",
                       "data": pio.snapshot(st)}
            written.append(pio.write_json(os.path.join(folder, "current_settings.json"), current))
        except (OSError, ValueError, pio.ExportError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, f"{len(written)} preset file(s) written to {folder}")
        return {'FINISHED'}


class CCA_OT_save_project(bpy.types.Operator):
    """Save the .blend file (or a copy into the export folder)"""
    bl_idname = "cca.save_project"
    bl_label = "Save Blender Project"
    bl_options = {'REGISTER'}

    copy_to_export: bpy.props.BoolProperty(name="Save Copy to Export Folder", default=False)

    def execute(self, context):
        st = settings(context)
        if self.copy_to_export:
            base = os.path.splitext(os.path.basename(bpy.data.filepath))[0] if bpy.data.filepath else "untitled"
            path = os.path.join(pio.export_dir(st), pio.safe_filename(base + "_production") + ".blend")
            res = bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
        else:
            if not bpy.data.filepath:
                self.report({'ERROR'}, "The project has never been saved. Use File > Save As first, "
                                       "or 'Save Copy to Export Folder'.")
                return {'CANCELLED'}
            path = bpy.data.filepath
            res = bpy.ops.wm.save_mainfile()
        if 'FINISHED' not in res or not os.path.isfile(path):
            self.report({'ERROR'}, f"Saving failed: {path}")
            return {'CANCELLED'}
        self.report({'INFO'}, f"Saved {path}")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Workspace
# ---------------------------------------------------------------------------

WORKSPACE_NAME = "Cinematic Studio"


class CCA_OT_create_workspace(bpy.types.Operator):
    """Create (or switch to) the Cinematic Studio workspace: viewport, camera preview, timeline and tools"""
    bl_idname = "cca.create_workspace"
    bl_label = "Open Cinematic Studio Workspace"

    @classmethod
    def poll(cls, context):
        return context.window is not None

    def execute(self, context):
        win = context.window
        ws = bpy.data.workspaces.get(WORKSPACE_NAME)
        if ws is not None:
            win.workspace = ws
            self.report({'INFO'}, "Switched to the Cinematic Studio workspace.")
            return {'FINISHED'}
        return self._build(context)

    def _build(self, context):
        win = context.window
        before = set(bpy.data.workspaces[:])
        with context.temp_override(window=win):
            bpy.ops.workspace.duplicate()
        created = [w for w in bpy.data.workspaces if w not in before]
        if not created:
            self.report({'ERROR'}, "Could not duplicate the current workspace.")
            return {'CANCELLED'}
        # Rename and activate the *copy*; the user's original workspace is never modified.
        ws = created[0]
        ws.name = WORKSPACE_NAME
        win.workspace = ws
        windows = list(context.window_manager.windows)
        win_index = windows.index(win) if win in windows else 0
        state = {"tries": 0}

        def finish():
            wm = bpy.context.window_manager
            if wm is None or win_index >= len(wm.windows):
                return None
            w = wm.windows[win_index]
            if w.workspace is None or w.workspace.name != WORKSPACE_NAME:
                state["tries"] += 1
                return 0.05 if state["tries"] < 60 else None  # workspace switching is deferred
            try:
                _layout_studio(w, bpy.context.scene)
            except Exception as exc:  # layout is cosmetic; never raise from a timer
                print(f"Cinematic Camera Assistant: studio layout skipped ({exc})")
            return None

        if win.workspace is not None and win.workspace.name == WORKSPACE_NAME:
            finish()
        else:
            bpy.app.timers.register(finish, first_interval=0.05)
        self.report({'INFO'}, "Cinematic Studio workspace created. Open the 'Cinematic Cam' sidebar tab (N).")
        return {'FINISHED'}


def _layout_studio(win, scene):
    """Arrange the (already active) Cinematic Studio screen: main viewport + camera preview + timeline."""
    screen = win.screen
    areas = sorted(screen.areas, key=lambda a: a.width * a.height, reverse=True)
    main = next((a for a in areas if a.type == 'VIEW_3D'), areas[0])
    main.type = 'VIEW_3D'
    others = [a for a in screen.areas if a != main]
    timeline = next((a for a in others if a.type in {'DOPESHEET_EDITOR', 'TIMELINE'}), None)
    if timeline is not None:
        timeline.ui_type = 'TIMELINE'
    props = next((a for a in others if a.type == 'PROPERTIES'), None)
    outliner = next((a for a in others if a.type == 'OUTLINER'), None)

    region = next((r for r in main.regions if r.type == 'WINDOW'), None)
    before = set(screen.areas[:])
    with bpy.context.temp_override(window=win, screen=screen, area=main, region=region):
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.68)
    new = [a for a in screen.areas if a not in before]
    if new:
        preview = new[0]
        if preview.x < main.x:
            preview, main = main, preview
        preview.type = 'VIEW_3D'
        sp = preview.spaces.active
        sp.region_3d.view_perspective = 'CAMERA'
        sp.show_region_ui = False
        sp.show_region_toolbar = False
        sp.overlay.show_overlays = True
        sp.shading.type = 'MATERIAL'
        if hasattr(sp, "show_gizmo"):
            sp.show_gizmo = False
    main.spaces.active.show_region_ui = True
    if outliner is not None:
        outliner.ui_type = 'OUTLINER'
    if props is not None:
        props.spaces.active.context = 'DATA' if scene.camera else 'OBJECT'


classes = (
    CCA_OT_preset_refresh, CCA_OT_preset_save, CCA_OT_preset_load, CCA_OT_preset_rename,
    CCA_OT_preset_duplicate, CCA_OT_preset_delete, CCA_OT_preset_import, CCA_OT_preset_export,
    CCA_OT_apply_output, CCA_OT_export_fbx, CCA_OT_export_metadata, CCA_OT_export_presets,
    CCA_OT_save_project, CCA_OT_create_workspace,
)
