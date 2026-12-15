"""Edit decision lists for editing software.

* CMX 3600 EDL  - Premiere Pro, DaVinci Resolve, Avid, Final Cut Pro 7.
* FCP7 XML      - Premiere Pro and DaVinci Resolve (keeps clip names and the render folders).
* FCPXML 1.9    - Final Cut Pro (10.4.1 and newer).

Each shot becomes one event: source in/out = the shot's frame range, record time = back to back from
01:00:00:00. Clips point at the shot's render folder from the render queue (relink if you move it).
"""

import os
from urllib.parse import quote

from . import production_io as pio


class EditExportError(Exception):
    pass


def _esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def fps_of(scene):
    return scene.render.fps / scene.render.fps_base


def timecode(frame, fps):
    """Non-drop-frame timecode for a 0-based frame count."""
    base = max(1, int(round(fps)))
    frame = max(0, int(frame))
    ff = frame % base
    s = frame // base
    return f"{s // 3600:02d}:{(s // 60) % 60:02d}:{s % 60:02d}:{ff:02d}"


def events(scene, st):
    """[(index, name, camera, src_in, src_out, rec_in, rec_out, media_folder)] in timeline order.
    Frames are 0-based, out points exclusive."""
    shots = [s for s in scene.cca_shots if s.camera is not None]
    if not shots:
        raise EditExportError("The shot list is empty: add shots first.")
    order = sorted(range(len(scene.cca_shots)), key=lambda i: scene.cca_shots[i].frame_start)
    root = os.path.join(pio.export_dir(st), "renders")
    rec = 3600 * max(1, int(round(fps_of(scene))))  # 01:00:00:00
    out = []
    n = 0
    for i in order:
        s = scene.cca_shots[i]
        if s.camera is None:
            continue
        n += 1
        length = max(1, s.frame_end - s.frame_start + 1)
        folder = os.path.join(root, pio.safe_filename(f"{i + 1:02d}_{s.name}"))
        out.append((n, s.name, s.camera.name, s.frame_start, s.frame_start + length, rec, rec + length, folder))
        rec += length
    return out


