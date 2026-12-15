"""Non-destructive compositor post-production.

The add-on never clears the user's compositor. All effects live in one node
group ("CCA Cinematic FX"). A single group node is spliced into the link that
feeds the final output; removing it restores that exact link. Each effect is a
named node inside the group that is muted when disabled.
"""

import bpy

from . import compat
from .presets_data import GRADES

GROUP_NAME = "CCA Cinematic FX"
NODE_NAME = "CCA_Cinematic_FX"
ROLE = "cca_role"

# effect id -> (label, description); availability checked at runtime
EFFECTS = [
    ('distortion', "Lens Distortion", "Radial barrel / pincushion distortion"),
    ('chromatic', "Chromatic Aberration", "Subtle colour fringing towards the edges"),
    ('streaks', "Anamorphic Streaks", "Horizontal two-way light streaks on highlights"),
    ('glow', "Glow", "Soft fog-glow around bright areas"),
    ('bloom', "Bloom", "Wide physically-inspired highlight bloom"),
    ('halation', "Halation", "Warm red-orange glow bleeding from highlights"),
    ('contrast', "Cinematic Contrast", "Contrast curve for a filmic punch"),
    ('highlights', "Highlight Control", "Compresses / rolls off bright highlights"),
    ('grade', "Color Grade", "Lift / gamma / gain grade preset"),
    ('vignette', "Vignette", "Darkened, softly blurred frame edges"),
    ('grain', "Film Grain", "Animated per-frame luminance grain"),
]


def _probe_tree():
    return bpy.data.node_groups.new("__cca_probe__", 'CompositorNodeTree')


def available_effects():
    """Return the set of effect ids this Blender build can actually create."""
    tree = _probe_tree()
    try:
        ok = {'distortion', 'chromatic', 'streaks', 'glow', 'contrast', 'highlights', 'grade', 'vignette'}
        if compat.glare_supports_bloom():
            ok.add('bloom')
        glare = tree.nodes.new('CompositorNodeGlare')
        if glare.inputs.get("Tint") is not None:
            ok.add('halation')
        if all(compat.can_create_node(tree, n) for n in
               ('ShaderNodeTexWhiteNoise', 'CompositorNodeImageCoordinates', 'CompositorNodeSceneTime')):
            ok.add('grain')
        return ok
    finally:
        bpy.data.node_groups.remove(tree)


_AVAILABLE = None


def effect_available(effect):
    global _AVAILABLE
    if _AVAILABLE is None:
        _AVAILABLE = available_effects()
    return effect in _AVAILABLE


# ---------------------------------------------------------------------------
# Group construction
# ---------------------------------------------------------------------------

def _group_io(grp):
    gin = next((n for n in grp.nodes if n.bl_idname == 'NodeGroupInput'), None)
    gout = next((n for n in grp.nodes if n.bl_idname == 'NodeGroupOutput'), None)
    if gin is None:
        gin = grp.nodes.new('NodeGroupInput')
    if gout is None:
        gout = grp.nodes.new('NodeGroupOutput')
    return gin, gout


def _blur_set(node, px, rel_pct):
    if node.inputs.get("Size") is not None and node.inputs["Size"].type == 'VECTOR':
        node.inputs["Size"].default_value = (px, px)
    else:
        if hasattr(node, "use_relative"):
            node.use_relative = True
            node.factor_x = rel_pct
            node.factor_y = rel_pct
        else:
            node.size_x = int(px)
            node.size_y = int(px)


MID_GREY = 0.18


def _new_contrast(grp):
    """Colour Balance in ASC-CDL mode, used as a contrast curve around mid grey. The Brightness/Contrast
    node pivots at 0.5 in linear light and cuts everything below a fixed level to black, which destroys
    dark studio shots."""
    node = grp.nodes.new('CompositorNodeColorBalance')
    if hasattr(node, "correction_method"):
        node.correction_method = 'OFFSET_POWER_SLOPE'
    else:
        compat.node_set(node, 'Offset/Power/Slope (ASC-CDL)', ("Type",), ())
    return node


def _set_contrast(node, amount):
    """``amount``: 0 = unchanged, positive = more contrast, negative = softer."""
    power = max(0.2, 1.0 + amount / 70.0)
    slope = MID_GREY ** (1.0 / power - 1.0)      # mid grey stays where it is
    for value, socket, prop in ((power, "Color Power", "power"), (slope, "Color Slope", "slope")):
        if not compat.node_set(node, (value, value, value, 1.0), (socket,), ()):
            setattr(node, prop, (value, value, value))


