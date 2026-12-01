#!/usr/bin/env python3
"""Build the SlowBooks Pro install disc image.

    python3 disc/build_disc.py --tag v2.32.0

Downloads the released files for the tag, checks each one against the
release's own SHA256SUMS files (and refuses to go on if any is missing or
wrong), takes the source at the tag, renders the guides, lays out the disc,
writes SHA256SUMS.txt and makes the ISO. Run it with no internet a second
time and it builds from what it already downloaded.

See disc/README.md for the details and for burning.
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import hashlib
import html
import http.client
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LAUNCHER_BUILD = ROOT / "launcher" / "build"  # what `make -C launcher` writes
sys.path.insert(0, str(HERE))

import guides as G  # noqa: E402  (after the sys.path line above)
import isodates  # noqa: E402

REPO = "VonHoltenCodes/SlowBooks-Pro-2026"
CLONE_URL = f"https://github.com/{REPO}.git"
DOWNLOAD_URL = f"https://github.com/{REPO}/releases/download/{{tag}}/{{name}}"
DEFAULT_TAG = "v2.32.0"
VOLUME_LABEL = "SLOWBOOKS_2320"
PUBLISHER = "SlowBooks Pro"

# Released files, by the folder they go in, and the sums file that covers them.
ASSETS = {
    "Windows": (
        ["SlowBooksPro-Setup-x64.exe", "SlowBooksPro-windows-x64.zip"],
        "SHA256SUMS.windows",
    ),
    "macOS": (["SlowBooksPro-macos-arm64.dmg"], "SHA256SUMS.macos"),
}

# A 700 MB (80 minute) CD-R holds 360,000 sectors of 2048 bytes.
CD_LIMIT = 360_000 * 2048

# The release date of the final tag. Other tags show their commit date.
RELEASE_DATES = {"v2.32.0": "2026-12-01"}

TEMPLATES = HERE / "templates"


class BuildError(Exception):
    pass


def say(msg: str = "") -> None:
    print(msg, flush=True)


def loud(msg: str) -> None:
    bar = "!" * 72
    print(f"\n{bar}\n{msg}\n{bar}\n", file=sys.stderr, flush=True)


# --------------------------------------------------------------------- sums


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_sums(text: str) -> dict[str, str]:
    """Read a sha256sum-style file: "<64 hex>  <name>" or "<64 hex> *<name>"."""
    out: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            raise BuildError(f"cannot read checksum line: {line!r}")
        digest, name = parts
        digest = digest.lower()
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise BuildError(f"not a SHA-256 checksum: {line!r}")
        name = name.lstrip("*").strip()
        if name in out and out[name] != digest:
            raise BuildError(f"two different checksums for {name}")
        out[name] = digest
    return out


def verify_assets(files: dict[str, Path], sums: dict[str, str]) -> dict[str, str]:
    """Check every file against its published sum. Raise on any problem."""
    problems = []
    verified = {}
    for name, path in sorted(files.items()):
        want = sums.get(name)
        if want is None:
            problems.append(f"{name}: the release publishes no checksum for it")
            continue
        got = sha256_file(path)
        if got != want:
            # Set the bad copy aside so the next run downloads it fresh.
            bad = path.with_name(path.name + ".bad")
            try:
                path.replace(bad)
                note = f"\n    set aside as {bad.name}; run again to download it fresh"
            except OSError:
                note = f"\n    delete {path} and run again to download it fresh"
            problems.append(
                f"{name}: checksum mismatch\n    published {want}\n    downloaded {got}{note}"
            )
            continue
        verified[name] = got
    if problems:
        raise BuildError(
            "REFUSING TO BUILD. The released files do not check out:\n  "
            + "\n  ".join(problems)
        )
    return verified


# ----------------------------------------------------------------- download


def download(url: str, dest: Path, always: bool = False) -> Path:
    """Fetch url to dest, resuming a partial download. Kept files are reused."""
    if dest.exists() and not always:
        say(f"  cached  {dest.name}")
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    if always and part.exists():
        part.unlink()
    have = part.stat().st_size if part.exists() else 0
    req = urllib.request.Request(url, headers={"User-Agent": "slowbooks-disc-builder"})
    if have:
        req.add_header("Range", f"bytes={have}-")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            if have and resp.status != 206:
                have = 0  # the server sent the whole file; start over
            mode = "ab" if have else "wb"
            total = resp.headers.get("Content-Length")
            say(
                f"  get     {dest.name}"
                + (f" ({int(total) + have:,} bytes)" if total else "")
            )
            with open(part, mode) as fh:
                shutil.copyfileobj(resp, fh, 1 << 20)
    except urllib.error.HTTPError as e:
        if e.code == 416 and have:
            pass  # already complete
        else:
            raise BuildError(f"download failed: {url}: HTTP {e.code}") from e
    except urllib.error.URLError as e:
        raise BuildError(f"download failed: {url}: {e.reason}") from e
    except (OSError, http.client.HTTPException) as e:
        raise BuildError(f"download failed: {url}: {e}; run again to resume it") from e
    part.replace(dest)
    return dest


def fetch_release(
    tag: str, cache: Path
) -> tuple[dict[str, Path], dict[str, dict[str, str]]]:
    files: dict[str, Path] = {}
    sums_by_folder: dict[str, dict[str, str]] = {}
    for folder, (names, sums_name) in ASSETS.items():
        sums_path = cache / sums_name
        try:
            download(
                DOWNLOAD_URL.format(tag=tag, name=sums_name), sums_path, always=True
            )
        except BuildError:
            if not sums_path.exists():
                raise
            say(f"  offline: using the cached {sums_name}")
        sums_by_folder[folder] = parse_sums(sums_path.read_text(encoding="utf-8"))
        for name in names:
            files[name] = download(
                DOWNLOAD_URL.format(tag=tag, name=name), cache / name
            )
    return files, sums_by_folder


# ------------------------------------------------------------------- source


def git(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def fetch_source(tag: str, cache: Path) -> tuple[Path, str, int]:
    """Shallow clone at the tag. Returns (checkout, commit, commit time)."""
    src = cache / "src"
    if not (src / ".git").exists():
        say(f"  clone   {CLONE_URL} at {tag}")
        subprocess.run(
            [
                "git",
                "-c",
                "advice.detachedHead=false",
                "clone",
                "-q",
                "--depth",
                "1",
                "--branch",
                tag,
                CLONE_URL,
                str(src),
            ],
            check=True,
        )
    else:
        say("  cached  source checkout")
    commit = git("rev-parse", "HEAD", cwd=src)
    tagged = git("rev-parse", f"refs/tags/{tag}^{{commit}}", cwd=src)
    if commit != tagged:
        raise BuildError(f"the checkout is at {commit}, but {tag} is {tagged}")
    if git("status", "--porcelain", cwd=src):
        raise BuildError(
            f"the source checkout in {src} has local changes; delete it and build again"
        )
    when = int(git("log", "-1", "--format=%ct", cwd=src))
    return src, commit, when


def make_tarball(src: Path, prefix: str, dest: Path) -> str:
    """git archive of HEAD, gzipped with no name or time in the header."""
    tar = subprocess.run(
        ["git", "archive", "--format=tar", f"--prefix={prefix}/", "HEAD"],
        cwd=src,
        check=True,
        capture_output=True,
    ).stdout
    with open(dest, "wb") as raw, gzip.GzipFile(
        filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9
    ) as gz:
        gz.write(tar)
    return sha256_file(dest)


# ------------------------------------------------------------------- guides


def build_guides(src: Path, out: Path, tag: str, version: str) -> list[G.Guide]:
    guides = G.find_guides(src)
    pages = {g.source: g.page for g in guides}
    media = G.media_for(guides, src)
    repo_files = set(git("ls-files", cwd=src).splitlines())
    frame = Template((TEMPLATES / "guide.html").read_text(encoding="utf-8"))
    footer = (
        f"From the SlowBooks Pro source at {html.escape(tag)}. "
        "Links marked (internet) open a web page and need a connection; everything else is on this disc."
    )
    out.mkdir(parents=True, exist_ok=True)
    for g in guides:
        G.render_guide(g, src, pages, media, repo_files, tag)
    for g in guides:
        page = frame.substitute(
            title=html.escape(g.title), version=version, body=g.body, footer=footer
        )
        (out / g.page).write_text(page, encoding="utf-8")

    # The index
    parts = [
        '<p class="sign" aria-hidden="true">The Midnight Special</p>',
        f"<h1>SlowBooks Pro {version} guides</h1>",
        '<p class="lede">Every guide for this version, on the disc. They open in any web browser '
        "with no internet. Start with the Installation Guide.</p>",
    ]
    for key, label, items in G.group_guides(guides):
        parts.append(f'<section class="group" aria-labelledby="g-{key}">')
        parts.append(f'<h2 id="g-{key}">{html.escape(label)}</h2>')
        parts.append('<ul class="guides">')
        for g in items:
            parts.append(
                f'<li><a href="{g.page}">{html.escape(g.title)}'
                f'<span class="file">{html.escape(g.source)}</span></a></li>'
            )
        parts.append("</ul></section>")
    index = frame.substitute(
        title="All guides", version=version, body="\n".join(parts), footer=footer
    )
    (out / "index.html").write_text(index, encoding="utf-8")

    # Pictures, the stylesheet, the logo and the fonts with their licenses.
    for repo_path, dest in media.items():
        target = out / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / repo_path, target)
    assets = out / "assets"
    (assets / "fonts").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(TEMPLATES / "guide.css", assets / "guide.css")
    shutil.copyfile(
        ROOT / "assets" / "lockup-reversed-no-keyline.svg", assets / "lockup.svg"
    )
    for name in (
        "Monoton-Regular.ttf",
        "OFL-Monoton.txt",
        "Yellowtail-Regular.ttf",
        "LICENSE-Yellowtail.txt",
        "JetBrainsMono.ttf",
        "OFL-JetBrainsMono.txt",
    ):
        shutil.copyfile(ROOT / "tools" / "fonts" / name, assets / "fonts" / name)
    return guides


# ------------------------------------------------------------- disc pages


def long_date(day: dt.date) -> str:
    return f"{day:%B} {day.day}, {day.year}"


def windows_body(has_launcher: bool) -> str:
    setup = '<span class="file">Windows\\SlowBooksPro-Setup-x64.exe</span>'
    if has_launcher:
        first = (
            '  <p>Double-click <span class="file">SlowBooksPro.exe</span> at the top of the disc, '
            "or say yes when Windows offers to run it as the disc goes in. "
            f"It runs the installer straight from the disc. You can also double-click {setup} yourself.</p>\n"
        )
    else:
        first = (
            '  <p>Open the <a href="Windows/">Windows</a> folder on this disc and double-click '
            '<span class="file">SlowBooksPro-Setup-x64.exe</span>, then follow the steps on screen.</p>\n'
        )
    return (
        first + "  <p>For 64-bit Windows. The installer is signed. The same folder has "
        '<span class="file">SlowBooksPro-windows-x64.zip</span>, a portable copy that needs no install.</p>\n'
        '  <p class="note">The app window uses Microsoft\'s WebView2 runtime, which Windows 11 and most '
        "Windows 10 computers already have. If it is missing, the installer gets it from Microsoft, "
        "which needs the internet for that step.</p>"
    )


EXTRA_GUIDES = [
    ("features", "Features"),
    ("migrate-from-quickbooks", "Moving from QuickBooks"),
    ("server-edition", "Server Edition, for an office"),
]


def write_start_here(
    tree: Path,
    version: str,
    date_text: str,
    tarball: str,
    has_launcher: bool,
    pages: set[str],
) -> None:
    extra = "\n".join(
        f'      <li><a href="Guides/{slug}.html">{html.escape(label)}</a></li>'
        for slug, label in EXTRA_GUIDES
        if f"{slug}.html" in pages
    )
    page = Template(
        (TEMPLATES / "start_here.html").read_text(encoding="utf-8")
    ).substitute(
        version=html.escape(version),
        date_long=html.escape(date_text),
        windows_body=windows_body(has_launcher),
        dmg=ASSETS["macOS"][0][0],
        tarball=html.escape(tarball),
        tardir=html.escape(tarball.removesuffix("-source.tar.gz")),
        extra_guides=extra,
    )
    (tree / "Start Here.html").write_text(page, encoding="utf-8")


def readme_text(version: str, date_text: str, tarball: str, has_launcher: bool) -> str:
    win = (
        "Windows: double-click SlowBooksPro.exe, or Windows\\SlowBooksPro-Setup-x64.exe."
        if has_launcher
        else "Windows: open the Windows folder, run SlowBooksPro-Setup-x64.exe."
    )
    lines = [
        f"SlowBooks Pro {version} - Install Disc - {date_text}",
        "Free and source-available accounting that runs on your own computer.",
        "",
        'Open "Start Here.html" in a web browser for the full instructions.',
        "",
        win,
        "macOS:   open the macOS folder, open the .dmg, drag SlowBooks Pro to",
        "         Applications. For Macs with Apple silicon.",
        f"Linux:   the Linux folder has the source ({tarball})",
        "         and the install guide.",
        "Guides:  Guides\\index.html opens every guide, no internet needed.",
        "",
        "SHA256SUMS.txt lists a checksum for every file on this disc.",
        "LICENSE.txt is the license. Once installed, SlowBooks Pro checks for",
        "a newer version and tells you when there is one.  slowbookspro.com",
    ]
    text = "\r\n".join(lines) + "\r\n"
    text.encode("ascii")  # plain ASCII only
    assert len(lines) == 15
    return text


def default_autorun(version: str) -> str:
    return (
        "[autorun]\r\n"
        "open=SlowBooksPro.exe\r\n"
        "icon=disc.ico\r\n"
        f"label=SlowBooks Pro {version}\r\n"
        "action=Install SlowBooks Pro\r\n"
    )


def write_disc_sums(tree: Path) -> int:
    rows = []
    for path in sorted(p for p in tree.rglob("*") if p.is_file()):
        rel = path.relative_to(tree).as_posix()
        if rel == "SHA256SUMS.txt":
            continue
        rows.append(f"{sha256_file(path)}  {rel}")
    (tree / "SHA256SUMS.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return len(rows)


def set_times(tree: Path, epoch: int) -> None:
    for p in sorted(tree.rglob("*"), reverse=True):
        os.utime(p, (epoch, epoch), follow_symlinks=False)
    os.utime(tree, (epoch, epoch))


def make_iso(
    tree: Path, iso: Path, version: str, epoch: int, has_launcher: bool
) -> None:
    # Small files the launcher needs go first on the disc, so it starts fast.
    sort_file = iso.with_suffix(".sort")
    weights = [
        "autorun.inf",
        "disc.ico",
        "SlowBooksPro.exe",
        "Start Here.html",
        "README.txt",
    ]
    sort_file.write_text(
        "".join(
            f"{tree / n} {100 - i}\n"
            for i, n in enumerate(weights)
            if (tree / n).exists()
        ),
        encoding="utf-8",
    )
    cmd = [
        "nice", "-n", "10",
        "genisoimage", "-quiet",
        "-o", str(iso),
        "-iso-level", "3",
        "-J", "-joliet-long",
        "-r",
        "-V", VOLUME_LABEL,
        "-volset", VOLUME_LABEL,
        "-publisher", PUBLISHER,
        "-p", PUBLISHER,
        "-A", f"SlowBooks Pro {version} Install Disc",
        "-sysid", "",
        "-input-charset", "utf-8",
        "-sort", str(sort_file),
        str(tree),
    ]  # fmt: skip
    subprocess.run(cmd, check=True)
    sort_file.unlink()
    isodates.pin_dates(str(iso), epoch)


# --------------------------------------------------------------------- main


def build(args: argparse.Namespace) -> Path:
    tag = args.tag
    version = tag.removeprefix("v")
    out = Path(args.out).resolve()
    cache = Path(args.cache).resolve() / tag
    tree = out / "tree"

    launcher = (
        Path(args.launcher) if args.launcher else LAUNCHER_BUILD / "SlowBooksPro.exe"
    )
    icon = Path(args.icon) if args.icon else LAUNCHER_BUILD / "disc.ico"
    autorun = Path(args.autorun) if args.autorun else ROOT / "launcher" / "autorun.inf"
    if args.launcher and not launcher.is_file():
        raise BuildError(f"--launcher {launcher} does not exist")
    if args.icon and not icon.is_file():
        raise BuildError(f"--icon {icon} does not exist")
    has_launcher = (not args.no_launcher) and launcher.is_file()
    if has_launcher and not icon.is_file():
        raise BuildError(
            f"the launcher is there but its icon is not: {icon} (pass --icon)"
        )

    say(f"SlowBooks Pro disc for {tag}")
    say("1. Released files")
    files, sums_by_folder = fetch_release(tag, cache)
    verified: dict[str, str] = {}
    for folder, (names, _) in ASSETS.items():
        verified.update(
            verify_assets({n: files[n] for n in names}, sums_by_folder[folder])
        )
    for name, digest in verified.items():
        say(f"  OK      {name}  {digest}")

    say("2. Source")
    src, commit, epoch = fetch_source(tag, cache)
    say(f"  {tag} is commit {commit}")

    if args.release_date:
        day = dt.date.fromisoformat(args.release_date)
    elif tag in RELEASE_DATES:
        day = dt.date.fromisoformat(RELEASE_DATES[tag])
    else:
        day = dt.datetime.fromtimestamp(epoch, dt.timezone.utc).date()
    date_text = long_date(day)

    say("3. Disc tree")
    if tree.exists():
        shutil.rmtree(tree)
    tree.mkdir(parents=True)
    for folder, (names, sums_name) in ASSETS.items():
        (tree / folder).mkdir()
        for name in names:
            shutil.copyfile(files[name], tree / folder / name)
            if sha256_file(tree / folder / name) != verified[name]:
                raise BuildError(f"copy of {name} does not match")
        shutil.copyfile(cache / sums_name, tree / folder / sums_name)

    tar_name = f"SlowBooks-Pro-{version}-source.tar.gz"
    (tree / "Linux").mkdir()
    tar_sha = make_tarball(src, f"SlowBooks-Pro-{version}", tree / "Linux" / tar_name)
    shutil.copyfile(src / "INSTALL.md", tree / "Linux" / "INSTALL.md")
    (tree / "Linux" / "SOURCE.txt").write_text(
        f"SlowBooks Pro {version}, source\n\n"
        f"{tar_name} is the source of SlowBooks Pro at the tag {tag},\n"
        f"commit {commit}, made with git archive and gzip.\n\n"
        f"SHA-256: {tar_sha}\n\n"
        'Install steps: INSTALL.md in this folder, "Option 2: Native Install (Linux)",\n'
        "or ../Guides/install.html in a web browser. Unpack it with:\n\n"
        f"    tar xzf {tar_name}\n",
        encoding="utf-8",
    )
    say(f"  source  {tar_name}  {tar_sha}")

    shutil.copyfile(src / "LICENSE", tree / "LICENSE.txt")

    say("4. Guides")
    guide_list = build_guides(src, tree / "Guides", tag, version)
    say(f"  {len(guide_list)} guides")

    say("5. Start Here, README, launcher")
    pages = {g.page for g in guide_list}
    write_start_here(tree, version, date_text, tar_name, has_launcher, pages)
    (tree / "README.txt").write_bytes(
        readme_text(version, date_text, tar_name, has_launcher).encode("ascii")
    )
    if has_launcher:
        shutil.copyfile(launcher, tree / "SlowBooksPro.exe")
        shutil.copyfile(icon, tree / "disc.ico")
        if autorun.is_file():
            text = autorun.read_bytes().decode("ascii")
        else:
            text = default_autorun(version)
        # Windows reads autorun.inf with CRLF line endings, whatever the checkout did.
        text = "\r\n".join(text.replace("\r\n", "\n").split("\n"))
        (tree / "autorun.inf").write_bytes(text.encode("ascii"))
        say(f"  launcher {launcher}")
    else:
        loud(
            "NO LAUNCHER. This disc has no SlowBooksPro.exe and no autorun.inf.\n"
            "Windows users will have to open the Windows folder themselves.\n"
            "Build the launcher (launcher/) or pass --launcher and --icon for the real disc."
        )

    say("6. Checksums")
    count = write_disc_sums(tree)
    say(f"  SHA256SUMS.txt covers {count} files")

    say("7. ISO")
    set_times(tree, epoch)
    iso = out / f"SlowBooks_Pro_{version}.iso"
    if iso.exists():
        iso.unlink()
    make_iso(tree, iso, version, epoch, has_launcher)
    size = iso.stat().st_size
    digest = sha256_file(iso)
    (out / (iso.name + ".sha256")).write_text(
        f"{digest}  {iso.name}\n", encoding="utf-8"
    )
    say(f"  {iso}")
    say(
        f"  size    {size:,} bytes ({size / 1_000_000:.1f} MB, {size / CD_LIMIT:.0%} of a 700 MB CD)"
    )
    say(f"  sha256  {digest}")
    if size > CD_LIMIT:
        raise BuildError(
            f"the image is {size:,} bytes, more than a 700 MB CD holds ({CD_LIMIT:,})"
        )
    if not has_launcher:
        loud("Built WITHOUT the launcher. Not the disc to burn.")
    return iso


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Build the SlowBooks Pro install disc image."
    )
    ap.add_argument(
        "--tag", default=DEFAULT_TAG, help=f"release tag (default {DEFAULT_TAG})"
    )
    ap.add_argument(
        "--launcher",
        help="the Windows launcher (default launcher/build/SlowBooksPro.exe when present)",
    )
    ap.add_argument("--icon", help="the disc icon (default launcher/build/disc.ico)")
    ap.add_argument(
        "--autorun",
        help="autorun.inf to use (default launcher/autorun.inf, else one is written)",
    )
    ap.add_argument(
        "--no-launcher",
        action="store_true",
        help="leave the launcher off even if it is built",
    )
    ap.add_argument(
        "--out", default=str(HERE / "build"), help="output folder (default disc/build)"
    )
    ap.add_argument(
        "--cache",
        default=str(HERE / "cache"),
        help="download folder (default disc/cache)",
    )
    ap.add_argument("--release-date", help="date shown on the disc, YYYY-MM-DD")
    args = ap.parse_args(argv)
    try:
        build(args)
    except BuildError as e:
        print(f"\nERROR: {e}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as e:
        print(
            f"\nERROR: {' '.join(map(str, e.cmd))} failed ({e.returncode})",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
