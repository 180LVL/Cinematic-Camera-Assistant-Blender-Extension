"""Blender version compatibility helpers.

Everything that differs between Blender 4.0 and 5.x lives here so the rest of
the add-on can stay version agnostic:

* Layered (slotted) actions arrived in 4.4 and the legacy ``Action.fcurves``
  accessor was removed in 5.0.
* The compositor moved from ``scene.node_tree`` + Composite node (4.x) to
  ``scene.compositing_node_group`` + Group Output (5.0+), and most node
  properties became input sockets (menu sockets use display names).
* EEVEE's engine identifier changed (``BLENDER_EEVEE_NEXT`` in 4.2-4.5).
"""

import bpy

BLENDER_VERSION = bpy.app.version


def version_at_least(major, minor=0, patch=0):
    return BLENDER_VERSION >= (major, minor, patch)


# ---------------------------------------------------------------------------
# Animation
# ---------------------------------------------------------------------------

def _assigned_channelbag(ad):
    """Channelbag of the slot assigned to ``ad`` (slotted actions, Blender 4.4+).

    Resolved by hand: in 4.4/4.5 ``anim_utils.animdata_get_channelbag_for_assigned_slot`` can return
    another slot's channelbag when object and object-data share one action (e.g. camera + lens keys).
    Returns (found, channelbag_or_None)."""
    action = ad.action
    layers = getattr(action, "layers", None)
    if layers is None or not hasattr(ad, "action_slot"):
        return False, None
    slot = ad.action_slot
    if slot is None:
        return True, None
    for layer in layers:
        for strip in layer.strips:
            getter = getattr(strip, "channelbag", None)
            if getter is None:
                continue
            bag = getter(slot)
            if bag is not None:
                return True, bag
    return True, None


def action_fcurves(id_data):
    """Return the F-Curves that animate ``id_data`` (object, camera data...)."""
    ad = getattr(id_data, "animation_data", None)
    if ad is None or ad.action is None:
        return []
    action = ad.action
    if version_at_least(4, 4):
        found, bag = _assigned_channelbag(ad)
        if found:
            return list(bag.fcurves) if bag is not None else []
    fcurves = getattr(action, "fcurves", None)
    return list(fcurves) if fcurves is not None else []


def find_fcurve(id_data, data_path, index=0):
    for fc in action_fcurves(id_data):
        if fc.data_path == data_path and fc.array_index == index:
            return fc
    return None


def remove_fcurve(id_data, fcurve):
    """Remove an F-Curve from whatever container owns it."""
    ad = id_data.animation_data
    if ad is None or ad.action is None:
        return False
    if version_at_least(4, 4):
        found, bag = _assigned_channelbag(ad)
        if found:
            if bag is None:
                return False
            try:
                bag.fcurves.remove(fcurve)
                return True
            except RuntimeError:
                return False
    fcurves = getattr(ad.action, "fcurves", None)
    if fcurves is not None:
        fcurves.remove(fcurve)
        return True
    return False


def has_action(id_data):
    ad = getattr(id_data, "animation_data", None)
    return ad is not None and ad.action is not None


def drop_empty_action(id_data):
    """Take away an action the add-on created once its last F-Curve is gone."""
    if not has_action(id_data) or action_fcurves(id_data):
        return False
    ad = id_data.animation_data
    act = ad.action
    ad.action = None
    if act.users == 0 and not act.use_fake_user:
        bpy.data.actions.remove(act)
    if not ad.drivers and not ad.nla_tracks:
        id_data.animation_data_clear()
    return True


def ensure_fcurve(id_data, data_path, index, rest_value, frame):
    """Return an F-Curve for the channel, creating it with one key if needed."""
    fc = find_fcurve(id_data, data_path, index)
    if fc is None:
        prop = id_data.path_resolve(data_path)
        try:
            prop[index] = rest_value
        except TypeError:
            pass
        id_data.keyframe_insert(data_path=data_path, index=index, frame=frame)
        fc = find_fcurve(id_data, data_path, index)
    return fc


def last_key_frame(id_data):
    frames = [kp.co.x for fc in action_fcurves(id_data) for kp in fc.keyframe_points]
    return max(frames) if frames else None


# ---------------------------------------------------------------------------
# Compositor
# ---------------------------------------------------------------------------

USES_GROUP_COMPOSITOR = "compositing_node_group" in bpy.types.Scene.bl_rna.properties


def get_compositor_tree(scene, create=False):
    """Return the scene's compositor node tree (creating one when asked)."""
    if USES_GROUP_COMPOSITOR:
        tree = scene.compositing_node_group
        if tree is None and create:
            tree = bpy.data.node_groups.new(f"{scene.name} Compositing", 'CompositorNodeTree')
            tree["cca_role"] = "COMPOSITOR_TREE"
            tree.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
            rl = tree.nodes.new('CompositorNodeRLayers')
            rl.location = (-400, 0)
            out = tree.nodes.new('NodeGroupOutput')
            out.location = (400, 0)
            tree.links.new(rl.outputs['Image'], out.inputs[0])
            scene.compositing_node_group = tree
        return tree
    if create and not scene.use_nodes:
        scene.use_nodes = True
    tree = scene.node_tree
    if tree is not None and create:
        has_output = any(n.bl_idname == 'CompositorNodeComposite' for n in tree.nodes)
        if not has_output:
            rl = next((n for n in tree.nodes if n.bl_idname == 'CompositorNodeRLayers'), None)
            if rl is None:
                rl = tree.nodes.new('CompositorNodeRLayers')
                rl.location = (-400, 0)
            comp = tree.nodes.new('CompositorNodeComposite')
            comp.location = (400, 0)
            tree.links.new(rl.outputs['Image'], comp.inputs['Image'])
    return tree


