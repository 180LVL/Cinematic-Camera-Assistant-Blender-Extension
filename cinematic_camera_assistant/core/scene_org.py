"""Scene organisation: production collections, tagging and safe naming.

Every datablock the add-on creates is tagged with the custom property
``cca_role`` (and usually ``cca_rig``). Lookups always go through these tags,
never through a single hard-coded global name, so user objects that happen to
share a name are never touched.
"""

import bpy

ROLE_KEY = "cca_role"
RIG_KEY = "cca_rig"
SUBJECT_KEY = "cca_subject"
SHOT_KEY = "cca_shot"

ROOT_NAME = "CINEMATIC_PRODUCTION"
SUB_COLLECTIONS = {
    'CAMERAS': "CP Cameras",
    'CAMERA_RIGS': "CP Camera Rigs",
    'CAMERA_TARGETS': "CP Camera Targets",
    'CAMERA_PATHS': "CP Camera Paths",
    'LIGHTING': "CP Lighting",
    'SHOTS': "CP Shots",
    'BACKDROP': "CP Backdrop",
}


def tag(id_data, role, rig=None):
    id_data[ROLE_KEY] = role
    if rig is not None:
        id_data[RIG_KEY] = rig
    return id_data


def role_of(id_data):
    if id_data is None:
        return None
    try:
        return id_data.get(ROLE_KEY)
    except (AttributeError, TypeError):
        return None


def rig_of(id_data):
    if id_data is None:
        return None
    try:
        return id_data.get(RIG_KEY)
    except (AttributeError, TypeError):
        return None


def unique_name(base, collection=None):
    """Return a name not used in ``collection`` (bpy.data.objects by default)."""
    pool = collection if collection is not None else bpy.data.objects
    if base not in pool:
        return base
    i = 1
    while f"{base}.{i:03d}" in pool:
        i += 1
    return f"{base}.{i:03d}"


def _find_tagged_collection(role):
    for coll in bpy.data.collections:
        if coll.get(ROLE_KEY) == role:
            return coll
    return None


def _ensure_linked(parent, child):
    if child.name not in parent.children:
        try:
            parent.children.link(child)
        except RuntimeError:
            pass


def production_root(scene):
    """The add-on's root collection of *this* scene (each scene gets its own, so add-on objects made in
    one scene never show up in another)."""
    root = next((c for c in scene.collection.children if c.get(ROLE_KEY) == 'ROOT'), None)
    if root is None:
        root = bpy.data.collections.new(unique_name(ROOT_NAME, bpy.data.collections))
        tag(root, 'ROOT')
        _ensure_linked(scene.collection, root)
    return root


def production_collection(scene, key):
    """Return (creating if needed) one of the CINEMATIC_PRODUCTION children."""
    root = production_root(scene)
    role = f"COLL_{key}"
    coll = next((c for c in root.children if c.get(ROLE_KEY) == role), None)
    if coll is None:
        coll = bpy.data.collections.new(unique_name(SUB_COLLECTIONS[key], bpy.data.collections))
        tag(coll, role)
        _ensure_linked(root, coll)
    return coll


def link_exclusive(obj, coll):
    """Link ``obj`` into ``coll`` (objects created via bpy.data are unlinked)."""
    if obj.name not in coll.objects:
        coll.objects.link(obj)


def iter_tagged(role=None, rig=None, scene=None):
    objects = scene.objects if scene is not None else bpy.data.objects
    for obj in objects:
        r = obj.get(ROLE_KEY)
        if r is None:
            continue
        if role is not None and r != role:
            continue
        if rig is not None and obj.get(RIG_KEY) != rig:
            continue
        yield obj


def rig_parts(rig_id, scene=None):
    """Return a dict role -> object for one camera rig."""
    parts = {}
    for obj in iter_tagged(rig=rig_id, scene=scene):
        parts[obj.get(ROLE_KEY)] = obj
    return parts


def new_rig_id(scene):
    existing = {obj.get(RIG_KEY) for obj in iter_tagged(scene=None)}
    i = 1
    while f"R{i:03d}" in existing:
        i += 1
    return f"R{i:03d}"


def remove_object_safely(obj):
    """Remove an object created by the add-on (never called on user data)."""
    if role_of(obj) is None:
        raise ValueError(f"Refusing to delete untagged object '{obj.name}'")
    data = obj.data
    actions = set()   # an animation that only this object used goes with it
    for idd in (obj, data if data is not None and data.users == 1 else None):
        ad = getattr(idd, "animation_data", None) if idd is not None else None
        if ad is not None and ad.action is not None and not ad.action.use_fake_user:
            actions.add(ad.action.name)
    bpy.data.objects.remove(obj, do_unlink=True)
    if data is not None and data.users == 0:
        if isinstance(data, bpy.types.Camera):
            bpy.data.cameras.remove(data)
        elif isinstance(data, bpy.types.Light):
            bpy.data.lights.remove(data)
        elif isinstance(data, bpy.types.Curve):
            bpy.data.curves.remove(data)
        elif isinstance(data, bpy.types.Mesh):
            bpy.data.meshes.remove(data)
    for name in actions:
        act = bpy.data.actions.get(name)
        if act is not None and act.users == 0:
            bpy.data.actions.remove(act)
