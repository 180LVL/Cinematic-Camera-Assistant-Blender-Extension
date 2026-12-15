"""Geometry-based framing solver.

Given subject sample points, an aim point, a viewing direction, the lens,
the sensor, the output aspect ratio and the desired margins, compute the exact
camera distance (or focal length) at which every point lands inside the frame.

The maths is the perspective projection in closed form: for a point ``q``
relative to the aim point and a camera at ``aim + d * u``::

    depth = d - q.u          x = q.right          y = q.up
    ndc_x = x / (depth * tan_h)  must lie inside the allowed band

which rearranges to a lower bound on ``d`` per point. Taking the maximum over
all points gives the tightest distance that still frames everything.
"""

import math

import numpy as np
from mathutils import Vector, Matrix

WORLD_UP = Vector((0.0, 0.0, 1.0))


class FrameResult:
    def __init__(self):
        self.position = Vector()
        self.aim = Vector()
        self.distance = 1.0
        self.lens = 50.0
        self.shift_x = 0.0
        self.shift_y = 0.0
        self.direction = Vector((0.0, -1.0, 0.0))
        self.right = Vector((1.0, 0.0, 0.0))
        self.up = Vector((0.0, 0.0, 1.0))
        self.roll = 0.0
        self.warnings = []
        self.pushed_back = False
        self.elevation = 0.0


def render_aspect(scene):
    r = scene.render
    w = r.resolution_x * r.pixel_aspect_x
    h = r.resolution_y * r.pixel_aspect_y
    return w / h if h > 0 else 1.0


def fit_axis(sensor_fit, aspect):
    if sensor_fit == 'HORIZONTAL':
        return 'H'
    if sensor_fit == 'VERTICAL':
        return 'V'
    return 'H' if aspect >= 1.0 else 'V'


def frame_tangents(lens, sensor_width, sensor_height, sensor_fit, aspect):
    """Half-angle tangents (tan_h, tan_v) of the rendered frame."""
    axis = fit_axis(sensor_fit, aspect)
    if sensor_fit == 'VERTICAL':
        tan_v = (sensor_height * 0.5) / lens
        tan_h = tan_v * aspect
    elif axis == 'H':
        tan_h = (sensor_width * 0.5) / lens
        tan_v = tan_h / aspect
    else:  # AUTO with portrait output: sensor width maps to the long side
        tan_v = (sensor_width * 0.5) / lens
        tan_h = tan_v * aspect
    return tan_h, tan_v


def lens_for_tangents(req_tan_h, req_tan_v, sensor_width, sensor_height, sensor_fit, aspect):
    """Longest focal length whose frame still covers both required tangents."""
    axis = fit_axis(sensor_fit, aspect)
    if sensor_fit == 'VERTICAL':
        half = sensor_height * 0.5
        tan_v_needed = max(req_tan_v, req_tan_h / aspect)
        return half / tan_v_needed
    half = sensor_width * 0.5
    if axis == 'H':
        tan_h_needed = max(req_tan_h, req_tan_v * aspect)
        return half / tan_h_needed
    tan_v_needed = max(req_tan_v, req_tan_h / aspect)
    return half / tan_v_needed


def shift_for_placement(px, py, tan_h, tan_v, sensor_fit, aspect):
    """Lens shift that moves the aim point to NDC position (px, py)."""
    fit_half = tan_h if fit_axis(sensor_fit, aspect) == 'H' else tan_v
    return -px * tan_h / (2.0 * fit_half), -py * tan_v / (2.0 * fit_half)


def camera_basis(direction, roll):
    """Return (right, up) of a camera at ``aim + d*direction`` looking at aim."""
    forward = -direction
    right = forward.cross(WORLD_UP)
    if right.length < 1e-6:
        right = Vector((1.0, 0.0, 0.0))
    right.normalize()
    up = right.cross(forward).normalized()
    if roll:
        c, s = math.cos(roll), math.sin(roll)
        right, up = right * c + up * s, -right * s + up * c
    return right, up


def rotation_for(direction, roll):
    """World rotation matrix of a camera looking along -direction."""
    right, up = camera_basis(direction, roll)
    back = direction.normalized()
    m = Matrix((right, up, back)).transposed()
    return m


def band_limits(margin, place):
    """Allowed NDC extent of the subject (right/up, left/down) around its centre.

    ``margin`` sets the subject size (half-extent 1 - margin); ``place`` moves
    that band inside the frame, which clips it while keeping a small edge gap.
    """
    edge = min(margin, 0.06)
    size = 1.0 - margin
    pos = min(size, 1.0 - edge - place)
    neg = min(size, 1.0 - edge + place)
    return max(1e-3, pos), max(1e-3, neg)


def solve_distance(points, aim, direction, roll, tan_h, tan_v, margin_x, margin_y,
                   px, py, near):
    """Smallest camera distance that keeps every point inside the frame band."""
    right, up = camera_basis(direction, roll)
    q = points - np.array(aim)
    qu = q @ np.array(direction)
    qx = q @ np.array(right)
    qy = q @ np.array(up)
    xp, xn = band_limits(margin_x, px)
    yp, yn = band_limits(margin_y, py)
    lim_x_pos, lim_x_neg = xp * tan_h, xn * tan_h
    lim_y_pos, lim_y_neg = yp * tan_v, yn * tan_v
    d = np.maximum.reduce([
        qx / lim_x_pos + qu,
        -qx / lim_x_neg + qu,
        qy / lim_y_pos + qu,
        -qy / lim_y_neg + qu,
        qu + near,
    ])
    return float(d.max()), right, up


