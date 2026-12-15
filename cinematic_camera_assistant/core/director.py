"""Live camera cutting and music-driven cuts.

Cuts are timeline markers named ``CUT nn <camera>`` that are bound to a camera,
so Blender itself switches the active camera during playback and rendering.
Only markers with that prefix are ever removed. Shot-list markers (``CCA ``)
are left alone unless the user asks for them to be cleared.
"""

import math
import os
import struct

import bpy

from . import rig as rigmod

CUT_PREFIX = "CUT "
SHOT_PREFIX = "CCA "


class BeatError(Exception):
    pass


# ---------------------------------------------------------------------------
# Cameras and cut markers
# ---------------------------------------------------------------------------

def cut_cameras(scene):
    """Cameras in cutting order: shot list first, then other add-on cameras, then any camera."""
    out = []
    for shot in scene.cca_shots:
        cam = shot.camera
        if cam is not None and cam.name in scene.objects and cam not in out:
            out.append(cam)
    rigs = sorted((o for o in scene.objects if rigmod.is_cca_camera(o) and o not in out), key=lambda o: o.name)
    out += rigs
    if not out:
        out = sorted((o for o in scene.objects if o.type == 'CAMERA'), key=lambda o: o.name)
    return out[:9] if len(out) > 9 else out


def all_cut_cameras(scene):
    out = []
    for shot in scene.cca_shots:
        cam = shot.camera
        if cam is not None and cam.name in scene.objects and cam not in out:
            out.append(cam)
    out += sorted((o for o in scene.objects if rigmod.is_cca_camera(o) and o not in out), key=lambda o: o.name)
    if not out:
        out = sorted((o for o in scene.objects if o.type == 'CAMERA'), key=lambda o: o.name)
    return out


def cut_markers(scene):
    return sorted((m for m in scene.timeline_markers if m.name.startswith(CUT_PREFIX)), key=lambda m: m.frame)


def clear_cuts(scene):
    n = 0
    for m in list(scene.timeline_markers):
        if m.name.startswith(CUT_PREFIX):
            scene.timeline_markers.remove(m)
            n += 1
    return n


def clear_shot_markers(scene):
    n = 0
    for m in list(scene.timeline_markers):
        if m.name.startswith(SHOT_PREFIX):
            scene.timeline_markers.remove(m)
            n += 1
    return n


def _renumber(scene):
    for k, m in enumerate(cut_markers(scene)):
        cam = m.camera.name if m.camera else "?"
        m.name = f"{CUT_PREFIX}{k + 1:02d} {cam}"[:63]


def add_cut(scene, cam, frame):
    """Cut to ``cam`` at ``frame`` (replaces a cut already on that frame)."""
    frame = int(frame)
    for m in list(scene.timeline_markers):
        if m.name.startswith(CUT_PREFIX) and m.frame == frame:
            scene.timeline_markers.remove(m)
    m = scene.timeline_markers.new(f"{CUT_PREFIX}{cam.name}"[:63], frame=frame)
    m.camera = cam
    scene.camera = cam
    _renumber(scene)
    return m


def cuts_to_shots(scene):
    """Append one shot per cut (cut -> next cut - 1, last cut -> scene end)."""
    marks = [m for m in cut_markers(scene) if m.camera is not None]
    added = 0
    for k, m in enumerate(marks):
        end = marks[k + 1].frame - 1 if k + 1 < len(marks) else scene.frame_end
        if end < m.frame:
            continue
        shot = scene.cca_shots.add()
        shot.name = f"Cut {k + 1:02d}"
        shot.camera = m.camera
        meta = rigmod.read_meta(m.camera)
        shot.shot_type = "Live cut" if not meta else f"Live cut - {meta.get('shot', '')}".rstrip(" -")
        shot.frame_start, shot.frame_end = m.frame, end
        mv = m.camera.get("cca_movement")
        if mv:
            shot.animation_profile = mv.replace("_", " ").title()
        added += 1
    return added


# ---------------------------------------------------------------------------
# Audio analysis
# ---------------------------------------------------------------------------

