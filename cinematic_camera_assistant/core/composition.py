"""Cinematic composition assistant: native guides, a GPU overlay for guides
Blender lacks (golden spiral, leading lines, aspect crops) and framing
analysis with concrete suggestions."""

import math

import bpy
import numpy as np
from mathutils import Vector

from . import framing, analysis, rig as rigmod

PHI = (1.0 + 5 ** 0.5) / 2.0
GOLD = 1.0 / PHI  # 0.618

# rule -> (place_x, place_y, extra param overrides)
RULES = {
    'THIRDS': ("Rule of Thirds", "Subject on a thirds intersection with leading room"),
    'GOLDEN_RATIO': ("Golden Ratio", "Subject on the phi grid (0.382 / 0.618)"),
    'GOLDEN_SPIRAL': ("Golden Spiral", "Subject at the eye of the golden spiral"),
    'CENTER': ("Center Composition", "Subject centred"),
    'SYMMETRY': ("Symmetry", "Square-on, level and centred"),
    'LEADING_LINES': ("Leading Lines", "Low wide framing so lines converge on the subject"),
    'DIAGONAL': ("Diagonal Composition", "Subject along the frame diagonal"),
    'NEGATIVE_SPACE': ("Negative Space", "Small subject with generous empty space"),
    'DEPTH': ("Depth Composition", "Low, wide, close for foreground-to-background depth"),
    'PRODUCT_AD': ("Product Advertising", "Centred slightly low with clean margins"),
}


# ---------------------------------------------------------------------------
# Native guides
# ---------------------------------------------------------------------------

def sync_native_guides(cam_data, st):
    cam_data.show_composition_thirds = st.guide_thirds
    cam_data.show_composition_golden = st.guide_golden
    cam_data.show_composition_golden_tria_a = st.guide_golden_triangle
    cam_data.show_composition_golden_tria_b = st.guide_golden_triangle and st.guide_flip
    cam_data.show_composition_harmony_tri_a = st.guide_harmony
    cam_data.show_composition_harmony_tri_b = st.guide_harmony and st.guide_flip
    cam_data.show_composition_center = st.guide_center
    cam_data.show_composition_center_diagonal = st.guide_diagonal
    cam_data.show_safe_areas = st.guide_safe_areas


def rule_guides(rule, st):
    """Turn on the guides that belong to a composition rule."""
    for name in ("guide_thirds", "guide_golden", "guide_golden_triangle", "guide_harmony",
                 "guide_center", "guide_diagonal", "overlay_spiral", "overlay_leading_lines"):
        setattr(st, name, False)
    mapping = {
        'THIRDS': ("guide_thirds",), 'GOLDEN_RATIO': ("guide_golden",),
        'GOLDEN_SPIRAL': ("overlay_spiral", "guide_golden"), 'CENTER': ("guide_center",),
        'SYMMETRY': ("guide_center", "guide_diagonal"), 'LEADING_LINES': ("overlay_leading_lines",),
        'DIAGONAL': ("guide_golden_triangle", "guide_diagonal"), 'NEGATIVE_SPACE': ("guide_thirds",),
        'DEPTH': ("guide_thirds", "overlay_leading_lines"), 'PRODUCT_AD': ("guide_center", "guide_thirds"),
    }
    for name in mapping.get(rule, ()):
        setattr(st, name, True)
    if any(getattr(st, n) for n in ("overlay_spiral", "overlay_leading_lines")):
        st.overlay_enabled = True


# ---------------------------------------------------------------------------
# Rule -> framing parameters
# ---------------------------------------------------------------------------

def facing_side(cam, meta):
    """+1 if the subject faces screen-right, -1 if screen-left, 0 if towards camera."""
    front = Vector(meta.get("subject", {}).get("front", (0.0, -1.0, 0.0)))
    right = cam.matrix_world.to_3x3() @ Vector((1.0, 0.0, 0.0))
    d = front.dot(right)
    if abs(d) < 0.3:
        return 0
    return 1 if d > 0 else -1


