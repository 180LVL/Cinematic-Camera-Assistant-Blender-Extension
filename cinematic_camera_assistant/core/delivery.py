"""Delivery: 360° spin as looping GIF / MP4, After Effects camera script, render quality presets with a
measured time estimate, and a YouTube thumbnail from the best frame.
"""

import math
import os
import time

import bpy
from mathutils import Vector

from . import production_io as pio, render_jobs, scene_org
from .commercial import CARD_ROLE, card_plane, card_text, fade_material, frame_size_at, load_font, \
    _remove_role


class DeliveryError(Exception):
    pass


# ---------------------------------------------------------------------------
# Looping GIF (own encoder: Blender cannot write GIF) and looping MP4
# ---------------------------------------------------------------------------

def spin_frames(st, label=None):
    root = os.path.join(pio.export_dir(st), "spin")
    if not os.path.isdir(root):
        return []
    folders = [os.path.join(root, d) for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))]
    if label:
        folders = [f for f in folders if os.path.basename(f) == pio.safe_filename(label)] or folders
    if not folders:
        return []
    newest = max(folders, key=os.path.getmtime)
    return sorted(os.path.join(newest, f) for f in os.listdir(newest) if f.lower().endswith(".png"))


def _load_rgb(path, max_size):
    import numpy as np
    img = bpy.data.images.load(path, check_existing=False)
    try:
        w, h = img.size[0], img.size[1]
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
    finally:
        bpy.data.images.remove(img)
    px = px.reshape(h, w, 4)[::-1]  # top row first
    rgb = px[:, :, :3] * px[:, :, 3:4] + (1.0 - px[:, :, 3:4])  # transparent -> white
    step = max(1, int(math.ceil(max(w, h) / float(max_size))))
    if step > 1:
        hh, ww = (h // step) * step, (w // step) * step
        rgb = rgb[:hh, :ww].reshape(hh // step, step, ww // step, step, 3).mean(axis=(1, 3))
    # the PNGs are already display-referred (sRGB) values
    return (np.clip(rgb, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)


def _palette(frames):
    """256-colour palette shared by all frames (popularity on a 5-bit grid, then refined by averaging)."""
    import numpy as np
    allpx = np.concatenate([f.reshape(-1, 3) for f in frames])
    if len(allpx) > 400000:
        allpx = allpx[:: len(allpx) // 400000 + 1]
    keys = (allpx[:, 0] >> 3).astype(np.int32) << 10 | (allpx[:, 1] >> 3).astype(np.int32) << 5 | \
        (allpx[:, 2] >> 3).astype(np.int32)
    counts = np.bincount(keys, minlength=32768)
    sums = np.zeros((32768, 3), dtype=np.float64)
    for c in range(3):
        sums[:, c] = np.bincount(keys, weights=allpx[:, c].astype(np.float64), minlength=32768)
    top = np.argsort(counts)[::-1][:256]
    top = top[counts[top] > 0]
    pal = (sums[top] / counts[top][:, None]).round().astype(np.int32)
    if len(pal) < 256:
        pal = np.vstack([pal, np.zeros((256 - len(pal), 3), dtype=np.int32)])
    return pal


def _index(frame, pal):
    """Map pixels to the palette with a light ordered dither (hides banding in soft studio gradients)."""
    import numpy as np
    h, w, _ = frame.shape
    bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32)
    thr = (np.tile(bayer, (h // 4 + 1, w // 4 + 1))[:h, :w] / 16.0 - 0.5) * 6.0
    f = np.clip(frame.astype(np.float32) + thr[:, :, None], 0, 255)
    flat = f.reshape(-1, 3)
    out = np.empty(len(flat), dtype=np.uint8)
    palf = pal.astype(np.float32)
    for i in range(0, len(flat), 65536):
        chunk = flat[i:i + 65536]
        d = ((chunk[:, None, :] - palf[None, :, :]) ** 2).sum(axis=2)
        out[i:i + 65536] = d.argmin(axis=1)
    return out


def _lzw(indices, min_code=8):
    """GIF LZW compression of a sequence of palette indices; returns the packed bytes."""
    clear, eoi = 1 << min_code, (1 << min_code) + 1
    out = bytearray()
    bitbuf, bitcount = 0, 0
    size = min_code + 1

    def emit(code):
        nonlocal bitbuf, bitcount
        bitbuf |= code << bitcount
        bitcount += size
        while bitcount >= 8:
            out.append(bitbuf & 0xFF)
            bitbuf >>= 8
            bitcount -= 8

    table = {}
    next_code = eoi + 1
    emit(clear)
    data = bytes(indices)
    if not data:
        emit(eoi)
        return bytes(out)
    prefix = data[0]
    for ch in data[1:]:
        key = (prefix, ch)
        code = table.get(key)
        if code is not None:
            prefix = code
            continue
        emit(prefix)
        if next_code < 4096:
            table[key] = next_code
            if next_code == (1 << size) and size < 12:
                size += 1
            next_code += 1
        else:
            emit(clear)
            table.clear()
            next_code = eoi + 1
            size = min_code + 1
        prefix = ch
    emit(prefix)
    emit(eoi)
    if bitcount:
        out.append(bitbuf & 0xFF)
    return bytes(out)


def write_gif(frames, path, fps=24, loop=0):
    import numpy as np
    if not frames:
        raise DeliveryError("No frames to write.")
    h, w, _ = frames[0].shape
    pal = _palette(frames)
    delay = max(2, int(round(100.0 / max(fps, 1))))
    with open(path, "wb") as fh:
        fh.write(b"GIF89a")
        fh.write(w.to_bytes(2, "little") + h.to_bytes(2, "little"))
        fh.write(bytes([0xF7, 0, 0]))  # global colour table, 256 entries
        fh.write(bytes(np.clip(pal, 0, 255).astype(np.uint8).reshape(-1)))
        fh.write(b"\x21\xFF\x0BNETSCAPE2.0\x03\x01" + loop.to_bytes(2, "little") + b"\x00")
        for frame in frames:
            idx = _index(frame, pal)
            fh.write(b"\x21\xF9\x04\x04" + delay.to_bytes(2, "little") + b"\x00\x00")
            fh.write(b"\x2C\x00\x00\x00\x00" + w.to_bytes(2, "little") + h.to_bytes(2, "little") + b"\x00")
            fh.write(b"\x08")
            data = _lzw(idx.tolist())
            for i in range(0, len(data), 255):
                block = data[i:i + 255]
                fh.write(bytes([len(block)]) + block)
            fh.write(b"\x00")
        fh.write(b"\x3B")
    return path


def _strips(se):
    coll = getattr(se, "strips", None)
    return coll if coll is not None else se.sequences


def write_loop_mp4(paths, out_path, fps, loops=3, size=None):
    """Encode an image sequence (repeated ``loops`` times) to H.264 through a temporary scene."""
    if not paths:
        raise DeliveryError("No frames to encode.")
    tmp = bpy.data.scenes.new("CCA_TMP_Encode")
    try:
        img = bpy.data.images.load(paths[0], check_existing=False)
        w, h = img.size[0], img.size[1]
        bpy.data.images.remove(img)
        if size:
            k = min(1.0, size / float(max(w, h)))
            w, h = int(round(w * k / 2)) * 2, int(round(h * k / 2)) * 2
        r = tmp.render
        r.resolution_x, r.resolution_y, r.resolution_percentage = w - w % 2, h - h % 2, 100
        r.fps, r.fps_base = int(fps), 1.0
        se = tmp.sequence_editor_create()
        n = len(paths)
        frame = 1
        for i in range(max(1, loops)):
            strip = _strips(se).new_image(f"Loop{i}", paths[0], 1, frame)
            for p in paths[1:]:
                strip.elements.append(os.path.basename(p))
            frame += n
        tmp.frame_start, tmp.frame_end = 1, frame - 1
        ims = r.image_settings
        if hasattr(ims, "media_type"):
            ims.media_type = 'VIDEO'
        ims.file_format = 'FFMPEG'
        ff = r.ffmpeg
        ff.format, ff.codec = 'MPEG4', 'H264'
        if hasattr(ff, "constant_rate_factor"):
            ff.constant_rate_factor = 'HIGH'
        ff.audio_codec = 'NONE'
        if hasattr(r, "use_sequencer"):
            r.use_sequencer = True
        r.filepath = out_path
        bpy.ops.render.render(animation=True, scene=tmp.name)
    finally:
        bpy.data.scenes.remove(tmp)
    produced = out_path if os.path.isfile(out_path) else None
    if produced is None:
        folder, stem = os.path.split(os.path.splitext(out_path)[0])
        cands = [os.path.join(folder, f) for f in os.listdir(folder) if f.startswith(stem) and f.endswith(".mp4")]
        produced = max(cands, key=os.path.getmtime) if cands else None
    if produced is None:
        raise DeliveryError("The MP4 was not written.")
    if produced != out_path:
        os.replace(produced, out_path)
    return out_path


def export_spin_loop(scene, st, label=None):
    paths = spin_frames(st, label)
    if not paths:
        raise DeliveryError("No 360° spin images found. Create the spin and press 'Render Images' first.")
    folder = os.path.dirname(paths[0])
    name = os.path.basename(folder)
    fps = max(1, int(st.loop_fps))
    written = []
    if st.loop_gif:
        frames = [_load_rgb(p, st.loop_size) for p in paths]
        written.append(write_gif(frames, os.path.join(folder, f"{name}_loop.gif"), fps=fps))
    if st.loop_mp4:
        written.append(write_loop_mp4(paths, os.path.join(folder, f"{name}_loop.mp4"), fps,
                                      loops=st.loop_repeats, size=st.loop_size if st.loop_size < 4096 else None))
    if not written:
        raise DeliveryError("Tick GIF and/or MP4.")
    return written


# ---------------------------------------------------------------------------
# After Effects camera script (.jsx)
# ---------------------------------------------------------------------------

def _ae_point(v, k, w, h):
    # Blender: X right, Y depth, Z up (metres) -> AE: X right, Y down, Z depth (pixels, origin top-left)
    return (v.x * k + w * 0.5, -v.z * k + h * 0.5, v.y * k)


def _zoom_px(scene, cam, w, h):
    d = cam.data
    fit = d.sensor_fit
    if fit == 'VERTICAL':
        return h * d.lens / d.sensor_height
    if fit == 'HORIZONTAL' or w >= h:
        return w * d.lens / d.sensor_width
    return h * d.lens / d.sensor_width


def camera_track(scene, cam, k, w, h, start, end):
    keys = []
    for f in range(start, end + 1):
        scene.frame_set(f)
        m = cam.matrix_world
        pos = m.translation.copy()
        fwd = (m.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
        up = (m.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
        dist = cam.data.dof.focus_distance if cam.data.dof.focus_distance > 0 else 1.0
        if cam.data.dof.focus_object is not None:
            dist = max(1e-3, (cam.data.dof.focus_object.matrix_world.translation - pos).dot(fwd))
        poi = pos + fwd * dist
        # roll: angle between the camera's up and the up a look-at camera would have (world Z projected)
        ref = Vector((0.0, 0.0, 1.0)) - fwd * fwd.z
        roll = 0.0
        if ref.length > 1e-6:
            ref.normalize()
            roll = math.degrees(math.atan2(fwd.dot(ref.cross(up)), ref.dot(up)))
        keys.append({"t": (f - start) / (scene.render.fps / scene.render.fps_base),
                     "pos": _ae_point(pos, k, w, h), "poi": _ae_point(poi, k, w, h),
                     "zoom": _zoom_px(scene, cam, w, h), "roll": roll,
                     "focus": dist * k})
    return keys


def write_ae_jsx(scene, cams, path, px_per_m=100.0):
    r = scene.render
    w = int(r.resolution_x * r.resolution_percentage / 100)
    h = int(r.resolution_y * r.resolution_percentage / 100)
    fps = r.fps / r.fps_base
    start, end = scene.frame_start, scene.frame_end
    keep = scene.frame_current
    tracks = []
    try:
        for cam in cams:
            tracks.append((cam.name, camera_track(scene, cam, px_per_m, w, h, start, end)))
    finally:
        scene.frame_set(keep)
    dur = (end - start + 1) / fps

    def arr(values):
        return "[" + ",".join(f"[{v[0]:.4f},{v[1]:.4f},{v[2]:.4f}]" if isinstance(v, tuple) else f"{v:.5f}"
                              for v in values) + "]"

    lines = [
        "// Cinematic Camera Pro - camera export for Adobe After Effects",
        "// File > Scripts > Run Script File... and pick this file. Creates a new comp with the cameras.",
        "(function () {",
        "app.beginUndoGroup('Cinematic Camera Pro import');",
        f"var comp = app.project.items.addComp('{_js(scene.name)} - Cinematic Camera', {w}, {h}, 1.0, "
        f"{dur:.5f}, {fps:.5f});",
    ]
    for name, keys in tracks:
        times = [k["t"] for k in keys]
        lines += [
            f"var cam = comp.layers.addCamera('{_js(name)}', [{w / 2:.1f}, {h / 2:.1f}]);",
            "cam.autoOrient = AutoOrientType.CAMERA_OR_POINT_OF_INTEREST;",
            f"var t = {arr(times)};",
            f"cam.property('ADBE Transform Group').property('ADBE Position').setValuesAtTimes(t, {arr([k['pos'] for k in keys])});",
            f"cam.property('ADBE Transform Group').property('ADBE Anchor Point').setValuesAtTimes(t, {arr([k['poi'] for k in keys])});",
            f"cam.property('ADBE Transform Group').property('ADBE Rotate Z').setValuesAtTimes(t, {arr([-k['roll'] for k in keys])});",
            f"cam.property('ADBE Camera Options Group').property('ADBE Camera Zoom').setValuesAtTimes(t, {arr([k['zoom'] for k in keys])});",
            f"cam.property('ADBE Camera Options Group').property('ADBE Camera Focus Distance').setValuesAtTimes(t, {arr([k['focus'] for k in keys])});",
        ]
    lines += [
        "var nul = comp.layers.addNull(); nul.threeDLayer = true; nul.name = 'Subject (scene origin)';",
        f"nul.property('ADBE Transform Group').property('ADBE Position').setValue([{w / 2:.1f}, {h / 2:.1f}, 0]);",
        "comp.openInViewer();",
        "app.endUndoGroup();",
        "})();",
    ]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


def _js(text):
    return str(text).replace("\\", "\\\\").replace("'", "\\'").replace("\n", " ")


# ---------------------------------------------------------------------------
# Render quality presets and a measured time estimate
# ---------------------------------------------------------------------------

QUALITY = {
    #           cycles samples, denoise, bounces, eevee samples, resolution %
    'DRAFT': (32, True, 4, 16, 50),
    'STANDARD': (128, True, 8, 64, 100),
    'FINAL': (512, True, 12, 128, 100),
}


def apply_quality(scene, level):
    samples, denoise, bounces, ee_samples, pct = QUALITY[level]
    scene.render.resolution_percentage = pct
    cy = getattr(scene, "cycles", None)
    if cy is not None:
        cy.samples = samples
        cy.use_denoising = denoise
        if hasattr(cy, "max_bounces"):
            cy.max_bounces = bounces
        if hasattr(cy, "use_adaptive_sampling"):
            cy.use_adaptive_sampling = True
            cy.adaptive_threshold = 0.01 if level == 'FINAL' else 0.03
    ee = getattr(scene, "eevee", None)
    if ee is not None and hasattr(ee, "taa_render_samples"):
        ee.taa_render_samples = ee_samples
        if level == 'FINAL':
            for attr in ("use_raytracing", "use_ssr", "use_gtao"):
                if hasattr(ee, attr):
                    setattr(ee, attr, True)
    scene["cca_quality"] = level


def _probe(scene, width):
    r = scene.render
    full_w = max(1, int(r.resolution_x * r.resolution_percentage / 100))
    pct = max(1, min(100, int(round(100.0 * width / max(1, r.resolution_x)))))
    keep = (r.resolution_percentage, r.filepath)
    r.resolution_percentage = pct
    t0 = time.perf_counter()
    try:
        try:
            bpy.ops.render.render(scene=scene.name)
        except RuntimeError as exc:
            cy = getattr(scene, "cycles", None)
            if "denois" not in str(exc).lower() or cy is None or not cy.use_denoising:
                raise
            # the denoiser is not available on this computer: measure without it
            cy.use_denoising = False
            try:
                t0 = time.perf_counter()
                bpy.ops.render.render(scene=scene.name)
            finally:
                cy.use_denoising = True
    finally:
        r.resolution_percentage, r.filepath = keep
    w = r.resolution_x * pct / 100.0
    h = r.resolution_y * pct / 100.0
    return time.perf_counter() - t0, w * h, full_w


def estimate_render_time(scene, animation=True):
    """Render two small probes, fit time = a + b * pixels and scale to the real size and frame count."""
    if scene.camera is None:
        raise DeliveryError("Needs an active camera.")
    t1, p1, _fw = _probe(scene, 96)
    t2, p2, _fw = _probe(scene, 192)
    b = max(0.0, (t2 - t1) / max(p2 - p1, 1.0))
    a = max(0.0, t1 - b * p1)
    r = scene.render
    full = r.resolution_x * r.resolution_y * (r.resolution_percentage / 100.0) ** 2
    per_frame = a + b * full
    frames = (scene.frame_end - scene.frame_start + 1) if animation else 1
    return per_frame, per_frame * frames, frames


def format_duration(seconds):
    seconds = max(0.0, seconds)
    if seconds < 90:
        return f"{seconds:.0f} s"
    if seconds < 3600 * 1.5:
        return f"{seconds / 60.0:.0f} min"
    return f"{seconds / 3600.0:.1f} h"


# ---------------------------------------------------------------------------
# YouTube thumbnail: best frame + title
# ---------------------------------------------------------------------------

def frame_score(scene, cam, pts):
    from bpy_extras.object_utils import world_to_camera_view
    proj = [world_to_camera_view(scene, cam, p) for p in pts]
    if any(p.z <= 0 for p in proj):
        return -1.0
    xs = [p.x for p in proj]
    ys = [p.y for p in proj]
    out = sum(max(0.0, -x) + max(0.0, x - 1.0) for x in xs) + sum(max(0.0, -y) + max(0.0, y - 1.0) for y in ys)
    area = (min(1.0, max(xs)) - max(0.0, min(xs))) * (min(1.0, max(ys)) - max(0.0, min(ys)))
    cx, cy = (min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5
    # big, fully in frame, and on the right half (the title goes on the left)
    return area - out * 4.0 - abs(cx - 0.62) * 0.3 - abs(cy - 0.5) * 0.3


def best_frame(scene, info, cams, step=4):
    c, hx, hy, hz = info.center, info.right * info.width * 0.5, info.front * info.depth * 0.5, \
        info.up * info.height * 0.5
    pts = [c + sx * hx + sy * hy + sz * hz for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    keep_frame, keep_cam = scene.frame_current, scene.camera
    best = (-9.0, None, scene.frame_current)
    try:
        for cam in cams:
            for f in range(scene.frame_start, scene.frame_end + 1, max(1, step)):
                scene.frame_set(f)
                s = frame_score(scene, cam, pts)
                if s > best[0]:
                    best = (s, cam, f)
    finally:
        scene.camera = keep_cam
        scene.frame_set(keep_frame)
    return best


def thumbnail_steps(context, scene, st, info):
    cams = [s.camera for s in scene.cca_shots if s.camera is not None] or \
        ([scene.camera] if scene.camera else [])
    if not cams:
        raise DeliveryError("Needs a camera.")
    score, cam, frame = best_frame(scene, info, cams)
    if cam is None:
        raise DeliveryError("No frame shows the subject.")
    c, hx, hy, hz = info.center, info.right * info.width * 0.5, info.front * info.depth * 0.5, \
        info.up * info.height * 0.5
    pts = [c + sx * hx + sy * hy + sz * hz for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    folder = os.path.join(pio.export_dir(st), "thumbnail")
    title = st.thumb_title.strip() or st.brand_slogan.strip() or (info.primary or "")
    made = []

    def apply(sc):
        r = sc.render
        r.resolution_x, r.resolution_y, r.resolution_percentage = 1280, 720, 100
        r.pixel_aspect_x = r.pixel_aspect_y = 1.0
        if title:
            # slide the picture (lens shift, no perspective change) so the product sits in the right half
            from bpy_extras.object_utils import world_to_camera_view
            keep_f = sc.frame_current
            sc.frame_set(frame)
            xs = [world_to_camera_view(sc, cam, p).x for p in pts]
            sc.frame_set(keep_f)
            made.append(("shift", cam.data, cam.data.shift_x))
            cx = (min(xs) + max(xs)) * 0.5
            half = (max(xs) - min(xs)) * 0.5
            target = min(0.97 - half, max(0.68, 0.5 + half * 0.2))
            cam.data.shift_x -= (target - cx)
            font = load_font(st.brand_font) if st.brand_font else None
            fw, fh, _c = frame_size_at(sc, cam, max(cam.data.clip_start * 3.0, 1e-3))
            plate_m = fade_material("CCA_Thumb_Plate", 'THUMB_MATERIAL', st.brand_color_main, strength=1.0)
            plate_m.node_tree.nodes["CCA_fade"].outputs[0].default_value = 0.82
            made.append(card_plane(sc, cam, "CCA_Thumb_Plate", CARD_ROLE, plate_m, fw * 0.46, fh * 1.02,
                                   offset=(-0.27, 0.0), order=0))
            text_m = fade_material("CCA_Thumb_Text", 'THUMB_MATERIAL', st.brand_color_text, strength=1.0)
            words = title.split()
            lines, line = [], ""
            for wd in words:
                if len(line) + len(wd) + 1 > 14 and line:
                    lines.append(line)
                    line = wd
                else:
                    line = (line + " " + wd).strip()
            if line:
                lines.append(line)
            txt = card_text(sc, cam, "CCA_Thumb_Title", CARD_ROLE, text_m, "\n".join(lines[:4]), 0.11,
                            offset=(-0.27, 0.0), font=font, order=1)
            txt.data.size = min(txt.data.size, fh * 0.11)
            bpy.context.view_layer.update()
            if txt.dimensions.x > fw * 0.42:
                txt.data.size *= fw * 0.42 / txt.dimensions.x
            made.append(txt)
            if cam.data.dof.use_dof:
                made.append(("dof", cam.data))
                cam.data.dof.use_dof = False

    def revert(sc):
        for item in made:
            if isinstance(item, tuple) and item[0] == "dof":
                item[1].dof.use_dof = True
            elif isinstance(item, tuple) and item[0] == "shift":
                item[1].shift_x = item[2]
        _remove_role(sc, CARD_ROLE)
        for m in list(bpy.data.materials):
            if m.get(scene_org.ROLE_KEY) == 'THUMB_MATERIAL' and m.users == 0:
                bpy.data.materials.remove(m)
        made.clear()

    step = {"label": "Thumbnail", "shot_index": -1, "camera": cam.name, "start": None, "end": None,
            "filepath": os.path.join(folder, "thumbnail.png"), "still_format": 'PNG',
            "still": True, "frame": frame, "apply": apply, "revert": revert}
    return [step], cam, frame
