"""Smart Scene Analysis Engine.

Collects the subject objects for the chosen target mode, gathers world-space
sample points from the *evaluated* geometry (modifiers, armature poses and
non-applied transforms included) and builds a subject-aligned frame so camera
presets can be expressed relative to the way the subject faces.
"""

import math

import bpy
import numpy as np
from mathutils import Vector, Matrix

from . import scene_org

GEOMETRY_TYPES = {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT', 'CURVES',
                  'POINTCLOUD', 'VOLUME', 'GREASEPENCIL', 'GPENCIL'}
MAX_POINTS = 400_000
WORLD_UP = Vector((0.0, 0.0, 1.0))


class AnalysisError(Exception):
    pass


class SubjectInfo:
    """Result of an analysis. All vectors are world space."""

    def __init__(self):
        self.objects = []          # object names
        self.primary = None        # primary object name (orientation reference)
        self.points = None         # numpy (N, 3)
        self.center = Vector()     # centre of the subject-aligned box
        self.right = Vector((1.0, 0.0, 0.0))
        self.front = Vector((0.0, -1.0, 0.0))
        self.up = WORLD_UP.copy()
        self.width = 1.0           # along right
        self.depth = 1.0           # along front
        self.height = 1.0          # along up
        self.radius = 1.0          # bounding sphere radius around centre
        self.bottom_z = 0.0
        self.top_z = 1.0
        self.world_min = Vector()
        self.world_max = Vector()
        self.is_animated = False
        self.point_method = 'BOUNDS'
        self.orientation_source = 'WORLD'

    # -- frame helpers -----------------------------------------------------
    def to_world(self, s, f, z):
        """Subject-frame offset (right, front, up) to world vector."""
        return self.right * s + self.front * f + self.up * z

    def direction(self, azimuth_deg, elevation_deg):
        """Unit vector from subject towards a camera at azimuth/elevation.

        Azimuth 0 = in front of the subject, positive = towards the viewer's
        right when looking at the subject's front.
        """
        az = math.radians(azimuth_deg)
        el = math.radians(max(-89.0, min(89.0, elevation_deg)))
        horiz = self.front * math.cos(az) + self.right * math.sin(az)
        d = horiz * math.cos(el) + self.up * math.sin(el)
        return d.normalized()

    def region_points(self, z_min=0.0, z_max=1.0, width_frac=1.0, depth_frac=1.0,
                      s_center=0.0, f_center=0.0):
        """Corners of a sub-box of the subject (fractions of the frame box)."""
        hz0 = -self.height * 0.5 + self.height * z_min
        hz1 = -self.height * 0.5 + self.height * z_max
        hw = self.width * 0.5 * width_frac
        hd = self.depth * 0.5 * depth_frac
        sc = s_center * self.width * 0.5
        fc = f_center * self.depth * 0.5
        pts = []
        for s in (-hw + sc, hw + sc):
            for f in (-hd + fc, hd + fc):
                for z in (hz0, hz1):
                    pts.append(tuple(self.center + self.to_world(s, f, z)))
        return np.array(pts, dtype=np.float64)

    def summary(self):
        return {
            "objects": len(self.objects),
            "width": self.width, "depth": self.depth, "height": self.height,
            "radius": self.radius, "points": 0 if self.points is None else len(self.points),
        }


# ---------------------------------------------------------------------------
# Target gathering
# ---------------------------------------------------------------------------

def _is_cca_helper(obj):
    return scene_org.role_of(obj) is not None


def _expand_children(objs):
    out = []
    seen = set()
    for obj in objs:
        for o in [obj] + list(obj.children_recursive):
            if o is not obj and _is_cca_helper(o):
                continue  # targets parented to the subject are not part of it
            if o.name not in seen:
                seen.add(o.name)
                out.append(o)
    return out


