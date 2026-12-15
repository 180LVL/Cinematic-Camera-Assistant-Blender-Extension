"""Product commercial tools: exploded view, camera cards (end card / fades), brand kit,
reflective floor and atmosphere (haze, light beam, dust).

Everything created here is tagged (``cca_role``) so Reset Everything removes it, and every change to a
user object (exploded view) is made on delta channels and can be removed exactly.
"""

import json
import math
import os

import bpy
from mathutils import Vector

from . import compat, scene_org
from .studio_extras import _input, _remove_role, floor_height

EXPLODE_KEY = "cca_explode"
CARD_ROLE = 'CARD_OVERLAY'
END_CARD_ROLE = 'END_CARD'
TRANSITION_CARD_ROLE = 'TRANSITION_CARD'
REFLECT_ROLE = 'REFLECT_FLOOR'
FLOOR_LINK_ROLE = 'REFLECT_LIGHT_LINK'
ATMOS_ROLES = ('ATMOS_VOLUME', 'ATMOS_BEAM', 'ATMOS_DUST', 'ATMOS_MOTE')


class CommercialError(Exception):
    pass


# ---------------------------------------------------------------------------
# Exploded view
# ---------------------------------------------------------------------------

def explode_parts(context, info, st):
    """The pieces to separate: the selected mesh objects, or the subject's mesh parts (with children)."""
    sel = [o for o in context.selected_objects if o.type == 'MESH' and scene_org.role_of(o) is None]
    if len(sel) >= 2:
        return sel
    primary = bpy.data.objects.get(info.primary) if info.primary else None
    if primary is None:
        return sel
    parts = [primary] + [c for c in primary.children_recursive if c.type == 'MESH'
                         and scene_org.role_of(c) is None]
    return [p for p in parts if p.type == 'MESH']


