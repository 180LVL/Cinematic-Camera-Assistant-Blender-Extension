"""Product studio extras: podium, reflector / flag cards, shadow-catcher transparent renders, batch
product shoots, multi-format renders, animatic, anamorphic look and camera-from-view.

Everything created here is tagged (``cca_role``) and lives in the production collections, so it can be
removed by its own button or by Reset Everything. Render jobs change settings only for the duration of
the render and put them back afterwards.
"""

import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import scene_org, production_io as pio

PODIUM_ROLE = 'PODIUM'
PODIUM_MAT_ROLE = 'PODIUM_MATERIAL'
CARD_ROLE = 'CARD'
FLOOR_ROLE = 'SHADOW_FLOOR'

PODIUM_STYLES = [
    ('CYLINDER', "Cylinder", "Round plinth with a soft top edge"),
    ('BOX', "Box", "Square plinth with bevelled edges"),
    ('STEPS', "Steps", "Two round tiers - a premium display stand"),
    ('HEX', "Hexagon", "Six-sided plinth"),
]

FORMATS = {
    'F16_9': ("16:9 YouTube", "16x9", 1920, 1080),
    'F9_16': ("9:16 Reels / TikTok", "9x16", 1080, 1920),
    'F1_1': ("1:1 Instagram", "1x1", 1080, 1080),
    'F4_5': ("4:5 Instagram Portrait", "4x5", 1080, 1350),
}


class StudioError(Exception):
    pass


def _input(node, *names):
    for n in names:
        sock = node.inputs.get(n)
        if sock is not None:
            return sock
    return None


def _principled(mat):
    if not mat.use_nodes or mat.node_tree is None:
        mat.use_nodes = True
    return next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)


def _set_principled(mat, color, roughness, emission=0.0, specular=0.2):
    mat.diffuse_color = tuple(color[:3]) + (1.0,)
    mat.roughness = roughness
    bsdf = _principled(mat)
    if bsdf is None:
        return
    for names, value in ((("Base Color",), tuple(color[:3]) + (1.0,)), (("Roughness",), roughness),
                         (("Specular IOR Level", "Specular"), specular),
                         (("Emission Color", "Emission"), tuple(color[:3]) + (1.0,)),
                         (("Emission Strength",), emission)):
        sock = _input(bsdf, *names)
        if sock is not None:
            sock.default_value = value


def _tagged_material(role, name):
    mat = next((m for m in bpy.data.materials if m.get(scene_org.ROLE_KEY) == role), None)
    if mat is None:
        mat = bpy.data.materials.new(scene_org.unique_name(name, bpy.data.materials))
        scene_org.tag(mat, role)
        mat.use_nodes = True
    return mat


def _remove_role(scene, role):
    n = 0
    for obj in [o for o in scene.objects if scene_org.role_of(o) == role]:
        scene_org.remove_object_safely(obj)
        n += 1
    return n


def _shade_smooth_sides(mesh):
    for poly in mesh.polygons:
        poly.use_smooth = abs(poly.normal.z) < 0.7
    if hasattr(mesh, "use_auto_smooth"):  # Blender 4.0
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = math.radians(35)
    for e in mesh.edges:
        faces = [p for p in mesh.polygons if e.key in p.edge_keys]
        if len(faces) == 2 and faces[0].normal.dot(faces[1].normal) < math.cos(math.radians(35)):
            e.use_edge_sharp = True


# ---------------------------------------------------------------------------
# Podium
# ---------------------------------------------------------------------------

def find_podiums(scene):
    return [o for o in scene.objects if scene_org.role_of(o) == PODIUM_ROLE]


def podium_floor(scene):
    """Lowest z and widest radius of the podium (for the backdrop), or None."""
    pods = find_podiums(scene)
    if not pods:
        return None
    zs = []
    r = 0.0
    for p in pods:
        corners = [p.matrix_world @ Vector(c) for c in p.bound_box]
        zs.extend(c.z for c in corners)
        cx, cy = p.matrix_world.translation.x, p.matrix_world.translation.y
        r = max(r, max(math.hypot(c.x - cx, c.y - cy) for c in corners))
    return min(zs), r