def gather_target_objects(context, settings):
    """Return (objects, primary_object) for the configured target mode."""
    mode = settings.target_mode
    objs = []
    primary = None
    if mode == 'ACTIVE':
        primary = context.view_layer.objects.active
        if primary is None:
            raise AnalysisError("No active object. Select a subject first.")
        objs = [primary]
        if settings.include_children:
            objs = _expand_children(objs)
    elif mode == 'SELECTED':
        objs = [o for o in context.selected_objects if not _is_cca_helper(o)]
        if not objs:
            raise AnalysisError("No selected objects.")
        primary = context.view_layer.objects.active
        if primary not in objs:
            primary = objs[0]
        if settings.include_children:
            objs = _expand_children(objs)
    elif mode == 'COLLECTION':
        coll = settings.target_collection
        if coll is None:
            raise AnalysisError("Choose a collection in the Target panel.")
        objs = [o for o in coll.all_objects if not _is_cca_helper(o)]
        if not objs:
            raise AnalysisError(f"Collection '{coll.name}' contains no objects.")
        geo = [o for o in objs if o.type in GEOMETRY_TYPES]
        primary = geo[0] if geo else objs[0]
    elif mode == 'OBJECT':
        primary = settings.target_object
        if primary is None:
            raise AnalysisError("Choose a camera target object.")
        objs = [primary]
        if settings.include_children:
            objs = _expand_children(objs)
    elif mode == 'EMPTY':
        primary = settings.target_empty
        if primary is None:
            raise AnalysisError("Choose a custom empty target.")
        objs = [primary]
    else:
        raise AnalysisError(f"Unknown target mode {mode}")
    return objs, primary


# ---------------------------------------------------------------------------
# Point extraction
# ---------------------------------------------------------------------------

def _bbox_points(obj_eval):
    mw = obj_eval.matrix_world
    return [tuple(mw @ Vector(c)) for c in obj_eval.bound_box]


def _geometry_points(obj_eval, budget):
    """Evaluated vertex positions in world space (None if unavailable)."""
    if obj_eval.type not in GEOMETRY_TYPES or obj_eval.type in {'VOLUME', 'CURVES', 'POINTCLOUD', 'GREASEPENCIL', 'GPENCIL'}:
        return None
    try:
        mesh = obj_eval.to_mesh()
    except RuntimeError:
        return None
    if mesh is None:
        return None
    try:
        n = len(mesh.vertices)
        if n == 0:
            return None
        co = np.empty(n * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", co)
        co = co.reshape(n, 3).astype(np.float64)
        if n > budget:
            step = int(math.ceil(n / budget))
            co = co[::step]
        mw = np.array(obj_eval.matrix_world, dtype=np.float64)
        co = co @ mw[:3, :3].T + mw[:3, 3]
        return co
    finally:
        obj_eval.to_mesh_clear()


def _object_is_animated(obj):
    o = obj
    while o is not None:
        ad = o.animation_data
        if ad is not None and (ad.action is not None or len(ad.drivers) > 0 or len(ad.nla_tracks) > 0):
            return True
        if o.constraints and any(c.enabled for c in o.constraints):
            return True
        if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers):
            return True
        o = o.parent
    return False


# ---------------------------------------------------------------------------
# Orientation
# ---------------------------------------------------------------------------

def _orientation(primary, axis_mode):
    if primary is None or axis_mode == 'WORLD':
        return Vector((0.0, -1.0, 0.0)), 'WORLD'
    m = primary.matrix_world.to_3x3().normalized()
    axes = {
        'NEG_Y': -Vector(m.col[1]), 'POS_Y': Vector(m.col[1]),
        'POS_X': Vector(m.col[0]), 'NEG_X': -Vector(m.col[0]),
    }
    key = 'NEG_Y' if axis_mode == 'AUTO' else axis_mode
    front = axes[key].copy()
    front.z = 0.0
    if front.length < 0.2:
        # The local Y axis is vertical: typical for imported Y-up models (90 degrees about X), whose
        # front is local +Z. Use that, then the world direction.
        alt = Vector(m.col[2])
        alt.z = 0.0
        if alt.length < 0.2:
            return Vector((0.0, -1.0, 0.0)), 'WORLD'
        return alt.normalized(), 'OBJECT_Z'
    return front.normalized(), 'OBJECT'


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

_CACHE = {}


