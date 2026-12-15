"""Property definitions (scene settings, analysis results, shot list)."""

import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty, FloatProperty,
                       FloatVectorProperty, IntProperty, PointerProperty, StringProperty)

from .core import presets_data as pd
from .core import composition as composition_rules

# ---------------------------------------------------------------------------
# Update callbacks
# ---------------------------------------------------------------------------

_LIVE_GUARD = [False]


def _live_update(self, context):
    """Live camera preview: re-solve the active Cinematic camera."""
    if _LIVE_GUARD[0] or not self.live_preview:
        return
    from .core import rig as rigmod
    cam = context.scene.camera
    if not rigmod.is_cca_camera(cam):
        return
    _LIVE_GUARD[0] = True
    try:
        from . import operators_camera
        operators_camera.reframe_from_settings(context, cam, self, use_current_shot=False)
    except Exception as exc:  # never break the UI from an update callback
        print(f"[CCA] live preview skipped: {exc}")
    finally:
        _LIVE_GUARD[0] = False


def _fx_update(self, context):
    from .core import compositor
    try:
        compositor.update_group(context.scene, self)
    except Exception as exc:
        print(f"[CCA] FX update skipped: {exc}")


def _guide_update(self, context):
    from .core import composition
    cam = context.scene.camera
    if cam is not None and cam.type == 'CAMERA':
        from .core import history
        with history.recorded(context.scene):
            composition.sync_native_guides(cam.data, self)


def _redraw(self, context):
    for win in context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()


def _backdrop_update(self, context):
    from .core import backdrop
    try:
        backdrop.update_live(context.scene, self)
    except Exception as exc:
        print(f"[CCA] backdrop update skipped: {exc}")


def _backdrop_lock_update(self, context):
    from .core import backdrop
    for obj in backdrop.find_backdrops(context.scene):
        obj.hide_select = self.backdrop_lock


def _podium_update(self, context):
    from .core import studio_extras
    try:
        studio_extras.update_podium_material(self)
    except Exception as exc:
        print(f"[CCA] podium update skipped: {exc}")


def _card_update(self, context):
    from .core import studio_extras
    try:
        studio_extras.update_cards(self)
    except Exception as exc:
        print(f"[CCA] card update skipped: {exc}")


def _reflect_update(self, context):
    from .core import commercial
    commercial.update_reflect(self)


def _template_items(self, context):
    from .core import templates
    items = []
    try:
        tpls = templates.all_templates()
    except Exception:
        tpls = dict(templates.BUILTIN)
    for key, tpl in tpls.items():
        label = tpl.get("name", key)
        items.append((key, label, "Your template" if key.startswith("USER:") else "Built-in template"))
    _template_items.cache = items
    return items


_template_items.cache = []


def _collection_poll(self, coll):
    return coll.get("cca_role") is None


def _curve_poll(self, obj):
    return obj.type == 'CURVE'


def _camera_poll(self, obj):
    return obj.type == 'CAMERA'


def _empty_poll(self, obj):
    return obj.type == 'EMPTY'


def _enum(items_dict, fmt=lambda k, v: (k, v[0], v[-1] if isinstance(v[-1], str) else v[0])):
    return [fmt(k, v) for k, v in items_dict.items()]


# own translation context, so Blender's built-in catalogue (e.g. 'Home' = keyboard key) does not win
_CTX = {"translation_context": "CinematicCamera"} if "translation_context" in bpy.props.EnumProperty.__doc__ else {}

SECTIONS = [
    ('HOME', "Home", "Overview and one-click workflow", 'HOME', 0),
    ('SMART', "Smart Camera", "Subject analysis and smart camera generation", 'CAMERA_DATA', 1),
    ('LIBRARY', "Library", "Multi-camera coverage and the preset library", 'ASSET_MANAGER', 2),
    ('ANIMATION', "Animation", "Movements, rigs and camera shake", 'ANIM', 3),
    ('LENS', "Lens & Focus", "Camera formats, lenses and depth of field", 'OUTLINER_OB_CAMERA', 4),
    ('FX', "Cinematic FX", "Non-destructive compositor effects and motion blur", 'SHADERFX', 5),
    ('LIGHTING', "Studio", "Studio backdrop and subject-aware lighting", 'LIGHT_AREA', 6),
    ('COMPOSITION', "Composition", "Guides, analysis and composition rules", 'MOD_LATTICE', 7),
    ('SHOTS', "Shots", "Shot list, timeline markers and preview", 'SEQUENCE', 8),
    ('PRODUCTION', "Production", "Product commercial and film production modes", 'RENDER_ANIMATION', 9),
    ('EXPORT', "Export", "Output formats, exports and studio workspace", 'EXPORT', 10),
]


class CCA_AnalysisResult(bpy.types.PropertyGroup):
    valid: BoolProperty(default=False)
    object_count: IntProperty()
    primary: StringProperty()
    width: FloatProperty(unit='LENGTH')
    depth: FloatProperty(unit='LENGTH')
    height: FloatProperty(unit='LENGTH')
    radius: FloatProperty(unit='LENGTH')
    center: FloatVectorProperty(size=3, subtype='TRANSLATION')
    front: FloatVectorProperty(size=3, subtype='DIRECTION')
    point_count: IntProperty()
    animated: BoolProperty()
    orientation: StringProperty()
    proportion: StringProperty()


RENDER_STATUS = [
    ('TODO', "To Do", "Not started", 'CHECKBOX_DEHLT', 0),
    ('IN_PROGRESS', "In Progress", "Being worked on", 'TIME', 1),
    ('READY', "Ready to Render", "Approved for rendering", 'RENDER_STILL', 2),
    ('RENDERED', "Rendered", "Render finished", 'CHECKMARK', 3),
    ('APPROVED', "Approved", "Final, approved", 'SOLO_ON', 4),
]


class CCA_ShotItem(bpy.types.PropertyGroup):
    name: StringProperty(name="Shot Name", default="Shot")
    camera: PointerProperty(name="Camera", type=bpy.types.Object, poll=_camera_poll)
    shot_type: StringProperty(name="Shot Type")
    frame_start: IntProperty(name="Start", default=1)
    frame_end: IntProperty(name="End", default=120)
    animation_profile: StringProperty(name="Animation")
    notes: StringProperty(name="Production Notes")
    render_status: EnumProperty(name="Render Status", items=RENDER_STATUS, default='TODO')


