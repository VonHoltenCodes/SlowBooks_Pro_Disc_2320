#!/usr/bin/env python3
"""Builds label.html (direction A, "the neon sign") for the SlowBooks Pro 2.32.0 install disc.

Design units are millimetres: viewBox 0 0 120 120, disc centre (60, 60).
Printable band r 20.5..59; words + logo kept inside r 22.5..56.5.
Run: python3 make_label.py && python3 render.py
"""
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FONTS = ROOT / "tools" / "fonts"
C = 60.0

# brand
NAVY, NAVY_D = "#003366", "#002244"
GREEN, GREEN_G = "#257321", "#6cc46a"
GOLD, GOLD_L = "#cc9933", "#e6b85c"
CREAM, BLUE, RED = "#f6f1e4", "#5b9bd5", "#cc3333"

# font cap-height ratios (from the font files)
CAP_MONO = 0.73       # JetBrains Mono 730/1000
CAP_MONOTON = 1656 / 2048


def pt(r, a):
    a = math.radians(a)
    return C + r * math.cos(a), C + r * math.sin(a)


def arc_top(r, centre, span):
    """Arc read left->right with glyph tops pointing OUTWARD (clockwise)."""
    x0, y0 = pt(r, centre - span)
    x1, y1 = pt(r, centre + span)
    large = 1 if 2 * span > 180 else 0
    return f"M{x0:.3f},{y0:.3f} A{r},{r} 0 {large} 1 {x1:.3f},{y1:.3f}"


def arc_bottom(r, centre, span):
    """Arc read left->right with glyph tops pointing INWARD (counter-clockwise)."""
    x0, y0 = pt(r, centre + span)
    x1, y1 = pt(r, centre - span)
    large = 1 if 2 * span > 180 else 0
    return f"M{x0:.3f},{y0:.3f} A{r},{r} 0 {large} 0 {x1:.3f},{y1:.3f}"


def inner_svg(name):
    s = (ROOT / "assets" / name).read_text()
    vb = re.search(r'viewBox="([^"]+)"', s).group(1)
    body = re.sub(r"^<svg[^>]*>", "", s.strip())
    body = re.sub(r"</svg>\s*$", "", body)
    return vb, body


def glow_filter(fid, near, far, sd_near=0.38, sd_far=1.5, far_op=0.9):
    return f"""
    <filter id="{fid}" x="-40%" y="-80%" width="180%" height="260%" color-interpolation-filters="sRGB">
      <feGaussianBlur in="SourceAlpha" stdDeviation="{sd_far}" result="bf"/>
      <feFlood flood-color="{far}" flood-opacity="{far_op}"/>
      <feComposite in2="bf" operator="in" result="gf"/>
      <feGaussianBlur in="SourceAlpha" stdDeviation="{sd_near}" result="bn"/>
      <feFlood flood-color="{near}"/>
      <feComposite in2="bn" operator="in" result="gn"/>
      <feMerge><feMergeNode in="gf"/><feMergeNode in="gn"/><feMergeNode in="gn"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>"""