def update_podium_material(st):
    mat = next((m for m in bpy.data.materials if m.get(scene_org.ROLE_KEY) == PODIUM_MAT_ROLE), None)
    if mat is not None:
        _set_principled(mat, st.podium_color, st.podium_roughness)


def _bevel_top(bm, amount, segments=4):
    top = max(v.co.z for v in bm.verts)
    edges = [e for e in bm.edges if all(abs(v.co.z - top) < 1e-6 for v in e.verts)]
    if edges and amount > 0:
        bmesh.ops.bevel(bm, geom=edges, offset=amount, segments=segments, profile=0.5, affect='EDGES',
                        clamp_overlap=True)


def build_podium(context, info, st):
    """Plinth under the subject: its top touches the subject's lowest point."""
    scene = context.scene
    _remove_role(scene, PODIUM_ROLE)
    r_sub = max(1e-3, math.hypot(info.width, info.depth) * 0.5)
    radius = r_sub * 1.25 * max(0.3, st.podium_size)
    height = max(info.height * 0.25, radius * 0.45) * max(0.05, st.podium_height)
    style = st.podium_style
    bm = bmesh.new()
    if style == 'STEPS':
        for r, z0, h in ((radius * 1.35, -height, height * 0.5), (radius, -height * 0.5, height * 0.5)):
            res = bmesh.ops.create_cone(bm, cap_ends=True, segments=96, radius1=r, radius2=r, depth=h)
            bmesh.ops.translate(bm, verts=res["verts"], vec=Vector((0, 0, z0 + h * 0.5)))
    else:
        seg = {'CYLINDER': 96, 'HEX': 6, 'BOX': 4}[style]
        r = radius / math.cos(math.pi / 4) if style == 'BOX' else radius
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=height)
        bmesh.ops.translate(bm, verts=res["verts"], vec=Vector((0, 0, -height * 0.5)))
        if style == 'BOX':
            bmesh.ops.rotate(bm, verts=bm.verts, cent=Vector(), matrix=Matrix.Rotation(math.pi / 4, 3, 'Z'))
        _bevel_top(bm, min(radius, height) * 0.04)
    mesh = bpy.data.meshes.new(scene_org.unique_name("CCA_Podium", bpy.data.meshes))
    bm.to_mesh(mesh)
    bm.free()
    _shade_smooth_sides(mesh)
    obj = bpy.data.objects.new(scene_org.unique_name("CCA_Podium"), mesh)
    scene_org.tag(obj, PODIUM_ROLE)
    obj["cca_podium"] = style
    obj.location = (info.center.x, info.center.y, info.world_min.z - max(1e-5, info.radius * 1e-4))
    mat = _tagged_material(PODIUM_MAT_ROLE, "CCA Podium")
    _set_principled(mat, st.podium_color, st.podium_roughness)
    mesh.materials.append(mat)
    scene_org.link_exclusive(obj, scene_org.production_collection(scene, 'BACKDROP'))
    obj.hide_select = st.backdrop_lock
    return obj


# ---------------------------------------------------------------------------
# Reflector / flag cards
# ---------------------------------------------------------------------------

def find_cards(scene):
    return [o for o in scene.objects if scene_org.role_of(o) == CARD_ROLE]


def _key_side(scene, info, cam):
    """+1 when the key light is on the camera's right, -1 on its left, 0 when unknown."""
    key = next((o for o in scene.objects if scene_org.role_of(o) == 'LIGHT'
                and str(o.get("cca_light_role", "")).upper() == 'KEY'), None)
    if key is None or cam is None:
        return 0
    right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
    return 1 if (key.matrix_world.translation - info.center).dot(right) > 0 else -1


