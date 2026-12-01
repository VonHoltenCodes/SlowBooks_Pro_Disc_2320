#!/usr/bin/env python3
"""Render the launcher's art with Chromium (Playwright) and Pillow.

Writes, into the output folder (default: launcher/build/):
  art-1x.png   the window art, 760 x 460
  art-2x.png   the same at 2x, 1520 x 920
  disc.ico     the turtle mark on a black tile at 16, 32, 48 and 256 px

The icon uses the turtle exactly as it is in assets/lockup-reversed-no-keyline.svg:
the white wordmark is left out and nothing is redrawn or recolored.

Run: python3 render.py [OUT_DIR]
"""
import io
import re
import struct
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
LOCKUP = ROOT / "assets" / "lockup-reversed-no-keyline.svg"
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE.parent / "build"

# Bounding box of the turtle mark (every non-white shape) in the lockup's own units.
TURTLE_BOX = (40.62, 80.54, 128.92, 143.18)
ICON_SIZES = (16, 32, 48, 256)


def turtle_svg():
    """The lockup with the white wordmark shapes dropped and the view cut to the turtle."""
    svg = LOCKUP.read_text(encoding="utf-8")
    svg = re.sub(r'<(path|rect|polygon|circle)\b[^>]*fill="#fff"[^>]*/>', "", svg)
    x0, y0, x1, y1 = TURTLE_BOX
    pad = 0.5
    view = f"{x0 - pad:.2f} {y0 - pad:.2f} {x1 - x0 + 2 * pad:.2f} {y1 - y0 + 2 * pad:.2f}"
    svg = re.sub(r'viewBox="[^"]*"', f'viewBox="{view}"', svg, count=1)
    return svg


def icon_page(size, svg):
    # A black rounded tile, like the disc itself. The mark fills more of the tile when small.
    radius = max(2, round(size * 0.18))
    inset = 1 if size <= 16 else round(size * 0.07)
    return f"""<!doctype html><html><head><style>
* {{ margin: 0; }}
html, body {{ width: {size}px; height: {size}px; background: transparent; overflow: hidden; }}
.tile {{ position: absolute; inset: 0; background: #000; border-radius: {radius}px; }}
.mark {{ position: absolute; left: {inset}px; top: {inset}px; width: {size - 2 * inset}px;
        height: {size - 2 * inset}px; display: flex; align-items: center; justify-content: center; }}
.mark svg {{ width: 100%; height: auto; display: block; }}
</style></head><body><div class="tile"></div><div class="mark">{svg}</div></body></html>"""


def ico_bmp_entry(img):
    """A 32-bit BGRA DIB for one icon image, with its AND mask."""
    w, h = img.size
    px = img.convert("RGBA").load()
    xor = bytearray()
    for y in range(h - 1, -1, -1):
        for x in range(w):
            r, g, b, a = px[x, y]
            xor += bytes((b, g, r, a))
    mask_stride = ((w + 31) // 32) * 4
    andmask = bytearray()
    for y in range(h - 1, -1, -1):
        row = bytearray(mask_stride)
        for x in range(w):
            if px[x, y][3] == 0:
                row[x // 8] |= 0x80 >> (x % 8)
        andmask += row
    header = struct.pack("<IiiHHIIiiII", 40, w, h * 2, 1, 32, 0, len(xor) + len(andmask), 0, 0, 0, 0)
    return header + bytes(xor) + bytes(andmask)


def write_ico(images, path):
    entries, blobs = [], []
    for img in images:
        w, h = img.size
        if w >= 256:
            buf = io.BytesIO()
            img.save(buf, "PNG", optimize=True)
            data = buf.getvalue()
        else:
            data = ico_bmp_entry(img)
        entries.append((w, h, data))
    offset = 6 + 16 * len(entries)
    out = bytearray(struct.pack("<HHH", 0, 1, len(entries)))
    for w, h, data in entries:
        out += struct.pack("<BBBBHHII", w % 256, h % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    for _, _, data in entries:
        out += data
    path.write_bytes(bytes(out))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    svg = turtle_svg()
    icons = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for scale in (1, 2):
            page = browser.new_page(viewport={"width": 760, "height": 460}, device_scale_factor=scale)
            page.goto((HERE / "window.html").as_uri())
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(300)
            png = page.screenshot()
            # Flatten to opaque RGB: the launcher draws it on black.
            Image.open(io.BytesIO(png)).convert("RGB").save(OUT / f"art-{scale}x.png", optimize=True)
            page.close()
        for size in ICON_SIZES:
            page = browser.new_page(viewport={"width": size, "height": size}, device_scale_factor=1)
            page.set_content(icon_page(size, svg))
            page.wait_for_timeout(100)
            png = page.screenshot(omit_background=True)
            icons.append(Image.open(io.BytesIO(png)).convert("RGBA"))
            page.close()
        browser.close()
    write_ico(icons, OUT / "disc.ico")
    icons[-1].save(OUT / "icon-256.png")
    for name in ("art-1x.png", "art-2x.png", "disc.ico"):
        print(OUT / name)


if __name__ == "__main__":
    main()