class CCA_PresetEntry(bpy.types.PropertyGroup):
    name: StringProperty()
    file_stem: StringProperty()
    category: StringProperty()
    builtin: BoolProperty()


class CCA_Settings(bpy.types.PropertyGroup):
    ui_section: EnumProperty(name="Section", items=SECTIONS, default='HOME', **_CTX)
    ui_show_advanced: BoolProperty(name="Advanced Positioning", default=False)
    ui_show_analysis: BoolProperty(name="Analysis Details", default=True)

    # --- Target ------------------------------------------------------------
    target_mode: EnumProperty(name="Target", items=[
        ('ACTIVE', "Active Object", "Frame the active object", 'OBJECT_DATA', 0),
        ('SELECTED', "Selected Objects", "Frame all selected objects together", 'RESTRICT_SELECT_OFF', 1),
        ('COLLECTION', "Collection", "Frame every object of a collection", 'OUTLINER_COLLECTION', 2),
        ('OBJECT', "Camera Target", "Frame a chosen object", 'PIVOT_CURSOR', 3),
        ('EMPTY', "Custom Empty", "Frame around a custom empty", 'EMPTY_AXIS', 4),
    ], default='ACTIVE')
    target_collection: PointerProperty(name="Collection", type=bpy.types.Collection)
    target_object: PointerProperty(name="Target Object", type=bpy.types.Object)
    target_empty: PointerProperty(name="Target Empty", type=bpy.types.Object, poll=_empty_poll)
    empty_target_size: FloatProperty(name="Subject Size", default=1.0, min=0.001, unit='LENGTH',
                                     description="Approximate size of the subject around the custom empty")
    include_children: BoolProperty(name="Include Children", default=True,
                                   description="Include child objects of the target in the framing")
    subject_front_axis: EnumProperty(name="Subject Front", items=[
        ('AUTO', "Auto (-Y)", "Use the object's local -Y axis (Blender front convention)"),
        ('NEG_Y', "-Y", "Object faces its local -Y"), ('POS_Y', "+Y", "Object faces its local +Y"),
        ('POS_X', "+X", "Object faces its local +X"), ('NEG_X', "-X", "Object faces its local -X"),
        ('WORLD', "World", "Ignore object rotation; front = world -Y"),
    ], default='AUTO')
    analysis_precision: EnumProperty(name="Precision", items=[
        ('GEOMETRY', "Geometry", "Use evaluated vertices for tight framing"),
        ('BOUNDS', "Bounding Boxes", "Use oriented bounding boxes (fastest)"),
    ], default='GEOMETRY')
    follow_subject: BoolProperty(name="Follow Animated Subject", default=True,
                                 description="Parent the camera target to the subject so rigs follow its animation")
    analysis: PointerProperty(type=CCA_AnalysisResult)

    # --- Smart camera ---------------------------------------------------------
    shot_category: EnumProperty(name="Category", items=pd.SHOT_CATEGORIES, default='PRODUCT', update=_live_update)
    shot_product: EnumProperty(name="Product Shot", items=pd.shot_items('PRODUCT'), update=_live_update)
    shot_film: EnumProperty(name="Film Shot", items=pd.shot_items('FILM'), update=_live_update)
    shot_hero: EnumProperty(name="Hero Angle", items=pd.shot_items('HERO'), update=_live_update)
    reuse_existing: BoolProperty(name="Update Existing Shot", default=True,
                                 description="Regenerating the same shot for the same subject updates its rig "
                                             "instead of creating a duplicate")
    auto_dof: BoolProperty(name="Smart Depth of Field", default=True,
                           description="Enable DoF focused on the shot's aim point")
    live_preview: BoolProperty(name="Live Preview", default=False,
                               description="Re-frame the active Cinematic camera whenever a setting changes")
    adj_azimuth: FloatProperty(name="Horizontal Angle", default=0.0, min=-180, max=180, update=_live_update,
                               description="Offset added to the preset azimuth (degrees)")
    adj_elevation: FloatProperty(name="Vertical Angle", default=0.0, min=-80, max=80, update=_live_update,
                                 description="Offset added to the preset elevation (degrees)")
    adj_roll: FloatProperty(name="Roll", default=0.0, min=-45, max=45, update=_live_update,
                            description="Camera roll (Dutch tilt) added to the preset (degrees)")
    adj_aim_height: FloatProperty(name="Target Height", default=0.0, min=-1, max=1, update=_live_update,
                                  description="Move the aim point up/down (fraction of half the subject height)")
    use_custom_lens: BoolProperty(name="Custom Focal Length", default=False, update=_live_update)
    custom_lens: FloatProperty(name="Focal Length", default=50.0, min=1.0, max=5000.0, unit='CAMERA',
                               update=_live_update)
    use_custom_margins: BoolProperty(name="Custom Margins", default=False, update=_live_update)
    margin_x: FloatProperty(name="Horizontal Margin", default=0.12, min=0.0, max=0.9, update=_live_update,
                            description="Empty band left/right of the subject (fraction of half frame)")
    margin_y: FloatProperty(name="Vertical Margin", default=0.12, min=0.0, max=0.9, update=_live_update,
                            description="Empty band above/below the subject (fraction of half frame)")
    use_custom_placement: BoolProperty(name="Custom Placement", default=False, update=_live_update)
    place_x: FloatProperty(name="Horizontal Framing", default=0.0, min=-0.7, max=0.7, update=_live_update,
                           description="Subject position in frame, -1 = left edge, 1 = right edge")
    place_y: FloatProperty(name="Vertical Framing", default=0.0, min=-0.7, max=0.7, update=_live_update,
                           description="Subject position in frame, -1 = bottom edge, 1 = top edge")
    distance_scale: FloatProperty(name="Distance", default=1.0, min=0.2, max=10.0, update=_live_update,
                                  description="Multiplier on the solved camera distance")
    fit_mode: EnumProperty(name="Fit", items=[
        ('DISTANCE', "Solve Distance", "Keep the focal length, compute the camera distance"),
        ('LENS', "Solve Focal Length", "Keep the camera distance, compute the focal length"),
    ], default='DISTANCE', update=_live_update)
    fixed_distance: FloatProperty(name="Camera Distance", default=5.0, min=0.01, unit='LENGTH', update=_live_update)
    respect_ground: BoolProperty(name="Stay Above Ground", default=True, update=_live_update,
                                 description="Raise the camera if it would go below the subject's base")

    # --- Camera body / lens ---------------------------------------------------
    camera_body: EnumProperty(name="Camera Format", items=[
        (k, v[0], v[4]) for k, v in pd.CAMERA_BODIES.items()] + [('CUSTOM', "Custom Sensor", "Custom sensor size")],
        default='BLENDER', update=_live_update)
    custom_sensor_width: FloatProperty(name="Sensor Width", default=36.0, min=1.0, max=100.0, unit='CAMERA')
    custom_sensor_height: FloatProperty(name="Sensor Height", default=24.0, min=1.0, max=100.0, unit='CAMERA')
    custom_sensor_fit: EnumProperty(name="Sensor Fit", items=[
        ('AUTO', "Auto", ""), ('HORIZONTAL', "Horizontal", ""), ('VERTICAL', "Vertical", "")], default='AUTO')
    lens_choice: EnumProperty(name="Lens", items=[(k, v[1], f"{v[0]:.0f} mm") for k, v in pd.LENSES.items()]
                              + [('CUSTOM', "Custom Focal Length", "")], default='L50')
    lens_custom_mm: FloatProperty(name="Focal Length", default=50.0, min=1.0, max=5000.0, unit='CAMERA')
    lens_kit: EnumProperty(name="Lens Preset", items=[(k, v[0], "") for k, v in pd.LENS_KITS.items()])
    keep_framing: BoolProperty(name="Keep Subject Size", default=True,
                               description="Move the camera when changing focal length so the subject keeps its size "
                                           "(changes perspective, not framing)")

    # --- Focus ---------------------------------------------------------------
    focus_mode: EnumProperty(name="Focus", items=[
        ('AUTO', "Smart Auto Focus", "Focus on the rig's aim point (follows movement)"),
        ('OBJECT', "Object Focus", "Focus on a chosen object"),
        ('MANUAL', "Manual Distance", "Fixed focus distance"),
    ], default='AUTO')
    focus_object: PointerProperty(name="Focus Object", type=bpy.types.Object)
    manual_focus_distance: FloatProperty(name="Focus Distance", default=5.0, min=0.0, unit='LENGTH')
    dof_preset: EnumProperty(name="DoF Preset", items=[
        ('KEEP_SHARP', "Keep Subject Sharp", "Smallest f-stop that keeps the full subject sharp"),
        ('PRODUCT', "Product Macro Focus", "Crisp product with gentle fall-off"),
        ('PORTRAIT', "Cinematic Portrait", "Face sharp, background melts"),
        ('SEPARATION', "Background Separation", "Sharp subject, clearly soft background"),
        ('MACRO', "Macro Detail", "Thin focal slice on the detail"),
        ('FILM', "Anamorphic Film", "Shallow focus with oval bokeh"),
        ('DEEP', "Deep Focus", "Everything sharp (f/11)"),
        ('MANUAL', "Manual", "Use the f-stop and bokeh values below"),
    ], default='KEEP_SHARP')
    f_stop: FloatProperty(name="F-Stop", default=4.0, min=0.5, max=64.0)
    aperture_blades: IntProperty(name="Blades", default=9, min=0, max=16,
                                 description="0 = perfectly round bokeh")
    aperture_rotation: FloatProperty(name="Blade Rotation", default=0.0, subtype='ANGLE')
    aperture_ratio: FloatProperty(name="Bokeh Ratio", default=1.0, min=0.01, max=4.0,
                                  description="Values above 1 give anamorphic oval bokeh")
    rack_object_b: PointerProperty(name="Rack To", type=bpy.types.Object,
                                   description="Second object for a rack focus")
    rack_start: IntProperty(name="Rack Start", default=1)
    rack_duration: IntProperty(name="Rack Duration", default=24, min=1)

    # --- Animation -----------------------------------------------------------
    movement: EnumProperty(name="Movement", items=pd.MOVEMENTS, default='PUSH_IN')
    start_frame: IntProperty(name="Start Frame", default=1)
    duration: IntProperty(name="Duration", default=120, min=1, max=100000)
    move_amount: FloatProperty(name="Movement Distance", default=0.35, min=0.0, max=3.0,
                               description="Travel as a fraction of the camera-to-subject distance")
    speed: FloatProperty(name="Speed", default=1.0, min=0.05, max=10.0,
                         description="Higher = the move completes in fewer frames")
    ease_in: FloatProperty(name="Ease In", default=0.8, min=0.0, max=1.0, subtype='FACTOR')
    ease_out: FloatProperty(name="Ease Out", default=0.8, min=0.0, max=1.0, subtype='FACTOR')
    acceleration: FloatProperty(name="Acceleration", default=0.5, min=0.0, max=1.0, subtype='FACTOR',
                                description="How gradually the move ramps up")
    deceleration: FloatProperty(name="Deceleration", default=0.5, min=0.0, max=1.0, subtype='FACTOR',
                                description="How gradually the move settles")
    smoothness: FloatProperty(name="Smoothness", default=0.8, min=0.0, max=1.0, subtype='FACTOR',
                              description="0 = linear, <0.5 = sharp corners, >=0.5 = smooth curves")
    motion_intensity: FloatProperty(name="Motion Intensity", default=1.0, min=0.0, max=5.0)
    loop_animation: BoolProperty(name="Loop", default=False,
                                 description="Ping-pong the move forever (orbits loop seamlessly)")
    reverse_animation: BoolProperty(name="Reverse", default=False)
    direction: EnumProperty(name="Direction", items=[
        ('POSITIVE', "Counter-Clockwise / Right", ""), ('NEGATIVE', "Clockwise / Left", "")], default='POSITIVE')
    anim_mode: EnumProperty(name="Existing Animation", items=[
        ('REPLACE', "Replace Channels", "Rewrite only the channels this movement uses"),
        ('EXTEND', "Extend", "Start where the existing animation ends"),
        ('NEW_ACTION', "New Action", "Keep previous actions (fake user) and create new ones"),
    ], default='REPLACE')
    keep_in_focus: BoolProperty(name="Keep Subject in Focus", default=True)
    fit_scene_range: BoolProperty(name="Extend Scene Range", default=True,
                                  description="Grow the scene frame range to include the move")

    # --- Shake ---------------------------------------------------------------
    shake_profile: EnumProperty(name="Shake Profile", items=[(k, v[0], "") for k, v in pd.SHAKE.items()],
                                default='HANDHELD_DOC')
    shake_intensity: FloatProperty(name="Intensity", default=1.0, min=0.0, max=10.0)
    shake_frequency: FloatProperty(name="Frequency", default=1.0, min=0.05, max=20.0)
    shake_translation: FloatProperty(name="Translation", default=1.0, min=0.0, max=5.0)
    shake_rotation: FloatProperty(name="Rotation", default=1.0, min=0.0, max=5.0)
    shake_randomness: FloatProperty(name="Randomness", default=0.5, min=0.0, max=1.0, subtype='FACTOR')
    shake_decay: FloatProperty(name="Decay", default=0.0, min=0.0, max=1.0, subtype='FACTOR',
                               description="Fraction of the range over which the shake fades out")
    shake_use_range: BoolProperty(name="Limit Frame Range", default=False)
    shake_start: IntProperty(name="Shake Start", default=1)
    shake_duration: IntProperty(name="Shake Duration", default=48, min=1)
    shake_seed: IntProperty(name="Seed", default=1, min=0)

    # --- Lighting --------------------------------------------------------------
    lighting_preset: EnumProperty(name="Lighting", items=[(k, v[0], v[1]) for k, v in pd.LIGHTING.items()],
                                  default='PRO_PRODUCT')
    light_intensity: FloatProperty(name="Light Power", default=1.0, min=0.0, max=100.0)
    light_distance: FloatProperty(name="Light Distance", default=1.0, min=0.2, max=10.0)
    light_softness: FloatProperty(name="Shadow Softness", default=1.0, min=0.0, max=10.0,
                                  description="Scales light sizes (bigger = softer shadows)")
    light_tint: FloatVectorProperty(name="Light Color", subtype='COLOR', size=3, min=0.0, max=1.0,
                                    default=(1.0, 1.0, 1.0))
    light_use_constraints: BoolProperty(name="Aim With Constraints", default=True,
                                        description="Lights keep pointing at the subject when moved")
    light_replace_previous: BoolProperty(name="Replace Previous CCA Rig", default=True,
                                         description="Replace lights this add-on created for the same subject "
                                                     "(your own lights are never touched)")

    # --- Composition -----------------------------------------------------------
    composition_rule: EnumProperty(name="Composition", items=[
        (k, v[0], v[1]) for k, v in composition_rules.RULES.items()], default='THIRDS')
    guide_thirds: BoolProperty(name="Thirds", default=True, update=_guide_update)
    guide_golden: BoolProperty(name="Golden Ratio", default=False, update=_guide_update)
    guide_golden_triangle: BoolProperty(name="Golden Triangle", default=False, update=_guide_update)
    guide_harmony: BoolProperty(name="Harmonious Triangle", default=False, update=_guide_update)
    guide_center: BoolProperty(name="Center", default=False, update=_guide_update)
    guide_diagonal: BoolProperty(name="Diagonal", default=False, update=_guide_update)
    guide_safe_areas: BoolProperty(name="Safe Areas", default=False, update=_guide_update)
    guide_flip: BoolProperty(name="Mirror", default=False, update=_guide_update)
    overlay_enabled: BoolProperty(name="Custom Overlay", default=False, update=_redraw)
    overlay_spiral: BoolProperty(name="Golden Spiral", default=False, update=_redraw)
    overlay_spiral_flip_y: BoolProperty(name="Flip Spiral Vertically", default=False, update=_redraw)
    overlay_leading_lines: BoolProperty(name="Leading Lines", default=False, update=_redraw)
    aspect_guide: EnumProperty(name="Aspect Guide", items=pd.ASPECT_GUIDES, default='NONE', update=_redraw)
    overlay_color: FloatVectorProperty(name="Overlay Color", subtype='COLOR', size=4, min=0.0, max=1.0,
                                       default=(1.0, 0.55, 0.1, 0.85), update=_redraw)

    # --- Multi camera -------------------------------------------------------------
    coverage: EnumProperty(name="Coverage", items=[
        ('4', "4-Camera Product Coverage", ""), ('8', "8-Camera Product Coverage", ""),
        ('12', "12-Camera Full Coverage", ""), ('16', "16-Camera Production Coverage", ""),
        ('PRO', "Pro Product Angle Set (10)", "Hero, front, both three-quarters, profile, catalogue, top, low, "
                                               "detail and rear - each with its own lens"),
        ('CUSTOM', "Custom Camera Layout", "Evenly spaced ring of cameras")], default='8')
    custom_count: IntProperty(name="Cameras", default=6, min=1, max=64)
    custom_elevation: FloatProperty(name="Elevation", default=15.0, min=-80, max=85)
    custom_start_az: FloatProperty(name="Start Angle", default=0.0, min=-180, max=180)
    custom_arc: FloatProperty(name="Arc", default=360.0, min=1.0, max=360.0)
    custom_ring_shot: EnumProperty(name="Base Shot", items=pd.shot_items(), default='THREE_QUARTER')
    multi_add_shots: BoolProperty(name="Add to Shot Manager", default=True)
    multi_shot_length: IntProperty(name="Frames per Shot", default=48, min=1)
    multi_animate: BoolProperty(name="Animate Each Camera", default=False,
                                description="Give every camera its shot profile's default movement")

    # --- Compositor FX -----------------------------------------------------------
    fx_enabled: BoolProperty(name="Enable Effects", default=True, update=_fx_update)
    fx_distortion: BoolProperty(name="Lens Distortion", default=False, update=_fx_update)
    fx_distortion_amount: FloatProperty(name="Amount", default=0.15, min=-1.0, max=1.0, update=_fx_update)
    fx_chromatic: BoolProperty(name="Chromatic Aberration", default=False, update=_fx_update)
    fx_chromatic_amount: FloatProperty(name="Amount", default=0.25, min=0.0, max=1.0, update=_fx_update)
    fx_streaks: BoolProperty(name="Anamorphic Streaks", default=False, update=_fx_update)
    fx_streaks_amount: FloatProperty(name="Amount", default=0.3, min=0.0, max=1.0, update=_fx_update)
    fx_glow: BoolProperty(name="Glow", default=False, update=_fx_update)
    fx_glow_amount: FloatProperty(name="Amount", default=0.25, min=0.0, max=1.0, update=_fx_update)
    fx_bloom: BoolProperty(name="Bloom", default=False, update=_fx_update)
    fx_bloom_amount: FloatProperty(name="Amount", default=0.3, min=0.0, max=1.0, update=_fx_update)
    fx_halation: BoolProperty(name="Halation", default=False, update=_fx_update)
    fx_halation_amount: FloatProperty(name="Amount", default=0.25, min=0.0, max=1.0, update=_fx_update)
    fx_contrast: BoolProperty(name="Cinematic Contrast", default=False, update=_fx_update)
    fx_contrast_amount: FloatProperty(name="Amount", default=0.3, min=0.0, max=1.0, update=_fx_update)
    fx_highlights: BoolProperty(name="Highlight Control", default=False, update=_fx_update)
    fx_highlights_amount: FloatProperty(name="Amount", default=0.3, min=0.0, max=1.0, update=_fx_update)
    fx_grade_enabled: BoolProperty(name="Color Grade", default=False, update=_fx_update)
    fx_grade: EnumProperty(name="Grade", items=[(k, v[0], "") for k, v in pd.GRADES.items()],
                           default='NEUTRAL', update=_fx_update)
    fx_grade_strength: FloatProperty(name="Strength", default=1.0, min=0.0, max=2.0, update=_fx_update)
    fx_vignette: BoolProperty(name="Vignette", default=False, update=_fx_update)
    fx_vignette_amount: FloatProperty(name="Amount", default=0.3, min=0.0, max=1.0, update=_fx_update)
    fx_grain: BoolProperty(name="Film Grain", default=False, update=_fx_update)
    fx_grain_amount: FloatProperty(name="Amount", default=0.2, min=0.0, max=1.0, update=_fx_update)
    motion_blur: BoolProperty(name="Motion Blur", default=False)
    motion_blur_shutter: FloatProperty(name="Shutter", default=0.5, min=0.0, max=2.0,
                                       description="0.5 = 180° film shutter")
    motion_blur_position: EnumProperty(name="Position", items=[
        ('START', "Start on Frame", ""), ('CENTER', "Center on Frame", ""), ('END', "End on Frame", "")],
        default='CENTER')

    # --- Production modes -------------------------------------------------------
    commercial_style: EnumProperty(name="Commercial Style", items=[
        (k, v["name"], "") for k, v in pd.COMMERCIAL_STYLES.items()], default='LUXURY_AD')
    prod_add_coverage: BoolProperty(name="Generate 4-Camera Coverage", default=True)
    prod_apply_fx: BoolProperty(name="Apply Compositor Look", default=True)
    prod_apply_output: BoolProperty(name="Apply Output Format", default=True)
    prod_animate: BoolProperty(name="Animate Hero Camera", default=True)
    prod_lighting: BoolProperty(name="Build Studio Lighting", default=True)
    film_partner: PointerProperty(name="Second Character", type=bpy.types.Object,
                                  description="Partner for dialogue coverage")
    film_action_preset: EnumProperty(name="Action Preset", items=[
        ('CHASE', "Chase / Pursuit", "Tracking + handheld running shake"),
        ('IMPACT', "Impact Hit", "Low hero angle + explosion shake at the current frame"),
        ('STANDOFF', "Standoff", "Wide symmetrical + slow push"),
        ('REVEAL', "Hero Reveal", "Low-angle crane up reveal"),
    ], default='CHASE')
    transition_frames: IntProperty(name="Whip Length", default=6, min=2, max=48)

    # --- Shots ---------------------------------------------------------------
    shot_index: IntProperty(default=0)
    compare_a: PointerProperty(name="Camera A", type=bpy.types.Object, poll=_camera_poll)
    compare_b: PointerProperty(name="Camera B", type=bpy.types.Object, poll=_camera_poll)

    # --- Output / export -----------------------------------------------------------
    output_mode: EnumProperty(name="Output", items=[
        ('PLATFORM', "Platform", "Social / production platform presets"),
        ('RESOLUTION', "Resolution", "Plain resolution presets")], default='PLATFORM')
    platform: EnumProperty(name="Platform", items=[(k, v[0], v[4]) for k, v in pd.PLATFORMS.items()],
                           default='YOUTUBE')
    resolution_preset: EnumProperty(name="Resolution", items=[(k, v[0], "") for k, v in pd.RESOLUTIONS.items()]
                                    + [('CUSTOM', "Custom Resolution", "")], default='HD')
    custom_res_x: IntProperty(name="Width", default=1920, min=4, max=65536)
    custom_res_y: IntProperty(name="Height", default=1080, min=4, max=65536)
    output_set_fps: BoolProperty(name="Also Set Frame Rate", default=False)
    export_dir: StringProperty(name="Export Folder", subtype='DIR_PATH', default="",
                             description="Empty: a 'cinematic_export' folder next to the .blend file (or in your home folder if unsaved)")
    export_scope: EnumProperty(name="Cameras", items=[
        ('ACTIVE', "Active Camera", ""), ('ALL', "All Cinematic Cameras", ""),
        ('SHOTS', "Shot Manager Cameras", "")], default='ALL')

    # --- Studio backdrop --------------------------------------------------------------
    backdrop_style: EnumProperty(name="Backdrop", items=[
        ('SWEEP', "Sweep (L-Curve)", "Floor curving up into one back wall - classic product sweep"),
        ('CYCLORAMA', "Cyclorama (3 Walls)", "Floor, back and side walls with rounded corners"),
        ('ROUND', "Round Studio (360°)", "Circular cyclorama all around the subject - for orbits and turntables")],
        default='SWEEP')
    backdrop_color: FloatVectorProperty(name="Backdrop Color", subtype='COLOR', size=3, min=0.0, max=1.0,
                                        default=(0.9, 0.9, 0.9), update=_backdrop_update)
    backdrop_roughness: FloatProperty(name="Roughness", default=0.65, min=0.0, max=1.0, update=_backdrop_update)
    backdrop_glow: FloatProperty(name="Self Illumination", default=0.0, min=0.0, max=5.0, update=_backdrop_update,
                                 description="Lets the backdrop emit its own colour, e.g. for a clean pure-white background")
    backdrop_size: FloatProperty(name="Size", default=1.0, min=0.25, max=10.0,
                                 description="Scale of the backdrop relative to the automatic size")
    backdrop_curve: FloatProperty(name="Curve Radius", default=1.0, min=0.1, max=2.5,
                                  description="Radius of the curved cove between floor and walls")
    backdrop_smoothness: IntProperty(name="Curve Segments", default=16, min=4, max=64)
    backdrop_lock: BoolProperty(name="Not Selectable", default=True, update=_backdrop_lock_update,
                                description="Clicks in the viewport go through the backdrop to your model")

    # --- Render queue & storyboard ---------------------------------------------------
    render_which: EnumProperty(name="Render", items=[
        ('PENDING', "Not Yet Rendered", "Every shot whose status is not Rendered / Approved"),
        ('READY', "Ready to Render", "Only shots marked 'Ready to Render'"),
        ('ALL', "All Shots", "Every shot in the list"),
        ('SELECTED', "Selected Shot", "Only the selected shot")], default='PENDING')
    render_mark_done: BoolProperty(name="Mark as Rendered", default=True)
    storyboard_frame: EnumProperty(name="Frame", items=[
        ('START', "First Frame", ""), ('MIDDLE', "Middle Frame", "")], default='MIDDLE')
    storyboard_engine: EnumProperty(name="Preview", items=[
        ('WORKBENCH', "Fast (Workbench)", "Quick solid-shaded previews"),
        ('SCENE', "Scene Render Engine", "Use the scene's own render engine (slower)")], default='WORKBENCH')
    storyboard_scale: IntProperty(name="Resolution %", default=40, min=10, max=100, subtype='PERCENTAGE')
    storyboard_columns: IntProperty(name="Columns", default=3, min=1, max=6)

    # --- Live director / beat cuts ------------------------------------------------------
    director_clear_shot_markers: BoolProperty(name="Remove Shot Markers", default=True,
        description="Shot-list markers also switch cameras; remove them while cutting live (they can be rebuilt)")
    director_clear_cuts: BoolProperty(name="Start Fresh", default=True,
                                      description="Remove previous live cuts when a new take starts")
    beat_file: StringProperty(name="Music", subtype='FILE_PATH', default="")
    beat_every: EnumProperty(name="Cut Every", items=[
        ('1', "Beat", ""), ('2', "2 Beats", ""), ('4', "Bar (4 Beats)", ""), ('8', "2 Bars", ""),
        ('16', "4 Bars", "")], default='4')
    beat_offset: IntProperty(name="Skip Beats", default=0, min=0, max=64)
    beat_start_frame: IntProperty(name="Music Start", default=1)
    beat_add_sound: BoolProperty(name="Add Music to Timeline", default=True)
    beat_set_range: BoolProperty(name="Fit Scene to Music", default=True)
    beat_bpm: FloatProperty(name="Detected Tempo", default=0.0)
    beat_count: IntProperty(name="Beats", default=0)

    # --- Curve path / A->B / collision -----------------------------------------------
    path_curve: PointerProperty(name="Path Curve", type=bpy.types.Object, poll=_curve_poll)
    path_ease: EnumProperty(name="Speed", items=[
        ('LINEAR', "Constant Speed", ""), ('EASE', "Ease In & Out", ""),
        ('EASE_IN', "Ease In", ""), ('EASE_OUT', "Ease Out", "")], default='EASE')
    pose_a_set: BoolProperty(default=False)
    pose_a_pos: FloatVectorProperty(size=3, subtype='TRANSLATION')
    pose_a_aim: FloatVectorProperty(size=3, subtype='TRANSLATION')
    pose_a_lens: FloatProperty(default=50.0)
    pose_a_roll: FloatProperty(default=0.0)
    pose_b_set: BoolProperty(default=False)
    pose_b_pos: FloatVectorProperty(size=3, subtype='TRANSLATION')
    pose_b_aim: FloatVectorProperty(size=3, subtype='TRANSLATION')
    pose_b_lens: FloatProperty(default=50.0)
    pose_b_roll: FloatProperty(default=0.0)
    collision_clearance: FloatProperty(name="Wall Clearance", default=0.04, min=0.0, max=0.5, subtype='FACTOR',
                                       description="Gap kept in front of walls, as a fraction of the camera distance")
    collision_keep_framing: BoolProperty(name="Keep Framing", default=True,
        description="Widen the lens as the camera moves closer, so the subject keeps its size in frame")
    collision_step: IntProperty(name="Check Every", default=1, min=1, max=10, description="Frames between checks")

    # --- 360 spin -----------------------------------------------------------------------
    spin_frames: EnumProperty(name="Images", items=[
        ('24', "24 (15°)", ""), ('36', "36 (10°)", ""), ('72', "72 (5°)", "")], default='36')
    spin_start: IntProperty(name="Start Frame", default=1, min=0)
    spin_follow_studio: BoolProperty(name="Studio Turns With Camera", default=True,
        description="Add-on lights and backdrop orbit with the camera, so the product appears to turn under constant light")

    # --- Backdrop gradient ---------------------------------------------------------------
    backdrop_gradient: BoolProperty(name="Gradient", default=False, update=_backdrop_update,
        description="Blend from the backdrop colour at the floor to a second colour at the top")
    backdrop_color2: FloatVectorProperty(name="Top Color", subtype='COLOR', size=3, min=0.0, max=1.0,
                                         default=(0.35, 0.35, 0.38), update=_backdrop_update)
    backdrop_halo: FloatProperty(name="Halo", default=0.0, min=0.0, max=1.0, update=_backdrop_update,
        description="Soft light spot on the backdrop behind the subject")
    backdrop_halo_size: FloatProperty(name="Halo Size", default=1.0, min=0.2, max=4.0, update=_backdrop_update)

    # --- Podium ---------------------------------------------------------------------------
    podium_reframe: BoolProperty(name="Reframe Camera", default=True,
                                 description="Re-frame the active camera so the podium's top edge is in view")
    podium_style: EnumProperty(name="Podium", items=[
        ('CYLINDER', "Cylinder", "Round plinth with a soft top edge"),
        ('BOX', "Box", "Square plinth with bevelled edges"),
        ('STEPS', "Steps", "Two round tiers - a premium display stand"),
        ('HEX', "Hexagon", "Six-sided plinth")], default='CYLINDER')
    podium_color: FloatVectorProperty(name="Podium Color", subtype='COLOR', size=3, min=0.0, max=1.0,
                                      default=(0.95, 0.95, 0.95), update=_podium_update)
    podium_roughness: FloatProperty(name="Roughness", default=0.45, min=0.0, max=1.0, update=_podium_update)
    podium_size: FloatProperty(name="Width", default=1.0, min=0.3, max=4.0,
        description="Podium width relative to the product footprint")
    podium_height: FloatProperty(name="Height", default=1.0, min=0.05, max=6.0)

    # --- Reflector / flag cards -------------------------------------------------------------
    card_mode: EnumProperty(name="Cards", items=[
        ('WHITE', "White Bounce", "A white card that bounces soft fill light into the shadow side"),
        ('BLACK', "Black Flag", "A black card that deepens one side (negative fill) for more contrast"),
        ('BOTH', "Bounce + Flag", "White bounce on the fill side, black flag on the other")], default='WHITE')
    card_side: EnumProperty(name="Side", items=[
        ('AUTO', "Auto", "Opposite the add-on key light (camera left when there is none)"),
        ('LEFT', "Left", "Camera left"), ('RIGHT', "Right", "Camera right")], default='AUTO')
    card_distance: FloatProperty(name="Distance", default=1.0, min=0.3, max=4.0)
    card_bounce: FloatProperty(name="Bounce", default=0.35, min=0.0, max=5.0, update=_card_update,
        description="Extra light from the white card (also visible in EEVEE)")

    # --- Transparent PNG ------------------------------------------------------------------------
    transparent_shadow: BoolProperty(name="Soft Shadow", default=True,
        description="Keep the product's shadow on a transparent background (Cycles shadow catcher)")
    transparent_keep_podium: BoolProperty(name="Keep Podium", default=True)
    transparent_samples: IntProperty(name="Samples", default=64, min=1, max=4096)
    transparent_denoise: BoolProperty(name="Denoise", default=True)

    # --- Batch product shoot -------------------------------------------------------------------
    batch_source: EnumProperty(name="Products", items=[
        ('COLLECTION', "Collection", "Every top-level object in a collection is one product"),
        ('SELECTED', "Selected", "Every selected top-level object is one product")], default='COLLECTION')
    batch_collection: PointerProperty(name="Collection", type=bpy.types.Collection, poll=_collection_poll)
    batch_backdrop: BoolProperty(name="Backdrop", default=True)
    batch_podium: BoolProperty(name="Podium", default=False)
    batch_lighting: BoolProperty(name="Lighting", default=True)
    batch_transparent: BoolProperty(name="Transparent PNG", default=False,
        description="Transparent background with shadow instead of the backdrop")
    batch_keep: BoolProperty(name="Keep Setups", default=False,
        description="Keep each product's camera, lights and backdrop after rendering")

    # --- Multi-format ---------------------------------------------------------------------------
    format_16_9: BoolProperty(name="16:9 YouTube", default=True)
    format_9_16: BoolProperty(name="9:16 Reels / TikTok", default=True)
    format_1_1: BoolProperty(name="1:1 Instagram", default=True)
    format_4_5: BoolProperty(name="4:5 Instagram Portrait", default=False)
    formats_animation: BoolProperty(name="Whole Animation", default=False,
        description="Render the frame range instead of the current frame")

    # --- Animatic -------------------------------------------------------------------------------
    animatic_engine: EnumProperty(name="Engine", items=[
        ('WORKBENCH', "Fast (Workbench)", "Quick grey preview"),
        ('SCENE', "Scene Engine", "The scene's own render engine (slower)")], default='WORKBENCH')
    animatic_scale: IntProperty(name="Size %", default=50, min=10, max=100, subtype='PERCENTAGE')
    animatic_note: StringProperty(name="Note", default="", description="Text burned into every frame")

    # --- Anamorphic -----------------------------------------------------------------------------
    anamorphic_aspect: BoolProperty(name="2.39:1 Frame", default=True)
    anamorphic_streaks: BoolProperty(name="Horizontal Flares", default=True)
    anamorphic_dof: BoolProperty(name="Oval Bokeh", default=True,
        description="Turn depth of field on so the oval bokeh shows")

    # --- Camera from view / live recording -----------------------------------------------------
    show_tour: BoolProperty(name="First Steps", default=True)
    view_cam_add_shot: BoolProperty(name="Add to Shots", default=True)
    record_sensitivity: FloatProperty(name="Sensitivity", default=1.0, min=0.1, max=5.0)
    record_smooth: IntProperty(name="Smoothing", default=3, min=0, max=24,
        description="Frames averaged after recording (0 = raw hand movement)")
    record_mode: EnumProperty(name="Mouse", items=[
        ('ORBIT', "Orbit + Crane", "Left/right orbits around the subject, up/down cranes"),
        ('PAN', "Pan + Tilt", "Left/right and up/down move where the camera looks")], default='ORBIT')

    # --- Exploded view ---------------------------------------------------------------------------
    explode_mode: EnumProperty(name="Direction", items=[
        ('RADIAL', "Outwards", "Every part flies away from the product centre"),
        ('VERTICAL', "Stacked", "Parts separate along the product's up axis in their stacking order")],
        default='RADIAL')
    explode_distance: FloatProperty(name="Distance", default=0.8, min=0.05, max=10.0,
        description="How far the parts travel, relative to the product size")
    explode_start: IntProperty(name="Start Frame", default=1, min=0)
    explode_duration: IntProperty(name="Length", default=96, min=8, max=10000,
        description="Frames for assemble -> apart -> hold -> back together")

    # --- Brand kit / end card ---------------------------------------------------------------------
    brand_name: StringProperty(name="Brand", default="")
    brand_slogan: StringProperty(name="Slogan", default="")
    brand_logo: StringProperty(name="Logo", subtype='FILE_PATH', default="",
                               description="PNG (ideally with a transparent background) or JPG")
    brand_font: StringProperty(name="Font", subtype='FILE_PATH', default="",
                               description="TTF / OTF font file; empty uses Blender's font")
    brand_color_main: FloatVectorProperty(name="Main", subtype='COLOR', size=3, min=0.0, max=1.0,
                                          default=(0.04, 0.04, 0.045))
    brand_color_second: FloatVectorProperty(name="Second", subtype='COLOR', size=3, min=0.0, max=1.0,
                                            default=(0.16, 0.16, 0.18))
    brand_color_accent: FloatVectorProperty(name="Accent", subtype='COLOR', size=3, min=0.0, max=1.0,
                                            default=(0.82, 0.68, 0.42))
    brand_color_text: FloatVectorProperty(name="Text", subtype='COLOR', size=3, min=0.0, max=1.0,
                                          default=(1.0, 1.0, 1.0))
    endcard_length: IntProperty(name="Card Length", default=72, min=6, max=2000)
    endcard_fade: IntProperty(name="Fade", default=18, min=1, max=500)
    endcard_background: BoolProperty(name="Colour Plate", default=True,
        description="Fade to a full-frame plate in the brand's main colour behind the logo")

    # --- Reflective floor -------------------------------------------------------------------------
    reflect_size: FloatProperty(name="Size", default=6.0, min=1.0, max=50.0,
        description="Floor radius relative to the product size (edges fade out softly)")
    reflect_roughness: FloatProperty(name="Blur", default=0.08, min=0.0, max=1.0, update=_reflect_update,
        description="0 = mirror, higher = softer, glossier reflection")
    reflect_color: FloatVectorProperty(name="Floor Color", subtype='COLOR', size=3, min=0.0, max=1.0,
                                       default=(0.02, 0.02, 0.024), update=_reflect_update)

    # --- Atmosphere -------------------------------------------------------------------------------
    atmos_haze: FloatProperty(name="Haze", default=1.0, min=0.0, max=10.0,
        description="Volumetric fog density (1 = light commercial haze)")
    atmos_beam: FloatProperty(name="Light Beam", default=1.0, min=0.0, max=10.0,
        description="Spot light that draws a visible shaft through the haze (0 = none)")
    atmos_beam_color: FloatVectorProperty(name="Beam Color", subtype='COLOR', size=3, min=0.0, max=1.0,
                                          default=(1.0, 0.95, 0.88))
    atmos_dust: IntProperty(name="Dust", default=150, min=0, max=20000,
        description="Floating dust specks around the product (0 = none)")

    # --- Speed ramp / transitions -----------------------------------------------------------------
    ramp_center: FloatProperty(name="Slow Point", default=0.5, min=0.05, max=0.95, subtype='FACTOR',
        description="Where in the move the slow motion happens")
    ramp_width: FloatProperty(name="Slow Part", default=0.35, min=0.05, max=0.9, subtype='FACTOR',
        description="How much of the move plays slowed down")
    ramp_slow: FloatProperty(name="Slow Speed", default=0.25, min=0.05, max=1.0, subtype='FACTOR',
        description="Speed during the slow part (0.25 = four times slower)")
    transition_type: EnumProperty(name="Transition", items=[(k, n, d) for k, n, d in [
        ('ZOOM', "Zoom Punch", "The outgoing shot punches in, the next one lands from a zoom"),
        ('SPIN', "Spin", "The camera rolls 90° out of one shot and into the next"),
        ('FADE_BLACK', "Fade Through Black", "Dip to black between the shots"),
        ('FADE_WHITE', "Fade Through White", "Flash to white between the shots"),
        ('FADE_BRAND', "Fade Through Brand Colour", "Dip to the brand kit's main colour")]], default='ZOOM')
    transition_length: IntProperty(name="Frames", default=8, min=2, max=120,
        description="Frames on each side of the cut")

    # --- Loop export / quality / thumbnail --------------------------------------------------------
    loop_gif: BoolProperty(name="GIF", default=True)
    loop_mp4: BoolProperty(name="MP4", default=True)
    loop_fps: IntProperty(name="FPS", default=24, min=1, max=60)
    loop_size: IntProperty(name="Max Size", default=540, min=64, max=4096,
        description="Longest side of the GIF in pixels (GIFs get big quickly)")
    loop_repeats: IntProperty(name="MP4 Loops", default=3, min=1, max=50,
        description="How many turns the MP4 contains")
    quality_level: EnumProperty(name="Quality", items=[
        ('DRAFT', "Draft", "Fast check: 50% size, 32 samples"),
        ('STANDARD', "Normal", "Full size, 128 samples with denoising"),
        ('FINAL', "Final", "Full size, 512 samples, more bounces")], default='STANDARD')
    quality_estimate: StringProperty(name="Estimate", default="")
    thumb_title: StringProperty(name="Title", default="",
        description="Text on the thumbnail (empty: the slogan, or the product name)")

    # --- Studio templates -------------------------------------------------------------------------
    template_choice: EnumProperty(name="Template", items=_template_items)
    template_name: StringProperty(name="Name", default="My Studio")

    # --- Preset library ---------------------------------------------------------------
    presets: CollectionProperty(type=CCA_PresetEntry)
    preset_index: IntProperty(default=0)
    preset_new_name: StringProperty(name="Preset Name", default="My Preset")
    preset_category: StringProperty(name="Category", default="CUSTOM")


classes = (CCA_AnalysisResult, CCA_ShotItem, CCA_PresetEntry, CCA_Settings)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.cca = PointerProperty(type=CCA_Settings)
    bpy.types.Scene.cca_shots = CollectionProperty(type=CCA_ShotItem)


def unregister():
    del bpy.types.Scene.cca_shots
    del bpy.types.Scene.cca
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