def find_final_output_socket(tree):
    """Return the input socket that receives the final image of the tree."""
    if tree is None:
        return None
    if USES_GROUP_COMPOSITOR:
        outs = [n for n in tree.nodes if n.bl_idname == 'NodeGroupOutput']
        outs.sort(key=lambda n: not getattr(n, "is_active_output", True))
        for node in outs:
            for sock in node.inputs:
                if sock.bl_idname != 'NodeSocketVirtual' and sock.type in {'RGBA', 'CUSTOM'} and sock.identifier != '__extend__':
                    return sock
        return None
    for node in tree.nodes:
        if node.bl_idname == 'CompositorNodeComposite':
            return node.inputs['Image']
    return None


def new_compositor_group(name):
    """Create an empty compositor node group with one Image in/out."""
    grp = bpy.data.node_groups.new(name, 'CompositorNodeTree')
    if hasattr(grp, "interface"):
        grp.interface.new_socket("Image", in_out='INPUT', socket_type='NodeSocketColor')
        grp.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    else:  # pragma: no cover - Blender < 4.0 is not supported
        grp.inputs.new('NodeSocketColor', "Image")
        grp.outputs.new('NodeSocketColor', "Image")
    return grp


# Menu socket display names (5.x) and legacy enum identifiers (4.x)
_GLARE_TYPES = {
    'STREAKS': "Streaks", 'FOG_GLOW': "Fog Glow", 'BLOOM': "Bloom",
    'GHOSTS': "Ghosts", 'SIMPLE_STAR': "Simple Star",
}


def node_set(node, value, socket_names=(), prop_names=()):
    """Set a node parameter that may be a socket (new API) or a property (old)."""
    for name in socket_names:
        sock = node.inputs.get(name)
        if sock is not None and hasattr(sock, "default_value"):
            try:
                sock.default_value = value
                return True
            except (TypeError, ValueError, AttributeError):
                continue
    for name in prop_names:
        if hasattr(node, name):
            try:
                setattr(node, name, value)
                return True
            except (TypeError, ValueError, AttributeError):
                continue
    return False


def glare_set_type(node, glare_type):
    """``glare_type`` is a legacy identifier such as 'STREAKS'."""
    sock = node.inputs.get("Type")
    if sock is not None:
        label = _GLARE_TYPES.get(glare_type, "Fog Glow")
        try:
            sock.default_value = label
            return True
        except (TypeError, ValueError):
            if glare_type == 'BLOOM':
                sock.default_value = "Fog Glow"
                return False
    if hasattr(node, "glare_type"):
        try:
            node.glare_type = glare_type
            return True
        except TypeError:
            if glare_type == 'BLOOM':
                node.glare_type = 'FOG_GLOW'
                return False
    return False


def glare_supports_bloom():
    try:
        tree = bpy.data.node_groups.new("__cca_probe__", 'CompositorNodeTree')
        try:
            node = tree.nodes.new('CompositorNodeGlare')
            return glare_set_type(node, 'BLOOM')
        finally:
            bpy.data.node_groups.remove(tree)
    except Exception:
        return False


def socket_by_id(sockets, identifier):
    for sock in sockets:
        if sock.identifier == identifier:
            return sock
    return None


def mix_factor(node):
    return socket_by_id(node.inputs, 'Factor_Float') or node.inputs[0]


def _shader_nodes_in_compositor():
    """Compositor trees accept generic ShaderNode* types from Blender 4.5 on.

    Checked by version instead of by trial, because a failed ``nodes.new`` prints an error to the console."""
    return bpy.app.version >= (4, 5, 0)


def new_mix_node(tree, blend_type='MIX'):
    """Create an RGBA mix node, returning (node, fac, a, b, out)."""
    try:
        if tree.bl_idname == 'CompositorNodeTree' and not _shader_nodes_in_compositor():
            raise RuntimeError("legacy compositor")
        node = tree.nodes.new('ShaderNodeMix')
        node.data_type = 'RGBA'
        node.blend_type = blend_type
        node.clamp_result = False
        return (node, socket_by_id(node.inputs, 'Factor_Float'), socket_by_id(node.inputs, 'A_Color'),
                socket_by_id(node.inputs, 'B_Color'), socket_by_id(node.outputs, 'Result_Color'))
    except RuntimeError:
        node = tree.nodes.new('CompositorNodeMixRGB')
        node.blend_type = blend_type
        return node, node.inputs[0], node.inputs[1], node.inputs[2], node.outputs[0]


def can_create_node(tree, idname):
    if (tree.bl_idname == 'CompositorNodeTree' and idname.startswith('ShaderNode')
            and not _shader_nodes_in_compositor()):
        return False
    try:
        node = tree.nodes.new(idname)
    except RuntimeError:
        return False
    tree.nodes.remove(node)
    return True


# ---------------------------------------------------------------------------
# Render engine
# ---------------------------------------------------------------------------

def eevee_identifier():
    items = bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items.keys()
    if 'BLENDER_EEVEE_NEXT' in items:
        return 'BLENDER_EEVEE_NEXT'
    return 'BLENDER_EEVEE'


# ---------------------------------------------------------------------------
# Context helpers
# ---------------------------------------------------------------------------

def find_view3d(context):
    """Return (window, area, region, space) of a 3D viewport, or Nones."""
    wm = context.window_manager
    windows = [context.window] if context.window else []
    windows += [w for w in wm.windows if w not in windows]
    for win in windows:
        if win is None:
            continue
        for area in win.screen.areas:
            if area.type == 'VIEW_3D':
                region = next((r for r in area.regions if r.type == 'WINDOW'), None)
                return win, area, region, area.spaces.active
    return None, None, None, None
