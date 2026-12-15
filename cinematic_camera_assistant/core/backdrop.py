"""Seamless studio backdrop (photo sweep / cyclorama / round studio).

The backdrop is real mesh geometry placed behind the subject, opening towards
the active camera and sized from the camera's view frustum so the frame is
filled. Large floor/wall faces are flat-shaded and the coves smooth-shaded, so
the curve is invisible in renders. One backdrop per scene: rebuilding replaces
only the add-on's own backdrop. Its material colour updates live.
"""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import scene_org

ROLE = 'BACKDROP'
MAT_ROLE = 'BACKDROP_MATERIAL'
STYLES = [
    ('SWEEP', "Sweep (L-Curve)", "Floor curving up into one back wall - classic product sweep"),
    ('CYCLORAMA', "Cyclorama (3 Walls)", "Floor, back and side walls with rounded corners - an infinity studio"),
    ('ROUND', "Round Studio (360°)", "Circular cyclorama all around the subject - for orbits and turntables"),
]


class BackdropError(Exception):
    pass


# ---------------------------------------------------------------------------
# Lookup / removal
# ---------------------------------------------------------------------------

def find_backdrops(scene=None):
    objs = scene.objects if scene is not None else bpy.data.objects
    return [o for o in objs if scene_org.role_of(o) == ROLE]


def remove_backdrops(scene=None):
    n = 0
    for obj in find_backdrops(scene):
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if mesh is not None and mesh.users == 0:
            bpy.data.meshes.remove(mesh)
        n += 1
    return n


# ---------------------------------------------------------------------------
# Material
# ---------------------------------------------------------------------------

def _input(node, *names):
    for n in names:
        sock = node.inputs.get(n)
        if sock is not None:
            return sock
    return None


def ensure_material(st):
    mat = next((m for m in bpy.data.materials if m.get(scene_org.ROLE_KEY) == MAT_ROLE), None)
    if mat is None:
        mat = bpy.data.materials.new(scene_org.unique_name("CCA Backdrop", bpy.data.materials))
        scene_org.tag(mat, MAT_ROLE)
        mat.use_nodes = True
    update_material(mat, st)
    return mat


GRAD_NODES = ("CCA_coords", "CCA_xyz", "CCA_height", "CCA_grad_mix", "CCA_halo_center", "CCA_halo_dist",
              "CCA_halo_falloff", "CCA_halo_mix")


def _mix_rgba(nodes, name, blend='MIX'):
    node = nodes.new('ShaderNodeMix')
    node.name = name
    node.data_type = 'RGBA'
    node.blend_type = blend
    return node


def _sock(sockets, ident, fallback):
    for s in sockets:
        if s.identifier == ident:
            return s
    return sockets[fallback]


def ensure_gradient_nodes(mat):
    """Base colour = mix(bottom, top) by height, plus a soft halo behind the subject (screen blend)."""
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    if all(nodes.get(n) is not None for n in GRAD_NODES):
        return
    for n in GRAD_NODES:
        if nodes.get(n) is not None:
            nodes.remove(nodes[n])
    bsdf = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        return
    x, y = bsdf.location.x - 1100, bsdf.location.y
    coords = nodes.new('ShaderNodeTexCoord')
    coords.name, coords.location = "CCA_coords", (x, y)
    xyz = nodes.new('ShaderNodeSeparateXYZ')
    xyz.name, xyz.location = "CCA_xyz", (x + 200, y)
    links.new(coords.outputs["Object"], xyz.inputs[0])
    hgt = nodes.new('ShaderNodeMapRange')
    hgt.name, hgt.location = "CCA_height", (x + 400, y)
    hgt.clamp = True
    links.new(xyz.outputs["Z"], hgt.inputs["Value"])
    grad = _mix_rgba(nodes, "CCA_grad_mix")
    grad.location = (x + 650, y)
    links.new(hgt.outputs["Result"], _sock(grad.inputs, "Factor_Float", 0))
    center = nodes.new('ShaderNodeCombineXYZ')
    center.name, center.location = "CCA_halo_center", (x + 200, y - 260)
    dist = nodes.new('ShaderNodeVectorMath')
    dist.name, dist.location = "CCA_halo_dist", (x + 400, y - 220)
    dist.operation = 'DISTANCE'
    links.new(coords.outputs["Object"], dist.inputs[0])
    links.new(center.outputs[0], dist.inputs[1])
    fall = nodes.new('ShaderNodeMapRange')
    fall.name, fall.location = "CCA_halo_falloff", (x + 650, y - 220)
    fall.clamp = True
    links.new(dist.outputs["Value"], fall.inputs["Value"])
    halo = _mix_rgba(nodes, "CCA_halo_mix", 'SCREEN')
    halo.location = (x + 880, y - 60)
    links.new(fall.outputs["Result"], _sock(halo.inputs, "Factor_Float", 0))
    links.new(_sock(grad.outputs, "Result_Color", 2), _sock(halo.inputs, "A_Color", 6))
    out = _sock(halo.outputs, "Result_Color", 2)
    links.new(out, _input(bsdf, "Base Color"))
    emit = _input(bsdf, "Emission Color", "Emission")
    if emit is not None:
        links.new(out, emit)


