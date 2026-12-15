"""Render queue (shots, 360° spin sets) and storyboard export.

A job is a list of steps; each step renders one frame range from one camera
into its own output path. Scene settings that a step changes (active camera,
frame range, output path, file format) are saved first and always restored.

* In a normal Blender window the queue runs asynchronously: every step is
  started with the regular render operator (render window, progress, Esc to
  cancel) and a main-thread timer moves on when the render job has finished.
* In background mode (command line) steps are rendered one after another.
"""

import os
import time

import bpy

from . import production_io as pio

MOVIE_FORMATS = {'FFMPEG', 'AVI_JPEG', 'AVI_RAW'}


class RenderJobError(Exception):
    pass


def _esc(text):
    """HTML escaping (Blender 4.x ships a reduced 'html' module without escape())."""
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#x27;"))


# ---------------------------------------------------------------------------
# Scene state
# ---------------------------------------------------------------------------

def _image_settings(scene):
    return scene.render.image_settings


# extra render settings the studio jobs may change (restored generically; missing ones are skipped)
EXTRA_PATHS = (
    "render.resolution_x", "render.resolution_y", "render.film_transparent", "render.use_stamp",
    "render.use_stamp_marker", "render.use_stamp_camera", "render.use_stamp_frame", "render.use_stamp_lens",
    "render.use_stamp_date", "render.use_stamp_time", "render.use_stamp_render_time", "render.use_stamp_scene",
    "render.use_stamp_filename", "render.use_stamp_memory", "render.use_stamp_hostname",
    "render.use_stamp_note", "render.stamp_note_text", "render.stamp_font_size", "render.use_stamp_labels",
    "render.image_settings.color_mode", "render.image_settings.color_depth",
    "render.ffmpeg.format", "render.ffmpeg.codec", "render.ffmpeg.constant_rate_factor",
    "render.ffmpeg.audio_codec", "render.ffmpeg.audio_channels",
    "cycles.samples", "cycles.use_denoising", "cycles.use_adaptive_sampling",
)


def _get_path(scene, path):
    obj = scene
    parts = path.split(".")
    for p in parts[:-1]:
        obj = getattr(obj, p, None)
        if obj is None:
            return None, None
    return (obj, parts[-1]) if hasattr(obj, parts[-1]) else (None, None)


def save_state(scene):
    r = scene.render
    ims = _image_settings(scene)
    state = {
        "camera": scene.camera.name if scene.camera else None,
        "frame_start": scene.frame_start, "frame_end": scene.frame_end,
        "frame_current": scene.frame_current,
        "filepath": r.filepath, "file_format": ims.file_format,
        "media_type": getattr(ims, "media_type", None),
        "engine": r.engine, "resolution_percentage": r.resolution_percentage,
        "extra": {},
    }
    for path in EXTRA_PATHS:
        owner, attr = _get_path(scene, path)
        if owner is not None:
            state["extra"][path] = getattr(owner, attr)
    return state


def restore_state(scene, state):
    r = scene.render
    ims = _image_settings(scene)
    cam = bpy.data.objects.get(state["camera"]) if state["camera"] else None
    scene.camera = cam
    scene.frame_start, scene.frame_end = state["frame_start"], state["frame_end"]
    r.filepath = state["filepath"]
    if state.get("media_type") is not None and hasattr(ims, "media_type"):
        try:
            ims.media_type = state["media_type"]
        except (TypeError, ValueError):
            pass
    try:
        ims.file_format = state["file_format"]
    except (TypeError, ValueError):
        pass
    r.engine = state["engine"]
    r.resolution_percentage = state["resolution_percentage"]
    for path, value in state.get("extra", {}).items():
        owner, attr = _get_path(scene, path)
        if owner is None:
            continue
        try:
            setattr(owner, attr, value)
        except (TypeError, ValueError, AttributeError):
            pass
    scene.frame_set(state["frame_current"])


