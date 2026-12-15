"""Sidebar dashboard (View3D > Sidebar > Cinematic Cam).

One dashboard panel with a section switcher, and context-sensitive panels per
section. Controls that need a camera / rig / analysed subject are disabled or
replaced by guidance when that context is missing.
"""

import math

import bpy
from bpy.app.translations import pgettext_iface as iface_

from .core import rig as rigmod, focus, compositor, composition, shake as shakemod, backdrop as backdropmod
from .core import render_jobs, director, history, studio_extras as sx, scene_org
from .core.presets_data import SHOTS, CAMERA_BODIES, COMMERCIAL_STYLES, PLATFORMS

CATEGORY = "Cinematic Cam"


def _st(context):
    return context.scene.cca


def _cam(context):
    cam = context.scene.camera
    return cam if cam is not None and cam.type == 'CAMERA' else None


def _header(layout, text, icon):
    row = layout.row()
    row.label(text=text, icon=icon)


def _chars_per_line(context, indent=1):
    """How many characters fit on one label line in the current region."""
    region = getattr(context, "region", None)
    width = region.width if region is not None and region.width > 1 else 300
    scale = context.preferences.system.ui_scale if context.preferences else 1.0
    usable = width - (28 + 22 * indent) * scale
    return max(14, int(usable / (6.3 * scale)))


def _wrap(layout, context, text, icon='NONE', indent=1):
    """Draw text as wrapped labels so nothing is cut off in a narrow sidebar."""
    import textwrap
    col = layout.column(align=True)
    col.scale_y = 0.8
    first = True
    width = _chars_per_line(context, indent + (icon != 'NONE'))
    for para in iface_(text).split("\n"):
        for line in textwrap.wrap(para, width) or [""]:
            col.label(text=line, icon=icon if first and icon != 'NONE' else ('BLANK1' if icon != 'NONE' else 'NONE'),
                      translate=False)
            first = False
    return col


def _hint(layout, text, icon='INFO', context=None):
    box = layout.box()
    if context is not None:
        _wrap(box, context, text, icon, indent=2)
        return
    col = box.column(align=True)
    col.scale_y = 0.85
    first = True
    for line in iface_(text).split("\n"):
        col.label(text=line, icon=icon if first else 'BLANK1', translate=False)
        first = False


def _camera_status(layout, context):
    cam = _cam(context)
    box = layout.box()
    row = box.row(align=True)
    if cam is None:
        row.label(text="No active camera", icon='ERROR')
        return
    is_rig = rigmod.is_cca_camera(cam)
    row.label(text=cam.name, icon='VIEW_CAMERA' if is_rig else 'CAMERA_DATA')
    row.label(text=f"{cam.data.lens:.0f} mm")
    if not is_rig:
        box.operator("cca.convert_camera", icon='CON_CAMERASOLVER')


def _subject_status(layout, context):
    a = _st(context).analysis
    box = layout.box()
    if not a.valid:
        box.label(text="Subject not analysed yet", icon='QUESTION')
        return
    row = box.row()
    row.label(text=f"{a.primary or 'Subject'} ({a.object_count} obj)", icon='MESH_CUBE')
    if a.animated:
        row.label(text="", icon='ANIM')
    box.label(text=f"W {a.width:.3g}  D {a.depth:.3g}  H {a.height:.3g}  ({a.proportion.title()})")


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

class CCA_PT_dashboard(bpy.types.Panel):
    bl_label = "Cinematic Camera Pro"
    bl_idname = "CCA_PT_dashboard"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = CATEGORY

    def draw_header(self, context):
        self.layout.label(text="", icon='OUTLINER_OB_CAMERA')

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        grid = layout.grid_flow(row_major=True, columns=2, even_columns=True, align=True)
        grid.scale_y = 1.1
        grid.prop_enum(st, "ui_section", 'HOME')
        grid.prop_enum(st, "ui_section", 'SMART')
        grid.prop_enum(st, "ui_section", 'LIBRARY')
        grid.prop_enum(st, "ui_section", 'ANIMATION')
        grid.prop_enum(st, "ui_section", 'LENS')
        grid.prop_enum(st, "ui_section", 'FX')
        grid.prop_enum(st, "ui_section", 'LIGHTING')
        grid.prop_enum(st, "ui_section", 'COMPOSITION')
        grid.prop_enum(st, "ui_section", 'SHOTS')
        grid.prop_enum(st, "ui_section", 'PRODUCTION')
        row = layout.row()
        row.prop_enum(st, "ui_section", 'EXPORT')


class _Section:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = CATEGORY
    section = 'HOME'

    @classmethod
    def poll(cls, context):
        return getattr(context.scene, "cca", None) is not None and context.scene.cca.ui_section == cls.section


# ---------------------------------------------------------------------------
# HOME
# ---------------------------------------------------------------------------

class CCA_PT_home(_Section, bpy.types.Panel):
    bl_label = "Home"
    bl_translation_context = "CinematicCamera"   # Blender's own catalog would say "Ev"
    section = 'HOME'

    def draw(self, context):
        layout = self.layout
        st = _st(context)
        _subject_status(layout, context)
        _camera_status(layout, context)
        col = layout.column(align=True)
        col.prop(st, "target_mode", text="Target")
        col.prop(st, "shot_category", text="")
        col.prop(st, _shot_prop(st), text="")
        col = layout.column(align=True)
        col.scale_y = 1.5
        col.operator("cca.one_click", text="One-Click Setup", icon='SHADING_RENDERED')
        row = layout.row(align=True)
        row.operator("cca.generate_camera", text="Camera Only", icon='CAMERA_DATA')
        row.operator("cca.analyze", text="Analyze", icon='VIEWZOOM')
        row = layout.row(align=True)
        row.scale_y = 1.2
        row.operator("cca.pro_angle_set", text="Pro Angle Set (10 Cameras)", icon='OUTLINER_OB_CAMERA')
        box = layout.box()
        box.label(text="Studio Templates", icon='PRESET')
        box.prop(st, "template_choice", text="")
        box.operator("cca.template_apply", text="Build Studio", icon='SCENE')
        _draw_tour(layout, context)
        _draw_history(layout, context)


TOUR = (
    ("Select your product", 'RESTRICT_SELECT_OFF', None),
    ("Add a studio backdrop", 'IMAGE_BACKGROUND', "cca.backdrop_add"),
    ("Generate a camera", 'CAMERA_DATA', "cca.generate_camera"),
    ("Build the lighting", 'LIGHT_AREA', "cca.build_lighting"),
    ("Add camera movement", 'ANIM', "cca.apply_movement"),
    ("Render a transparent PNG", 'RENDER_STILL', "cca.transparent_render"),
)


def tour_progress(context):
    scene = context.scene
    obj = context.active_object
    cam = scene.camera
    roles = {scene_org.role_of(o) for o in scene.objects}
    return [
        obj is not None and scene_org.role_of(obj) is None and obj.type in {'MESH', 'CURVE', 'EMPTY', 'FONT'},
        'BACKDROP' in roles,
        rigmod.is_cca_camera(cam),
        'LIGHT' in roles,
        bool(cam is not None and cam.get("cca_movement")),
        bool(scene.get("cca_tour_rendered")),
    ]


def _draw_tour(layout, context):
    st = _st(context)
    box = layout.box()
    row = box.row()
    row.prop(st, "show_tour", text="", icon='TRIA_DOWN' if st.show_tour else 'TRIA_RIGHT', emboss=False)
    done = tour_progress(context)
    row.label(text=iface_("First Steps") + f"  {sum(done)}/{len(done)}", icon='HELP', translate=False)
    if not st.show_tour:
        return
    col = box.column(align=True)
    for i, ((label, icon, op), ok) in enumerate(zip(TOUR, done)):
        r = col.row(align=True)
        r.label(text="", icon='CHECKBOX_HLT' if ok else 'CHECKBOX_DEHLT')
        if op is None:
            r.label(text=f"{i + 1}. " + iface_(label), icon=icon, translate=False)
        else:
            r.operator(op, text=f"{i + 1}. " + iface_(label), icon=icon, translate=False)
    box.operator("cca.demo_scene", icon='FILE_BLEND')


def _draw_history(layout, context):
    box = layout.box()
    items = history.history(context.scene)
    row = box.row(align=True)
    row.label(text="History", icon='RECOVER_LAST')
    row.operator("cca.undo", text="", icon='LOOP_BACK')
    row.operator("cca.redo", text="", icon='LOOP_FORWARDS')
    if items:
        col = box.column(align=True)
        col.scale_y = 0.8
        for label in reversed(items[-4:]):
            col.label(text=iface_(label), icon='DOT', translate=False)
    else:
        box.label(text="No add-on changes yet", icon='INFO')
    # one button per line: side by side the labels are cut off in a narrow sidebar
    col = box.column(align=True)
    col.operator("cca.reset_settings", text="Reset Settings", icon='PREFERENCES')
    sub = col.row(align=True)
    sub.alert = True
    sub.operator("cca.reset_all", text="Reset Everything", icon='TRASH')


def _shot_prop(st):
    return {"PRODUCT": "shot_product", "FILM": "shot_film", "HERO": "shot_hero"}[st.shot_category]