def build_group(scene):
    """(Re)build the FX group from scratch. Only the add-on's group is touched."""
    grp = bpy.data.node_groups.get(GROUP_NAME)
    if grp is not None and grp.get(ROLE) != "FX_GROUP":
        raise RuntimeError(f"A node group called '{GROUP_NAME}' exists that was not created by this add-on.")
    if grp is None:
        grp = compat.new_compositor_group(GROUP_NAME)
        grp[ROLE] = "FX_GROUP"
    for node in list(grp.nodes):
        grp.nodes.remove(node)
    gin, gout = _group_io(grp)
    gin.location = (-200, 0)
    links = grp.links
    x = 0
    cur = gin.outputs[0]

    def place(node, name):
        nonlocal x
        node.name = f"CCA_{name}"
        node.label = name.replace("_", " ").title()
        node.location = (x, 0)
        x += 220
        return node

    # Lens distortion & chromatic aberration
    for name in ('distortion', 'chromatic'):
        n = place(grp.nodes.new('CompositorNodeLensdist'), name)
        links.new(cur, n.inputs['Image'])
        cur = n.outputs['Image']

    # Glares
    for name, gtype in (('streaks', 'STREAKS'), ('glow', 'FOG_GLOW'), ('bloom', 'BLOOM'), ('halation', 'FOG_GLOW')):
        if not effect_available(name):
            continue
        n = place(grp.nodes.new('CompositorNodeGlare'), name)
        compat.glare_set_type(n, gtype)
        links.new(cur, n.inputs['Image'])
        cur = n.outputs['Image']

    n = place(_new_contrast(grp), 'contrast')
    links.new(cur, n.inputs['Image'])
    cur = n.outputs['Image']

    n = place(grp.nodes.new('CompositorNodeColorCorrection'), 'highlights')
    links.new(cur, n.inputs['Image'])
    cur = n.outputs['Image']

    # Grade: colour balance -> hue/sat -> contrast
    cb = place(grp.nodes.new('CompositorNodeColorBalance'), 'grade')
    links.new(cur, cb.inputs['Image'])
    hs = place(grp.nodes.new('CompositorNodeHueSat'), 'grade_sat')
    links.new(cb.outputs['Image'], hs.inputs['Image'])
    bc = place(_new_contrast(grp), 'grade_contrast')
    links.new(hs.outputs['Image'], bc.inputs['Image'])
    cur = bc.outputs['Image']

    # Vignette: ellipse mask -> blur -> multiply
    mask = grp.nodes.new('CompositorNodeEllipseMask')
    mask.name, mask.label, mask.location = "CCA_vignette_mask", "Vignette Mask", (x, -260)
    compat.node_set(mask, (0.5, 0.5), ("Position",), ())
    if not compat.node_set(mask, (0.92, 0.92), ("Size",), ()):
        compat.node_set(mask, 0.92, (), ("width",))
        compat.node_set(mask, 0.92, (), ("height",))
    compat.node_set(mask, 1.0, ("Value",), ())
    blur = grp.nodes.new('CompositorNodeBlur')
    blur.name, blur.label, blur.location = "CCA_vignette_blur", "Vignette Blur", (x + 220, -260)
    _blur_set(blur, max(16, scene.render.resolution_x * 0.12), 12.0)
    links.new(mask.outputs[0], blur.inputs[0])
    vig, fac, a, b, out = compat.new_mix_node(grp, 'MULTIPLY')
    place(vig, 'vignette')
    x += 220
    links.new(cur, a)
    links.new(blur.outputs[0], b)
    cur = out

    # Film grain (5.x shader-style nodes in the compositor)
    if effect_available('grain'):
        coords = grp.nodes.new('CompositorNodeImageCoordinates')
        coords.name, coords.location = "CCA_grain_coords", (x, -260)
        links.new(cur, coords.inputs['Image'])
        t = grp.nodes.new('CompositorNodeSceneTime')
        t.name, t.location = "CCA_grain_time", (x, -420)
        noise = grp.nodes.new('ShaderNodeTexWhiteNoise')
        noise.name, noise.location = "CCA_grain_noise", (x + 220, -300)
        noise.noise_dimensions = '4D'
        links.new(coords.outputs['Pixel'], noise.inputs['Vector'])
        links.new(t.outputs['Frame'], noise.inputs['W'])
        gm, gfac, ga, gb, gout_sock = compat.new_mix_node(grp, 'OVERLAY')
        place(gm, 'grain')
        links.new(cur, ga)
        links.new(noise.outputs['Color'], gb)
        cur = gout_sock

    gout.location = (x + 100, 0)
    links.new(cur, gout.inputs[0])
    return grp