def load_audio(path):
    """Return (mono float32 samples, sample rate). Uses Blender's audio library, falls back to WAV."""
    import numpy as np
    path = bpy.path.abspath(path)
    if not path or not os.path.isfile(path):
        raise BeatError("Audio file not found.")
    try:
        import aud
        snd = aud.Sound(path)
        rate = int(snd.specs[0])
        data = np.asarray(snd.data(), dtype=np.float32)
        if data.ndim == 2:
            data = data.mean(axis=1)
        if data.size and rate > 0:
            return data, rate
    except Exception:
        pass
    try:
        rate, ch, width, raw = read_wav(path)
    except (OSError, ValueError, struct.error) as exc:
        raise BeatError(f"Could not read the audio file ({exc}).")
    if width == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif width == 3:
        b = np.frombuffer(raw[:len(raw) // 3 * 3], dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        data = (np.where(v >= 1 << 23, v - (1 << 24), v)).astype(np.float32) / 8388608.0
    elif width == 4:
        data = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    else:
        raise BeatError("Unsupported WAV sample size.")
    frames = data.size // max(1, ch)
    data = data[:frames * ch]
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    return data, rate


def read_wav(path):
    """Minimal PCM WAV reader without external modules."""
    with open(path, "rb") as fh:
        head = fh.read(12)
        if len(head) < 12 or head[:4] != b"RIFF" or head[8:12] != b"WAVE":
            raise ValueError("not a WAV file")
        fmt = None
        data = None
        while True:
            hdr = fh.read(8)
            if len(hdr) < 8:
                break
            cid, size = hdr[:4], struct.unpack("<I", hdr[4:])[0]
            if cid == b"fmt ":
                body = fh.read(size)
                tag, ch, rate, _br, _ba, bits = struct.unpack("<HHIIHH", body[:16])
                if tag not in (1, 0xFFFE):
                    raise ValueError("only PCM WAV is supported")
                fmt = (rate, ch, bits // 8)
            elif cid == b"data":
                data = fh.read(size)
            else:
                fh.seek(size, 1)
            if size % 2:
                fh.seek(1, 1)
            if fmt and data is not None:
                break
    if fmt is None or data is None:
        raise ValueError("missing fmt or data chunk")
    return fmt[0], fmt[1], fmt[2], data


def analyse_beats(samples, rate, min_bpm=60.0, max_bpm=200.0):
    """Estimate tempo and beat times. Returns (bpm, [beat seconds], onset envelope info)."""
    import numpy as np
    if samples.size < rate:
        raise BeatError("The audio is shorter than one second.")
    hop = max(64, int(rate * 0.01))          # 10 ms
    win = hop * 4
    n = (samples.size - win) // hop
    if n < 50:
        raise BeatError("The audio is too short to find a beat.")
    # windowed RMS through a running sum: O(N) memory, fine for long songs
    csum = np.concatenate(([0.0], np.cumsum(samples.astype(np.float64) ** 2)))
    starts = hop * np.arange(n)
    rms = np.sqrt((csum[starts + win] - csum[starts]) / win)
    energy = np.log1p(1000.0 * rms)
    onset = np.maximum(0.0, np.diff(energy, prepend=energy[0]))
    k = 5
    onset = np.convolve(onset, np.ones(k) / k, mode="same")
    onset -= onset.mean()
    onset[onset < 0] = 0.0
    if onset.max() <= 0:
        raise BeatError("No rhythmic onsets were found in the audio.")

    hop_s = hop / rate
    lag_min = max(1, int(round(60.0 / max_bpm / hop_s)))
    lag_max = int(round(60.0 / min_bpm / hop_s))
    ac = np.correlate(onset, onset, mode="full")[onset.size - 1:]
    lags = np.arange(lag_min, min(lag_max, ac.size - 1) + 1)
    if lags.size == 0:
        raise BeatError("The audio is too short to estimate a tempo.")
    # prefer common tempi (log-gaussian around 120 BPM)
    bpm_of = 60.0 / (lags * hop_s)
    weight = np.exp(-0.5 * (np.log2(bpm_of / 120.0) / 1.0) ** 2)
    score = ac[lags] * weight
    lag = int(lags[int(np.argmax(score))])
    # parabolic refinement
    if 1 <= lag < ac.size - 1:
        a, b, c = ac[lag - 1], ac[lag], ac[lag + 1]
        denom = a - 2 * b + c
        frac = 0.5 * (a - c) / denom if denom != 0 else 0.0
    else:
        frac = 0.0
    period = lag + max(-0.5, min(0.5, frac))
    bpm = 60.0 / (period * hop_s)

    # phase: offset that collects the most onset energy on the beat grid
    best, phase = -1.0, 0
    for off in range(int(period)):
        pos = np.arange(off, onset.size, period).astype(int)
        s = onset[pos].sum()
        if s > best:
            best, phase = s, off
    beats = []
    t = float(phase)
    while t < onset.size:
        i = int(round(t))
        lo, hi = max(0, i - 2), min(onset.size, i + 3)
        j = lo + int(np.argmax(onset[lo:hi])) if hi > lo else i
        beats.append((j + win / (2 * hop)) * hop_s)
        t += period
    return bpm, beats


def beat_cut_frames(beats, fps, start_frame, every, offset_beats=0):
    frames = []
    for k, t in enumerate(beats[offset_beats:]):
        if k % max(1, every):
            continue
        f = start_frame + int(round(t * fps))
        if not frames or f > frames[-1]:
            frames.append(f)
    return frames


def apply_beat_cuts(scene, frames, cameras, replace=True):
    if not cameras:
        raise BeatError("There are no cameras to cut between.")
    if replace:
        clear_cuts(scene)
    for k, f in enumerate(frames):
        add_cut(scene, cameras[k % len(cameras)], f)
    if frames:
        scene.camera = cameras[0]
    return len(frames)


# ---------------------------------------------------------------------------
# Sequencer sound strip (4.x ``sequences`` / 5.x ``strips``)
# ---------------------------------------------------------------------------

def _strips(se):
    coll = getattr(se, "strips", None)
    if coll is None:
        coll = se.sequences
    return coll


def _all_strips(se):
    allc = getattr(se, "strips_all", None)
    if allc is None:
        allc = getattr(se, "sequences_all", [])
    return list(allc)


def add_sound_strip(scene, path, frame_start):
    path = bpy.path.abspath(path)
    se = scene.sequence_editor or scene.sequence_editor_create()
    for s in _all_strips(se):
        if s.type == 'SOUND' and s.get("cca_music") and bpy.path.abspath(s.sound.filepath) == path:
            return s  # already there
    channel = max([s.channel for s in _all_strips(se)] + [0]) + 1
    known = set(bpy.data.sounds)
    strip = _strips(se).new_sound("CCA Music", path, channel, frame_start)
    strip["cca_music"] = True
    if strip.sound is not None and strip.sound not in known:
        strip.sound["cca_role"] = "MUSIC"
    return strip


def music_length_frames(samples, rate, fps):
    return int(math.ceil(samples.size / rate * fps))