def _part_center(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return sum(pts, Vector()) / 8.0


def apply_exploded_view(context, info, st):
    """Animate the parts apart and back together on their delta location channel."""
    parts = explode_parts(context, info, st)
    if len(parts) < 2:
        raise CommercialError("Exploded view needs a product made of at least two parts "
                              "(select the parts, or use an object with child parts).")
    remove_exploded_view(parts)
    start = st.explode_start
    total = max(8, st.explode_duration)
    t_open = start + round(total * 0.3)
    t_hold = start + round(total * 0.7)
    end = start + total
    center = info.center
    dist = max(info.radius, 1e-4) * st.explode_distance
    centers = {p.name: _part_center(p) for p in parts}
    # vertical mode spreads the parts along the subject's up axis in their stacking order
    order = sorted(parts, key=lambda p: centers[p.name].dot(info.up))
    n = len(order)
    moved = []
    for i, part in enumerate(order):
        if st.explode_mode == 'VERTICAL':
            k = (i - (n - 1) * 0.5) / max(1.0, (n - 1) * 0.5)
            world_off = info.up * (k * dist)
        else:
            d = centers[part.name] - center
            if d.length < 1e-6 * max(info.radius, 1e-3):
                d = info.up.copy() * (1.0 if i % 2 == 0 else -1.0)
            world_off = d.normalized() * dist
        # a child's delta is applied in its parent's space; convert the world offset
        if part.parent is not None:
            local_off = part.parent.matrix_world.to_3x3().inverted_safe() @ world_off
        else:
            local_off = world_off
        before = tuple(part.delta_location)
        part[EXPLODE_KEY] = json.dumps({"delta": list(before), "frames": [start, t_open, t_hold, end],
                                        "had_action": compat.has_action(part)})
        for f, off in ((start, Vector()), (t_open, local_off), (t_hold, local_off), (end, Vector())):
            part.delta_location = Vector(before) + off
            part.keyframe_insert("delta_location", frame=f)
        for idx in range(3):
            fc = compat.find_fcurve(part, "delta_location", idx)
            if fc is not None:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'BEZIER'
                    kp.easing = 'AUTO'
                    kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
        part.delta_location = before
        moved.append(part)
    if end > context.scene.frame_end:
        context.scene.frame_end = end
    return moved


def remove_exploded_view(objects=None):
    n = 0
    for obj in list(objects if objects is not None else bpy.data.objects):
        raw = obj.get(EXPLODE_KEY)
        if raw is None:
            continue
        try:
            data = json.loads(raw)
        except (TypeError, ValueError):
            data = {}
        for idx in range(3):
            fc = compat.find_fcurve(obj, "delta_location", idx)
            if fc is not None:
                compat.remove_fcurve(obj, fc)
        if not data.get("had_action", True):
            compat.drop_empty_action(obj)
        obj.delta_location = data.get("delta", (0.0, 0.0, 0.0))
        del obj[EXPLODE_KEY]
        n += 1
    return n


# ---------------------------------------------------------------------------
# Camera cards: planes / text held in front of a camera, faded with one keyed value
# ---------------------------------------------------------------------------

def frame_size_at(scene, cam, depth):
    """Width and height of the camera frame at ``depth`` in front of the lens, and the frame centre."""
    corners = cam.data.view_frame(scene=scene)
    if cam.data.type == 'ORTHO':
        scale = 1.0
    else:
        scale = depth / max(abs(corners[0].z), 1e-9)
    xs = [c.x * scale for c in corners]
    ys = [c.y * scale for c in corners]
    return (max(xs) - min(xs), max(ys) - min(ys),
            Vector(((max(xs) + min(xs)) * 0.5, (max(ys) + min(ys)) * 0.5, -depth)))


def card_depth(cam):
    d = cam.data
    return max(d.clip_start * 3.0, 1e-3)


def _blend_setup(mat):
    if hasattr(mat, "surface_render_method"):  # 4.2+
        mat.surface_render_method = 'BLENDED'
    if hasattr(mat, "blend_method"):
        try:
            mat.blend_method = 'BLEND'
        except TypeError:
            pass
    if hasattr(mat, "shadow_method"):
        try:
            mat.shadow_method = 'NONE'
        except TypeError:
            pass
    if hasattr(mat, "use_backface_culling"):
        mat.use_backface_culling = False


def fade_material(name, role, color=(1.0, 1.0, 1.0), image=None, strength=1.0):
    """Emission material whose visibility is a single 'CCA_fade' value (0 = invisible, 1 = shown)."""
    mat = bpy.data.materials.new(scene_org.unique_name(name, bpy.data.materials))
    scene_org.tag(mat, role)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    emit = nt.nodes.new("ShaderNodeEmission")
    fade = nt.nodes.new("ShaderNodeValue")
    fade.name = fade.label = "CCA_fade"
    fade.outputs[0].default_value = 1.0
    emit.inputs["Color"].default_value = tuple(color[:3]) + (1.0,)
    emit.inputs["Strength"].default_value = strength
    fac = fade.outputs[0]
    if image is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.interpolation = 'Cubic'
        tex.extension = 'CLIP'
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = 'MULTIPLY'
        nt.links.new(tex.outputs["Color"], emit.inputs["Color"])
        nt.links.new(tex.outputs["Alpha"], mul.inputs[0])
        nt.links.new(fade.outputs[0], mul.inputs[1])
        fac = mul.outputs[0]
    nt.links.new(fac, mix.inputs[0])
    nt.links.new(transp.outputs[0], mix.inputs[1])
    nt.links.new(emit.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    _blend_setup(mat)
    return mat


def key_fade(mat, frames_values):
    sock = mat.node_tree.nodes["CCA_fade"].outputs[0]
    for f, v in frames_values:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=f)
    ad = mat.node_tree.animation_data
    if ad and ad.action:
        for fc in compat.action_fcurves(mat.node_tree):
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'


def _card_object(name, data, role, cam, mat, local_loc, hide_select=True):
    obj = bpy.data.objects.new(scene_org.unique_name(name), data)
    scene_org.tag(obj, role)
    if hasattr(data, "materials"):
        data.materials.append(mat)
    obj.parent = cam
    obj.location = local_loc
    obj.hide_select = hide_select
    for attr in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission",
                 "visible_volume_scatter"):
        if hasattr(obj, attr):
            setattr(obj, attr, False)
    cam_coll = cam.users_collection[0] if cam.users_collection else None
    return obj, cam_coll