def set_gradient_geometry(mat, height, halo_center, halo_radius):
    nodes = mat.node_tree.nodes
    hgt = nodes.get("CCA_height")
    if hgt is None:
        return
    hgt.inputs["From Min"].default_value = 0.0
    hgt.inputs["From Max"].default_value = max(1e-4, height)
    c = nodes["CCA_halo_center"]
    for i, v in enumerate(halo_center):
        c.inputs[i].default_value = v
    fall = nodes["CCA_halo_falloff"]
    fall.inputs["From Min"].default_value = 0.0
    fall.inputs["From Max"].default_value = max(1e-4, halo_radius)
    fall.inputs["To Min"].default_value = 1.0
    fall.inputs["To Max"].default_value = 0.0
    mat["cca_grad_height"] = height
    mat["cca_halo_radius"] = halo_radius


def update_material(mat, st):
    col = tuple(st.backdrop_color[:3])
    mat.diffuse_color = col + (1.0,)
    mat.roughness = st.backdrop_roughness
    if not mat.use_nodes or mat.node_tree is None:
        mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        return
    sock = _input(bsdf, "Base Color")
    if sock is not None:
        sock.default_value = col + (1.0,)
    sock = _input(bsdf, "Roughness")
    if sock is not None:
        sock.default_value = st.backdrop_roughness
    sock = _input(bsdf, "Specular IOR Level", "Specular")
    if sock is not None:
        sock.default_value = 0.2
    emit = _input(bsdf, "Emission Color", "Emission")
    strength = _input(bsdf, "Emission Strength")
    if emit is not None:
        emit.default_value = col + (1.0,)
    if strength is not None:
        strength.default_value = st.backdrop_glow
    ensure_gradient_nodes(mat)
    nodes = mat.node_tree.nodes
    grad = nodes.get("CCA_grad_mix")
    if grad is not None:
        top = tuple(st.backdrop_color2[:3]) if st.backdrop_gradient else col
        _sock(grad.inputs, "A_Color", 6).default_value = col + (1.0,)
        _sock(grad.inputs, "B_Color", 7).default_value = top + (1.0,)
        nodes["CCA_height"].inputs["To Max"].default_value = 1.0
        halo = nodes["CCA_halo_mix"]
        hc = tuple(min(1.0, c * 0.5 + 0.5) for c in col)
        _sock(halo.inputs, "B_Color", 7).default_value = hc + (1.0,)
        fall = nodes["CCA_halo_falloff"]
        fall.inputs["To Min"].default_value = max(0.0, st.backdrop_halo)
        fall.inputs["To Max"].default_value = 0.0
        r0 = mat.get("cca_halo_radius")
        if r0 is not None:
            fall.inputs["From Max"].default_value = max(1e-4, float(r0) * max(0.2, st.backdrop_halo_size))


def update_live(scene, st):
    """Colour / finish changes from the panel: update the existing material only."""
    mat = next((m for m in bpy.data.materials if m.get(scene_org.ROLE_KEY) == MAT_ROLE), None)
    if mat is not None:
        update_material(mat, st)


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------

def _arc(cy, cz, r, n):
    """Quarter arc from the floor (tangent) to the wall (tangent) in the (y, z) plane."""
    return [(cy + r * math.sin(math.pi * 0.5 * i / n), cz - r * math.cos(math.pi * 0.5 * i / n))
            for i in range(n + 1)]