def analyze(context, settings):
    objs, primary = gather_target_objects(context, settings)
    depsgraph = context.evaluated_depsgraph_get()

    info = SubjectInfo()
    info.objects = [o.name for o in objs]
    info.primary = primary.name if primary else None
    info.point_method = settings.analysis_precision

    chunks = []
    n_objs = max(1, len(objs))
    budget = max(2000, MAX_POINTS // n_objs)
    for obj in objs:
        obj_eval = obj.evaluated_get(depsgraph)
        pts = None
        if settings.analysis_precision == 'GEOMETRY':
            pts = _geometry_points(obj_eval, budget)
        if pts is None:
            if obj.type in GEOMETRY_TYPES or obj.type == 'ARMATURE':
                pts = np.array(_bbox_points(obj_eval), dtype=np.float64)
            elif obj.type == 'EMPTY':
                r = obj.empty_display_size * max(obj.matrix_world.to_scale())
                if settings.target_mode == 'EMPTY':
                    r = max(r, settings.empty_target_size * 0.5)
                c = obj.matrix_world.translation
                pts = np.array([tuple(c + Vector((sx, sy, sz)) * r)
                                for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], dtype=np.float64)
            else:
                c = obj.matrix_world.translation
                r = 0.25
                pts = np.array([tuple(c + Vector((sx, sy, sz)) * r)
                                for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], dtype=np.float64)
        chunks.append(pts)
        if _object_is_animated(obj):
            info.is_animated = True

    points = np.concatenate(chunks, axis=0)
    if not np.all(np.isfinite(points)):
        points = points[np.all(np.isfinite(points), axis=1)]
    if len(points) == 0:
        raise AnalysisError("Subject has no measurable geometry.")
    info.points = points

    front, source = _orientation(primary, settings.subject_front_axis)
    info.orientation_source = source
    info.front = front
    info.up = WORLD_UP.copy()
    info.right = WORLD_UP.cross(front).normalized()

    R = np.array(info.right)
    F = np.array(info.front)
    U = np.array(info.up)
    ps = points @ R
    pf = points @ F
    pu = points @ U
    smin, smax = ps.min(), ps.max()
    fmin, fmax = pf.min(), pf.max()
    umin, umax = pu.min(), pu.max()
    info.width = max(float(smax - smin), 1e-4)
    info.depth = max(float(fmax - fmin), 1e-4)
    info.height = max(float(umax - umin), 1e-4)
    c = R * (smin + smax) * 0.5 + F * (fmin + fmax) * 0.5 + U * (umin + umax) * 0.5
    info.center = Vector(c.tolist())
    info.radius = max(float(np.sqrt(((points - c) ** 2).sum(axis=1)).max()), 1e-3)
    info.bottom_z = float(points[:, 2].min())
    info.top_z = float(points[:, 2].max())
    info.world_min = Vector(points.min(axis=0).tolist())
    info.world_max = Vector(points.max(axis=0).tolist())

    _CACHE[context.scene.name] = info
    _store_summary(settings, info)
    return info


def cached(context):
    return _CACHE.get(context.scene.name)


def clear_cache():
    _CACHE.clear()


def analyze_or_cached(context, settings, force=False):
    info = None if force else cached(context)
    if info is not None:
        # Re-analyse if the target objects changed since the cached run
        try:
            objs, _ = gather_target_objects(context, settings)
            if [o.name for o in objs] != info.objects:
                info = None
        except AnalysisError:
            info = None
    if info is None:
        info = analyze(context, settings)
    return info


def _store_summary(settings, info):
    a = settings.analysis
    a.valid = True
    a.object_count = len(info.objects)
    a.primary = info.primary or ""
    a.width = info.width
    a.depth = info.depth
    a.height = info.height
    a.radius = info.radius
    a.center = info.center
    a.front = info.front
    a.point_count = len(info.points)
    a.animated = info.is_animated
    a.orientation = info.orientation_source
    a.proportion = classify_proportion(info)


def classify_proportion(info):
    w, d, h = info.width, info.depth, info.height
    horiz = max(w, d)
    if h > horiz * 1.8:
        return 'TALL'
    if horiz > h * 2.2:
        return 'WIDE'
    if min(w, d, h) < max(w, d, h) * 0.15:
        return 'FLAT'
    return 'BALANCED'


def subject_info_from_dict(data):
    """Rebuild a light-weight SubjectInfo from stored shot metadata."""
    info = SubjectInfo()
    info.center = Vector(data["center"])
    info.front = Vector(data["front"])
    info.right = WORLD_UP.cross(info.front).normalized()
    info.width, info.depth, info.height = data["dims"]
    info.radius = data.get("radius", max(info.width, info.depth, info.height))
    info.bottom_z = data.get("bottom_z", info.center.z - info.height * 0.5)
    info.points = info.region_points()
    info.objects = data.get("objects", [])
    info.primary = data.get("primary")
    return info


def subject_info_to_dict(info):
    return {
        "center": list(info.center), "front": list(info.front),
        "dims": [info.width, info.depth, info.height], "radius": info.radius,
        "bottom_z": info.bottom_z, "objects": list(info.objects), "primary": info.primary,
    }