def card_plane(scene, cam, name, role, mat, width, height, offset=(0.0, 0.0), depth=None, order=0):
    depth = depth if depth is not None else card_depth(cam)
    depth = depth * (1.0 - 0.002 * order)  # later cards sit a hair in front
    fw, fh, centre = frame_size_at(scene, cam, depth)
    import bmesh
    me = bpy.data.meshes.new(scene_org.unique_name(name, bpy.data.meshes))
    bm = bmesh.new()
    hw, hh = width * 0.5, height * 0.5
    vs = [bm.verts.new(v) for v in ((-hw, -hh, 0), (hw, -hh, 0), (hw, hh, 0), (-hw, hh, 0))]
    face = bm.faces.new(vs)
    uv = bm.loops.layers.uv.new("UVMap")
    for loop, co in zip(face.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = co
    bm.to_mesh(me)
    bm.free()
    loc = centre + Vector((offset[0] * fw, offset[1] * fh, 0.0))
    obj, coll = _card_object(name, me, role, cam, mat, loc)
    scene_org.link_exclusive(obj, coll or scene_org.production_collection(scene, 'CAMERAS'))
    return obj


def card_text(scene, cam, name, role, mat, text, rel_height, offset=(0.0, 0.0), font=None, depth=None, order=1):
    depth = depth if depth is not None else card_depth(cam)
    depth = depth * (1.0 - 0.002 * order)
    fw, fh, centre = frame_size_at(scene, cam, depth)
    cu = bpy.data.curves.new(scene_org.unique_name(name, bpy.data.curves), 'FONT')
    cu.body = text
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    cu.size = fh * rel_height
    if font is not None:
        cu.font = font
    loc = centre + Vector((offset[0] * fw, offset[1] * fh, 0.0))
    obj, coll = _card_object(name, cu, role, cam, mat, loc)
    scene_org.link_exclusive(obj, coll or scene_org.production_collection(scene, 'CAMERAS'))
    # keep long slogans inside the frame
    bpy.context.view_layer.update() if bpy.context.view_layer else None
    dims = obj.dimensions
    if dims.x > fw * 0.86 and dims.x > 0:
        cu.size *= fw * 0.86 / dims.x
    return obj


def load_font(path):
    if not path:
        return None
    path = bpy.path.abspath(path)
    if not os.path.isfile(path):
        raise CommercialError(f"Font file not found: {path}")
    try:
        return bpy.data.fonts.load(path, check_existing=True)
    except RuntimeError as exc:
        raise CommercialError(f"Could not load the font: {exc}")


def load_logo(path):
    path = bpy.path.abspath(path or "")
    if not path:
        return None
    if not os.path.isfile(path):
        raise CommercialError(f"Logo file not found: {path}")
    if path.lower().endswith(".svg"):
        raise CommercialError("SVG logos: export the logo as PNG with a transparent background "
                              "(Blender cannot place an SVG as an image).")
    try:
        img = bpy.data.images.load(path, check_existing=True)
    except RuntimeError as exc:
        raise CommercialError(f"Could not load the logo: {exc}")
    img.alpha_mode = 'STRAIGHT'
    return img


# ---------------------------------------------------------------------------
# End card (logo + slogan) with the brand colours
# ---------------------------------------------------------------------------

def find_end_cards(scene):
    return [o for o in scene.objects if scene_org.role_of(o) == END_CARD_ROLE]


def remove_end_card(scene):
    n = 0
    for obj in find_end_cards(scene):
        mats = [m for m in getattr(obj.data, "materials", []) if m is not None]
        scene_org.remove_object_safely(obj)
        for m in mats:
            if m.users == 0:
                bpy.data.materials.remove(m)
        n += 1
    for cam in [o for o in scene.objects if o.type == 'CAMERA' and "cca_endcard_dof" in o.data]:
        _restore_dof_key(cam)
    return n


def _restore_dof_key(cam):
    d = cam.data
    raw = d.get("cca_endcard_dof")
    fc = compat.find_fcurve(d, "dof.use_dof", 0)
    if fc is not None and raw is not None:
        try:
            info = json.loads(raw)
        except (TypeError, ValueError):
            info = {}
        if info.get("created"):
            compat.remove_fcurve(d, fc)
        else:
            for f in info.get("frames", []):
                for kp in list(fc.keyframe_points):
                    if abs(kp.co.x - f) < 1e-3:
                        fc.keyframe_points.remove(kp)
                        break
        d.dof.use_dof = bool(info.get("value", d.dof.use_dof))
    if "cca_endcard_dof" in d:
        del d["cca_endcard_dof"]


def build_end_card(context, cam, st):
    """Logo, slogan and a brand-colour plate in front of ``cam`` that fade in over the last frames."""
    scene = context.scene
    if cam is None or cam.type != 'CAMERA':
        raise CommercialError("Needs an active camera for the end card.")
    if not st.brand_slogan.strip() and not st.brand_logo.strip():
        raise CommercialError("Enter a slogan or choose a logo in the Brand Kit first.")
    remove_end_card(scene)
    font = load_font(st.brand_font)
    logo = load_logo(st.brand_logo)
    end = scene.frame_end
    length = max(6, st.endcard_length)
    start = max(scene.frame_start, end - length + 1)
    fade = max(1, min(st.endcard_fade, length - 1))
    frames = [(start - 1, 0.0), (start - 1 + fade, 1.0), (end, 1.0)]
    made = []
    depth = card_depth(cam)
    fw, fh, _c = frame_size_at(scene, cam, depth)
    if st.endcard_background:
        m = fade_material("CCA_EndCard_Plate", 'END_CARD_MATERIAL', st.brand_color_main, strength=1.0)
        key_fade(m, frames)
        made.append(card_plane(scene, cam, "CCA_EndCard_Plate", END_CARD_ROLE, m, fw * 1.02, fh * 1.02,
                               order=0))
    has_text = bool(st.brand_slogan.strip())
    if logo is not None:
        w, h = logo.size[0], logo.size[1]
        if w <= 0 or h <= 0:
            raise CommercialError("The logo image is empty.")
        box_h = fh * (0.34 if has_text else 0.46)
        box_w = fw * 0.6
        s = min(box_w / w, box_h / h)
        m = fade_material("CCA_EndCard_Logo", 'END_CARD_MATERIAL', image=logo)
        key_fade(m, frames)
        obj = card_plane(scene, cam, "CCA_EndCard_Logo", END_CARD_ROLE, m, w * s, h * s,
                         offset=(0.0, 0.1 if has_text else 0.0), order=1)
        # a slow push towards the viewer while the card is up
        obj.scale = (0.96, 0.96, 1.0)
        obj.keyframe_insert("scale", frame=start)
        obj.scale = (1.0, 1.0, 1.0)
        obj.keyframe_insert("scale", frame=end)
        made.append(obj)
    if has_text:
        m = fade_material("CCA_EndCard_Text", 'END_CARD_MATERIAL', st.brand_color_text)
        key_fade(m, [(start - 1 + fade // 2, 0.0), (start - 1 + fade + fade // 2, 1.0), (end, 1.0)])
        made.append(card_text(scene, cam, "CCA_EndCard_Slogan", END_CARD_ROLE, m, st.brand_slogan.strip(),
                              0.075, offset=(0.0, -0.26 if logo is not None else 0.0), font=font, order=2))
    # cards sit close to the lens: switch depth of field off while the card is up
    d = cam.data
    if d.dof.use_dof:
        existed = compat.find_fcurve(d, "dof.use_dof", 0) is not None
        d["cca_endcard_dof"] = json.dumps({"created": not existed, "value": True, "frames": [start - 2, start - 1]})
        d.dof.use_dof = True
        d.keyframe_insert("dof.use_dof", frame=start - 2)
        d.dof.use_dof = False
        d.keyframe_insert("dof.use_dof", frame=start - 1)
        d.dof.use_dof = True
    return made, start


# ---------------------------------------------------------------------------
# Brand kit
# ---------------------------------------------------------------------------

def apply_brand_kit(st):
    """Feed the brand colours into the studio (the update callbacks recolour existing objects)."""
    st.backdrop_color = st.brand_color_main
    st.backdrop_color2 = st.brand_color_second
    st.backdrop_gradient = True
    st.podium_color = st.brand_color_accent
    return ["backdrop_color", "backdrop_color2", "backdrop_gradient", "podium_color"]


# ---------------------------------------------------------------------------
# Reflective floor
# ---------------------------------------------------------------------------

def find_reflect_floor(scene):
    return [o for o in scene.objects if scene_org.role_of(o) == REFLECT_ROLE]


def _reflect_material(st):
    mat = next((m for m in bpy.data.materials if m.get(scene_org.ROLE_KEY) == 'REFLECT_MATERIAL'), None)
    if mat is None:
        mat = bpy.data.materials.new(scene_org.unique_name("CCA_ReflectiveFloor", bpy.data.materials))
        scene_org.tag(mat, 'REFLECT_MATERIAL')
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.name = "CCA_reflect_bsdf"
        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        coord = nt.nodes.new("ShaderNodeTexCoord")
        length = nt.nodes.new("ShaderNodeVectorMath")
        length.operation = 'LENGTH'
        ramp = nt.nodes.new("ShaderNodeMapRange")
        ramp.name = "CCA_reflect_fade"
        ramp.inputs["From Min"].default_value = 0.55
        ramp.inputs["From Max"].default_value = 1.0
        ramp.inputs["To Min"].default_value = 1.0
        ramp.inputs["To Max"].default_value = 0.0
        nt.links.new(coord.outputs["Object"], length.inputs[0])
        nt.links.new(length.outputs["Value"], ramp.inputs["Value"])
        nt.links.new(ramp.outputs["Result"], mix.inputs[0])
        nt.links.new(transp.outputs[0], mix.inputs[1])
        nt.links.new(bsdf.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = 'DITHERED'
        if hasattr(mat, "blend_method"):
            try:
                mat.blend_method = 'HASHED'
            except TypeError:
                pass
    update_reflect_material(mat, st)
    return mat


def update_reflect_material(mat, st):
    bsdf = mat.node_tree.nodes.get("CCA_reflect_bsdf")
    if bsdf is None:
        return
    color = tuple(st.reflect_color[:3]) + (1.0,)
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = st.reflect_roughness
    spec = _input(bsdf, "Specular IOR Level", "Specular")
    if spec is not None:
        spec.default_value = 1.0
    coat = _input(bsdf, "Coat Weight", "Clearcoat")
    if coat is not None:
        coat.default_value = 1.0
    croug = _input(bsdf, "Coat Roughness", "Clearcoat Roughness")
    if croug is not None:
        croug.default_value = min(0.05, st.reflect_roughness)
    mat.diffuse_color = color
    mat.roughness = st.reflect_roughness


def update_reflect(st):
    for mat in bpy.data.materials:
        if mat.get(scene_org.ROLE_KEY) == 'REFLECT_MATERIAL':
            update_reflect_material(mat, st)


def build_reflect_floor(context, info, st):
    scene = context.scene
    _remove_role(scene, REFLECT_ROLE)
    radius = max(info.radius, 1e-3) * st.reflect_size
    import bmesh
    me = bpy.data.meshes.new(scene_org.unique_name("CCA_ReflectiveFloor", bpy.data.meshes))
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=96, radius=1.0)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(scene_org.unique_name("CCA_ReflectiveFloor"), me)
    scene_org.tag(obj, REFLECT_ROLE)
    z = floor_height(scene, info) + max(info.radius * 2e-3, 1e-5)
    obj.location = (info.center.x, info.center.y, z)
    obj.scale = (radius, radius, 1.0)
    obj.hide_select = True
    me.materials.append(_reflect_material(st))
    scene_org.link_exclusive(obj, scene_org.production_collection(scene, 'BACKDROP'))
    _enable_reflections(scene)
    link_floor_lights(scene)
    return obj


def link_floor_lights(scene):
    """Keep the add-on's softboxes out of the reflective floor: without this the strip lights show up in
    it as white bars next to the product. The floor still mirrors the product and the set."""
    floors = find_reflect_floor(scene)
    lights = [o for o in scene.objects if o.type == 'LIGHT' and scene_org.role_of(o) is not None
              and hasattr(o, "light_linking")]
    coll = next((c for c in bpy.data.collections if scene_org.role_of(c) == FLOOR_LINK_ROLE), None)
    if not floors or not lights:
        if coll is not None:
            bpy.data.collections.remove(coll)
        return
    if coll is None:
        coll = bpy.data.collections.new(scene_org.unique_name("CCA Floor Light Linking", bpy.data.collections))
        scene_org.tag(coll, FLOOR_LINK_ROLE)
    for o in list(coll.objects):
        if o not in floors:
            coll.objects.unlink(o)
    for o in floors:
        if o.name not in coll.objects:
            coll.objects.link(o)
    for item in coll.collection_objects:
        item.light_linking.link_state = 'EXCLUDE'
    for o in lights:
        if o.light_linking.receiver_collection is None:
            o.light_linking.receiver_collection = coll


def _enable_reflections(scene):
    ee = getattr(scene, "eevee", None)
    if ee is None:
        return
    for attr in ("use_raytracing", "use_ssr"):
        if hasattr(ee, attr):
            setattr(ee, attr, True)


def remove_reflect_floor(scene):
    n = _remove_role(scene, REFLECT_ROLE)
    link_floor_lights(scene)
    return n


# ---------------------------------------------------------------------------
# Atmosphere: haze volume, a light beam through it, floating dust
# ---------------------------------------------------------------------------

def find_atmosphere(scene):
    return [o for o in scene.objects if scene_org.role_of(o) in ATMOS_ROLES]


def remove_atmosphere(scene):
    n = 0
    for obj in find_atmosphere(scene):
        psys_settings = [ps.settings for ps in getattr(obj, "particle_systems", [])]
        scene_org.remove_object_safely(obj)
        for s in psys_settings:
            if s.users == 0:
                bpy.data.particles.remove(s)
        n += 1
    for mat in list(bpy.data.materials):
        if mat.get(scene_org.ROLE_KEY) == 'ATMOS_MATERIAL' and mat.users == 0:
            bpy.data.materials.remove(mat)
    return n


def _atmos_box(info, cam):
    pts = [info.center]
    if cam is not None:
        pts.append(cam.matrix_world.translation.copy())
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    pad = max(info.radius, 1e-3) * 4.0
    lo -= Vector((pad, pad, pad))
    hi += Vector((pad, pad, pad))
    return (lo + hi) * 0.5, (hi - lo) * 0.5


def build_atmosphere(context, info, st, cam=None):
    from . import lighting
    scene = context.scene
    remove_atmosphere(scene)
    coll = scene_org.production_collection(scene, 'LIGHTING')
    centre, half = _atmos_box(info, cam)
    k = lighting._scene_scale(scene)
    made = []
    if st.atmos_haze > 0.0:
        me = bpy.data.meshes.new(scene_org.unique_name("CCA_Haze", bpy.data.meshes))
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=2.0)
        bm.to_mesh(me)
        bm.free()
        obj = bpy.data.objects.new(scene_org.unique_name("CCA_Haze"), me)
        scene_org.tag(obj, 'ATMOS_VOLUME')
        obj.location = centre
        obj.scale = half
        obj.display_type = 'BOUNDS'
        obj.hide_select = True
        mat = bpy.data.materials.new(scene_org.unique_name("CCA_Haze", bpy.data.materials))
        scene_org.tag(mat, 'ATMOS_MATERIAL')
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        vol = nt.nodes.new("ShaderNodeVolumePrincipled")
        vol.name = "CCA_haze"
        # density so the haze dims light by about 15 % (x amount) across the camera-to-subject distance
        span = max((cam.matrix_world.translation - info.center).length if cam else info.radius * 6.0,
                   1e-3) * k
        vol.inputs["Density"].default_value = (-math.log(0.85) / span) * st.atmos_haze / max(k, 1e-6)
        vol.inputs["Anisotropy"].default_value = 0.45
        vol.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        nt.links.new(vol.outputs[0], out.inputs["Volume"])
        me.materials.append(mat)
        scene_org.link_exclusive(obj, coll)
        made.append(obj)
    if st.atmos_beam > 0.0:
        cam_dir = (cam.matrix_world.translation - info.center) if cam else info.front
        cam_dir.z = 0.0
        cam_dir = cam_dir.normalized() if cam_dir.length > 1e-6 else info.front
        side = cam_dir.cross(info.up).normalized()
        dist = max(info.radius, 1e-3) * 5.0
        loc = info.center - cam_dir * dist * 0.6 + side * dist * 0.5 + info.up * dist * 0.9
        data = bpy.data.lights.new(scene_org.unique_name("CCA_LightBeam"), 'SPOT')
        data.spot_size = math.radians(22.0)
        data.spot_blend = 0.35
        data.shadow_soft_size = max(info.radius, 1e-3) * 0.05
        data.color = tuple(st.atmos_beam_color[:3])
        data.energy = lighting.calibrated_energy('SPOT', 1.6 * st.atmos_beam, (loc - info.center).length * k)
        obj = bpy.data.objects.new(data.name, data)
        scene_org.tag(obj, 'ATMOS_BEAM')
        obj["cca_light_role"] = "BEAM"
        obj.location = loc
        obj.rotation_mode = 'QUATERNION'
        obj.rotation_quaternion = (info.center - loc).to_track_quat('-Z', 'Y')
        obj.rotation_mode = 'XYZ'
        scene_org.link_exclusive(obj, coll)
        made.append(obj)
    if st.atmos_dust > 0:
        made.extend(_build_dust(scene, info, st, centre, half, coll))
    ee = getattr(scene, "eevee", None)
    if ee is not None and hasattr(ee, "use_volumetric_lights"):
        ee.use_volumetric_lights = True
    link_floor_lights(scene)
    return made


def _build_dust(scene, info, st, centre, half, coll):
    import bmesh
    # the speck that is instanced; it sits far below the set so it never shows itself
    me = bpy.data.meshes.new(scene_org.unique_name("CCA_DustMote", bpy.data.meshes))
    bm = bmesh.new()
    # the size lives in the mesh: Blender clamps particle_size at 0.001, far too big for a ring
    r = max(info.radius, 1e-3)
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r * 0.12)
    bm.to_mesh(me)
    bm.free()
    mote = bpy.data.objects.new(scene_org.unique_name("CCA_DustMote"), me)
    scene_org.tag(mote, 'ATMOS_MOTE')
    mote.location = (centre.x, centre.y, centre.z - half.z * 50.0)
    mat = bpy.data.materials.new(scene_org.unique_name("CCA_Dust", bpy.data.materials))
    scene_org.tag(mat, 'ATMOS_MATERIAL')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = tuple(st.atmos_beam_color[:3]) + (1.0,)
    emit.inputs["Strength"].default_value = 0.25
    nt.links.new(emit.outputs[0], out.inputs["Surface"])
    me.materials.append(mat)
    scene_org.link_exclusive(mote, coll)

    emme = bpy.data.meshes.new(scene_org.unique_name("CCA_DustVolume", bpy.data.meshes))
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bm.to_mesh(emme)
    bm.free()
    emitter = bpy.data.objects.new(scene_org.unique_name("CCA_DustVolume"), emme)
    scene_org.tag(emitter, 'ATMOS_DUST')
    emitter.location = info.center
    emitter.scale = (r * 2.2, r * 2.2, r * 1.6)
    emitter.display_type = 'BOUNDS'
    emitter.hide_select = True
    scene_org.link_exclusive(emitter, coll)
    mod = emitter.modifiers.new("CCA Dust", 'PARTICLE_SYSTEM')
    ps = mod.particle_system.settings
    ps.name = scene_org.unique_name("CCA_Dust", bpy.data.particles)
    ps["cca_role"] = "ATMOS_PARTICLES"
    ps.count = int(st.atmos_dust)
    ps.emit_from = 'VOLUME'
    ps.use_emit_random = True
    ps.frame_start = scene.frame_start - 1
    ps.frame_end = scene.frame_start - 1
    ps.lifetime = max(10, scene.frame_end - scene.frame_start + 50)
    ps.physics_type = 'NEWTON'
    ps.normal_factor = 0.0
    ps.brownian_factor = r * 0.02
    ps.effector_weights.gravity = 0.0
    ps.render_type = 'OBJECT'
    ps.instance_object = mote
    ps.particle_size = 0.05
    ps.size_random = 0.6
    ps.display_method = 'DOT'
    emitter.show_instancer_for_render = False
    emitter.show_instancer_for_viewport = False
    return [mote, emitter]