def _finish_shading(bm, mesh):
    """Flat big faces, smooth coves, sharp edges between them (works on 4.0 - 5.x)."""
    def axis_aligned(f):
        n = f.normal
        return max(abs(n.x), abs(n.y), abs(n.z)) > 0.99995
    flat = {f: axis_aligned(f) for f in bm.faces}
    for f in bm.faces:
        f.smooth = not flat[f]
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) == 2 and flat[lf[0]] != flat[lf[1]]:
            e.smooth = False
    bm.to_mesh(mesh)
    bm.free()
    if hasattr(mesh, "use_auto_smooth"):  # Blender 4.0: needed for sharp edges
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = math.radians(180.0)
    mesh.update()


def _orient_up(bm, probe_up=True):
    """Make face normals point into the studio (floor normal +Z)."""
    bm.normal_update()
    floor = [f for f in bm.faces if abs(f.normal.z) > 0.99]
    if floor and sum(f.normal.z for f in floor) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.normal_update()


def build_sweep(mesh, width, front, back, height, r, seg):
    prof = [(-front, 0.0)] + _arc(back - r, r, r, seg) + [(back, height)]
    bm = bmesh.new()
    hw = width * 0.5
    left = [bm.verts.new((-hw, y, z)) for y, z in prof]
    right = [bm.verts.new((hw, y, z)) for y, z in prof]
    for i in range(len(prof) - 1):
        bm.faces.new((left[i], right[i], right[i + 1], left[i + 1]))
    _orient_up(bm)
    _finish_shading(bm, mesh)


def build_cyclorama(mesh, width, front, back, height, r, seg):
    hw = width * 0.5
    bm = bmesh.new()
    v = {}
    for name, co in {
        "fl": (-hw, -front, 0.0), "fr": (hw, -front, 0.0), "bl": (-hw, back, 0.0), "br": (hw, back, 0.0),
        "blt": (-hw, back, height), "brt": (hw, back, height),
        "flt": (-hw, -front, height), "frt": (hw, -front, height),
    }.items():
        v[name] = bm.verts.new(co)
    floor = bm.faces.new((v["fl"], v["fr"], v["br"], v["bl"]))
    bm.faces.new((v["bl"], v["br"], v["brt"], v["blt"]))      # back
    bm.faces.new((v["fl"], v["bl"], v["blt"], v["flt"]))      # left
    bm.faces.new((v["br"], v["fr"], v["frt"], v["brt"]))      # right
    bm.normal_update()
    if floor.normal.z < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    # make every wall face the inside (consistent winding through shared edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    if floor.normal.z < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    inner = [e for e in bm.edges if len(e.link_faces) == 2]
    bmesh.ops.bevel(bm, geom=inner + list({vv for e in inner for vv in e.verts}), offset=r,
                    offset_type='OFFSET', segments=seg, profile=0.5, affect='EDGES', clamp_overlap=True)
    _orient_up(bm)
    _finish_shading(bm, mesh)


def build_round(mesh, radius, height, r, seg, ring=96):
    prof = [(0.0, 0.0)] + _arc(radius - r, r, r, seg) + [(radius, height)]
    bm = bmesh.new()
    center = bm.verts.new((0.0, 0.0, 0.0))
    rings = []
    for k in range(ring):
        a = 2.0 * math.pi * k / ring
        ca, sa = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((rad * ca, rad * sa, z)) for rad, z in prof[1:]])
    for k in range(ring):
        cur, nxt = rings[k], rings[(k + 1) % ring]
        bm.faces.new((center, cur[0], nxt[0]))
        for i in range(len(cur) - 1):
            bm.faces.new((cur[i], nxt[i], nxt[i + 1], cur[i + 1]))
    _orient_up(bm)
    # walls of a round studio are curved horizontally: only the floor is flat
    bm.normal_update()
    for f in bm.faces:
        f.smooth = abs(f.normal.z) < 0.99995
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) == 2 and lf[0].smooth != lf[1].smooth:
            e.smooth = False
    bm.to_mesh(mesh)
    bm.free()
    if hasattr(mesh, "use_auto_smooth"):
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = math.radians(180.0)
    mesh.update()


# ---------------------------------------------------------------------------
# Sizing from subject and camera
# ---------------------------------------------------------------------------