def force_still_format(scene, fmt='PNG'):
    """Switch output to an image format (a movie format cannot hold a still set)."""
    ims = _image_settings(scene)
    if hasattr(ims, "media_type") and ims.media_type != 'IMAGE':
        ims.media_type = 'IMAGE'
    if ims.file_format in MOVIE_FORMATS or fmt != ims.file_format:
        ims.file_format = fmt


def workbench_engine():
    return 'BLENDER_WORKBENCH'


# ---------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------

def shot_steps(scene, st, which):
    """Steps for the shot list. ``which``: ALL, PENDING, READY, SELECTED."""
    root = os.path.join(pio.export_dir(st), "renders")
    steps = []
    for i, shot in enumerate(scene.cca_shots):
        if shot.camera is None or shot.camera.name not in scene.objects:
            continue
        if which == 'SELECTED' and i != st.shot_index:
            continue
        if which == 'PENDING' and shot.render_status in {'RENDERED', 'APPROVED'}:
            continue
        if which == 'READY' and shot.render_status != 'READY':
            continue
        name = pio.safe_filename(f"{i + 1:02d}_{shot.name}")
        steps.append({
            "label": shot.name, "shot_index": i, "camera": shot.camera.name,
            "start": shot.frame_start, "end": max(shot.frame_start, shot.frame_end),
            "filepath": os.path.join(root, name, name + "_"), "still_format": None,
        })
    return steps


def spin_steps(scene, st, cam, start, count, label):
    folder = os.path.join(pio.export_dir(st), "spin", pio.safe_filename(label))
    return [{
        "label": f"360° {label}", "shot_index": -1, "camera": cam.name,
        "start": start, "end": start + count - 1,
        "filepath": os.path.join(folder, pio.safe_filename(label) + "_"), "still_format": 'PNG',
    }]


def _apply_step(scene, step):
    """Set the scene up for one step. A step may carry ``apply`` / ``revert`` callables and
    ``still`` (render one frame with write_still instead of an animation)."""
    if step.get("camera"):
        cam = bpy.data.objects.get(step["camera"])
        if cam is None:
            raise RenderJobError(f"Camera '{step['camera']}' no longer exists.")
        scene.camera = cam
    if step.get("start") is not None:
        scene.frame_start, scene.frame_end = step["start"], step["end"]
    os.makedirs(os.path.dirname(step["filepath"]), exist_ok=True)
    scene.render.filepath = step["filepath"]
    if step.get("still_format"):
        force_still_format(scene, step["still_format"])
    if step.get("apply"):
        step["apply"](scene)
    if step.get("still"):
        scene.frame_set(step.get("frame", scene.frame_current))


def _revert_step(scene, step):
    if step.get("revert"):
        try:
            step["revert"](scene)
        except Exception as exc:
            print("Cinematic Camera: could not revert a render step:", exc)


def _render_kwargs(step):
    return {"write_still": True} if step.get("still") else {"animation": True}


def _mark(scene, step, status):
    i = step.get("shot_index", -1)
    if 0 <= i < len(scene.cca_shots):
        scene.cca_shots[i].render_status = status


def run_blocking(scene, steps, mark_done=True):
    """Render every step now (used in background mode and by tests)."""
    state = save_state(scene)
    done = []
    try:
        for step in steps:
            try:
                _apply_step(scene, step)
                _mark(scene, step, 'IN_PROGRESS')
                bpy.ops.render.render(scene=scene.name, **_render_kwargs(step))
            finally:
                _revert_step(scene, step)
            if mark_done:
                _mark(scene, step, 'RENDERED')
            done.append(step)
    finally:
        restore_state(scene, state)
    return done


# ---------------------------------------------------------------------------
# Asynchronous queue (interactive Blender)
# ---------------------------------------------------------------------------

_QUEUE = {"active": False}


def queue_status():
    q = _QUEUE
    if not q.get("active"):
        return None
    return f"Rendering {q['i'] + 1}/{len(q['steps'])}: {q['steps'][q['i']]['label']}"