def build():
    paths = []      # <path> defs for textPaths
    art = []        # drawn elements

    def tp(pid, d, text, cls, size, fill, ls=0.0, filt=None, extra=""):
        paths.append(f'<path id="{pid}" d="{d}" fill="none"/>')
        f = f' filter="url(#{filt})"' if filt else ""
        art.append(
            f'<text class="{cls}" font-size="{size:.3f}" fill="{fill}" letter-spacing="{ls}"{f}{extra}>'
            f'<textPath href="#{pid}" startOffset="50%" text-anchor="middle">{text}</textPath></text>')

    # ---------- rim: checkerboard trim + gold neon tube ----------
    n = 180
    checks = []
    for i in range(0, n, 2):
        a0, a1 = 360 * i / n, 360 * (i + 1) / n
        p0, p1 = pt(57.15, a0), pt(57.15, a1)
        q1, q0 = pt(60.0, a1), pt(60.0, a0)
        checks.append(f"M{p0[0]:.3f},{p0[1]:.3f}L{q0[0]:.3f},{q0[1]:.3f}"
                      f"A60,60 0 0 1 {q1[0]:.3f},{q1[1]:.3f}L{p1[0]:.3f},{p1[1]:.3f}"
                      f"A57.15,57.15 0 0 0 {p0[0]:.3f},{p0[1]:.3f}Z")
    art.append(f'<path d="{"".join(checks)}" fill="{CREAM}" opacity="0.92"/>')
    art.append(f'<circle cx="60" cy="60" r="55.9" fill="none" stroke="#ffe3a6" stroke-width="0.55" filter="url(#gGoldRing)"/>')

    # ---------- hub: green neon tube + thin blue tube ----------
    art.append(f'<circle cx="60" cy="60" r="23.35" fill="none" stroke="#c9f5c4" stroke-width="0.5" filter="url(#gGreenRing)"/>')
    art.append(f'<circle cx="60" cy="60" r="24.9" fill="none" stroke="#bcdcff" stroke-width="0.3" filter="url(#gBlueRing)" opacity="0.95"/>')

    # ---------- top: OPEN LATE (the one red sign) ----------
    cap = 4.4
    tp("pOpen", arc_top(49.4, -90, 60), "OPEN LATE", "monoton", cap / CAP_MONOTON, "#ffb3a8",
       ls=0.3, filt="gRed", extra=' word-spacing="2.2"')

    # small flanks on the top arc (cream mono, outward)
    small = 2.1 / CAP_MONO
    tp("pOS", arc_top(50.55, -147, 45), "Windows · macOS · Linux", "mono", small, CREAM, ls=0.32)
    tp("pFree", arc_top(50.55, -33, 45), "FREE AND SOURCE-AVAILABLE", "mono", small, CREAM, ls=0.32)

    # ---------- bottom rim: url + flanks (inward) ----------
    url_size = 2.6 / CAP_MONO
    tp("pUrl", arc_bottom(53.3, 90, 40), "slowbookspro.com", "mono b", url_size, GOLD_L, ls=0.4)
    tp("pDate", arc_bottom(52.9, 140, 30), "DECEMBER 1, 2026", "mono", small, CREAM, ls=0.32)
    tp("pPress", arc_bottom(52.9, 40, 30), "FIRST PRESSING", "mono", small, CREAM, ls=0.32)

    # ---------- 9 o'clock: neon coffee cup ----------
    cup = (f'<g transform="translate({C - 38.5},{C + 0.6})" fill="none" stroke-linecap="round" stroke-linejoin="round">'
           f'<g stroke="#d6e9ff" stroke-width="0.55" filter="url(#gBlue)">'
           f'<path d="M-4.4,-1.6 H4.4 L3.5,3.6 Q3.3,4.6 2.3,4.6 H-2.3 Q-3.3,4.6 -3.5,3.6 Z"/>'
           f'<path d="M4.25,-0.7 C7.2,-0.9 7.2,3.1 3.6,3.0"/>'
           f'<path d="M-6,6 H6"/></g>'
           f'<g stroke="#fff3dc" stroke-width="0.45" filter="url(#gGoldSoft)">'
           f'<path d="M-2,-3 c-1,-1.1 1,-1.9 0,-3 c-1,-1.1 1,-1.9 0,-3"/>'
           f'<path d="M0.4,-3 c-1,-1.1 1,-1.9 0,-3 c-1,-1.1 1,-1.9 0,-3"/>'
           f'<path d="M2.8,-3 c-1,-1.1 1,-1.9 0,-3 c-1,-1.1 1,-1.9 0,-3"/></g></g>')
    art.append(cup)

    # ---------- 3 o'clock: guest-check stub for hand numbering ----------
    gx, gw, gh = C + 28.6, 19.6, 8.4
    gy = C - gh / 2
    art.append(f'<rect x="{gx}" y="{gy}" width="{gw}" height="{gh}" rx="0.7" fill="{CREAM}"/>')
    art.append(f'<rect x="{gx + 0.8}" y="{gy + 0.8}" width="{gw - 1.6}" height="{gh - 1.6}" rx="0.3" fill="none" '
               f'stroke="{NAVY}" stroke-width="0.3"/>')
    ncap = 2.2
    art.append(f'<text class="mono b" x="{gx + 2.0}" y="{C + ncap / 2 + 0.2}" font-size="{ncap / CAP_MONO:.3f}" '
               f'fill="{RED}">No.</text>')
    art.append(f'<path d="M{gx + 7.0},{C + ncap / 2 + 0.25} H{gx + gw - 2.0}" stroke="{NAVY}" stroke-width="0.3"/>')

    # ---------- logo above the hole ----------
    vb, body = inner_svg("lockup-reversed.svg")
    vbx = [float(v) for v in vb.split()]
    W = 54.0
    H = W * vbx[3] / vbx[2]
    x, y = C - W / 2, C - 25.6 - H
    art.append(f'<svg x="{x:.3f}" y="{y:.3f}" width="{W}" height="{H:.3f}" viewBox="{vb}" overflow="visible">{body}</svg>')

    # ---------- below the hole: script, version, install disc ----------
    art.append(f'<text class="script" x="60" y="{C + 31.2}" font-size="8.2" fill="#ffe7b0" text-anchor="middle" '
               f'filter="url(#gGold)">The Midnight Special</text>')
    vcap = 3.9
    art.append(f'<text class="monoton" x="60" y="{C + 40.9}" font-size="{vcap / CAP_MONOTON:.3f}" fill="#d8ebff" '
               f'text-anchor="middle" letter-spacing="0.25" word-spacing="1.4" filter="url(#gBlue)">VERSION 2.32.0</text>')
    icap = 2.3
    art.append(f'<text class="mono b" x="60" y="{C + 45.6}" font-size="{icap / CAP_MONO:.3f}" fill="{CREAM}" '
               f'text-anchor="middle" letter-spacing="0.9">INSTALL DISC</text>')

    fonts = f"""
  @font-face {{ font-family: Monoton; src: url("file://{FONTS}/Monoton-Regular.ttf"); }}
  @font-face {{ font-family: Yellowtail; src: url("file://{FONTS}/Yellowtail-Regular.ttf"); }}
  @font-face {{ font-family: JBMono; src: url("file://{FONTS}/JetBrainsMono.ttf"); font-weight: 100 800; }}"""

    filters = "".join([
        glow_filter("gRed", RED, RED, 0.35, 1.4, 0.95),
        glow_filter("gGold", GOLD_L, GOLD, 0.4, 1.6, 0.9),
        glow_filter("gBlue", BLUE, BLUE, 0.3, 1.2, 0.85),
        glow_filter("gGoldSoft", GOLD_L, GOLD, 0.3, 1.0, 0.7),
        glow_filter("gGoldRing", GOLD_L, GOLD, 0.3, 1.0, 0.9),
        glow_filter("gGreenRing", GREEN_G, GREEN, 0.3, 1.1, 1.0),
        glow_filter("gBlueRing", BLUE, NAVY, 0.25, 0.8, 0.8),
    ])

    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Neon Sign Disc</title>
