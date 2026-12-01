#!/usr/bin/env python3
"""Check the links of the pages inside a built disc image.

    python3 disc/check_links.py path/to/SlowBooks_Pro_2.32.0.iso

Reads the image with isoinfo (Rock Ridge and Joliet names both), takes
every .html, .css and .svg file out of it, and checks that each relative link and
picture resolves to a file on the disc, that each #anchor exists in the page
it points to, and that nothing on the pages would load from the network.
Exits 1 and lists the problems if anything is off.
"""

from __future__ import annotations

import posixpath
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

HREF = re.compile(r"""\b(href|src|poster)\s*=\s*"([^"]*)\"""", re.IGNORECASE)
SRCSET = re.compile(r"""\bsrcset\s*=\s*"([^"]*)\"""", re.IGNORECASE)
CSS_URL = re.compile(r"""url\(\s*["']?([^"')]+)""")
IDS = re.compile(r"""\bid="([^"]+)\"""")


def isoinfo(*args: str) -> bytes:
    return subprocess.run(["isoinfo", *args], check=True, capture_output=True).stdout


def listing(iso: str, mode: str) -> set[str]:
    out = isoinfo(mode, "-f", "-i", iso).decode("utf-8")
    return {line.strip().lstrip("/") for line in out.splitlines() if line.strip()}


def check(iso: str) -> list[str]:
    problems: list[str] = []
    rr = listing(iso, "-R")
    joliet = listing(iso, "-J")
    for name in (
        "Start Here.html",
        "README.txt",
        "SHA256SUMS.txt",
        "LICENSE.txt",
        "Guides/index.html",
    ):
        if name not in rr:
            problems.append(f"missing from the Rock Ridge names: {name}")
        if name not in joliet:
            problems.append(f"missing from the Joliet names: {name}")
    dirs = {posixpath.dirname(p) for p in rr} | {""}
    for p in list(dirs):
        while p:
            p = posixpath.dirname(p)
            dirs.add(p)
    files = rr

    pages: dict[str, str] = {}
    for path in sorted(p for p in files if p.endswith((".html", ".css", ".svg"))):
        pages[path] = isoinfo("-R", "-x", "/" + path, "-i", iso).decode("utf-8")
    ids = {p: set(IDS.findall(t)) for p, t in pages.items() if p.endswith(".html")}

    for path, text in pages.items():
        base = posixpath.dirname(path)
        refs = [(a.lower(), u) for a, u in HREF.findall(text)]
        refs = [(a if a != "poster" else "src", u) for a, u in refs]
        refs += [("src", u) for u in CSS_URL.findall(text)]
        for srcset in SRCSET.findall(text):
            refs += [("src", c.split()[0]) for c in srcset.split(",") if c.strip()]
        for attr, url in refs:
            url = url.replace("&amp;", "&")
            parts = urlsplit(url)
            if parts.scheme == "data":
                continue  # inline data, not a network load
            if parts.scheme or url.startswith("//"):
                if (
                    attr == "src"
                    or path.endswith((".css", ".svg"))
                    or 'rel="stylesheet"' in url
                ):
                    problems.append(f"{path}: loads from the network: {url}")
                elif parts.scheme not in ("https", "http", "mailto"):
                    problems.append(f"{path}: odd link: {url}")
                continue
            target = (
                path
                if not parts.path
                else posixpath.normpath(posixpath.join(base, unquote(parts.path)))
            )
            if target.startswith(".."):
                problems.append(f"{path}: link leaves the disc: {url}")
                continue
            if target not in files and target.rstrip("/") not in dirs:
                problems.append(f"{path}: broken link: {url}")
                continue
            if (
                parts.fragment
                and target in ids
                and unquote(parts.fragment) not in ids[target]
            ):
                problems.append(f"{path}: no #{parts.fragment} in {target}")
        if re.search(r"<link[^>]+href=\"https?:", text) or re.search(
            r"<script[^>]+src=", text
        ):
            problems.append(f"{path}: loads a stylesheet or script from elsewhere")
    return problems


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    problems = check(sys.argv[1])
    for p in problems:
        print(p)
    print(f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