def required_tangents(points, aim, direction, roll, distance, margin_x, margin_y, px, py):
    right, up = camera_basis(direction, roll)
    q = points - np.array(aim)
    depth = distance - (q @ np.array(direction))
    depth = np.maximum(depth, 1e-4)
    nx = (q @ np.array(right)) / depth
    ny = (q @ np.array(up)) / depth
    xp, xn = band_limits(margin_x, px)
    yp, yn = band_limits(margin_y, py)
    t_h = max(float((nx / xp).max()), float((-nx / xn).max()), 1e-4)
    t_v = max(float((ny / yp).max()), float((-ny / yn).max()), 1e-4)
    return t_h, t_v


def frame_subject(info, params, scene, frame_points=None):
    """Compute a full camera placement.

    ``params`` keys: azimuth, elevation, roll (deg), lens, sensor_width,
    sensor_height, sensor_fit, margin_x, margin_y, place_x, place_y,
    aim_offset (Vector, subject frame fractions), fit_mode ('DISTANCE'|'LENS'),
    distance (for LENS mode), distance_scale, clip_start, respect_ground,
    ground_clearance.
    """
    res = FrameResult()
    aspect = render_aspect(scene)
    pts = frame_points if frame_points is not None else info.points
    full_pts = info.points

    ao = params.get("aim_offset", (0.0, 0.0, 0.0))
    aim = info.center + info.to_world(ao[0] * info.width * 0.5, ao[1] * info.depth * 0.5,
                                      ao[2] * info.height * 0.5)
    roll = math.radians(params.get("roll", 0.0))
    px = max(-0.7, min(0.7, params.get("place_x", 0.0)))
    py = max(-0.7, min(0.7, params.get("place_y", 0.0)))
    mx = max(0.0, min(0.9, params.get("margin_x", 0.1)))
    my = max(0.0, min(0.9, params.get("margin_y", 0.1)))
    near = max(0.001, params.get("clip_start", 0.1)) * 2.0
    sw = params.get("sensor_width", 36.0)
    sh = params.get("sensor_height", 24.0)
    fit = params.get("sensor_fit", 'AUTO')
    elevation = params.get("elevation", 0.0)
    azimuth = params.get("azimuth", 0.0)
    lens = params.get("lens", 50.0)
    mode = params.get("fit_mode", 'DISTANCE')
    ground = info.bottom_z + params.get("ground_clearance", 0.02) * info.height

    for _attempt in range(45):
        direction = info.direction(azimuth, elevation)
        if mode == 'LENS':
            distance = max(params.get("distance", 5.0), near)
            t_h, t_v = required_tangents(pts, aim, direction, roll, distance, mx, my, px, py)
            lens = lens_for_tangents(t_h, t_v, sw, sh, fit, aspect)
            lens = max(1.0, min(5000.0, lens))
            right, up = camera_basis(direction, roll)
        else:
            tan_h, tan_v = frame_tangents(lens, sw, sh, fit, aspect)
            distance, right, up = solve_distance(pts, aim, direction, roll, tan_h, tan_v,
                                                 mx, my, px, py, near)
            distance *= max(0.05, params.get("distance_scale", 1.0))

        # Never place the camera inside the subject
        q = full_pts - np.array(aim)
        inside_limit = float((q @ np.array(direction)).max()) + near
        if distance < inside_limit:
            distance = inside_limit
            res.pushed_back = True

        position = aim + direction * distance
        if params.get("respect_ground", True) and position.z < ground and elevation < 85.0:
            elevation += 2.0
            res.pushed_back = res.pushed_back
            continue
        break
    else:
        res.warnings.append("Could not keep the camera above the ground plane.")

    tan_h, tan_v = frame_tangents(lens, sw, sh, fit, aspect)
    res.shift_x, res.shift_y = shift_for_placement(px, py, tan_h, tan_v, fit, aspect)
    res.position = position
    res.aim = aim
    res.distance = distance
    res.lens = lens
    res.direction = direction
    res.right = right
    res.up = up
    res.roll = roll
    res.elevation = elevation
    if elevation != params.get("elevation", 0.0):
        res.warnings.append(
            f"Elevation raised to {elevation:.0f}° to keep the camera above the ground.")
    if res.pushed_back:
        res.warnings.append("Camera pulled back so it does not enter the subject.")
    return res


def dolly_zoom_distance(current_distance, old_lens, new_lens):
    """Distance that keeps subject size constant when the focal length changes."""
    if old_lens <= 0:
        return current_distance
    return current_distance * (new_lens / old_lens)


def project_points(points, cam_matrix_world, tan_h, tan_v, shift_x, shift_y, sensor_fit, aspect):
    """Project world points to NDC (-1..1) for a camera. Returns (nx, ny, depth)."""
    inv = np.array(cam_matrix_world.inverted(), dtype=np.float64)
    local = points @ inv[:3, :3].T + inv[:3, 3]
    depth = -local[:, 2]
    safe = np.where(depth > 1e-6, depth, 1e-6)
    fit_half = tan_h if fit_axis(sensor_fit, aspect) == 'H' else tan_v
    nx = local[:, 0] / (safe * tan_h) - shift_x * 2.0 * fit_half / tan_h
    ny = local[:, 1] / (safe * tan_v) - shift_y * 2.0 * fit_half / tan_v
    return nx, ny, depth