def draw_quick(layout, context):
    """F7 quick menu: the everyday workflow in one floating panel."""
    st = _st(context)
    cam = _cam(context)
    rigged = rigmod.parts_for_camera(cam) is not None if cam else False

    row = layout.row(align=True)
    row.label(text="Cinematic Camera Pro", icon='OUTLINER_OB_CAMERA')
    row.operator("cca.undo", text="", icon='LOOP_BACK')
    row.operator("cca.redo", text="", icon='LOOP_FORWARDS')
    sub = row.row(align=True)
    sub.alert = True
    sub.operator("cca.reset_all", text="", icon='TRASH')
    _subject_status(layout, context)

    # 1 shot
    col = layout.column(align=True)
    col.label(text="Shot", icon='CAMERA_DATA')
    row = col.row(align=True)
    row.prop_enum(st, "shot_category", 'PRODUCT', text="Product")
    row.prop_enum(st, "shot_category", 'FILM', text="Film")
    row.prop_enum(st, "shot_category", 'HERO', text="Hero")
    col.prop(st, _shot_prop(st), text="")
    row = layout.row(align=True)
    row.scale_y = 1.4
    row.operator("cca.generate_camera", text="Generate Camera", icon='CAMERA_DATA')
    row.operator("cca.one_click", text="One-Click", icon='SHADING_RENDERED')
    layout.operator("cca.pro_angle_set", text="Pro Angle Set (10 Cameras)", icon='OUTLINER_OB_CAMERA')

    # 2 active camera
    box = layout.box()
    row = box.row(align=True)
    row.operator("cca.cycle_camera", text="", icon='TRIA_LEFT').step = -1
    if cam is None:
        row.label(text="No active camera", icon='ERROR')
    else:
        row.label(text=f"{cam.name}  ({cam.data.lens:.0f} mm)",
                  icon='VIEW_CAMERA' if rigged else 'CAMERA_DATA')
    row.operator("cca.cycle_camera", text="", icon='TRIA_RIGHT').step = 1
    if cam is not None:
        row = box.row(align=True)
        row.operator("view3d.view_camera", text="Look Through", icon='HIDE_OFF')
        if rigged:
            row.operator("cca.reframe", text="Reframe", icon='FILE_REFRESH')
        else:
            row.operator("cca.convert_camera", text="Make Rig", icon='CON_CAMERASOLVER')

    # 3 movement
    col = layout.column(align=True)
    col.label(text="Movement", icon='ANIM')
    col.enabled = rigged
    col.prop(st, "movement", text="")
    row = col.row(align=True)
    row.prop(st, "duration", text="Frames")
    row.prop(st, "anim_mode", text="")
    row = col.row(align=True)
    row.operator("cca.apply_movement", text="Apply Movement", icon='PLAY')
    row.operator("cca.clear_movement", text="", icon='X')
    if cam is not None and not rigged:
        layout.label(text="Generate a camera to animate it.", icon='INFO')

    # 4 studio backdrop
    _draw_backdrop_quick(layout, context)

    # 5 quick tools
    col = layout.column(align=True)
    col.label(text="Quick Tools", icon='TOOL_SETTINGS')
    grid = col.grid_flow(row_major=True, columns=2, even_columns=True, align=True)
    sub = grid.row(align=True)
    sub.enabled = cam is not None
    sub.operator("cca.apply_focus", text="Smart Focus", icon='CON_TRACKTO')
    sub = grid.row(align=True)
    sub.enabled = cam is not None
    sub.operator("cca.apply_shake", text="Add Shake", icon='MOD_NOISE')
    sub = grid.row(align=True)
    sub.enabled = st.analysis.valid or context.active_object is not None
    sub.operator("cca.build_lighting", text="Build Lighting", icon='LIGHT_AREA')
    sub = grid.row(align=True)
    sub.enabled = cam is not None
    sub.operator("cca.shot_add", text="Add to Shots", icon='SEQUENCE')
    from .core import compat
    tree = compat.get_compositor_tree(context.scene, create=False)
    sub = grid.row(align=True)
    if compositor.find_fx_node(tree) is None:
        sub.operator("cca.fx_insert", text="Cinematic FX", icon='NODE_COMPOSITING')
    else:
        sub.prop(st, "fx_enabled", text="FX On" if st.fx_enabled else "FX Off", toggle=True,
                 icon='HIDE_OFF' if st.fx_enabled else 'HIDE_ON')
    sub = grid.row(align=True)
    sub.enabled = cam is not None and shakemod.has_shake(cam)
    sub.operator("cca.remove_shake", text="Remove Shake", icon='X')
    sub = grid.row(align=True)
    sub.operator("cca.podium_add", text="Podium", icon='MESH_CYLINDER')
    sub = grid.row(align=True)
    sub.operator("cca.view_to_camera", text="Camera From View", icon='VIEW_CAMERA')
    row = col.row(align=True)
    row.scale_y = 1.2
    row.operator("cca.transparent_render", text="Transparent PNG", icon='RENDER_STILL')
    row.operator("cca.render_formats", text="All Formats", icon='FULLSCREEN_ENTER')


def _draw_backdrop_quick(layout, context):
    st = _st(context)
    has = bool(backdropmod.find_backdrops(context.scene))
    col = layout.column(align=True)
    col.label(text="Studio Backdrop", icon='WORLD')
    row = col.row(align=True)
    row.prop(st, "backdrop_style", text="")
    row = col.row(align=True)
    row.scale_y = 1.2
    row.operator("cca.backdrop_add", text="Rebuild Backdrop" if has else "Add Backdrop", icon='IMAGE_BACKGROUND')
    sub = row.row(align=True)
    sub.scale_x = 0.9
    sub.prop(st, "backdrop_color", text="")
    sub = row.row(align=True)
    sub.enabled = has
    sub.operator("cca.backdrop_remove", text="", icon='X')


# ---------------------------------------------------------------------------
# SMART CAMERA
# ---------------------------------------------------------------------------

class CCA_PT_smart_target(_Section, bpy.types.Panel):
    bl_label = "Subject & Analysis"
    section = 'SMART'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        col = layout.column()
        col.prop(st, "target_mode")
        if st.target_mode == 'COLLECTION':
            col.prop(st, "target_collection")
        elif st.target_mode == 'OBJECT':
            col.prop(st, "target_object")
        elif st.target_mode == 'EMPTY':
            col.prop(st, "target_empty")
            col.prop(st, "empty_target_size")
        if st.target_mode != 'EMPTY':
            col.prop(st, "include_children")
        col.prop(st, "subject_front_axis")
        col.prop(st, "analysis_precision")
        col.prop(st, "follow_subject", text="Follow Animation")
        layout.operator("cca.analyze", icon='VIEWZOOM')
        a = st.analysis
        if a.valid:
            box = layout.box()
            box.use_property_split = False
            g = box.grid_flow(columns=2, even_columns=True)
            g.label(text=iface_("Objects") + f": {a.object_count}")
            g.label(text=iface_("Points") + f": {a.point_count:,}")
            g.label(text=iface_("Width") + f": {a.width:.4g}")
            g.label(text=iface_("Depth") + f": {a.depth:.4g}")
            g.label(text=iface_("Height") + f": {a.height:.4g}")
            g.label(text=iface_("Radius") + f": {a.radius:.4g}")
            g.label(text=iface_("Shape") + f": {a.proportion.title()}")
            g.label(text=iface_("Facing") + f": {a.orientation.title()}")
            if a.animated:
                _wrap(box, context, "Animated subject - rigs will follow it", 'ANIM')


class CCA_PT_smart_shot(_Section, bpy.types.Panel):
    bl_label = "Smart Cinematic Camera"
    section = 'SMART'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        row = layout.row(align=True)
        row.prop_enum(st, "shot_category", 'PRODUCT', text="Product")
        row.prop_enum(st, "shot_category", 'FILM', text="Film")
        row.prop_enum(st, "shot_category", 'HERO', text="Hero")
        layout.prop(st, _shot_prop(st), text="")
        key = rigmod.active_shot_key(st)
        s = SHOTS[key]
        box = layout.box()
        _wrap(box, context, s["desc"], 'INFO', indent=2)
        box.label(text=f"{s['lens']:.0f} mm  |  az {s['azimuth']:+.0f}°  el {s['elevation']:+.0f}°"
                       + (f"  roll {s['roll']:.0f}°" if s["roll"] else ""))
        row = layout.row(align=True)
        row.prop(st, "camera_body", text="")
        col = layout.column(align=True)
        col.prop(st, "reuse_existing")
        col.prop(st, "auto_dof")
        col = layout.column(align=True)
        col.scale_y = 1.4
        col.operator("cca.generate_camera", icon='CAMERA_DATA')
        row = layout.row(align=True)
        row.operator("cca.reframe", text="Reframe", icon='FILE_REFRESH')
        op = row.operator("cca.reframe", text="Apply Settings", icon='CHECKMARK')
        op.apply_panel_settings = True
        row = layout.row(align=True)
        row.operator("cca.pro_angle_set", text="Pro Angle Set (10 Cameras)", icon='OUTLINER_OB_CAMERA')
        row = layout.row()
        row.prop(st, "live_preview", icon='HIDE_OFF', toggle=True)
        if st.live_preview and not rigmod.is_cca_camera(_cam(context)):
            _wrap(layout, context, "Live preview needs an active Cinematic camera.", 'ERROR')


