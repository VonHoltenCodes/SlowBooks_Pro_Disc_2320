#!/usr/bin/env python3
"""Renders label.html -> label-120mm.png (2835 px = 120 mm @ 600 dpi), label-120mm.pdf,
preview-900.png and proof-guides.png (safe-band circles)."""
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PX = 2835
PNG = HERE / "label-120mm.png"

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": PX, "height": PX}, device_scale_factor=1)
    pg.goto((HERE / "label.html").as_uri())
    pg.evaluate("document.fonts.ready")
    pg.wait_for_timeout(300)
    loaded = pg.evaluate("[...document.fonts].map(f => f.family + ':' + f.status)")
    print("fonts:", loaded)
    pg.screenshot(path=str(PNG), clip={"x": 0, "y": 0, "width": PX, "height": PX})
    b.close()

im = Image.open(PNG).convert("RGB")
assert im.size == (PX, PX), im.size
im.save(PNG, dpi=(600, 600))
im.save(HERE / "label-120mm.pdf", "PDF", resolution=600.0)

prev = im.resize((900, 900), Image.LANCZOS)
prev.save(HERE / "preview-900.png")

g = prev.copy()
d = ImageDraw.Draw(g)
s = 900 / 120.0
for r, col in ((20.5, (255, 0, 255)), (22.5, (0, 255, 255)), (56.5, (0, 255, 255)), (59, (255, 0, 255))):
    R = r * s
    d.ellipse((450 - R, 450 - R, 450 + R, 450 + R), outline=col, width=1)
g.save(HERE / "proof-guides.png")
print("done")