def _frame_rays(scene, cam):
    """World-space directions of the four frame corners of ``cam``."""
    frame = cam.data.view_frame(scene=scene)
    mw = cam.matrix_world
    origin = mw.translation
    return origin, [((mw @ c) - origin).normalized() for c in frame]


def _studio_cameras(scene, cam=None):
    cams = {c for c in (getattr(sh, "camera", None) for sh in getattr(scene, "cca_shots", [])) if c}
    cams |= {o for o in scene.objects if o.type == 'CAMERA' and scene_org.rig_of(o)}
    if cam is not None and cam.type == 'CAMERA':
        cams.add(cam)
    return [c for c in cams if c.name in scene.objects]


def _animated_range(cams):
    """First and last keyed frame of the cameras' rigs, or None when nothing moves."""
    from . import compat, rig as rigmod
    lo, hi = None, None
    for cam in cams:
        for obj in {cam, *(rigmod.parts_for_camera(cam) or {}).values()}:
            for fc in compat.action_fcurves(obj):
                if len(fc.keyframe_points) > 1:
                    a, b = fc.range()
                    lo = a if lo is None else min(lo, a)
                    hi = b if hi is None else max(hi, b)
    return None if lo is None or hi - lo < 1.0 else (lo, hi)


def camera_extent(scene, center, cam=None, samples=12):
    """Largest horizontal distance from ``center`` and largest height above it that any add-on camera
    reaches, over its whole movement."""
    cams = _studio_cameras(scene, cam)
    far, high = 0.0, 0.0
    if not cams:
        return far, high

    def measure():
        nonlocal far, high
        for c in cams:
            d = c.matrix_world.translation - center
            far = max(far, math.hypot(d.x, d.y))
            high = max(high, d.z)

    bpy.context.view_layer.update()
    measure()
    span = _animated_range(cams)
    if span is not None:
        keep = scene.frame_current
        try:
            for i in range(samples + 1):
                scene.frame_set(int(round(span[0] + (span[1] - span[0]) * i / samples)))
                measure()
        finally:
            scene.frame_set(keep)
    return far, high


def ensure_encloses(context, st):
    """Enlarge a round studio when a camera (or its movement) has left it. Returns True if rebuilt."""
    scene = context.scene
    for obj in find_backdrops(scene):
        if obj.get("cca_backdrop") != 'ROUND' or "cca_radius" not in obj:
            continue
        far, high = camera_extent(scene, obj.matrix_world.translation.copy(), scene.camera)
        if far > obj["cca_radius"] * 0.93 or high > obj["cca_height"] * 0.97:
            from . import analysis
            info = analysis.analyze_or_cached(context, st)
            style = st.backdrop_style
            if style != 'ROUND':
                return False
            build(context, info, st, scene.camera)
            return True
    return False