class CCA_PT_smart_advanced(_Section, bpy.types.Panel):
    bl_label = "Advanced Camera Positioning"
    bl_options = {'DEFAULT_CLOSED'}
    section = 'SMART'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        col = layout.column(align=True)
        col.prop(st, "adj_azimuth")
        col.prop(st, "adj_elevation")
        col.prop(st, "adj_roll")
        col.prop(st, "adj_aim_height")
        col = layout.column(align=True)
        col.prop(st, "fit_mode")
        if st.fit_mode == 'LENS':
            col.prop(st, "fixed_distance")
        else:
            col.prop(st, "distance_scale")
        col.prop(st, "use_custom_lens")
        sub = col.column()
        sub.active = st.use_custom_lens
        sub.prop(st, "custom_lens")
        col = layout.column(align=True)
        col.prop(st, "use_custom_margins")
        sub = col.column(align=True)
        sub.active = st.use_custom_margins
        sub.prop(st, "margin_x")
        sub.prop(st, "margin_y")
        col = layout.column(align=True)
        col.prop(st, "use_custom_placement")
        sub = col.column(align=True)
        sub.active = st.use_custom_placement
        sub.prop(st, "place_x")
        sub.prop(st, "place_y")
        layout.prop(st, "respect_ground")
        if st.camera_body == 'CUSTOM':
            col = layout.column(align=True)
            col.prop(st, "custom_sensor_width")
            col.prop(st, "custom_sensor_height")
            col.prop(st, "custom_sensor_fit")


class CCA_PT_smart_rig(_Section, bpy.types.Panel):
    bl_label = "Rig Controls"
    bl_options = {'DEFAULT_CLOSED'}
    section = 'SMART'

    def draw(self, context):
        layout = self.layout
        cam = _cam(context)
        if not rigmod.is_cca_camera(cam):
            _camera_status(layout, context)
            return
        meta = rigmod.read_meta(cam) or {}
        for w in meta.get("warnings", []):
            _wrap(layout, context, w, 'ERROR')
        grid = layout.grid_flow(columns=3, align=True)
        for role, icon in (('PIVOT', 'ORIENTATION_GIMBAL'), ('BASE', 'CON_LOCLIKE'), ('AIM', 'CON_TRACKTO'),
                           ('CAMERA', 'CAMERA_DATA'), ('TARGET', 'PIVOT_CURSOR')):
            grid.operator("cca.select_rig_control", text=role.title(), icon=icon).role = role
        layout.operator("cca.delete_rig", icon='TRASH')


# ---------------------------------------------------------------------------
# SHOT LIBRARY
# ---------------------------------------------------------------------------

class CCA_PT_view_record(_Section, bpy.types.Panel):
    bl_label = "Camera From View & Live Recording"
    bl_options = {'DEFAULT_CLOSED'}
    section = 'SMART'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        box = layout.box()
        box.label(text="Camera From View", icon='VIEW_CAMERA')
        _wrap(box, context, "Find a nice angle in the viewport and turn it into a rigged camera.")
        box.prop(st, "view_cam_add_shot")
        row = box.row()
        row.scale_y = 1.3
        row.operator("cca.view_to_camera", icon='VIEW_CAMERA')

        box = layout.box()
        box.label(text="Live Recording", icon='REC')
        _wrap(box, context, "Playback starts and the mouse moves the camera like a handheld operator; "
                            "the wheel dollies. Esc or right-click stops.")
        box.prop(st, "record_mode", text="")
        row = box.row(align=True)
        row.prop(st, "record_sensitivity")
        row.prop(st, "record_smooth")
        row = box.row()
        row.scale_y = 1.3
        row.operator("cca.record_camera", icon='REC')


class CCA_PT_library_multi(_Section, bpy.types.Panel):
    bl_label = "Multi-Camera Coverage"
    section = 'LIBRARY'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        layout.prop(st, "coverage", text="")
        if st.coverage == 'CUSTOM':
            col = layout.column(align=True)
            col.prop(st, "custom_ring_shot", text="Shot")
            col.prop(st, "custom_count")
            col.prop(st, "custom_elevation")
            col.prop(st, "custom_start_az")
            col.prop(st, "custom_arc")
        col = layout.column(align=True)
        col.prop(st, "multi_add_shots")
        sub = col.row()
        sub.active = st.multi_add_shots
        sub.prop(st, "multi_shot_length")
        col.prop(st, "multi_animate")
        col.prop(st, "auto_dof")
        row = layout.row()
        row.scale_y = 1.4
        row.operator("cca.multi_camera", icon='OUTLINER_OB_CAMERA')
        layout.operator("cca.pro_angle_set", text="Pro Angle Set (10 Cameras)", icon='OUTLINER_OB_CAMERA')
        _wrap(layout, context, "Hero, front, both three-quarters, profile, catalogue, top, low, detail and "
                               "rear - lenses and heights chosen like a commercial camera operator would.")


