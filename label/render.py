#!/usr/bin/env python3
"""Renders the label (and the white variant, if built) to a 2835 px PNG (120 mm at 600 dpi), a PDF,
previews and proof-guides pictures (safe-band circles)."""
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PX = 2835


def render(stem):
    """stem "label" -> label.html -> label-120mm.png/.pdf, preview-900.png, proof-guides.png."""
    tag = stem[len("label"):]          # "" or "-white"
    png = HERE / f"label{tag}-120mm.png"
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page(viewport={"width": PX, "height": PX}, device_scale_factor=1)
        pg.goto((HERE / f"{stem}.html").as_uri())
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(300)
        print("fonts:", pg.evaluate("[...document.fonts].map(f => f.family + ':' + f.status)"))
        pg.screenshot(path=str(png), clip={"x": 0, "y": 0, "width": PX, "height": PX})
        b.close()

    im = Image.open(png).convert("RGB")
    assert im.size == (PX, PX), im.size
    im.save(png, dpi=(600, 600))
    im.save(HERE / f"label{tag}-120mm.pdf", "PDF", resolution=600.0)

    prev = im.resize((900, 900), Image.LANCZOS)
    prev.save(HERE / f"preview{tag}-900.png")

    g = prev.copy()
    d = ImageDraw.Draw(g)
    s = 900 / 120.0
    for r, col in ((20.5, (255, 0, 255)), (22.5, (0, 255, 255)), (56.5, (0, 255, 255)), (59, (255, 0, 255))):
        R = r * s
        d.ellipse((450 - R, 450 - R, 450 + R, 450 + R), outline=col, width=1)
    g.save(HERE / f"proof-guides{tag}.png")
    print("done", stem)


for stem in ("label", "label-white"):
    if (HERE / f"{stem}.html").exists():
        render(stem)
