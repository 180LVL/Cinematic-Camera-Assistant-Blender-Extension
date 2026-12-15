"""Build the installable packages into ./dist.

    python build.py

Produces two zips from the same sources:
  cinematic_camera_assistant_v<ver>_addon.zip      - classic add-on (package folder inside the zip);
                                                      Blender 4.0 - 4.1 "Install..." and 4.2+ "Install from Disk"
  cinematic_camera_assistant_v<ver>_extension.zip  - Blender 4.2+ extension (blender_manifest.toml at zip root)
"""

import os
import re
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
PKG = "cinematic_camera_assistant"
SRC = os.path.join(ROOT, PKG)
DIST = os.path.join(ROOT, "dist")


def version():
    with open(os.path.join(SRC, "blender_manifest.toml"), encoding="utf-8") as fh:
        return re.search(r'^version\s*=\s*"([^"]+)"', fh.read(), re.M).group(1)


def sources():
    for base, dirs, files in os.walk(SRC):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in sorted(files):
            if name.endswith((".pyc", ".pyo")):
                continue
            full = os.path.join(base, name)
            yield full, os.path.relpath(full, SRC).replace(os.sep, "/")


def write_zip(path, prefix, extra=()):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for full, rel in sources():
            zf.write(full, prefix + rel)
        for full, arc in extra:
            zf.write(full, arc)
    return path


def main():
    os.makedirs(DIST, exist_ok=True)
    ver = version()
    docs = [(os.path.join(ROOT, n), n) for n in ("LICENSE",) if os.path.isfile(os.path.join(ROOT, n))]
    out = [
        write_zip(os.path.join(DIST, f"{PKG}_v{ver}_addon.zip"), PKG + "/"),
        write_zip(os.path.join(DIST, f"{PKG}_v{ver}_extension.zip"), "", docs),
    ]
    for p in out:
        with zipfile.ZipFile(p) as zf:
            bad = zf.testzip()
            print(f"{os.path.basename(p)}: {len(zf.namelist())} files, {os.path.getsize(p)} bytes"
                  + ("" if bad is None else f", CORRUPT: {bad}"))


if __name__ == "__main__":
    main()