def _card_in_frame(scene, cam, loc, center, w, h):
    from bpy_extras.object_utils import world_to_camera_view
    n = (center - loc)
    n = n.normalized() if n.length > 1e-9 else Vector((0, 0, 1))
    up = Vector((0, 0, 1))
    tang = n.cross(up)
    tang = tang.normalized() if tang.length > 1e-6 else Vector((1, 0, 0))
    vert = tang.cross(n).normalized()
    for sx in (-0.5, 0.0, 0.5):
        for sy in (-0.5, 0.0, 0.5):
            p = world_to_camera_view(scene, cam, loc + tang * (w * sx) + vert * (h * sy))
            if p.z > 0 and -0.02 < p.x < 1.02 and -0.02 < p.y < 1.02:
                return True
    return False


def build_cards(context, info, cam, st):
    """White bounce card on the fill side and / or black flag on the other side, outside the frame."""
    scene = context.scene
    _remove_role(scene, CARD_ROLE)
    if cam is None:
        raise StudioError("Cards are placed relative to the camera: set an active camera first.")
    side = {'LEFT': -1, 'RIGHT': 1}.get(st.card_side, 0)
    if side == 0:
        key = _key_side(scene, info, cam)
        side = -key if key else -1          # white card opposite the key light
    to_cam = cam.matrix_world.translation - info.center
    flat = Vector((to_cam.x, to_cam.y, 0.0))
    if flat.length < 1e-6:
        flat = Vector((0, -1, 0))
    flat.normalize()
    right = flat.cross(Vector((0, 0, 1))).normalized() * -1.0   # camera right in world
    r_sub = max(1e-3, math.hypot(info.width, info.depth) * 0.5)
    dist = max(r_sub * 2.2, info.height * 0.9) * max(0.3, st.card_distance)
    w = max(info.height, r_sub * 2.0) * 1.1
    h = max(info.height * 1.4, w * 0.8)
    plans = []
    if st.card_mode in {'WHITE', 'BOTH'}:
        plans.append(('WHITE', side))
    if st.card_mode in {'BLACK', 'BOTH'}:
        plans.append(('BLACK', -side if st.card_mode == 'BOTH' else side))
    coll = scene_org.production_collection(scene, 'LIGHTING')
    made = []
    for kind, s in plans:
        ang_deg, dist_k = 80.0, dist
        for _attempt in range(24):
            ang = math.radians(ang_deg) * s
            d = (flat * math.cos(ang) + right * math.sin(ang)).normalized()
            loc = info.center + d * dist_k
            if not _card_in_frame(scene, cam, loc, info.center, w, h):
                break
            # a card in the shot is useless: swing it further round, then further out
            if ang_deg < 110.0:
                ang_deg += 6.0
            else:
                dist_k *= 1.15
        mesh = bpy.data.meshes.new(scene_org.unique_name(f"CCA_{kind.title()}Card", bpy.data.meshes))
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        bmesh.ops.scale(bm, vec=Vector((w, h, 1.0)), verts=bm.verts)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(scene_org.unique_name(f"CCA_{kind.title()}Card"), mesh)
        scene_org.tag(obj, CARD_ROLE)
        obj["cca_card"] = kind
        obj.location = loc
        obj.rotation_mode = 'QUATERNION'
        obj.rotation_quaternion = (info.center - loc).to_track_quat('Z', 'Y')
        obj.rotation_mode = 'XYZ'
        mat = _tagged_material(f"CARD_{kind}_MATERIAL", f"CCA {kind.title()} Card")
        if kind == 'WHITE':
            _set_principled(mat, (1.0, 1.0, 1.0), 0.9, emission=st.card_bounce, specular=0.1)
        else:
            _set_principled(mat, (0.0, 0.0, 0.0), 1.0, emission=0.0, specular=0.0)
        mesh.materials.append(mat)
        for attr in ("visible_camera", "visible_shadow"):
            if hasattr(obj, attr):
                setattr(obj, attr, False)
        scene_org.link_exclusive(obj, coll)
        made.append(obj)
    return made


def update_cards(st):
    mat = next((m for m in bpy.data.materials if m.get(scene_org.ROLE_KEY) == "CARD_WHITE_MATERIAL"), None)
    if mat is not None:
        _set_principled(mat, (1.0, 1.0, 1.0), 0.9, emission=st.card_bounce, specular=0.1)