def plan(scene, info, cam, st):
    """Return placement and dimensions for the backdrop."""
    bpy.context.view_layer.update()   # cameras moved a moment ago must be read where they are now
    floor_z = info.world_min.z - max(1e-4, info.radius * 1e-3)
    r_sub = max(1e-3, math.hypot(info.width, info.depth) * 0.5)
    h_sub = max(1e-3, info.height)
    from . import studio_extras
    pod = studio_extras.podium_floor(scene)
    if pod is not None:               # stand the backdrop under the podium
        h_sub += max(0.0, floor_z - pod[0])
        floor_z = min(floor_z, pod[0] - max(1e-4, info.radius * 1e-3))
        r_sub = max(r_sub, pod[1])
    center = Vector((info.center.x, info.center.y, floor_z))
    size = max(0.25, st.backdrop_size)

    if cam is not None and cam.type == 'CAMERA':
        to_cam = cam.matrix_world.translation - center
        horiz = Vector((to_cam.x, to_cam.y, 0.0))
    else:
        horiz = Vector((info.front.x, info.front.y, 0.0))
    if horiz.length < 1e-6:
        horiz = Vector((0.0, -1.0, 0.0))
    d_cam = max(horiz.length, r_sub * 2.0) if cam is not None else r_sub * 4.0
    horiz.normalize()
    # local -Y faces the camera
    angle = math.atan2(horiz.y, horiz.x) + math.pi * 0.5
    rot = Matrix.Rotation(angle, 4, 'Z')
    to_local = (Matrix.Translation(center) @ rot).inverted()

    back = (r_sub * 2.2 + h_sub * 0.15) * size
    front = max(d_cam * 1.25, r_sub * 3.0) * size
    width = r_sub * 6.0 * size
    height = max(h_sub * 2.5, r_sub * 2.5) * size

    if cam is not None and cam.type == 'CAMERA':
        origin, rays = _frame_rays(scene, cam)
        o = to_local @ origin
        for d in rays:
            dl = (to_local.to_3x3() @ d)
            hits = []
            if dl.y > 1e-6:                       # back wall plane y = back
                t = (back - o.y) / dl.y
                if t > 0:
                    hits.append(o + dl * t)
            if dl.z < -1e-6:                      # floor plane z = 0
                t = -o.z / dl.z
                if t > 0:
                    hits.append(o + dl * t)
            if not hits:
                continue
            hit = min(hits, key=lambda p: (p - o).length)
            width = max(width, abs(hit.x) * 2.0 * 1.2)
            height = max(height, hit.z * 1.15)
            front = max(front, -hit.y * 1.1)
        height = min(height, max(h_sub, r_sub) * 60.0)
        width = min(width, max(h_sub, r_sub) * 120.0)
        if st.backdrop_style == 'ROUND':
            front = max(front, d_cam * 1.3)

    round_d = d_cam
    if st.backdrop_style == 'ROUND':
        # a 360° studio must enclose every add-on camera of the scene, not only the active one,
        # or cameras further out look at the outside of the wall
        far, high = camera_extent(scene, center, cam)
        round_d = max(round_d, far)
        height = max(min(height, max(h_sub, r_sub) * 80.0), high * 1.25)

    cove = st.backdrop_curve * 0.35 * min(height, back + front)
    cove = max(min(cove, back - r_sub * 1.05, height * 0.9), min(back, height) * 0.08)
    return {
        "subject_height": h_sub, "subject_radius": r_sub,
        "matrix": Matrix.Translation(center) @ rot,
        "width": width, "front": front, "back": back, "height": height, "cove": cove,
        "round_radius": max(round_d * 1.3, back) if st.backdrop_style == 'ROUND' else None,
    }


def build(context, info, st, cam=None):
    """(Re)build the backdrop. Returns the backdrop object."""
    scene = context.scene
    cam = cam if cam is not None else scene.camera
    p = plan(scene, info, cam, st)
    remove_backdrops(scene)

    mesh = bpy.data.meshes.new(scene_org.unique_name("CCA_Backdrop", bpy.data.meshes))
    seg = max(4, int(st.backdrop_smoothness))
    style = st.backdrop_style
    if style == 'SWEEP':
        build_sweep(mesh, p["width"], p["front"], p["back"], p["height"], p["cove"], seg)
    elif style == 'CYCLORAMA':
        build_cyclorama(mesh, p["width"], p["front"], p["back"], p["height"], p["cove"], seg)
    elif style == 'ROUND':
        radius = p["round_radius"]
        cove = min(p["cove"], radius - math.hypot(info.width, info.depth) * 0.55)
        build_round(mesh, radius, max(p["height"], radius * 0.6), max(cove, radius * 0.05), seg)
    else:
        raise BackdropError(f"Unknown backdrop style '{style}'")

    obj = bpy.data.objects.new(scene_org.unique_name("CCA_Backdrop"), mesh)
    scene_org.tag(obj, ROLE)
    obj.matrix_world = p["matrix"]
    obj["cca_backdrop"] = style
    if style == 'ROUND':
        obj["cca_radius"] = radius
        obj["cca_height"] = max(p["height"], radius * 0.6)
    mat = ensure_material(st)
    if style == 'ROUND':
        halo_center = (0.0, p["round_radius"], p["subject_height"] * 0.8)
        grad_h = max(p["height"], p["round_radius"] * 0.6)
    else:
        halo_center = (0.0, p["back"], p["subject_height"] * 0.8)
        grad_h = p["height"]
    set_gradient_geometry(mat, grad_h, halo_center, max(p["subject_height"], p["subject_radius"]) * 2.5)
    update_material(mat, st)
    mesh.materials.append(mat)
    coll = scene_org.production_collection(scene, 'BACKDROP')
    scene_org.link_exclusive(obj, coll)
    obj.hide_select = st.backdrop_lock
    return obj