class CCA_UL_presets(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        layout.label(text=item.name, icon='LOCKED' if item.builtin else 'PRESET')
        layout.label(text=item.category.title())


class CCA_PT_library_presets(_Section, bpy.types.Panel):
    bl_label = "Preset Library"
    section = 'LIBRARY'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        if len(st.presets) == 0:
            layout.operator("cca.preset_refresh", text="Load Preset Library", icon='FILE_REFRESH')
            return
        row = layout.row()
        row.template_list("CCA_UL_presets", "", st, "presets", st, "preset_index", rows=5)
        col = row.column(align=True)
        col.operator("cca.preset_refresh", text="", icon='FILE_REFRESH')
        col.operator("cca.preset_duplicate", text="", icon='DUPLICATE')
        col.operator("cca.preset_rename", text="", icon='GREASEPENCIL')
        col.operator("cca.preset_delete", text="", icon='TRASH')
        row = layout.row(align=True)
        row.scale_y = 1.2
        row.operator("cca.preset_load", icon='IMPORT')
        row = layout.row(align=True)
        row.operator("cca.preset_import", text="Import", icon='FILEBROWSER')
        row.operator("cca.preset_export", text="Export", icon='EXPORT')
        box = layout.box()
        col = box.column(align=True)
        col.prop(st, "preset_new_name", text="Name")
        col.prop(st, "preset_category", text="Category")
        col.operator("cca.preset_save", icon='FILE_TICK')


# ---------------------------------------------------------------------------
# CAMERA ANIMATION
# ---------------------------------------------------------------------------

class CCA_PT_animation(_Section, bpy.types.Panel):
    bl_label = "Camera Movement"
    section = 'ANIMATION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        cam = _cam(context)
        _camera_status(layout, context)
        if cam is None:
            return
        rigged = rigmod.parts_for_camera(cam) is not None
        layout.prop(st, "movement", text="")
        desc = st.bl_rna.properties['movement'].enum_items[st.movement].description
        _wrap(layout, context, desc, 'INFO')
        layout.use_property_split = True
        layout.use_property_decorate = False
        col = layout.column(align=True)
        col.prop(st, "start_frame")
        col.prop(st, "duration")
        sub = col.row()
        sub.enabled = False
        sub.label(text=iface_("End Frame") + f": {st.start_frame + max(1, round(st.duration / max(0.05, st.speed)))}")
        col.prop(st, "speed")
        col = layout.column(align=True)
        col.prop(st, "move_amount", text="Distance")
        col.prop(st, "motion_intensity", text="Intensity")
        col.prop(st, "direction")
        col = layout.column(align=True)
        col.prop(st, "ease_in", slider=True)
        col.prop(st, "ease_out", slider=True)
        col.prop(st, "acceleration", slider=True)
        col.prop(st, "deceleration", slider=True)
        col.prop(st, "smoothness", slider=True)
        col = layout.column(heading="Options", align=True)
        col.prop(st, "loop_animation")
        col.prop(st, "reverse_animation")
        col.prop(st, "keep_in_focus", text="Keep in Focus")
        col.prop(st, "fit_scene_range", text="Extend Range")
        layout.use_property_split = False
        layout.label(text="Existing Animation:")
        layout.prop(st, "anim_mode", text="")
        row = layout.row()
        row.scale_y = 1.4
        row.enabled = rigged
        row.operator("cca.apply_movement", icon='PLAY')
        row = layout.row(align=True)
        row.enabled = rigged
        row.operator("cca.clear_movement", text="Clear", icon='X')
        row.operator("cca.preview_path", text="Show Path", icon='CURVE_PATH')


class CCA_PT_shake(_Section, bpy.types.Panel):
    bl_label = "Cinematic Camera Shake"
    section = 'ANIMATION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        cam = _cam(context)
        layout.prop(st, "shake_profile", text="")
        layout.use_property_split = True
        layout.use_property_decorate = False
        col = layout.column(align=True)
        col.prop(st, "shake_intensity")
        col.prop(st, "shake_frequency")
        col.prop(st, "shake_translation")
        col.prop(st, "shake_rotation")
        col.prop(st, "shake_randomness", slider=True)
        col.prop(st, "shake_decay", slider=True)
        col.prop(st, "shake_seed")
        col = layout.column(align=True)
        col.prop(st, "shake_use_range")
        sub = col.column(align=True)
        sub.active = st.shake_use_range or st.shake_profile == 'EXPLOSION'
        sub.prop(st, "shake_start")
        sub.prop(st, "shake_duration")
        layout.use_property_split = False
        row = layout.row(align=True)
        row.enabled = cam is not None
        row.scale_y = 1.2
        row.operator("cca.apply_shake", icon='MOD_NOISE')
        sub = row.row(align=True)
        sub.enabled = cam is not None and shakemod.has_shake(cam)
        sub.operator("cca.remove_shake", text="", icon='X')


class CCA_PT_paths(_Section, bpy.types.Panel):
    bl_label = "Camera Path & A → B"
    bl_options = {'DEFAULT_CLOSED'}
    section = 'ANIMATION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        rigged = rigmod.parts_for_camera(_cam(context)) is not None if _cam(context) else False
        layout.enabled = rigged
        if not rigged:
            _wrap(layout, context, "Needs an active Cinematic camera.", 'INFO')
        box = layout.box()
        box.label(text="Follow a Curve", icon='CURVE_BEZCURVE')
        row = box.row(align=True)
        row.prop(st, "path_curve", text="")
        row.operator("cca.path_create", text="", icon='ADD')
        box.prop(st, "path_ease", text="")
        row = box.row()
        row.scale_y = 1.2
        row.enabled = st.path_curve is not None
        row.operator("cca.path_apply", icon='CON_FOLLOWPATH')
        _wrap(box, context, "Uses Start Frame, Duration and mode from Camera Movement. The camera keeps looking "
                            "at the subject.")

        box = layout.box()
        box.label(text="Pose A → B", icon='IPO_EASE_IN_OUT')
        for slot in ("a", "b"):
            row = box.row(align=True)
            is_set = getattr(st, f"pose_{slot}_set")
            row.operator("cca.pose_set", text=iface_("Set {slot}").format(slot=slot.upper()),
                         icon='CHECKBOX_HLT' if is_set else 'CHECKBOX_DEHLT').slot = slot
            sub = row.row(align=True)
            sub.enabled = is_set
            sub.operator("cca.pose_go", text=iface_("Go to {slot}").format(slot=slot.upper()), icon='VIEW_CAMERA').slot = slot
        row = box.row()
        row.scale_y = 1.2
        row.enabled = st.pose_a_set and st.pose_b_set
        row.operator("cca.pose_apply", icon='PLAY')


class CCA_PT_collision(_Section, bpy.types.Panel):
    bl_label = "Wall Avoidance"
    bl_options = {'DEFAULT_CLOSED'}
    section = 'ANIMATION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        cam = _cam(context)
        rigged = rigmod.parts_for_camera(cam) is not None if cam else False
        layout.enabled = rigged
        _wrap(layout, context, "For interiors: on every frame where a wall or object blocks the view, "
                               "the camera moves in front of it.")
        col = layout.column(align=True)
        col.prop(st, "collision_clearance", slider=True)
        col.prop(st, "collision_step")
        layout.prop(st, "collision_keep_framing")
        row = layout.row(align=True)
        row.scale_y = 1.2
        row.operator("cca.collision_guard", icon='MOD_PHYSICS')
        row.operator("cca.collision_clear", text="", icon='X')
        if cam is not None and cam.get("cca_collision_guard"):
            layout.label(text="Wall avoidance is active on this camera.", icon='CHECKMARK')


# ---------------------------------------------------------------------------
# LENS & FOCUS
# ---------------------------------------------------------------------------

class CCA_PT_lens(_Section, bpy.types.Panel):
    bl_label = "Lens & Camera System"
    section = 'LENS'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        cam = _cam(context)
        _camera_status(layout, context)
        if cam is None:
            return
        row = layout.row(align=True)
        row.prop(st, "camera_body", text="")
        row.operator("cca.apply_camera_body", text="", icon='CHECKMARK')
        if st.camera_body in CAMERA_BODIES:
            _wrap(layout, context, CAMERA_BODIES[st.camera_body][4] + " (sensor size only)", 'INFO')
        row = layout.row(align=True)
        row.prop(st, "lens_choice", text="")
        if st.lens_choice == 'CUSTOM':
            row.prop(st, "lens_custom_mm", text="")
        row.operator("cca.apply_lens", text="", icon='CHECKMARK')
        layout.prop(st, "keep_framing")
        row = layout.row(align=True)
        row.prop(st, "lens_kit", text="")
        row.operator("cca.apply_lens_kit", text="", icon='CHECKMARK')
        box = layout.box()
        box.label(text="Camera Data (live)", icon='CAMERA_DATA')
        col = box.column(align=True)
        d = cam.data
        col.prop(d, "lens")
        row = col.row(align=True)
        row.label(text="Sensor Fit")
        row.prop(d, "sensor_fit", text="")
        sub = col.column(align=True)
        sub.prop(d, "sensor_width", text="Sensor Width")
        if d.sensor_fit != 'AUTO':
            sub.prop(d, "sensor_height", text="Sensor Height")
        col.prop(d, "shift_x")
        col.prop(d, "shift_y")
        col.prop(d, "clip_start")
        col.prop(d, "clip_end")
        fov = math.degrees(d.angle)
        box.label(text=iface_("Field of view") + f": {fov:.1f}°")


class CCA_PT_anamorphic(_Section, bpy.types.Panel):
    bl_label = "Anamorphic Look"
    bl_options = {'DEFAULT_CLOSED'}
    section = 'LENS'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        _wrap(layout, context, "Wide 2.39:1 cinema frame, oval bokeh and horizontal light flares in one click.")
        col = layout.column(align=True)
        col.prop(st, "anamorphic_aspect")
        col.prop(st, "anamorphic_dof")
        col.prop(st, "anamorphic_streaks")
        row = layout.row(align=True)
        row.scale_y = 1.3
        row.operator("cca.anamorphic", icon='SEQ_PREVIEW')
        row.operator("cca.anamorphic_remove", text="", icon='LOOP_BACK')


class CCA_PT_focus(_Section, bpy.types.Panel):
    bl_label = "Smart Depth of Field & Focus"
    section = 'LENS'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        cam = _cam(context)
        if cam is None:
            layout.label(text="No active camera.", icon='ERROR')
            return
        layout.prop(st, "focus_mode", text="")
        if st.focus_mode == 'OBJECT':
            layout.prop(st, "focus_object")
        elif st.focus_mode == 'MANUAL':
            layout.prop(st, "manual_focus_distance")
        layout.prop(st, "dof_preset", text="")
        if st.dof_preset == 'MANUAL':
            col = layout.column(align=True)
            col.prop(st, "f_stop")
            col.prop(st, "aperture_ratio")
        col = layout.column(align=True)
        col.prop(st, "aperture_blades")
        col.prop(st, "aperture_rotation")
        row = layout.row(align=True)
        row.scale_y = 1.3
        row.operator("cca.apply_focus", icon='CON_TRACKTO')
        row.operator("cca.disable_dof", text="", icon='X')

        dof = cam.data.dof
        box = layout.box()
        box.prop(dof, "use_dof", text="Depth of Field")
        if dof.use_dof:
            col = box.column(align=True)
            col.label(text="Focus Object:")
            col.prop(dof, "focus_object", text="")
            sub = col.column()
            sub.active = dof.focus_object is None
            sub.prop(dof, "focus_distance")
            col.prop(dof, "aperture_fstop")
            col.prop(dof, "aperture_ratio")
            rep = focus.report(context.scene, cam)
            far = "∞" if not math.isfinite(rep["far_m"]) else f"{rep['far_m']:.3g} m"
            box.label(text=iface_("Focus {d} m").format(d=f"{rep['focus_m']:.3g}"))
            box.label(text=iface_("Sharp {near} m - {far}").format(near=f"{rep['near_m']:.3g}", far=far))
            for w in rep["warnings"]:
                _wrap(box, context, w, 'ERROR')

        box = layout.box()
        box.label(text="Rack Focus", icon='TRACKING_FORWARDS')
        col = box.column(align=True)
        col.prop(st, "rack_object_b", text="To")
        col.prop(st, "rack_start")
        col.prop(st, "rack_duration")
        row = box.row()
        row.enabled = rigmod.parts_for_camera(cam) is not None
        row.operator("cca.rack_focus", icon='KEYFRAME')


# ---------------------------------------------------------------------------
# CINEMATIC FX
# ---------------------------------------------------------------------------

class CCA_PT_fx(_Section, bpy.types.Panel):
    bl_label = "Compositor Post-Production"
    section = 'FX'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        from .core import compat
        tree = compat.get_compositor_tree(context.scene, create=False)
        inserted = compositor.find_fx_node(tree) is not None
        row = layout.row(align=True)
        row.scale_y = 1.3
        if inserted:
            row.prop(st, "fx_enabled", text="Effects On" if st.fx_enabled else "Effects Off",
                     icon='HIDE_OFF' if st.fx_enabled else 'HIDE_ON', toggle=True)
            row.operator("cca.fx_remove", text="", icon='TRASH')
            row.operator("cca.fx_reset", text="", icon='LOOP_BACK')
        else:
            row.operator("cca.fx_insert", icon='NODE_COMPOSITING')
            _wrap(layout, context, "Your existing compositor nodes are preserved.", 'INFO')
            return
        col = layout.column(align=True)
        col.active = st.fx_enabled
        for eid, label, _d in compositor.EFFECTS:
            if eid == 'grade':
                continue
            if not compositor.effect_available(eid):
                continue
            row = col.split(factor=0.62, align=True)
            row.prop(st, f"fx_{eid}", text=label)
            sub = row.row(align=True)
            sub.active = getattr(st, f"fx_{eid}")
            sub.prop(st, f"fx_{eid}_amount", text="", slider=True)
        box = layout.box()
        box.active = st.fx_enabled
        row = box.row(align=True)
        row.prop(st, "fx_grade_enabled", text="Color Grade")
        sub = row.row(align=True)
        sub.active = st.fx_grade_enabled
        sub.prop(st, "fx_grade", text="")
        sub = box.row()
        sub.active = st.fx_grade_enabled
        sub.prop(st, "fx_grade_strength", slider=True)


class CCA_PT_motion_blur(_Section, bpy.types.Panel):
    bl_label = "Motion Blur"
    bl_options = {'DEFAULT_CLOSED'}
    section = 'FX'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        layout.use_property_split = True
        layout.prop(st, "motion_blur")
        col = layout.column()
        col.active = st.motion_blur
        col.prop(st, "motion_blur_shutter")
        col.prop(st, "motion_blur_position")
        layout.operator("cca.motion_blur", icon='CHECKMARK')
        r = context.scene.render
        layout.label(text=iface_("Scene: {state}, shutter {v}").format(state=iface_("on" if r.use_motion_blur else "off"), v=f"{r.motion_blur_shutter:.2f}"))


# ---------------------------------------------------------------------------
# LIGHTING STUDIO
# ---------------------------------------------------------------------------

class CCA_PT_backdrop(_Section, bpy.types.Panel):
    bl_label = "Studio Backdrop"
    section = 'LIGHTING'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        has = bool(backdropmod.find_backdrops(context.scene))
        layout.prop(st, "backdrop_style", text="")
        desc = st.bl_rna.properties['backdrop_style'].enum_items[st.backdrop_style].description
        _wrap(layout, context, desc, 'INFO')
        row = layout.row(align=True)
        row.scale_y = 1.4
        row.operator("cca.backdrop_add", text="Rebuild Backdrop" if has else "Add Backdrop", icon='IMAGE_BACKGROUND')
        sub = row.row(align=True)
        sub.enabled = has
        sub.operator("cca.backdrop_remove", text="", icon='TRASH')
        box = layout.box()
        box.label(text="Look (live)", icon='MATERIAL')
        box.prop(st, "backdrop_color", text="")
        col = box.column(align=True)
        col.prop(st, "backdrop_roughness", slider=True)
        col.prop(st, "backdrop_glow", text="Self Light")
        row = box.row(align=True)
        row.prop(st, "backdrop_gradient")
        sub = row.row(align=True)
        sub.enabled = st.backdrop_gradient
        sub.prop(st, "backdrop_color2", text="")
        col = box.column(align=True)
        col.prop(st, "backdrop_halo", slider=True)
        sub = col.row(align=True)
        sub.enabled = st.backdrop_halo > 0
        sub.prop(st, "backdrop_halo_size")
        box = layout.box()
        box.label(text="Shape (on Rebuild)", icon='MOD_SMOOTH')
        col = box.column(align=True)
        col.prop(st, "backdrop_size")
        col.prop(st, "backdrop_curve", text="Curve")
        col.prop(st, "backdrop_smoothness", text="Segments")
        layout.prop(st, "backdrop_lock")
        if not context.scene.camera:
            _wrap(layout, context, "Tip: with an active camera the backdrop opens towards it and fills the frame.")
        elif st.backdrop_style != 'ROUND' and rigmod.parts_for_camera(context.scene.camera) and \
                context.scene.camera.get("cca_movement") in {"ORBIT_180", "ORBIT_360", "CIRCULAR", "TURNTABLE",
                                                               "SPIN_360"}:
            _wrap(layout, context, "This camera orbits: use 'Round Studio (360°)' so the backdrop stays "
                                   "behind the subject from every angle.", 'ERROR')


class CCA_PT_podium(_Section, bpy.types.Panel):
    bl_label = "Podium & Cards"
    section = 'LIGHTING'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        scene = context.scene
        box = layout.box()
        box.label(text="Podium", icon='MESH_CYLINDER')
        box.prop(st, "podium_style", text="")
        row = box.row(align=True)
        row.prop(st, "podium_size")
        row.prop(st, "podium_height")
        row = box.row(align=True)
        row.prop(st, "podium_color", text="")
        row.prop(st, "podium_roughness", slider=True)
        has = bool(sx.find_podiums(scene))
        row = box.row(align=True)
        row.scale_y = 1.3
        row.operator("cca.podium_add", text="Rebuild Podium" if has else "Add Podium", icon='MESH_CYLINDER')
        row.operator("cca.podium_remove", text="", icon='TRASH')
        _wrap(box, context, "The podium goes under the product; the backdrop moves down with it.")

        box = layout.box()
        box.label(text="Bounce Cards & Flags", icon='MOD_MIRROR')
        box.prop(st, "card_mode", text="")
        row = box.row(align=True)
        row.prop(st, "card_side", expand=True)
        col = box.column(align=True)
        col.prop(st, "card_distance")
        col.prop(st, "card_bounce", slider=True)
        row = box.row(align=True)
        row.scale_y = 1.3
        row.operator("cca.cards_add", icon='MOD_MIRROR')
        row.operator("cca.cards_remove", text="", icon='TRASH')
        _wrap(box, context, "Cards sit beside the product outside the frame. White brightens the shadow "
                            "side, black adds contrast.")


class CCA_PT_lighting(_Section, bpy.types.Panel):
    bl_label = "Cinematic Lighting Studio"
    section = 'LIGHTING'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        _subject_status(layout, context)
        layout.prop(st, "lighting_preset", text="")
        desc = st.bl_rna.properties['lighting_preset'].enum_items[st.lighting_preset].description
        _wrap(layout, context, desc, 'INFO')
        layout.use_property_split = True
        layout.use_property_decorate = False
        col = layout.column(align=True)
        col.prop(st, "light_intensity")
        col.prop(st, "light_distance")
        col.prop(st, "light_softness", text="Softness")
        col.prop(st, "light_tint")
        col = layout.column(align=True)
        col.prop(st, "light_use_constraints", text="Aim Constraints")
        col.prop(st, "light_replace_previous", text="Replace Previous")
        layout.use_property_split = False
        row = layout.row()
        row.scale_y = 1.4
        row.operator("cca.build_lighting", icon='LIGHT_AREA')
        row = layout.row(align=True)
        row.operator("cca.remove_lighting", icon='TRASH')
        row = layout.row(align=True)
        row.operator("cca.toggle_scene_lights", text="Hide Others", icon='HIDE_ON').hide = True
        row.operator("cca.toggle_scene_lights", text="Restore", icon='HIDE_OFF').hide = False


# ---------------------------------------------------------------------------
# COMPOSITION
# ---------------------------------------------------------------------------

class CCA_PT_composition(_Section, bpy.types.Panel):
    bl_label = "Composition Assistant"
    section = 'COMPOSITION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        cam = _cam(context)
        layout.prop(st, "composition_rule", text="")
        desc = st.bl_rna.properties['composition_rule'].enum_items[st.composition_rule].description
        _wrap(layout, context, desc, 'INFO')
        row = layout.row()
        row.scale_y = 1.3
        row.enabled = rigmod.parts_for_camera(cam) is not None if cam else False
        row.operator("cca.apply_composition", icon='MOD_LATTICE')

        box = layout.box()
        box.label(text="Suggestions", icon='LIGHT')
        if cam is None:
            box.label(text="No active camera.")
        else:
            try:
                _stats, msgs = composition.analyze_framing(context, cam, st.composition_rule)
            except Exception as exc:  # drawing must never fail
                msgs = [('ERROR', f"Analysis unavailable: {exc}")]
            for level, text in msgs:
                icon = {'ERROR': 'ERROR', 'WARNING': 'ERROR', 'INFO': 'INFO'}.get(level, level)
                _wrap(box, context, text, icon, indent=2)


class CCA_PT_guides(_Section, bpy.types.Panel):
    bl_label = "Viewport Guides"
    section = 'COMPOSITION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        layout.label(text="Camera guides (native)")
        g = layout.grid_flow(columns=2, align=True)
        for p in ("guide_thirds", "guide_golden", "guide_golden_triangle", "guide_harmony",
                  "guide_center", "guide_diagonal", "guide_safe_areas", "guide_flip"):
            g.prop(st, p, toggle=True)
        layout.separator()
        layout.prop(st, "overlay_enabled", text="Custom Overlay", icon='OVERLAY')
        col = layout.column(align=True)
        col.active = st.overlay_enabled
        row = col.row(align=True)
        row.prop(st, "overlay_spiral", toggle=True)
        row.prop(st, "overlay_spiral_flip_y", text="", icon='ARROW_LEFTRIGHT')
        col.prop(st, "overlay_leading_lines", toggle=True)
        col.prop(st, "aspect_guide", text="Aspect")
        col.prop(st, "overlay_color", text="")


class CCA_PT_compare(_Section, bpy.types.Panel):
    bl_label = "Camera Preview & Comparison"
    section = 'COMPOSITION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        row = layout.row(align=True)
        row.operator("cca.cycle_camera", text="Previous", icon='TRIA_LEFT').step = -1
        row.operator("cca.cycle_camera", text="Next", icon='TRIA_RIGHT').step = 1
        col = layout.column(align=True)
        col.prop(st, "compare_a")
        col.prop(st, "compare_b")
        row = layout.row(align=True)
        row.operator("cca.compare_toggle", text="A/B", icon='ARROW_LEFTRIGHT')
        row.operator("cca.compare_split", text="Split View", icon='SEQ_SPLITVIEW')
        cams = [o for o in context.scene.objects if o.type == 'CAMERA']
        if cams:
            box = layout.box()
            head = box.row()
            head.label(text="Camera")
            head.label(text="Lens")
            head.label(text="Dist.")
            for cam in sorted(cams, key=lambda c: c.name):
                row = box.row(align=True)
                meta = rigmod.read_meta(cam)
                dist = f"{meta['distance']:.3g}" if meta and "distance" in meta else "-"
                op = row.operator("cca.set_active_camera", text=cam.name[:22],
                                  icon='VIEW_CAMERA' if cam == context.scene.camera else 'CAMERA_DATA',
                                  depress=cam == context.scene.camera)
                op.camera_name = cam.name
                row.label(text=f"{cam.data.lens:.0f}")
                row.label(text=dist)


# ---------------------------------------------------------------------------
# SHOT MANAGER
# ---------------------------------------------------------------------------

class CCA_PT_shots(_Section, bpy.types.Panel):
    bl_label = "Shot Manager"
    section = 'SHOTS'

    def draw(self, context):
        scene = context.scene
        st = _st(context)
        layout = self.layout
        row = layout.row()
        row.template_list("CCA_UL_shots", "", scene, "cca_shots", st, "shot_index", rows=6)
        col = row.column(align=True)
        col.operator("cca.shot_add", text="", icon='ADD')
        col.operator("cca.shot_delete", text="", icon='REMOVE')
        col.separator()
        col.operator("cca.shot_duplicate", text="", icon='DUPLICATE')
        col.operator("cca.shot_rename", text="", icon='GREASEPENCIL')
        col.separator()
        col.operator("cca.shot_move", text="", icon='TRIA_UP').direction = 'UP'
        col.operator("cca.shot_move", text="", icon='TRIA_DOWN').direction = 'DOWN'

        if 0 <= st.shot_index < len(scene.cca_shots):
            shot = scene.cca_shots[st.shot_index]
            box = layout.box()
            col = box.column(align=True)
            col.prop(shot, "camera", text="")
            col.prop(shot, "shot_type", text="Type")
            row = col.row(align=True)
            row.prop(shot, "frame_start")
            row.prop(shot, "frame_end")
            col.prop(shot, "animation_profile", text="Move")
            col.prop(shot, "render_status", text="Status")
            col.prop(shot, "notes", text="Notes")
            if shot.camera is not None and shot.camera.type == 'CAMERA':
                d = shot.camera.data
                focus_txt = (d.dof.focus_object.name if d.dof.focus_object else f"{d.dof.focus_distance:.3g} m") \
                    if d.dof.use_dof else "DoF off"
                _wrap(box, context, f"{d.lens:.0f} mm  |  f/{d.dof.aperture_fstop:.1f}  |  focus: {focus_txt}")
            row = box.row(align=True)
            row.operator("cca.shot_activate", text="Activate", icon='VIEW_CAMERA')
            row.operator("cca.shot_preview", text="Preview", icon='PLAY').play = False
            row = box.row(align=True)
            row.operator("cca.shot_preview", text="Preview & Play", icon='PLAY_SOUND').play = True
            row.operator("cca.shot_clear_preview", text="", icon='X')
            box.operator("cca.shot_save_preset", icon='PRESET_NEW')
        row = layout.row(align=True)
        row.scale_y = 1.3
        row.operator("cca.shot_sequence", text="Sequence Shots", icon='SEQ_STRIP_DUPLICATE')
        layout.operator("cca.shot_markers", text="Timeline Markers", icon='MARKER_HLT')


class CCA_PT_render_queue(_Section, bpy.types.Panel):
    bl_label = "Render Queue & Storyboard"
    section = 'SHOTS'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        status = render_jobs.queue_status()
        if status:
            box = layout.box()
            _wrap(box, context, status, 'RENDER_ANIMATION')
            box.operator("cca.render_stop", icon='CANCEL')
        box = layout.box()
        box.label(text="Render Shots", icon='RENDER_ANIMATION')
        box.prop(st, "render_which", text="")
        box.prop(st, "render_mark_done")
        row = box.row(align=True)
        row.scale_y = 1.3
        row.operator("cca.render_shots", icon='RENDER_ANIMATION')
        row.operator("cca.open_export_folder", text="", icon='FILE_FOLDER').sub = "renders"
        _wrap(box, context, "Each shot is rendered with its own camera and frames into "
                            "export folder / renders / <shot>.")

        box = layout.box()
        box.label(text="Storyboard", icon='IMAGE_DATA')
        col = box.column(align=True)
        col.prop(st, "storyboard_frame", text="")
        col.prop(st, "storyboard_engine", text="")
        row = box.row(align=True)
        row.prop(st, "storyboard_scale", text="Size")
        row.prop(st, "storyboard_columns", text="Columns")
        row = box.row(align=True)
        row.scale_y = 1.3
        row.operator("cca.storyboard", icon='DOCUMENTS')
        row.operator("cca.open_export_folder", text="", icon='FILE_FOLDER').sub = "storyboard"
        _wrap(box, context, "Writes storyboard.html (print to PDF from the browser) and storyboard_sheet.png.")


class CCA_PT_director(_Section, bpy.types.Panel):
    bl_label = "Live Director & Music Cuts"
    section = 'SHOTS'

    def draw(self, context):
        st = _st(context)
        scene = context.scene
        layout = self.layout
        cams = director.cut_cameras(scene)
        box = layout.box()
        box.label(text="Live Director", icon='REC')
        if len(cams) < 2:
            _wrap(box, context, "Needs at least two cameras (generate coverage or add shots).", 'INFO')
        else:
            col = box.column(align=True)
            for i, cam in enumerate(cams):
                row = col.row(align=True)
                op = row.operator("cca.cut_here", text=f"{i + 1}   {cam.name}",
                                  icon='VIEW_CAMERA' if cam == scene.camera else 'CAMERA_DATA',
                                  depress=cam == scene.camera)
                op.camera_name = cam.name
        col = box.column(align=True)
        col.prop(st, "director_clear_cuts")
        col.prop(st, "director_clear_shot_markers")
        row = box.row()
        row.scale_y = 1.4
        row.operator("cca.director_live", text="Start Live Take", icon='REC')
        _wrap(box, context, "Playback starts; press 1-9 to cut, Esc to finish. Cuts become timeline markers.")
        n = len(director.cut_markers(scene))
        row = box.row(align=True)
        row.label(text=iface_("{n} cut(s)").format(n=n))
        row.operator("cca.cuts_to_shots", text="To Shots", icon='SEQUENCE')
        row.operator("cca.cuts_clear", text="", icon='TRASH')

        box = layout.box()
        box.label(text="Cut to the Music", icon='SOUND')
        box.prop(st, "beat_file", text="")
        col = box.column(align=True)
        col.prop(st, "beat_every", text="Cut")
        col.prop(st, "beat_offset")
        col.prop(st, "beat_start_frame")
        col = box.column(align=True)
        col.prop(st, "beat_add_sound")
        col.prop(st, "beat_set_range")
        row = box.row()
        row.scale_y = 1.3
        row.enabled = bool(st.beat_file)
        row.operator("cca.beat_cuts", icon='SOUND')
        if st.beat_bpm > 0:
            box.label(text=iface_("Last analysis: {bpm} BPM, {n} beats").format(bpm=f"{st.beat_bpm:.1f}", n=st.beat_count), icon='INFO')


# ---------------------------------------------------------------------------
# PRODUCTION
# ---------------------------------------------------------------------------

class CCA_PT_product_mode(_Section, bpy.types.Panel):
    bl_label = "Product Commercial Production"
    section = 'PRODUCTION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        _subject_status(layout, context)
        layout.prop(st, "commercial_style", text="")
        s = COMMERCIAL_STYLES[st.commercial_style]
        box = layout.box()
        col = box.column(align=True)
        col.label(text=iface_("Shot") + ": " + iface_(SHOTS[s['shot']]['name']), icon='CAMERA_DATA')
        col.label(text=iface_("Lighting") + ": " + iface_(s['lighting'].replace('_', ' ').title()), icon='LIGHT_AREA')
        col.label(text=iface_("Movement") + ": " + iface_(s['movement'].replace('_', ' ').title()), icon='ANIM')
        col.label(text=iface_("Grade") + ": " + iface_(s['grade'].replace('_', ' ').title()), icon='COLOR')
        col.label(text=iface_("Output") + ": " + iface_(PLATFORMS[s['output']][0]), icon='OUTPUT')
        col = layout.column(align=True)
        col.prop(st, "prod_add_coverage", text="4-Camera Coverage")
        col.prop(st, "prod_lighting", text="Studio Lighting")
        col.prop(st, "prod_animate", text="Animate Hero Camera")
        col.prop(st, "prod_apply_fx", text="Compositor Look")
        col.prop(st, "prod_apply_output", text="Output Format")
        row = layout.row()
        row.scale_y = 1.5
        row.operator("cca.product_production", icon='RENDER_ANIMATION')
        _hint(layout, "Then review the shots in Shots, fine-tune Lens & Focus and render.", context=context)


class CCA_PT_spin(_Section, bpy.types.Panel):
    bl_label = "360° Product Spin"
    section = 'PRODUCTION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        rigged = rigmod.parts_for_camera(_cam(context)) is not None if _cam(context) else False
        layout.enabled = rigged
        _wrap(layout, context, "Numbered images all around the product for web shops and 360° viewers.")
        row = layout.row(align=True)
        row.prop(st, "spin_frames", expand=True)
        layout.prop(st, "spin_start")
        layout.prop(st, "spin_follow_studio")
        row = layout.row(align=True)
        row.scale_y = 1.3
        row.operator("cca.spin_create", text="Create Spin", icon='FILE_REFRESH')
        row.operator("cca.spin_render", text="Render Images", icon='RENDER_STILL')
        row = layout.row(align=True)
        row.operator("cca.spin_remove", icon='X')
        row.operator("cca.open_export_folder", text="", icon='FILE_FOLDER').sub = "spin"
        box = layout.box()
        box.enabled = True
        box.label(text="Looping Video", icon='FILE_MOVIE')
        row = box.row(align=True)
        row.prop(st, "loop_gif", toggle=True)
        row.prop(st, "loop_mp4", toggle=True)
        row = box.row(align=True)
        row.prop(st, "loop_fps")
        row.prop(st, "loop_size")
        if st.loop_mp4:
            box.prop(st, "loop_repeats")
        box.operator("cca.spin_loop", icon='FILE_MOVIE')
        _wrap(box, context, "Uses the rendered spin images. Animated WebP is not supported by Blender; "
                            "use the GIF or MP4.")


class CCA_PT_transparent(_Section, bpy.types.Panel):
    bl_label = "Transparent PNG (E-commerce)"
    section = 'PRODUCTION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        _wrap(layout, context, "The product on a transparent background with its soft shadow, ready for "
                               "online shops. Rendered with Cycles.")
        col = layout.column(align=True)
        col.prop(st, "transparent_shadow")
        col.prop(st, "transparent_keep_podium")
        row = layout.row(align=True)
        row.prop(st, "transparent_samples")
        row.prop(st, "transparent_denoise")
        row = layout.row(align=True)
        row.scale_y = 1.4
        row.operator("cca.transparent_render", icon='RENDER_STILL')
        row.operator("cca.open_export_folder", text="", icon='FILE_FOLDER').sub = "transparent"
        layout.operator("cca.shadow_floor_remove", icon='X')