def params_for_rule(rule, params, cam, meta):
    p = dict(params)
    side = facing_side(cam, meta)
    # leading room: put the subject on the side opposite to where it looks
    sx = -side if side != 0 else -1
    if rule == 'THIRDS':
        p["place_x"], p["place_y"] = sx / 3.0, 0.0
    elif rule == 'GOLDEN_RATIO':
        p["place_x"], p["place_y"] = sx * (2 * GOLD - 1.0), 0.0
    elif rule == 'GOLDEN_SPIRAL':
        p["place_x"], p["place_y"] = sx * (2 * GOLD - 1.0), -(2 * GOLD - 1.0)
    elif rule == 'CENTER':
        p["place_x"], p["place_y"] = 0.0, 0.0
    elif rule == 'SYMMETRY':
        p["place_x"], p["place_y"] = 0.0, 0.0
        p["azimuth"] = round(p["azimuth"] / 90.0) * 90.0
        p["elevation"] = 0.0
        p["roll"] = 0.0
    elif rule == 'LEADING_LINES':
        p["place_x"], p["place_y"] = 0.0, -0.12
        p["elevation"] = min(p["elevation"], 4.0)
        p["lens"] = min(p["lens"], 24.0)
        p["margin_x"] = p["margin_y"] = max(p["margin_x"], 0.3)
    elif rule == 'DIAGONAL':
        p["place_x"], p["place_y"] = sx / 3.0, -1.0 / 3.0
    elif rule == 'NEGATIVE_SPACE':
        p["place_x"], p["place_y"] = sx * 0.42, 0.0
        p["margin_x"] = p["margin_y"] = max(p["margin_x"], 0.4)
    elif rule == 'DEPTH':
        p["elevation"] = -6.0
        p["lens"] = min(p["lens"], 24.0)
        p["place_x"], p["place_y"] = 0.0, -0.08
    elif rule == 'PRODUCT_AD':
        p["place_x"], p["place_y"] = 0.0, -0.08
        p["margin_x"] = p["margin_y"] = max(0.16, min(p["margin_x"], 0.22))
    return p


# ---------------------------------------------------------------------------
# Framing analysis & suggestions
# ---------------------------------------------------------------------------

def subject_points_for(context, cam, meta):
    info = analysis.cached(context)
    if info is not None and rigmod.subject_key(info) == meta.get("subject_key"):
        return info.points
    return analysis.subject_info_from_dict(meta["subject"]).points


