#!/usr/bin/env python3
"""Create web-sized copies of every case image (max side 1800 px) for the app.

Writes assets/web/<deck>/<stem>.jpg (or .png when the source has transparency)
and data/image_map.json mapping the original relative path -> web relative path.
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "images"
WEB = ROOT / "assets" / "web"
DATA = ROOT / "data"
MAX_SIDE = 1800

def main() -> None:
    WEB.mkdir(parents=True, exist_ok=True)
    mapping: dict[str, str] = {}
    total = 0
    for f in sorted(SRC.rglob("*")):
        if f.suffix.lower() not in (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff"):
            continue
        rel = f.relative_to(SRC).as_posix()
        deck = f.parent.name
        out_dir = WEB / deck
        out_dir.mkdir(parents=True, exist_ok=True)
        try:
            im = Image.open(f)
            im.load()
        except Exception as e:  # pragma: no cover
            print("skip", rel, e)
            continue
        has_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
        if has_alpha:
            out = out_dir / (f.stem + ".png")
            im = im.convert("RGBA")
            if max(im.size) > MAX_SIDE:
                im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
            im.save(out, "PNG", optimize=True)
        else:
            out = out_dir / (f.stem + ".jpg")
            im = im.convert("RGB")
            if max(im.size) > MAX_SIDE:
                im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
            im.save(out, "JPEG", quality=88, optimize=True, progressive=True)
        mapping[rel] = out.relative_to(WEB).as_posix()
        total += 1
    (DATA / "image_map.json").write_text(json.dumps(mapping))
    print("web images:", total)

if __name__ == "__main__":
    main()