class CCA_PT_batch(_Section, bpy.types.Panel):
    bl_label = "Batch Product Shoot"
    bl_options = {'DEFAULT_CLOSED'}
    section = 'PRODUCTION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        _wrap(layout, context, "Every product gets the same camera style, lighting and backdrop and is "
                               "rendered to its own image.")
        layout.prop(st, "batch_source", expand=True)
        if st.batch_source == 'COLLECTION':
            layout.prop(st, "batch_collection", text="")
        from .operators_extras import batch_products
        n = len(batch_products(context, st))
        layout.label(text=iface_("{n} product(s) found").format(n=n), icon='PACKAGE', translate=False)
        grid = layout.grid_flow(columns=2, even_columns=True, align=True)
        grid.prop(st, "batch_lighting")
        grid.prop(st, "batch_backdrop")
        grid.prop(st, "batch_podium")
        grid.prop(st, "batch_transparent")
        layout.prop(st, "batch_keep")
        row = layout.row(align=True)
        row.scale_y = 1.4
        row.enabled = n > 0
        row.operator("cca.batch_render", icon='RENDERLAYERS')
        row.operator("cca.open_export_folder", text="", icon='FILE_FOLDER').sub = "batch"


class CCA_PT_film_mode(_Section, bpy.types.Panel):
    bl_label = "Film & Animation Production"
    section = 'PRODUCTION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        box = layout.box()
        box.label(text="Character Framing", icon='OUTLINER_OB_ARMATURE')
        row = box.row(align=True)
        for key, label in (('WIDE', "Wide"), ('MEDIUM', "Medium"), ('CLOSE_UP', "Close"), ('EXTREME_CLOSE', "ECU")):
            row.operator("cca.generate_camera", text=label).shot = key
        row = box.row(align=True)
        row.operator("cca.generate_camera", text="Establishing").shot = 'ESTABLISHING'
        row.operator("cca.generate_camera", text="OTS").shot = 'OVER_SHOULDER'
        row.operator("cca.generate_camera", text="POV").shot = 'POV'

        box = layout.box()
        box.label(text="Follow / Tracking Camera", icon='CON_FOLLOWPATH')
        box.operator_menu_enum("cca.follow_camera", "shot", text="Create Follow Camera")

        box = layout.box()
        box.label(text="Dialogue Coverage", icon='COMMUNITY')
        box.label(text="Active object = character A")
        box.label(text="Character B:")
        box.prop(st, "film_partner", text="")
        box.operator("cca.dialogue_coverage", icon='OUTLINER_OB_CAMERA')

        box = layout.box()
        box.label(text="Action Scene", icon='FORCE_FORCE')
        row = box.row(align=True)
        row.prop(st, "film_action_preset", text="")
        row.operator("cca.action_preset", text="Create", icon='ADD')

        box = layout.box()
        box.label(text="Transitions", icon='SEQ_STRIP_META')
        row = box.row(align=True)
        row.prop(st, "transition_frames")
        row.operator("cca.whip_transition", text="Whip Pan", icon='IPO_EXPO')
        _wrap(box, context, "Cuts follow the Shots timeline markers.")