<style>{fonts}
  html, body {{ margin: 0; padding: 0; background: #fff; }}
  svg.label {{ display: block; width: 2835px; height: 2835px; }}
  .monoton {{ font-family: Monoton; }}
  .script {{ font-family: Yellowtail; }}
  .mono {{ font-family: JBMono; font-weight: 600; }}
  .mono.b {{ font-weight: 700; }}
</style></head>
<body>
<svg class="label" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="2835" height="2835">
  <defs>{filters}
    <clipPath id="disc"><circle cx="60" cy="60" r="59"/></clipPath>
    <radialGradient id="bg" cx="60" cy="60" r="59" gradientUnits="userSpaceOnUse">
      <stop offset="0.35" stop-color="#05070b"/>
      <stop offset="0.75" stop-color="#030406"/>
      <stop offset="1" stop-color="#000"/>
    </radialGradient>
    {"".join(paths)}
  </defs>
  <rect width="120" height="120" fill="#fff"/>
  <g clip-path="url(#disc)">
    <circle cx="60" cy="60" r="59" fill="url(#bg)"/>
    {chr(10).join("    " + a for a in art)}
  </g>
  <circle cx="60" cy="60" r="20.5" fill="#fff"/>
</svg>
</body></html>
"""
    (HERE / "label.html").write_text(html)
    print("wrote", HERE / "label.html")


if __name__ == "__main__":
    build()
