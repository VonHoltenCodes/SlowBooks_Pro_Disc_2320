"""Light tests for the disc builder: no network, no ISO.

python3 -m pytest disc/test_build_disc.py
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_disc as B
import guides as G

TAG = "v2.32.0"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ------------------------------------------------------------ checksums


def test_parse_sums_both_forms():
    a, b = "a" * 64, "B" * 64
    sums = B.parse_sums(f"{a}  one.exe\n{b} *two.zip\n\n")
    assert sums == {"one.exe": a, "two.zip": b.lower()}


def test_parse_sums_rejects_garbage():
    with pytest.raises(B.BuildError):
        B.parse_sums("not-a-hash  file.exe\n")


def test_verify_accepts_matching(tmp_path):
    f = tmp_path / "one.exe"
    f.write_bytes(b"installer")
    assert B.verify_assets({"one.exe": f}, {"one.exe": _sha(b"installer")}) == {
        "one.exe": _sha(b"installer")
    }


def test_verify_refuses_mismatch(tmp_path):
    f = tmp_path / "one.exe"
    f.write_bytes(b"tampered")
    with pytest.raises(B.BuildError, match="REFUSING"):
        B.verify_assets({"one.exe": f}, {"one.exe": _sha(b"installer")})
    assert (
        not f.exists() and (tmp_path / "one.exe.bad").exists()
    )  # the next run downloads it fresh


def test_verify_refuses_missing_sum(tmp_path):
    f = tmp_path / "one.exe"
    f.write_bytes(b"installer")
    with pytest.raises(B.BuildError, match="no checksum"):
        B.verify_assets({"one.exe": f}, {"other.exe": _sha(b"installer")})


def test_build_stops_before_layout_on_bad_sum(tmp_path, monkeypatch):
    """A bad download must stop the build before anything is laid out."""
    cache = tmp_path / "cache" / TAG
    cache.mkdir(parents=True)
    for folder, (names, sums_name) in B.ASSETS.items():
        lines = []
        for n in names:
            (cache / n).write_bytes(b"real " + n.encode())
            lines.append(f"{_sha(b'real ' + n.encode())}  {n}")
        (cache / sums_name).write_text("\n".join(lines) + "\n")
    (cache / "SlowBooksPro-Setup-x64.exe").write_bytes(b"swapped")

    def offline(url, dest, always=False):
        if always:
            raise B.BuildError("offline")
        return dest

    monkeypatch.setattr(B, "download", offline)
    rc = B.main(
        [
            "--tag",
            TAG,
            "--out",
            str(tmp_path / "out"),
            "--cache",
            str(tmp_path / "cache"),
            "--no-launcher",
        ]
    )
    assert rc == 1
    assert not (tmp_path / "out" / "tree").exists()


# -------------------------------------------------------- link rewriter

PAGES = {
    "INSTALL.md": "install.html",
    "docs/banking.md": "banking.html",
    "docs/server-edition.md": "server-edition.html",
}
MEDIA = {
    "screenshots/a.png": "media/screenshots/a.png",
    "docs/img/hare mark.png": "media/docs/img/hare mark.png",
}
FILES = {
    "INSTALL.md",
    "SECURITY.md",
    "docs/banking.md",
    "docs/server-edition.md",
    "docs/todo.md",
    "cloudflare/README.md",
}


def rw(url, source="docs/features.md"):
    return G.rewrite_link(url, source, PAGES, MEDIA, FILES, TAG)


def test_link_between_guides_is_relative():
    assert rw("banking.md") == G.LinkResult("banking.html", "guide")
    assert (
        rw("banking.md#pre-printed-deposit-slips").url
        == "banking.html#pre-printed-deposit-slips"
    )
    assert rw("../INSTALL.md#upgrading").url == "install.html#upgrading"


def test_link_from_repo_root_doc():
    assert (
        rw("docs/server-edition.md", source="INSTALL.md").url == "server-edition.html"
    )


def test_docs_prefixed_link_inside_docs():
    # Written from inside docs/ but meaning the repo path.
    assert rw("docs/server-edition.md").url == "server-edition.html"


def test_anchor_stays():
    assert rw("#quickbooks-desktop--iif-interoperability") == G.LinkResult(
        "#quickbooks-desktop--iif-interoperability", "anchor"
    )


def test_picture_is_copied_path():
    assert rw("../screenshots/a.png") == G.LinkResult(
        "media/screenshots/a.png", "media"
    )
    assert rw("img/hare%20mark.png").url == "media/docs/img/hare%20mark.png"


def test_outside_docs_goes_to_repo_at_tag():
    r = rw("../SECURITY.md")
    assert r.kind == "external"
    assert (
        r.url
        == f"https://github.com/VonHoltenCodes/SlowBooks-Pro-2026/blob/{TAG}/SECURITY.md"
    )
    assert rw("todo.md").url.endswith(f"/blob/{TAG}/docs/todo.md")
    assert rw("../cloudflare/").url.endswith(f"/tree/{TAG}/cloudflare")


def test_web_links_stay_and_are_external():
    r = rw("https://www.slowbookspro.com")
    assert r == G.LinkResult("https://www.slowbookspro.com", "external")


def test_gh_slug_matches_github():
    assert (
        G.gh_slug("Option 2: Native Install (Linux)") == "option-2-native-install-linux"
    )
    assert (
        G.gh_slug("QuickBooks Desktop & IIF interoperability")
        == "quickbooks-desktop--iif-interoperability"
    )


def test_render_marks_external_and_drops_web_pictures(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "x.md").write_text(
        "# X \u2014 SlowBooks Pro 2026\n\n[bank](banking.md) [site](https://www.slowbookspro.com) "
        "![badge](https://img.example.com/b.svg)\n\n<script>alert(1)</script>\n\n## Option 2: Native Install (Linux)\n"
    )
    g = G.Guide("docs/x.md", "x")
    G.render_guide(g, tmp_path, {"docs/banking.md": "banking.html"}, {}, set(), TAG)
    assert g.title == "X"
    assert 'href="banking.html"' in g.body
    assert (
        'class="ext" href="https://www.slowbookspro.com">site</a><span class="net">'
        in g.body
    )
    assert "<img" not in g.body and "img.example.com" in g.body
    assert "<script" not in g.body and "alert(1)" not in g.body
    assert "option-2-native-install-linux" in g.ids


def test_render_strips_everything_that_could_load_or_run(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "x.md").write_text(
        "# X\n\n<style>body{background:url(https://e.example/a.png)}</style>\n\n"
        '<p onclick="go()" style="background:url(https://e.example/b.png)">hi</p>\n\n'
        '<video poster="https://e.example/p.png"><source src="https://e.example/v.mp4"></video>\n\n'
        '<img src="a.png" srcset="https://e.example/a2.png 2x" alt="a">\n\n'
        "| a |\n|:-:|\n| 1 |\n"
    )
    g = G.Guide("docs/x.md", "x")
    G.render_guide(g, tmp_path, {}, {"docs/a.png": "media/docs/a.png"}, set(), TAG)
    assert "e.example" not in g.body
    assert "onclick" not in g.body and "srcset" not in g.body and "<video" not in g.body
    assert ">hi</p>" in g.body
    assert "text-align: center" in g.body  # table alignment survives


def test_media_reads_only_inside_the_repo(tmp_path):
    src = tmp_path / "repo"
    (src / "docs").mkdir(parents=True)
    (src / "shots").mkdir()
    (src / "shots" / "a.png").write_bytes(b"png")
    (tmp_path / "outside.png").write_bytes(b"png")
    (src / "docs" / "x.md").write_text(
        f"# X\n\n![a](/shots/a.png) ![b](../../outside.png) ![c]({tmp_path / 'outside.png'})\n"
    )
    media = G.media_for([G.Guide("docs/x.md", "x")], src)
    assert media == {"shots/a.png": "media/shots/a.png"}


# --------------------------------------------------------------- layout


@pytest.fixture
def fake_repo(tmp_path):
    src = tmp_path / "src"
    (src / "docs" / "img").mkdir(parents=True)
    (src / "screenshots").mkdir()
    (src / "INSTALL.md").write_text(
        "# Installation Guide\n\n## Option 2: Native Install (Linux)\n\nSee [banking](docs/banking.md).\n"
    )
    (src / "docs" / "banking.md").write_text(
        "# Banking\n\n![shot](../screenshots/a.png)\n\n[todo](todo.md)\n"
    )
    (src / "docs" / "features.md").write_text(
        "# Features\n\n[install](../INSTALL.md#option-2-native-install-linux)\n"
    )
    (src / "docs" / "todo.md").write_text("# TODO\n")
    (src / "screenshots" / "a.png").write_bytes(b"\x89PNG fake")
    (src / "LICENSE").write_text("license text\n")
    subprocess.run(["git", "init", "-q"], cwd=src, check=True)
    subprocess.run(["git", "add", "-A"], cwd=src, check=True)
    return src


def test_guides_layout(fake_repo, tmp_path):
    out = tmp_path / "Guides"
    gl = B.build_guides(fake_repo, out, TAG, "2.32.0")
    names = {g.page for g in gl}
    assert names == {
        "install.html",
        "banking.html",
        "features.html",
    }  # todo.md is left off
    for f in (
        "index.html",
        "assets/guide.css",
        "assets/lockup.svg",
        "assets/fonts/Monoton-Regular.ttf",
        "assets/fonts/OFL-Monoton.txt",
        "media/screenshots/a.png",
    ):
        assert (out / f).is_file(), f
    banking = (out / "banking.html").read_text()
    assert 'src="media/screenshots/a.png"' in banking
    assert f"/blob/{TAG}/docs/todo.md" in banking
    assert 'href="../Start%20Here.html"' in banking
    index = (out / "index.html").read_text()
    assert index.index("install.html") < index.index("banking.html")
    for page in out.glob("*.html"):
        text = page.read_text()
        assert "http://" not in text.replace("http://localhost", "")
        assert 'src="http' not in text and "<script" not in text


def test_start_here_and_readme(tmp_path):
    B.write_start_here(
        tmp_path,
        "2.32.0",
        "December 1, 2026",
        "SlowBooks-Pro-2.32.0-source.tar.gz",
        True,
        {"install.html", "features.html"},
    )
    page = (tmp_path / "Start Here.html").read_text()
    for needle in (
        "Windows",
        "macOS",
        "Linux",
        "SlowBooksPro.exe",
        "Windows\\SlowBooksPro-Setup-x64.exe",
        "SlowBooksPro-macos-arm64.dmg",
        "Guides/index.html",
        "December 1, 2026",
        "checks for a newer version",
        "free and source-available",
    ):
        assert needle in page, needle
    assert "open source" not in page.lower() and "\u2014" not in page
    B.write_start_here(
        tmp_path, "2.32.0", "December 1, 2026", "x-source.tar.gz", False, set()
    )
    assert (
        "SlowBooksPro.exe</span> at the top"
        not in (tmp_path / "Start Here.html").read_text()
    )
    for launcher in (True, False):
        text = B.readme_text(
            "2.32.0", "December 1, 2026", "SlowBooks-Pro-2.32.0-source.tar.gz", launcher
        )
        lines = text.split("\r\n")[:-1]
        assert len(lines) == 15
        text.encode("ascii")
        assert max(len(line) for line in lines) <= 78


def test_disc_sums_cover_everything_but_themselves(tmp_path):
    (tmp_path / "Windows").mkdir()
    (tmp_path / "Windows" / "a.exe").write_bytes(b"a")
    (tmp_path / "Start Here.html").write_text("x")
    (tmp_path / "SHA256SUMS.txt").write_text("old")
    assert B.write_disc_sums(tmp_path) == 2
    rows = (tmp_path / "SHA256SUMS.txt").read_text().splitlines()
    assert rows == sorted(rows, key=lambda r: r.split("  ", 1)[1]) or len(rows) == 2
    assert {r.split("  ", 1)[1] for r in rows} == {"Windows/a.exe", "Start Here.html"}
    assert f"{_sha(b'a')}  Windows/a.exe" in rows


def test_correction_replaces_the_one_sentence():
    wrong, right = G.CORRECTIONS["docs/support.md"][0]
    assert G.correct("docs/support.md", f"a ({wrong} b") == f"a ({right} b"
    assert G.correct("docs/banking.md", wrong) == wrong


def test_correction_refuses_a_guide_without_its_sentence():
    with pytest.raises(ValueError):
        G.correct("docs/support.md", "nothing to correct here")