# ---------------------------------------------------------------------------
# EXPORT & SETTINGS
# ---------------------------------------------------------------------------

class CCA_PT_output(_Section, bpy.types.Panel):
    bl_label = "Output Formats"
    section = 'EXPORT'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        layout.prop(st, "output_mode", expand=True)
        if st.output_mode == 'PLATFORM':
            layout.prop(st, "platform", text="")
            _wrap(layout, context, PLATFORMS[st.platform][4], 'INFO')
            layout.prop(st, "output_set_fps", text="Set Frame Rate")
        else:
            layout.prop(st, "resolution_preset", text="")
            if st.resolution_preset == 'CUSTOM':
                row = layout.row(align=True)
                row.prop(st, "custom_res_x")
                row.prop(st, "custom_res_y")
        layout.prop(st, "aspect_guide", text="Guide")
        layout.operator("cca.apply_output", text="Apply Output Format", icon='CHECKMARK')
        r = context.scene.render
        layout.label(text=iface_("Current") + f": {r.resolution_x} x {r.resolution_y} @ {r.fps / r.fps_base:.3g} fps")


class CCA_PT_formats(_Section, bpy.types.Panel):
    bl_label = "Social Media Formats"
    section = 'EXPORT'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        col = layout.column(align=True)
        col.prop(st, "format_16_9")
        col.prop(st, "format_9_16")
        col.prop(st, "format_1_1")
        col.prop(st, "format_4_5")
        layout.prop(st, "formats_animation")
        row = layout.row(align=True)
        row.scale_y = 1.4
        row.operator("cca.render_formats", icon='FULLSCREEN_ENTER')
        row.operator("cca.open_export_folder", text="", icon='FILE_FOLDER').sub = "formats"
        _wrap(layout, context, "Each format is framed again so the subject keeps its size.")
        box = layout.box()
        box.label(text="YouTube Thumbnail", icon='IMAGE_DATA')
        box.prop(st, "thumb_title")
        row = box.row(align=True)
        row.scale_y = 1.2
        row.operator("cca.thumbnail", icon='RENDER_STILL')
        row.operator("cca.open_export_folder", text="", icon='FILE_FOLDER').sub = "thumbnail"