def _on_cancel(*_args):
    if _QUEUE.get("active"):
        _QUEUE["cancelled"] = True


def _window_context():
    wm = bpy.context.window_manager
    for win in wm.windows:
        for area in win.screen.areas:
            if area.type in {'VIEW_3D', 'PROPERTIES', 'IMAGE_EDITOR'}:
                return {"window": win, "area": area}
    return {"window": wm.windows[0]} if wm.windows else None


def _start_current():
    q = _QUEUE
    scene = bpy.data.scenes.get(q["scene"])
    step = q["steps"][q["i"]]
    _apply_step(scene, step)
    _mark(scene, step, 'IN_PROGRESS')
    ctx = _window_context()
    with bpy.context.temp_override(**ctx):
        bpy.ops.render.render('INVOKE_DEFAULT', **_render_kwargs(step))
    q["started"] = True
    q["started_at"] = time.monotonic()


def _finish(scene, message):
    q = _QUEUE
    try:
        if scene is not None and q.get("started") and q.get("steps"):
            _revert_step(scene, q["steps"][q["i"]])
        if scene is not None:
            restore_state(scene, q["state"])
    finally:
        if _on_cancel in bpy.app.handlers.render_cancel:
            bpy.app.handlers.render_cancel.remove(_on_cancel)
        q.clear()
        q["active"] = False
        q["last_message"] = message
    print(f"Cinematic Camera Assistant: {message}")


def _tick():
    q = _QUEUE
    if not q.get("active"):
        return None
    scene = bpy.data.scenes.get(q["scene"])
    if scene is None:
        _finish(None, "Render queue stopped: scene was removed.")
        return None
    if bpy.app.is_job_running('RENDER') or \
            (q.get("started") and time.monotonic() - q.get("started_at", 0.0) < 1.0):
        return 0.5
    if q.get("cancelled"):
        _finish(scene, f"Render queue cancelled after {q['i']} of {len(q['steps'])} item(s).")
        return None
    if q.get("started"):
        _revert_step(scene, q["steps"][q["i"]])
        if q["mark_done"]:
            _mark(scene, q["steps"][q["i"]], 'RENDERED')
        q["i"] += 1
        q["started"] = False
        if q["i"] >= len(q["steps"]):
            _finish(scene, f"Render queue finished: {len(q['steps'])} item(s).")
            return None
    try:
        _start_current()
    except Exception as exc:  # never leave the scene in the queue's state
        _finish(scene, f"Render queue stopped: {exc}")
        return None
    return 0.5


def start_async(scene, steps, mark_done=True):
    if _QUEUE.get("active"):
        raise RenderJobError("A render queue is already running.")
    if not steps:
        raise RenderJobError("Nothing to render.")
    _QUEUE.clear()
    _QUEUE.update({"active": True, "scene": scene.name, "steps": steps, "i": 0, "started": False,
                   "cancelled": False, "mark_done": mark_done, "state": save_state(scene)})
    if _on_cancel not in bpy.app.handlers.render_cancel:
        bpy.app.handlers.render_cancel.append(_on_cancel)
    bpy.app.timers.register(_tick, first_interval=0.1)


def stop_async():
    """Stop after the current render (the running render can be cancelled with Esc)."""
    if _QUEUE.get("active"):
        _QUEUE["cancelled"] = True
        return True
    return False


def unregister():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    if _on_cancel in bpy.app.handlers.render_cancel:
        bpy.app.handlers.render_cancel.remove(_on_cancel)
    _QUEUE.clear()
    _QUEUE["active"] = False


# ---------------------------------------------------------------------------
# Storyboard
# ---------------------------------------------------------------------------

# 5x7 bitmap digits for the shot number badges on the contact sheet
_DIGITS = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
}