def write_edl(scene, st, path):
    fps = fps_of(scene)
    title = (os.path.splitext(os.path.basename(path))[0] or "Cinematic")[:60]
    lines = [f"TITLE: {title}", "FCM: NON-DROP FRAME", ""]
    for n, name, cam, si, so, ri, ro, folder in events(scene, st):
        reel = f"SHOT{n:03d}"[:8]
        lines.append(f"{n:03d}  {reel:<8} V     C        {timecode(si, fps)} {timecode(so, fps)} "
                     f"{timecode(ri, fps)} {timecode(ro, fps)}")
        lines.append(f"* FROM CLIP NAME: {name}")
        lines.append(f"* COMMENT: CAMERA {cam}")
        lines.append(f"* SOURCE FILE: {folder}")
        lines.append("")
    with open(path, "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write("\n".join(lines))
    return path


def _file_url(path):
    p = os.path.abspath(path).replace("\\", "/")
    if not p.startswith("/"):
        p = "/" + p
    return "file://localhost" + quote(p)


def _first_frame(folder):
    if os.path.isdir(folder):
        files = sorted(f for f in os.listdir(folder) if not f.startswith("."))
        if files:
            return os.path.join(folder, files[0])
    return os.path.join(folder, os.path.basename(folder) + "_0001.png")


def write_fcp7_xml(scene, st, path):
    fps = fps_of(scene)
    tb = max(1, int(round(fps)))
    ntsc = "TRUE" if abs(fps - round(fps)) > 1e-3 else "FALSE"
    w, h = scene.render.resolution_x, scene.render.resolution_y
    evs = events(scene, st)
    total = evs[-1][6] - evs[0][5]
    rate = f"<rate><timebase>{tb}</timebase><ntsc>{ntsc}</ntsc></rate>"
    clips = []
    for n, name, cam, si, so, ri, ro, folder in evs:
        length = so - si
        media = _first_frame(folder)
        clips.append(f"""        <clipitem id="clipitem-{n}">
          <name>{_esc(name)}</name>
          <duration>{length}</duration>
          {rate}
          <start>{ri - evs[0][5]}</start>
          <end>{ro - evs[0][5]}</end>
          <in>0</in>
          <out>{length}</out>
          <file id="file-{n}">
            <name>{_esc(os.path.basename(media))}</name>
            <pathurl>{_esc(_file_url(media))}</pathurl>
            {rate}
            <duration>{length}</duration>
            <media><video><samplecharacteristics><width>{w}</width><height>{h}</height></samplecharacteristics></video></media>
          </file>
          <comments><mastercomment1>{_esc("Camera " + cam)}</mastercomment1></comments>
        </clipitem>""")
    seq_name = _esc(os.path.splitext(os.path.basename(path))[0] or "Cinematic")
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE xmeml>
<xmeml version="5">
  <sequence id="sequence-1">
    <name>{seq_name}</name>
    <duration>{total}</duration>
    {rate}
    <timecode>{rate}<string>01:00:00:00</string><frame>{evs[0][5]}</frame><displayformat>NDF</displayformat></timecode>
    <media>
      <video>
        <format><samplecharacteristics>{rate}<width>{w}</width><height>{h}</height></samplecharacteristics></format>
        <track>
{chr(10).join(clips)}
        </track>
      </video>
    </media>
  </sequence>
</xmeml>
"""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(xml)
    return path


def _rational(frames, fps):
    """FCPXML time value: frames as a fraction of a second."""
    if abs(fps - round(fps)) < 1e-3:
        return f"{int(frames)}/{int(round(fps))}s" if frames else "0s"
    num = int(round(fps * 1001 / 1000)) * 1000  # 23.976 -> 24000/1001
    return f"{int(frames) * 1001}/{num}s" if frames else "0s"


def write_fcpxml(scene, st, path):
    fps = fps_of(scene)
    w, h = scene.render.resolution_x, scene.render.resolution_y
    evs = events(scene, st)
    fd = _rational(1, fps)
    assets = []
    spine = []
    offset = 0
    for n, name, cam, si, so, ri, ro, folder in evs:
        length = so - si
        media = _first_frame(folder)
        assets.append(f'    <asset id="a{n}" name="{_esc(name)}" start="0s" duration="{_rational(length, fps)}" '
                      f'hasVideo="1" format="r1"><media-rep kind="original-media" '
                      f'src="{_esc(_file_url(media))}"/></asset>')
        spine.append(f'          <asset-clip ref="a{n}" name="{_esc(name)}" offset="{_rational(offset, fps)}" '
                     f'duration="{_rational(length, fps)}" start="0s" format="r1">'
                     f'<note>{_esc("Camera " + cam)}</note></asset-clip>')
        offset += length
    name = _esc(os.path.splitext(os.path.basename(path))[0] or "Cinematic")
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE fcpxml>
<fcpxml version="1.9">
  <resources>
    <format id="r1" name="FFVideoFormatRateUndefined" frameDuration="{fd}" width="{w}" height="{h}"/>
{chr(10).join(assets)}
  </resources>
  <library>
    <event name="{name}">
      <project name="{name}">
        <sequence format="r1" duration="{_rational(offset, fps)}" tcStart="0s" tcFormat="NDF">
          <spine>
{chr(10).join(spine)}
          </spine>
        </sequence>
      </project>
    </event>
  </library>
</fcpxml>
"""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(xml)
    return path


def export_all(scene, st, kinds=("EDL", "XML", "FCPXML")):
    folder = os.path.join(pio.export_dir(st), "edit")
    os.makedirs(folder, exist_ok=True)
    import bpy
    base = pio.safe_filename(bpy.path.display_name_from_filepath(bpy.data.filepath) or scene.name)
    written = []
    if "EDL" in kinds:
        written.append(write_edl(scene, st, os.path.join(folder, base + ".edl")))
    if "XML" in kinds:
        written.append(write_fcp7_xml(scene, st, os.path.join(folder, base + ".xml")))
    if "FCPXML" in kinds:
        written.append(write_fcpxml(scene, st, os.path.join(folder, base + ".fcpxml")))
    return written