def _n(grp, name):
    return grp.nodes.get(f"CCA_{name}")


def update_group(scene, st):
    """Push the current FX settings into the group's nodes."""
    grp = bpy.data.node_groups.get(GROUP_NAME)
    if grp is None or grp.get(ROLE) != "FX_GROUP":
        return False
    g = st

    def mute(name, enabled):
        node = _n(grp, name)
        if node is not None:
            node.mute = not (g.fx_enabled and enabled)
        return node

    n = mute('distortion', g.fx_distortion)
    if n:
        compat.node_set(n, g.fx_distortion_amount * 0.1, ("Distortion", "Distort"), ())
        compat.node_set(n, 0.0, ("Dispersion",), ())
        compat.node_set(n, True, ("Fit",), ("use_fit",))
    n = mute('chromatic', g.fx_chromatic)
    if n:
        compat.node_set(n, 0.0, ("Distortion", "Distort"), ())
        compat.node_set(n, g.fx_chromatic_amount * 0.04, ("Dispersion",), ())
        compat.node_set(n, True, ("Jitter",), ("use_jitter",))

    def glare(name, enabled, amount, extra):
        node = mute(name, enabled)
        if node is None:
            return
        if not compat.node_set(node, amount * 1.5, ("Strength",), ()):
            compat.node_set(node, max(-1.0, min(1.0, amount * 2.0 - 1.0)), (), ("mix",))
        compat.node_set(node, 0.9, ("Highlights Threshold", "Threshold"), ("threshold",))
        for key, (sockets, props, value) in extra.items():
            compat.node_set(node, value, sockets, props)

    glare('streaks', g.fx_streaks, g.fx_streaks_amount, {
        "n": (("Streaks",), ("streaks",), 2),
        "a": (("Streaks Angle",), ("angle_offset",), 0.0),
        "f": (("Fade",), ("fade",), 0.9),
    })
    glare('glow', g.fx_glow, g.fx_glow_amount, {"s": (("Size",), (), 0.6)})
    glare('bloom', g.fx_bloom, g.fx_bloom_amount, {"s": (("Size",), (), 0.85)})
    glare('halation', g.fx_halation, g.fx_halation_amount, {
        "s": (("Size",), (), 0.4), "t": (("Tint",), (), (1.0, 0.35, 0.15, 1.0))})

    n = mute('contrast', g.fx_contrast)
    if n:
        _set_contrast(n, g.fx_contrast_amount * 25.0)
    n = mute('highlights', g.fx_highlights)
    if n:
        compat.node_set(n, 1.0 - g.fx_highlights_amount * 0.4, ("Highlights Gain",), ("highlights_gain",))

    grade = GRADES.get(g.fx_grade, GRADES['NEUTRAL'])
    _label, lift, gamma, gain, sat, contrast = grade
    k = g.fx_grade_strength

    def blend(c):
        return tuple(1.0 + (v - 1.0) * k for v in c) + (1.0,)

    cb = mute('grade', g.fx_grade_enabled)
    for extra in ('grade_sat', 'grade_contrast'):
        mute(extra, g.fx_grade_enabled)
    if cb:
        # Lift is an offset, and near-black tones turn into solid colour when it is too strong. Blender 5
        # applies it in linear light, where the same number weighs far more than in the sRGB space of 4.x.
        damp = 0.1 if cb.inputs.get("Type") is not None else 0.5
        lift = tuple(1.0 + (v - 1.0) * damp for v in lift)
        if not compat.node_set(cb, blend(lift), ("Color Lift",), ()):
            cb.lift = blend(lift)[:3]
            cb.gamma = blend(gamma)[:3]
            cb.gain = blend(gain)[:3]
        else:
            compat.node_set(cb, blend(gamma), ("Color Gamma",), ())
            compat.node_set(cb, blend(gain), ("Color Gain",), ())
    hs = _n(grp, 'grade_sat')
    if hs:
        compat.node_set(hs, 1.0 + (sat - 1.0) * k, ("Saturation",), ())
    bc = _n(grp, 'grade_contrast')
    if bc:
        _set_contrast(bc, contrast * k)

    vig = mute('vignette', g.fx_vignette)
    for extra in ('vignette_mask', 'vignette_blur'):
        node = _n(grp, extra)
        if node is not None:
            node.mute = False
    if vig:
        fac = compat.mix_factor(vig)
        fac.default_value = g.fx_vignette_amount
    gr = mute('grain', g.fx_grain)
    if gr:
        fac = compat.mix_factor(gr)
        fac.default_value = g.fx_grain_amount * 0.25
    return True


