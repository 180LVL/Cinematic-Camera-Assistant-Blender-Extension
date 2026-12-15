"""Smart depth of field & focus assistant (thin-lens optics)."""

import math

from . import rig as rigmod


def scene_to_m(scene):
    us = scene.unit_settings
    return us.scale_length if us.system != 'NONE' else 1.0


def circle_of_confusion_mm(sensor_width, sensor_height):
    """Classic d/1500 criterion on the sensor diagonal."""
    return math.hypot(sensor_width, sensor_height) / 1500.0


def dof_limits(focus_m, lens_mm, fstop, coc_mm):
    """Return (near_m, far_m, hyperfocal_m); far may be math.inf."""
    f = lens_mm / 1000.0
    c = coc_mm / 1000.0
    n = max(0.1, fstop)
    H = f * f / (n * c) + f
    s = max(focus_m, f * 1.01)
    near = s * (H - f) / (H + s - 2 * f)
    far = math.inf if s >= H else s * (H - f) / (H - s)
    return near, far, H


def fstop_for_depth(focus_m, lens_mm, coc_mm, depth_m, min_n=1.4, max_n=22.0):
    """Smallest f-number that keeps ``depth_m`` (centred on focus) sharp."""
    half = depth_m * 0.5
    lo, hi = min_n, max_n
    near, far, _ = dof_limits(focus_m, lens_mm, hi, coc_mm)
    if near > focus_m - half or far < focus_m + half:
        return hi
    for _ in range(40):
        mid = (lo + hi) * 0.5
        near, far, _ = dof_limits(focus_m, lens_mm, mid, coc_mm)
        if near <= focus_m - half and far >= focus_m + half:
            hi = mid
        else:
            lo = mid
    return hi


def current_focus_distance(cam):
    dof = cam.data.dof
    if dof.focus_object is not None:
        return (dof.focus_object.matrix_world.translation - cam.matrix_world.translation).length
    return dof.focus_distance


def subject_depth(cam):
    meta = rigmod.read_meta(cam)
    if meta:
        return float(meta.get("subject_depth", 0.0))
    return 0.0


def report(scene, cam):
    """Return a dict with DoF figures and human-readable warnings."""
    data = cam.data
    dof = data.dof
    k = scene_to_m(scene)
    focus = current_focus_distance(cam) * k
    coc = circle_of_confusion_mm(data.sensor_width, data.sensor_height)
    near, far, hyper = dof_limits(max(focus, 1e-4), data.lens, dof.aperture_fstop, coc)
    depth = subject_depth(cam) * k
    warnings = []
    if dof.use_dof:
        if dof.focus_object is None and dof.focus_distance <= 0.0:
            warnings.append("Focus distance is zero; nothing will be sharp.")
        if depth > 0:
            sharp = (far - near) if math.isfinite(far) else math.inf
            if sharp < depth * 0.35:
                warnings.append(
                    f"Only {sharp:.3g} m of the {depth:.3g} m deep subject is sharp. "
                    "Raise the f-stop, use 'Keep Subject Sharp' or move the camera back "
                    "(at close range the sharp zone is physically very thin).")
            elif sharp < depth:
                warnings.append("Front/back of the subject falls outside the sharp zone (may be intended).")
        if dof.aperture_fstop < 1.2:
            warnings.append("Apertures below f/1.2 are extremely shallow for most subjects.")
    return {"focus_m": focus, "near_m": near, "far_m": far, "hyperfocal_m": hyper,
            "coc_mm": coc, "subject_depth_m": depth, "warnings": warnings}


def nearest_focus_distance(scene, cam, samples=24):
    """Closest camera-to-focus distance over the scene frame range (animated rigs move)."""
    f0 = scene.frame_current
    best = None
    try:
        span = max(1, scene.frame_end - scene.frame_start)
        for i in range(samples + 1):
            scene.frame_set(int(round(scene.frame_start + span * i / samples)))
            d = current_focus_distance(cam)
            best = d if best is None else min(best, d)
    finally:
        scene.frame_set(f0)
    return best


def apply_preset(scene, cam, preset, st, focus_override=None):
    """Configure DoF on real camera data for a named focus preset."""
    import bpy
    bpy.context.view_layer.update()  # newly built rigs need evaluated world matrices
    data = cam.data
    dof = data.dof
    dof.use_dof = True
    parts = rigmod.parts_for_camera(cam)
    focus_target = None
    if st.focus_mode == 'OBJECT' and st.focus_object is not None:
        focus_target = st.focus_object
    elif st.focus_mode == 'AUTO':
        focus_target = (parts.get('FOCUS') or parts.get('AIM')) if parts else None
    if st.focus_mode == 'MANUAL':
        dof.focus_object = None
        dof.focus_distance = st.manual_focus_distance
    elif focus_target is not None:
        dof.focus_object = focus_target
    else:
        dof.focus_object = None
        meta = rigmod.read_meta(cam)
        if meta:
            dof.focus_distance = meta.get("distance", dof.focus_distance)

    k = scene_to_m(scene)
    dist = current_focus_distance(cam) if focus_override is None else focus_override
    focus_m = max(1e-3, dist * k)
    coc = circle_of_confusion_mm(data.sensor_width, data.sensor_height)
    depth = max(1e-4, subject_depth(cam) * k)

    dof.aperture_blades = st.aperture_blades
    dof.aperture_rotation = st.aperture_rotation
    dof.aperture_ratio = 1.0
    if preset == 'MANUAL':
        dof.aperture_fstop = st.f_stop
        dof.aperture_ratio = st.aperture_ratio
    elif preset == 'KEEP_SHARP':
        dof.aperture_fstop = fstop_for_depth(focus_m, data.lens, coc, depth * 1.1, max_n=64.0)
    elif preset == 'PORTRAIT':
        # face-depth sharp, background melts
        dof.aperture_fstop = max(1.4, fstop_for_depth(focus_m, data.lens, coc, min(depth, 0.12), min_n=1.2))
    elif preset == 'PRODUCT':
        dof.aperture_fstop = fstop_for_depth(focus_m, data.lens, coc, depth * 1.05, min_n=2.8, max_n=45.0)
    elif preset == 'MACRO':
        dof.aperture_fstop = fstop_for_depth(focus_m, data.lens, coc, depth * 0.5, min_n=2.8, max_n=45.0)
    elif preset == 'FILM':
        dof.aperture_fstop = max(2.0, fstop_for_depth(focus_m, data.lens, coc, depth * 0.6))
        dof.aperture_ratio = 2.0 if st.aperture_ratio == 1.0 else st.aperture_ratio
    elif preset == 'SEPARATION':
        # sharp subject, background (2x focus distance) clearly soft
        n = fstop_for_depth(focus_m, data.lens, coc, depth)
        _near, far, _h = dof_limits(focus_m, data.lens, n, coc)
        dof.aperture_fstop = n
        if not math.isfinite(far) or far > focus_m * 1.6:
            # open up for softer background, but never below ~60% of the subject in focus
            dof.aperture_fstop = max(1.4, n * 0.7, fstop_for_depth(focus_m, data.lens, coc, depth * 0.6))
    elif preset == 'DEEP':
        dof.aperture_fstop = 11.0
    st.f_stop = dof.aperture_fstop
    bpy.context.view_layer.update()
    return report(scene, cam)