# ---------------------------------------------------------------------------
# Shadow catcher / transparent PNG
# ---------------------------------------------------------------------------

def floor_height(scene, info):
    pod = podium_floor(scene)
    z = info.world_min.z
    if pod is not None:
        z = min(z, pod[0])
    return z - max(1e-5, info.radius * 1e-4)


def ensure_shadow_floor(context, info):
    scene = context.scene
    _remove_role(scene, FLOOR_ROLE)
    size = max(info.radius, 1e-3) * 40.0
    mesh = bpy.data.meshes.new(scene_org.unique_name("CCA_ShadowFloor", bpy.data.meshes))
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size * 0.5)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(scene_org.unique_name("CCA_ShadowFloor"), mesh)
    scene_org.tag(obj, FLOOR_ROLE)
    obj.location = (info.center.x, info.center.y, floor_height(scene, info))
    obj.is_shadow_catcher = True
    obj.display_type = 'WIRE'
    obj.hide_select = True
    scene_org.link_exclusive(obj, scene_org.production_collection(scene, 'BACKDROP'))
    return obj


def transparent_hooks(st):
    """apply / revert callables that turn a render into a transparent PNG with a caught shadow."""
    saved = {}

    def apply(scene):
        r = scene.render
        saved["engine"] = r.engine
        r.engine = 'CYCLES'
        r.film_transparent = True
        ims = r.image_settings
        if hasattr(ims, "media_type") and ims.media_type != 'IMAGE':
            ims.media_type = 'IMAGE'
        ims.file_format = 'PNG'
        ims.color_mode = 'RGBA'
        if hasattr(scene, "cycles"):
            scene.cycles.samples = max(1, int(st.transparent_samples))
            scene.cycles.use_denoising = st.transparent_denoise
        hide = {'BACKDROP'} | ({'PODIUM'} if not st.transparent_keep_podium else set())
        saved["hidden"] = []
        for o in scene.objects:
            if scene_org.role_of(o) in hide and not o.hide_render:
                o.hide_render = True
                saved["hidden"].append(o.name)
        floors = [o for o in scene.objects if scene_org.role_of(o) == FLOOR_ROLE]
        saved["floor_visible"] = [o.name for o in floors if not o.hide_render]
        for o in floors:
            o.hide_render = not st.transparent_shadow

    def revert(scene):
        for name in saved.get("hidden", []):
            o = scene.objects.get(name)
            if o is not None:
                o.hide_render = False
        for o in scene.objects:
            if scene_org.role_of(o) == FLOOR_ROLE:
                o.hide_render = o.name not in saved.get("floor_visible", [])
        if "engine" in saved:
            scene.render.engine = saved["engine"]

    return apply, revert


def transparent_steps(scene, st, cam, label):
    folder = os.path.join(pio.export_dir(st), "transparent")
    apply, revert = transparent_hooks(st)
    return [{"label": f"Transparent {label}", "shot_index": -1, "camera": cam.name, "start": None,
             "end": None, "still": True, "frame": scene.frame_current,
             "filepath": os.path.join(folder, pio.safe_filename(label) + ".png"),
             "still_format": 'PNG', "apply": apply, "revert": revert}]


# ---------------------------------------------------------------------------
# Multi-format renders
# ---------------------------------------------------------------------------

def _subject_corners(info):
    a, b = info.world_min, info.world_max
    return [Vector((x, y, z)) for x in (a.x, b.x) for y in (a.y, b.y) for z in (a.z, b.z)]


def _fill(scene, cam, pts):
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    m = 0.0
    for p in pts:
        c = world_to_camera_view(scene, cam, p)
        m = max(m, abs(c.x - 0.5) * 2.0, abs(c.y - 0.5) * 2.0)
    return max(m, 1e-4)