# ---------------------------------------------------------------------------
# Splicing into the scene tree
# ---------------------------------------------------------------------------

def find_fx_node(tree):
    if tree is None:
        return None
    for node in tree.nodes:
        if node.get(ROLE) == "FX_NODE":
            return node
    return None


def insert(scene, st):
    """Insert the FX group in front of the final output (idempotent)."""
    tree = compat.get_compositor_tree(scene, create=True)
    if tree is None:
        raise RuntimeError("Could not access the scene compositor.")
    grp = bpy.data.node_groups.get(GROUP_NAME)
    if grp is None or len(grp.nodes) == 0:
        grp = build_group(scene)
    node = find_fx_node(tree)
    if node is None:
        out_sock = compat.find_final_output_socket(tree)
        if out_sock is None:
            raise RuntimeError("No compositor output node found.")
        node = tree.nodes.new('CompositorNodeGroup')
        node.node_tree = grp
        node[ROLE] = "FX_NODE"
        node.name = NODE_NAME
        node.label = "Cinematic FX (CCA)"
        out_node = out_sock.node
        node.location = (out_node.location.x - 220, out_node.location.y - 160)
        if out_sock.is_linked:
            link = out_sock.links[0]
            src = link.from_socket
            tree.links.remove(link)
            tree.links.new(src, node.inputs[0])
        else:
            rl = next((n for n in tree.nodes if n.bl_idname == 'CompositorNodeRLayers'), None)
            if rl is None:
                rl = tree.nodes.new('CompositorNodeRLayers')
                rl.location = (node.location.x - 300, node.location.y)
            tree.links.new(rl.outputs['Image'], node.inputs[0])
        tree.links.new(node.outputs[0], out_sock)
    update_group(scene, st)
    _enable_compositing(scene)
    return node


def _enable_compositing(scene):
    if hasattr(scene.render, "use_compositing"):
        scene.render.use_compositing = True


def remove(scene):
    """Remove the FX node and reconnect the original link. Returns True if removed."""
    tree = compat.get_compositor_tree(scene, create=False)
    node = find_fx_node(tree)
    if node is None:
        return False
    src = node.inputs[0].links[0].from_socket if node.inputs[0].is_linked else None
    dests = [l.to_socket for l in node.outputs[0].links] if node.outputs[0].is_linked else []
    tree.nodes.remove(node)
    if src is not None:
        for d in dests:
            tree.links.new(src, d)
    return True


def reset(scene, st):
    for prop, default in FX_DEFAULTS.items():
        setattr(st, prop, default)
    build_group(scene)
    update_group(scene, st)


FX_DEFAULTS = {
    "fx_distortion": False, "fx_distortion_amount": 0.15,
    "fx_chromatic": False, "fx_chromatic_amount": 0.25,
    "fx_streaks": False, "fx_streaks_amount": 0.3,
    "fx_glow": False, "fx_glow_amount": 0.25,
    "fx_bloom": False, "fx_bloom_amount": 0.3,
    "fx_halation": False, "fx_halation_amount": 0.25,
    "fx_contrast": False, "fx_contrast_amount": 0.3,
    "fx_highlights": False, "fx_highlights_amount": 0.3,
    "fx_grade_enabled": False, "fx_grade": 'NEUTRAL', "fx_grade_strength": 1.0,
    "fx_vignette": False, "fx_vignette_amount": 0.3,
    "fx_grain": False, "fx_grain_amount": 0.2,
}