def analyze_framing(context, cam, rule):
    """Return (stats dict, list of (level, message))."""
    scene = context.scene
    meta = rigmod.read_meta(cam)
    if meta is None:
        return None, [('INFO', "Generate a Cinematic camera (or convert this one) to analyse framing.")]
    pts = subject_points_for(context, cam, meta)
    if meta.get("region"):
        info = analysis.subject_info_from_dict(meta["subject"])
        z0, z1, w, sc = meta["region"]
        pts = info.region_points(z0, z1, w, 1.0, sc, 0.0)
    data = cam.data
    aspect = framing.render_aspect(scene)
    tan_h, tan_v = framing.frame_tangents(data.lens, data.sensor_width, data.sensor_height,
                                          data.sensor_fit, aspect)
    depsgraph = context.evaluated_depsgraph_get()
    mw = cam.evaluated_get(depsgraph).matrix_world
    nx, ny, depth = framing.project_points(pts, mw, tan_h, tan_v, data.shift_x, data.shift_y,
                                           data.sensor_fit, aspect)
    msgs = []
    if (depth <= 0).any():
        msgs.append(('ERROR', "Part of the subject is behind the camera."))
    x0, x1, y0, y1 = float(nx.min()), float(nx.max()), float(ny.min()), float(ny.max())
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    fill = max(0.0, (min(x1, 1) - max(x0, -1))) * max(0.0, (min(y1, 1) - max(y0, -1))) / 4.0
    stats = {"x0": x0, "x1": x1, "y0": y0, "y1": y1, "cx": cx, "cy": cy, "fill": fill}

    cropped = []
    if x0 < -1.001: cropped.append("left")
    if x1 > 1.001: cropped.append("right")
    if y1 > 1.001: cropped.append("top")
    if y0 < -1.001: cropped.append("bottom")
    if cropped and not meta.get("region"):
        msgs.append(('ERROR', f"Subject is cropped ({', '.join(cropped)}). Use Reframe or increase the margin."))
    if fill < 0.03 and rule not in {'NEGATIVE_SPACE'}:
        msgs.append(('WARNING', f"Subject covers only {fill * 100:.1f}% of the frame."))
    if fill > 0.85 and not meta.get("region"):
        msgs.append(('INFO', "Very tight framing - consider a little breathing room."))
    top_room = 1.0 - y1
    if 0.0 <= top_room < 0.03 and not meta.get("region"):
        msgs.append(('WARNING', "No headroom: the subject touches the top edge."))

    if rule == 'THIRDS':
        best = min(((abs(cx - tx) + abs(cy - ty)), tx, ty) for tx in (-1/3, 1/3) for ty in (-1/3, 0.0, 1/3))
        if best[0] > 0.15:
            msgs.append(('INFO', f"Move the subject towards the {'left' if best[1] < 0 else 'right'} third "
                                 "(Apply Composition does this)."))
    elif rule in {'CENTER', 'SYMMETRY', 'PRODUCT_AD'}:
        if abs(cx) > 0.06:
            msgs.append(('INFO', "Subject is off-centre for a centred composition."))
        roll = abs(cam.rotation_euler.z)
        if rule == 'SYMMETRY' and roll > math.radians(0.5):
            msgs.append(('WARNING', "Horizon is tilted - level the camera for symmetry."))
    elif rule == 'NEGATIVE_SPACE' and fill > 0.25:
        msgs.append(('INFO', "Reduce subject size to create negative space."))

    side = facing_side(cam, meta)
    if side != 0 and abs(cx) > 0.1 and (cx > 0) == (side > 0):
        msgs.append(('INFO', "Subject looks towards the near edge - give it leading room on the other side."))
    if not msgs:
        msgs.append(('CHECKMARK', "Framing looks good for this composition."))
    return stats, msgs


# ---------------------------------------------------------------------------
# GPU overlay (golden spiral, leading lines, aspect crops)
# ---------------------------------------------------------------------------

_HANDLE = None


def spiral_points(flip_x=False, flip_y=False, steps=9, seg=12):
    """Golden spiral in normalised 0..1 frame coordinates."""
    x, y, w, h = 0.0, 0.0, PHI, 1.0
    pts = []
    for k in range(steps):
        d = k % 4
        if d == 0:
            s = h; cx, cy = x + s, y; x, w = x + s, w - s
        elif d == 1:
            s = w; cx, cy = x, y + h - s; h = h - s
        elif d == 2:
            s = h; cx, cy = x + w - s, y + h; w = w - s
        else:
            s = w; cx, cy = x, y + s; y, h = y + s, h - s
        a0 = math.radians(180.0 - 90.0 * d)
        for i in range(seg + 1):
            if pts and i == 0:
                continue
            a = a0 - math.radians(90.0) * i / seg
            pts.append((cx + s * math.cos(a), cy + s * math.sin(a)))
    out = []
    for px, py in pts:
        u, v = px / PHI, py
        if flip_x:
            u = 1.0 - u
        if flip_y:
            v = 1.0 - v
        out.append((u, v))
    return out


def _frame_rect(context, cam):
    from bpy_extras import view3d_utils
    region = context.region
    rv3d = context.region_data
    scene = context.scene
    corners = [cam.matrix_world @ c for c in cam.data.view_frame(scene=scene)]
    pts = [view3d_utils.location_3d_to_region_2d(region, rv3d, c) for c in corners]
    if any(p is None for p in pts):
        return None
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _draw_lines(coords, color, width=1.5):
    import gpu
    from gpu_extras.batch import batch_for_shader
    if not coords:
        return
    try:
        shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
        batch = batch_for_shader(shader, 'LINES', {"pos": [(x, y, 0.0) for x, y in coords]})
        shader.bind()
        vp = gpu.state.viewport_get()
        shader.uniform_float("viewportSize", (vp[2], vp[3]))
        shader.uniform_float("lineWidth", width)
        shader.uniform_float("color", color)
    except Exception:
        shader = gpu.shader.from_builtin('UNIFORM_COLOR')
        batch = batch_for_shader(shader, 'LINES', {"pos": coords})
        shader.bind()
        shader.uniform_float("color", color)
    batch.draw(shader)