def format_hooks(scene, cam, info, fmt_key, base_fill=None):
    """apply / revert for one output format: new resolution, lens scaled so the subject keeps its fill."""
    _label, _tag, w, h = FORMATS[fmt_key]
    pts = _subject_corners(info)
    saved = {}

    def apply(sc):
        r = sc.render
        target = base_fill if base_fill is not None else _fill(sc, cam, pts)
        target = min(target, 0.9)
        saved["res"] = (r.resolution_x, r.resolution_y, r.pixel_aspect_x, r.pixel_aspect_y)
        r.resolution_x, r.resolution_y = w, h
        r.pixel_aspect_x = r.pixel_aspect_y = 1.0
        d = cam.data
        from . import compat
        fc = compat.find_fcurve(d, "ortho_scale" if d.type == 'ORTHO' else "lens", 0)
        saved["lens"] = (d.lens, d.ortho_scale, fc.mute if fc else None)
        if fc is not None:
            fc.mute = True
        k = target / _fill(sc, cam, pts)
        if d.type == 'ORTHO':
            d.ortho_scale = max(1e-4, d.ortho_scale / k)
        else:
            d.lens = max(1.0, d.lens * k)

    def revert(sc):
        r = sc.render
        if "res" in saved:
            r.resolution_x, r.resolution_y, r.pixel_aspect_x, r.pixel_aspect_y = saved["res"]
        if "lens" in saved:
            d = cam.data
            d.lens, d.ortho_scale, mute = saved["lens"]
            from . import compat
            fc = compat.find_fcurve(d, "ortho_scale" if d.type == 'ORTHO' else "lens", 0)
            if fc is not None and mute is not None:
                fc.mute = mute

    return apply, revert


def format_steps(scene, st, cam, info, keys):
    base = os.path.join(pio.export_dir(st), "formats")
    fill = _fill(scene, cam, _subject_corners(info))
    steps = []
    name = pio.safe_filename(cam.name)
    for key in keys:
        label, tag, _w, _h = FORMATS[key]
        apply, revert = format_hooks(scene, cam, info, key, base_fill=fill)
        if st.formats_animation:
            path = os.path.join(base, tag, f"{name}_{tag}_")
            steps.append({"label": label, "shot_index": -1, "camera": cam.name, "start": scene.frame_start,
                          "end": scene.frame_end, "filepath": path, "still_format": None,
                          "apply": apply, "revert": revert})
        else:
            path = os.path.join(base, tag, f"{name}_{tag}.png")
            steps.append({"label": label, "shot_index": -1, "camera": cam.name, "start": None, "end": None,
                          "still": True, "frame": scene.frame_current, "filepath": path,
                          "still_format": 'PNG', "apply": apply, "revert": revert})
    return steps


# ---------------------------------------------------------------------------
# Animatic
# ---------------------------------------------------------------------------

def has_sound(scene):
    se = scene.sequence_editor
    if se is None:
        return False
    strips = getattr(se, "strips_all", None)
    if strips is None:
        strips = getattr(se, "sequences_all", [])
    return any(s.type == 'SOUND' and not s.mute for s in strips)


def animatic_hooks(st):
    def apply(scene):
        r = scene.render
        if st.animatic_engine == 'WORKBENCH':
            r.engine = 'BLENDER_WORKBENCH'
        r.resolution_percentage = max(10, int(st.animatic_scale))
        for name, value in (("use_stamp", True), ("use_stamp_marker", True), ("use_stamp_camera", True),
                            ("use_stamp_frame", True), ("use_stamp_lens", True), ("use_stamp_date", False),
                            ("use_stamp_time", False), ("use_stamp_render_time", False),
                            ("use_stamp_scene", False), ("use_stamp_filename", False),
                            ("use_stamp_memory", False), ("use_stamp_hostname", False),
                            ("use_stamp_labels", True), ("use_stamp_note", bool(st.animatic_note)),
                            ("stamp_note_text", st.animatic_note), ("stamp_font_size", 22)):
            if hasattr(r, name):
                setattr(r, name, value)
        ims = r.image_settings
        if hasattr(ims, "media_type"):
            ims.media_type = 'VIDEO'
        ims.file_format = 'FFMPEG'
        ff = r.ffmpeg
        ff.format = 'MPEG4'
        ff.codec = 'H264'
        if hasattr(ff, "constant_rate_factor"):
            ff.constant_rate_factor = 'MEDIUM'
        ff.audio_codec = 'AAC' if has_sound(scene) else 'NONE'
        if ff.audio_codec == 'AAC':
            ff.audio_channels = 'STEREO'

    return apply, lambda scene: None