class CCA_PT_animatic(_Section, bpy.types.Panel):
    bl_label = "Animatic & Edit Export"
    section = 'EXPORT'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        box = layout.box()
        box.label(text="Animatic (MP4)", icon='FILE_MOVIE')
        box.prop(st, "animatic_engine", text="")
        row = box.row(align=True)
        row.prop(st, "animatic_scale")
        box.prop(st, "animatic_note")
        row = box.row(align=True)
        row.scale_y = 1.3
        row.operator("cca.animatic", icon='FILE_MOVIE')
        row.operator("cca.open_export_folder", text="", icon='FILE_FOLDER').sub = "animatic"
        _wrap(box, context, "Shot names, camera and frame are written on every frame; music on the timeline "
                            "is included.")
        box = layout.box()
        box.label(text="Editing Software", icon='SEQUENCE')
        _wrap(box, context, "EDL and XML for Premiere Pro and DaVinci Resolve, FCPXML for Final Cut Pro.")
        row = box.row(align=True)
        row.scale_y = 1.3
        row.operator("cca.export_edit", icon='EXPORT')
        row.operator("cca.open_export_folder", text="", icon='FILE_FOLDER').sub = "edit"


class CCA_PT_export(_Section, bpy.types.Panel):
    bl_label = "Production Export"
    section = 'EXPORT'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        from .core import production_io
        layout.label(text="Export Folder:")
        layout.prop(st, "export_dir", text="")
        if not st.export_dir.strip():
            _wrap(layout, context, "Default: " + production_io.resolve_export_dir(st), 'INFO')
        elif st.export_dir.startswith("//") and not bpy.data.filepath:
            _wrap(layout, context, "File not saved yet - exports go to "
                  + production_io.resolve_export_dir(st), 'INFO')
        layout.prop(st, "export_scope", text="Cameras")
        if not production_io.fbx_available():
            _wrap(layout, context, "FBX exporter unavailable - enable the 'FBX format' add-on", 'ERROR')
        col = layout.column(align=True)
        col.operator("cca.export_fbx", text="Export Cameras (FBX)", icon='CAMERA_DATA').mode = 'CAMERAS'
        col.operator("cca.export_fbx", text="Export Camera Animation (FBX)", icon='ANIM').mode = 'ANIMATION'
        col.operator("cca.export_fbx", text="Export Camera Rig (FBX)", icon='OUTLINER_OB_EMPTY').mode = 'RIG'
        col = layout.column(align=True)
        col.operator("cca.export_ae", text="After Effects (.jsx)", icon='SCRIPT')
        col.operator("cca.export_unreal", text="Unreal Engine (FBX)", icon='EXPORT')
        col = layout.column(align=True)
        col.operator("cca.export_metadata", icon='TEXT')
        col.operator("cca.export_presets", icon='PRESET')
        row = layout.row(align=True)
        row.operator("cca.save_project", text="Save", icon='FILE_TICK').copy_to_export = False
        row.operator("cca.save_project", text="Save Copy", icon='DUPLICATE').copy_to_export = True