def _draw_number(canvas, text, x, y, scale, color):
    """Draw digits into a (H, W, 4) float array; (x, y) = top-left in image rows from the top."""
    h = canvas.shape[0]
    cx = x
    for ch in text:
        glyph = _DIGITS.get(ch)
        if glyph is None:
            cx += 6 * scale
            continue
        for row, bits in enumerate(glyph):
            for col, bit in enumerate(bits):
                if bit == "1":
                    y0 = h - (y + (row + 1) * scale)
                    canvas[max(0, y0):max(0, y0 + scale), cx + col * scale:cx + (col + 1) * scale] = color
        cx += 6 * scale


def _load_pixels(path):
    import numpy as np
    img = bpy.data.images.load(path, check_existing=False)
    try:
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        return px.reshape(h, w, 4)
    finally:
        bpy.data.images.remove(img)


def contact_sheet(frames, path, columns=3, pad=24):
    """Compose storyboard frames into one PNG grid. ``frames`` = [(number, png_path)]."""
    import numpy as np
    tiles = [(n, _load_pixels(p)) for n, p in frames if p and os.path.isfile(p)]
    if not tiles:
        raise RenderJobError("No storyboard frames were rendered.")
    th = max(t.shape[0] for _n, t in tiles)
    tw = max(t.shape[1] for _n, t in tiles)
    cols = max(1, min(columns, len(tiles)))
    rows = (len(tiles) + cols - 1) // cols
    badge = max(2, th // 60)
    W = cols * tw + (cols + 1) * pad
    H = rows * (th + pad + badge * 9) + pad
    canvas = np.zeros((H, W, 4), dtype=np.float32)
    canvas[...] = (0.08, 0.08, 0.09, 1.0)
    for k, (num, tile) in enumerate(tiles):
        r, c = divmod(k, cols)
        x = pad + c * (tw + pad)
        y_top = pad + r * (th + pad + badge * 9) + badge * 9   # rows from the top
        h, w = tile.shape[:2]
        y0 = H - (y_top + h)
        canvas[y0:y0 + h, x:x + w] = tile
        canvas[y0:y0 + h, x:x + w, 3] = 1.0
        _draw_number(canvas, f"{num:02d}", x, y_top - badge * 8, badge, (1.0, 0.62, 0.15, 1.0))
    img = bpy.data.images.new("CCA_Storyboard", W, H, alpha=False)
    try:
        img.pixels.foreach_set(canvas.ravel())
        img.filepath_raw = path
        img.file_format = 'PNG'
        img.save()
    finally:
        bpy.data.images.remove(img)
    return path


def render_storyboard(scene, st):
    """Render one still per shot and write storyboard.html + storyboard_sheet.png."""
    shots = [(i, s) for i, s in enumerate(scene.cca_shots) if s.camera is not None and s.camera.name in scene.objects]
    if not shots:
        raise RenderJobError("The shot list has no shots with cameras.")
    folder = os.path.join(pio.export_dir(st), "storyboard")
    os.makedirs(folder, exist_ok=True)
    state = save_state(scene)
    frames = []
    try:
        r = scene.render
        if st.storyboard_engine == 'WORKBENCH':
            r.engine = workbench_engine()
        r.resolution_percentage = st.storyboard_scale
        force_still_format(scene, 'PNG')
        for i, shot in shots:
            frame = shot.frame_start if st.storyboard_frame == 'START' else \
                (shot.frame_start + shot.frame_end) // 2
            scene.camera = shot.camera
            scene.frame_set(frame)
            path = os.path.join(folder, pio.safe_filename(f"{i + 1:02d}_{shot.name}") + ".png")
            r.filepath = path
            try:
                bpy.ops.render.render(write_still=True, scene=scene.name)
            except RuntimeError as exc:
                print(f"Cinematic Camera Assistant: storyboard frame {i + 1} failed ({exc})")
                path = None
            frames.append((i + 1, path if path and os.path.isfile(path) else None, shot, frame))
    finally:
        restore_state(scene, state)

    sheet = None
    try:
        sheet = contact_sheet([(n, p) for n, p, _s, _f in frames], os.path.join(folder, "storyboard_sheet.png"),
                              columns=st.storyboard_columns)
    except RenderJobError:
        pass
    html_path = os.path.join(folder, "storyboard.html")
    _write_html(scene, frames, html_path, st.storyboard_columns)
    return html_path, sheet, sum(1 for f in frames if f[1])


def _write_html(scene, frames, path, columns):
    fps = scene.render.fps / scene.render.fps_base
    esc = _esc
    cards = []
    for num, img, shot, frame in frames:
        cam = shot.camera
        d = cam.data
        dof = f"f/{d.dof.aperture_fstop:.1f}" if d.dof.use_dof else "DoF off"
        length = shot.frame_end - shot.frame_start + 1
        status = shot.bl_rna.properties['render_status'].enum_items[shot.render_status].name
        pic = (f'<img src="{esc(os.path.basename(img))}" alt="Shot {num}">' if img
               else '<div class="missing">no preview</div>')
        cards.append(f"""
  <div class="card">
    <div class="frame">{pic}<span class="num">{num:02d}</span></div>
    <h2>{esc(shot.name)}</h2>
    <p class="type">{esc(shot.shot_type or 'Custom')}</p>
    <table>
      <tr><td>Camera</td><td>{esc(cam.name)}</td></tr>
      <tr><td>Lens</td><td>{d.lens:.0f} mm · {dof}</td></tr>
      <tr><td>Movement</td><td>{esc(shot.animation_profile or '-')}</td></tr>
      <tr><td>Frames</td><td>{shot.frame_start}–{shot.frame_end} ({length / fps:.1f} s)</td></tr>
      <tr><td>Status</td><td>{esc(status)}</td></tr>
    </table>
    <p class="notes">{esc(shot.notes)}</p>
  </div>""")
    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Storyboard - {esc(scene.name)}</title>
<style>
 body {{ font-family: Segoe UI, Helvetica, Arial, sans-serif; background:#17171a; color:#e8e8ea; margin:32px; }}
 h1 {{ font-weight:600; margin:0 0 4px; }} .sub {{ color:#9a9aa2; margin:0 0 24px; }}
 .grid {{ display:grid; grid-template-columns: repeat({max(1, columns)}, 1fr); gap:22px; }}
 .card {{ background:#222226; border-radius:8px; padding:12px; break-inside:avoid; }}
 .frame {{ position:relative; }} .frame img {{ width:100%; display:block; border-radius:4px; }}
 .missing {{ aspect-ratio:16/9; display:flex; align-items:center; justify-content:center; background:#333; color:#888; }}
 .num {{ position:absolute; top:8px; left:8px; background:#ff9e26; color:#111; font-weight:700; padding:2px 8px; border-radius:4px; }}
 h2 {{ font-size:16px; margin:10px 0 0; }} .type {{ color:#ff9e26; margin:2px 0 8px; font-size:13px; }}
 table {{ width:100%; font-size:12px; border-collapse:collapse; }} td {{ padding:2px 0; }} td:first-child {{ color:#9a9aa2; width:34%; }}
 .notes {{ font-size:12px; color:#c8c8cc; white-space:pre-wrap; }}
 @media print {{ body {{ background:#fff; color:#111; margin:12mm; }} .card {{ background:#f3f3f3; }}
   td:first-child, .sub {{ color:#555; }} .grid {{ grid-template-columns: repeat({max(1, columns)}, 1fr); }} }}
</style></head><body>
<h1>Storyboard – {esc(scene.name)}</h1>
<p class="sub">{len(frames)} shots · {scene.render.resolution_x}×{scene.render.resolution_y} · {fps:.3g} fps ·
 print this page to PDF from the browser (Ctrl+P)</p>
<div class="grid">{''.join(cards)}
</div></body></html>
"""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(doc)
    return path