def animatic_steps(scene, st):
    folder = os.path.join(pio.export_dir(st), "animatic")
    name = pio.safe_filename(bpy.path.display_name_from_filepath(bpy.data.filepath) or scene.name)
    apply, revert = animatic_hooks(st)
    cam = scene.camera
    return [{"label": "Animatic", "shot_index": -1, "camera": cam.name if cam else None,
             "start": scene.frame_start, "end": scene.frame_end,
             "filepath": os.path.join(folder, f"{name}_animatic.mp4"), "still_format": None,
             "apply": apply, "revert": revert}]


# ---------------------------------------------------------------------------
# Anamorphic look
# ---------------------------------------------------------------------------

ANAMORPHIC_KEY = "cca_anamorphic_prev"


def apply_anamorphic(scene, cam, st):
    import json
    r = scene.render
    d = cam.data
    if not cam.get(ANAMORPHIC_KEY):
        cam[ANAMORPHIC_KEY] = json.dumps({
            "res": [r.resolution_x, r.resolution_y], "ratio": d.dof.aperture_ratio,
            "blades": d.dof.aperture_blades, "use_dof": d.dof.use_dof, "streaks": st.fx_streaks,
            "streaks_amount": st.fx_streaks_amount})
    if st.anamorphic_aspect:
        r.resolution_y = max(2, int(round(r.resolution_x / 2.39 / 2.0)) * 2)
    d.dof.aperture_ratio = 2.0
    d.dof.aperture_blades = 0
    if st.anamorphic_dof:
        d.dof.use_dof = True
    return r.resolution_x, r.resolution_y


def remove_anamorphic(scene, cam, st):
    import json
    raw = cam.get(ANAMORPHIC_KEY)
    if not raw:
        return False
    s = json.loads(raw)
    r = scene.render
    r.resolution_x, r.resolution_y = s["res"]
    d = cam.data
    d.dof.aperture_ratio = s["ratio"]
    d.dof.aperture_blades = s["blades"]
    d.dof.use_dof = s["use_dof"]
    st.fx_streaks = s["streaks"]
    st.fx_streaks_amount = s["streaks_amount"]
    del cam[ANAMORPHIC_KEY]
    return True


# ---------------------------------------------------------------------------
# Camera from the viewport
# ---------------------------------------------------------------------------

def view_camera_matrix(rv3d):
    """World matrix of a camera that sees what the viewport sees."""
    return rv3d.view_matrix.inverted()


def viewport_lens(v3d):
    # the viewport's perspective uses twice the camera zoom (CAMERA_PARAM_ZOOM_INIT_PERSP)
    return max(1.0, v3d.lens * 0.5)


def make_camera_from_view(context, matrix, lens, aim_point, name="CAM_View"):
    """Create an add-on camera at ``matrix`` wrapped in a rig aimed at ``aim_point``."""
    from . import rig as rigmod
    scene = context.scene
    data = bpy.data.cameras.new(scene_org.unique_name(name, bpy.data.cameras))
    data.lens = lens
    data.sensor_width = 36.0
    data.sensor_fit = 'AUTO'
    data.show_composition_thirds = True
    data.passepartout_alpha = 0.85
    cam = bpy.data.objects.new(scene_org.unique_name(name), data)
    scene_org.link_exclusive(cam, scene_org.production_collection(scene, 'CAMERAS'))
    cam.matrix_world = matrix
    context.view_layer.update()
    rigmod.convert_camera(context, cam, aim_point, user_camera=False)
    data.display_size = max(0.05, (matrix.translation - aim_point).length * 0.05)
    scene.camera = cam
    return cam