def _draw_tris(coords, color):
    import gpu
    from gpu_extras.batch import batch_for_shader
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    batch = batch_for_shader(shader, 'TRIS', {"pos": coords})
    shader.bind()
    shader.uniform_float("color", color)
    batch.draw(shader)


def _aspect_value(key):
    return {'2.39': 2.39, '1.85': 1.85, '16:9': 16 / 9, '4:5': 0.8, '1:1': 1.0, '9:16': 9 / 16}.get(key)


def _draw_callback():
    context = bpy.context
    scene = context.scene
    st = getattr(scene, "cca", None)
    if st is None or not st.overlay_enabled:
        return
    rv3d = context.region_data
    space = context.space_data
    if rv3d is None or rv3d.view_perspective != 'CAMERA':
        return
    cam = space.camera if getattr(space, "use_local_camera", False) and space.camera else scene.camera
    if cam is None or cam.type != 'CAMERA':
        return
    rect = _frame_rect(context, cam)
    if rect is None:
        return
    import gpu
    x0, y0, x1, y1 = rect
    w, h = x1 - x0, y1 - y0
    col = tuple(st.overlay_color)
    gpu.state.blend_set('ALPHA')
    try:
        if st.overlay_spiral:
            pts = spiral_points(st.guide_flip, st.overlay_spiral_flip_y)
            seg = []
            for a, b in zip(pts[:-1], pts[1:]):
                seg += [(x0 + a[0] * w, y0 + a[1] * h), (x0 + b[0] * w, y0 + b[1] * h)]
            _draw_lines(seg, col)
        if st.overlay_leading_lines:
            meta = rigmod.read_meta(cam)
            fx, fy = x0 + w * 0.5, y0 + h * 0.5
            if meta:
                from bpy_extras import view3d_utils
                c = Vector(meta["subject"]["center"])
                p = view3d_utils.location_3d_to_region_2d(context.region, rv3d, c)
                if p is not None:
                    fx, fy = p.x, p.y
            seg = []
            for sx, sy in ((x0, y0), (x1, y0), (x0, y1), (x1, y1), (x0 + w * 0.5, y0), (x0, y0 + h * 0.5),
                           (x1, y0 + h * 0.5)):
                seg += [(sx, sy), (fx, fy)]
            _draw_lines(seg, (col[0], col[1], col[2], col[3] * 0.6), 1.0)
        ratio = _aspect_value(st.aspect_guide)
        if ratio:
            frame_ratio = w / h if h > 0 else 1.0
            shade = (0.0, 0.0, 0.0, 0.45)
            if ratio > frame_ratio:  # letterbox
                bh = (h - w / ratio) * 0.5
                quads = [(x0, y0, x1, y0 + bh), (x0, y1 - bh, x1, y1)]
            else:  # pillarbox
                bw = (w - h * ratio) * 0.5
                quads = [(x0, y0, x0 + bw, y1), (x1 - bw, y0, x1, y1)]
            tris = []
            lines = []
            for a, b, c, d in quads:
                tris += [(a, b), (c, b), (c, d), (a, b), (c, d), (a, d)]
                lines += [(a, b), (c, b), (c, b), (c, d), (c, d), (a, d), (a, d), (a, b)]
            _draw_tris(tris, shade)
            _draw_lines(lines, col, 1.0)
    finally:
        gpu.state.blend_set('NONE')


def register_overlay():
    global _HANDLE
    if _HANDLE is None and not bpy.app.background:
        _HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_callback, (), 'WINDOW', 'POST_PIXEL')


def unregister_overlay():
    global _HANDLE
    if _HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_HANDLE, 'WINDOW')
        _HANDLE = None