class CCA_PT_settings(_Section, bpy.types.Panel):
    bl_label = "Studio & About"
    section = 'EXPORT'

    def draw(self, context):
        layout = self.layout
        layout.operator("cca.create_workspace", text="Studio Workspace", icon='WORKSPACE')
        from . import bl_info
        v = ".".join(map(str, bl_info["version"]))
        box = layout.box()
        box.label(text=f"Cinematic Camera Pro {v}", icon='OUTLINER_OB_CAMERA')
        box.label(text="Ultimate Edition")
        box.label(text="No activation required")
        box.label(text="Quick menu: F7 in the 3D Viewport")
        col = layout.column(align=True)
        col.operator("cca.reset_settings", icon='PREFERENCES')
        sub = col.row(align=True)
        sub.alert = True
        sub.operator("cca.reset_all", icon='TRASH')


class CCA_PT_templates(_Section, bpy.types.Panel):
    bl_label = "Studio Templates"
    section = 'PRODUCTION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        _wrap(layout, context, "A complete commercial look built around your product in one click.")
        layout.prop(st, "template_choice", text="")
        row = layout.row(align=True)
        row.scale_y = 1.4
        row.operator("cca.template_apply", icon='SCENE')
        row = layout.row(align=True)
        row.prop(st, "template_name", text="")
        row.operator("cca.template_save", text="Save", icon='FILE_TICK')
        row.operator("cca.template_delete", text="", icon='TRASH')


class CCA_PT_brand(_Section, bpy.types.Panel):
    bl_label = "Brand Kit & End Card"
    section = 'PRODUCTION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        col = layout.column(align=True)
        col.prop(st, "brand_name")
        col.prop(st, "brand_slogan")
        col.prop(st, "brand_logo")
        col.prop(st, "brand_font")
        grid = layout.grid_flow(columns=2, even_columns=True, align=True)
        grid.prop(st, "brand_color_main")
        grid.prop(st, "brand_color_second")
        grid.prop(st, "brand_color_accent")
        grid.prop(st, "brand_color_text")
        layout.operator("cca.brand_apply", icon='COLOR')
        box = layout.box()
        box.label(text="End Card", icon='IMAGE_PLANE')
        row = box.row(align=True)
        row.prop(st, "endcard_length")
        row.prop(st, "endcard_fade")
        box.prop(st, "endcard_background")
        row = box.row(align=True)
        row.scale_y = 1.2
        row.enabled = _cam(context) is not None
        row.operator("cca.endcard_add", icon='ADD')
        row.operator("cca.endcard_remove", text="", icon='X')


class CCA_PT_exploded(_Section, bpy.types.Panel):
    bl_label = "Exploded View"
    section = 'PRODUCTION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        _wrap(layout, context, "Select the product's parts (or use a product with child parts). They fly "
                               "apart, hold, and come back together.")
        layout.prop(st, "explode_mode", expand=True)
        col = layout.column(align=True)
        col.prop(st, "explode_distance")
        col.prop(st, "explode_start")
        col.prop(st, "explode_duration")
        row = layout.row(align=True)
        row.scale_y = 1.2
        row.operator("cca.explode_add", icon='MOD_EXPLODE')
        row.operator("cca.explode_remove", text="", icon='X')


class CCA_PT_reflect_atmos(_Section, bpy.types.Panel):
    bl_label = "Reflective Floor & Atmosphere"
    section = 'LIGHTING'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        box = layout.box()
        box.label(text="Reflective Floor", icon='MOD_MIRROR')
        col = box.column(align=True)
        col.prop(st, "reflect_size")
        col.prop(st, "reflect_roughness")
        col.prop(st, "reflect_color", text="")
        row = box.row(align=True)
        row.operator("cca.reflect_add", icon='ADD')
        row.operator("cca.reflect_remove", text="", icon='X')
        box = layout.box()
        box.label(text="Atmosphere", icon='OUTLINER_DATA_VOLUME')
        col = box.column(align=True)
        col.prop(st, "atmos_haze")
        col.prop(st, "atmos_beam")
        col.prop(st, "atmos_beam_color", text="")
        col.prop(st, "atmos_dust")
        row = box.row(align=True)
        row.operator("cca.atmosphere_add", icon='ADD')
        row.operator("cca.atmosphere_remove", text="", icon='X')
        if context.scene.render.engine != 'CYCLES':
            _wrap(box, context, "Light shafts look best in Cycles.", 'INFO')


class CCA_PT_camfx(_Section, bpy.types.Panel):
    bl_label = "Dolly Zoom & Speed Ramp"
    section = 'ANIMATION'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        cam = _cam(context)
        rigged = rigmod.parts_for_camera(cam) is not None if cam else False
        col = layout.column(align=True)
        col.label(text="Dolly Zoom (Vertigo)", icon='CON_CAMERASOLVER')
        row = col.row(align=True)
        row.enabled = rigged
        row.operator("cca.dolly_zoom", text="Push In").direction = 'IN'
        row.operator("cca.dolly_zoom", text="Pull Out").direction = 'OUT'
        box = layout.box()
        box.label(text="Speed Ramp", icon='TIME')
        col = box.column(align=True)
        col.prop(st, "ramp_center")
        col.prop(st, "ramp_width")
        col.prop(st, "ramp_slow")
        row = box.row(align=True)
        row.enabled = cam is not None
        row.operator("cca.speed_ramp", icon='IPO_EASE_IN_OUT')
        row.operator("cca.speed_ramp_remove", text="", icon='X')


class CCA_PT_transitions(_Section, bpy.types.Panel):
    bl_label = "Shot Transitions"
    section = 'SHOTS'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        layout.prop(st, "transition_type", text="")
        layout.prop(st, "transition_length")
        row = layout.row(align=True)
        row.operator("cca.transitions_add", icon='ADD')
        row.operator("cca.transitions_remove", text="", icon='X')
        _wrap(layout, context, "Added at every cut of the shot sequence (Generate Shot Sequence first).")


class CCA_PT_quality(_Section, bpy.types.Panel):
    bl_label = "Render Quality"
    section = 'EXPORT'

    def draw(self, context):
        st = _st(context)
        layout = self.layout
        layout.prop(st, "quality_level", expand=True)
        row = layout.column(align=True)
        row.operator("cca.quality_apply", icon='CHECKMARK')
        row.operator("cca.quality_estimate", icon='TIME')
        if st.quality_estimate:
            _wrap(layout, context, st.quality_estimate, 'TIME')


classes = (
    CCA_PT_dashboard, CCA_PT_home, CCA_PT_smart_target, CCA_PT_smart_shot, CCA_PT_smart_advanced,
    CCA_PT_smart_rig, CCA_PT_view_record, CCA_UL_presets, CCA_PT_library_multi, CCA_PT_library_presets, CCA_PT_animation,
    CCA_PT_camfx, CCA_PT_shake, CCA_PT_paths, CCA_PT_collision, CCA_PT_lens, CCA_PT_anamorphic, CCA_PT_focus, CCA_PT_fx, CCA_PT_motion_blur,
    CCA_PT_backdrop, CCA_PT_podium, CCA_PT_lighting, CCA_PT_reflect_atmos,
    CCA_PT_composition, CCA_PT_guides, CCA_PT_compare, CCA_PT_shots, CCA_PT_transitions, CCA_PT_render_queue, CCA_PT_director,
    CCA_PT_product_mode, CCA_PT_templates, CCA_PT_brand, CCA_PT_exploded, CCA_PT_spin, CCA_PT_transparent, CCA_PT_batch,
    CCA_PT_film_mode, CCA_PT_output, CCA_PT_quality, CCA_PT_formats, CCA_PT_animatic, CCA_PT_export, CCA_PT_settings,
)
