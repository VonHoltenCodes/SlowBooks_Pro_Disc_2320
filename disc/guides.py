"""Render the product's guides to static HTML that reads offline from the disc.

Every page lands flat in /Guides/. Links between guides become relative
links to the matching page; pictures the guides use are copied beside them;
anything that points outside the guides becomes a full https:// address and
is marked as needing the internet. The pages load nothing from the network:
no fonts, no scripts, no pictures from elsewhere.
"""

from __future__ import annotations

import html
import posixpath
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

import markdown

REPO = "VonHoltenCodes/SlowBooks-Pro-2026"
REPO_URL = f"https://github.com/{REPO}"

# Working notes for the people who make the product, not guides for the
# people who use it. They stay on the web.
EXCLUDED_DOCS = {"docs/todo.md", "docs/wiring-audit.md", "docs/release-checklist.md"}

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"}

# Groups for the index, matched against each guide's file name. A guide that
# is not listed here (a new one at a later tag) lands in "More guides".
GROUPS: list[tuple[str, str, list[str]]] = [
    (
        "start",
        "Getting started",
        [
            "install",
            "features",
            "migrate-from-quickbooks",
            "migrate-from-myob",
            "working-with-your-accountant",
            "support",
            "accessibility",
        ],
    ),
    (
        "books",
        "Banking, payments and printed forms",
        [
            "banking",
            "setup-bank-feeds",
            "setup-mercury",
            "setup-stripe",
            "setup-square",
            "setup-paypal",
            "local-templates",
            "company-file-encryption",
        ],
    ),
    (
        "modes",
        "Modes for your kind of business",
        [
            "contractor-mode",
            "nonprofit-module",
            "payroll-hr-module",
            "state-withholding",
        ],
    ),
    (
        "server",
        "Running it for an office or on a server",
        [
            "server-edition",
            "cloud-hosting",
            "tls-proxy-setup",
            "security-hardening",
            "operations",
            "hipaa-compliance",
        ],
    ),
    ("dev", "For developers", ["development", "data-model"]),
]


def gh_slug(value: str, separator: str = "-") -> str:
    """Heading ids the way GitHub makes them, so #anchors in the guides work."""
    value = unicodedata.normalize("NFC", value).strip().lower()
    value = re.sub(r"[^\w\- ]", "", value)
    return value.replace(" ", separator)


@dataclass
class Guide:
    source: str  # repo path, e.g. "docs/banking.md"
    slug: str  # page name without .html
    title: str = ""
    body: str = ""
    ids: set[str] = field(default_factory=set)

    @property
    def page(self) -> str:
        return self.slug + ".html"


def find_guides(src: Path) -> list[Guide]:
    guides = []
    if (src / "INSTALL.md").is_file():
        guides.append(Guide("INSTALL.md", "install"))
    for p in sorted((src / "docs").glob("*.md")):
        rel = f"docs/{p.name}"
        if rel in EXCLUDED_DOCS:
            continue
        guides.append(Guide(rel, p.stem.lower()))
    return guides


@dataclass
class LinkResult:
    url: str
    kind: str  # "anchor", "guide", "media", "external"


def rewrite_link(
    url: str,
    source: str,
    guide_pages: dict[str, str],
    media: dict[str, str],
    repo_files: set[str],
    ref: str,
) -> LinkResult:
    """Map one link found in the guide at repo path ``source``.

    guide_pages maps a repo path ("docs/banking.md") to its page
    ("banking.html"); media maps a repo path of a copied picture to its
    path under /Guides/; repo_files is every file in the repo at the tag;
    ref is the tag used for links that go back to the repository.
    """
    url = url.strip()
    if not url:
        return LinkResult(url, "anchor")
    if url.startswith("#"):
        return LinkResult(url, "anchor")
    parts = urlsplit(url)
    if parts.scheme or url.startswith("//"):
        if url.startswith("//"):
            url = "https:" + url
        elif parts.scheme == "http" and parts.netloc.endswith(
            ("slowbookspro.com", "github.com")
        ):
            url = "https" + url[4:]
        return LinkResult(url, "external")

    path = unquote(parts.path)
    frag = parts.fragment
    if path.startswith("/"):
        resolved = posixpath.normpath(path.lstrip("/"))
    else:
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))

    candidates = [resolved]
    # Some guides write "docs/x.md" from inside docs/; that means the repo path.
    if not path.startswith("/"):
        candidates.append(posixpath.normpath(path))
    for cand in candidates:
        if cand in guide_pages:
            return LinkResult(guide_pages[cand] + (f"#{frag}" if frag else ""), "guide")
        if cand in media:
            return LinkResult(quote(media[cand]), "media")

    target = resolved if not resolved.startswith("..") else ""
    for cand in candidates:
        if cand in repo_files:
            target = cand
            break
    is_dir = bool(target) and any(
        f.startswith(target.rstrip("/") + "/") for f in repo_files
    )
    if not target or target == ".":
        new = f"{REPO_URL}/tree/{ref}"
    elif is_dir:
        new = f"{REPO_URL}/tree/{ref}/{quote(target.rstrip('/'))}"
    else:
        new = f"{REPO_URL}/blob/{ref}/{quote(target)}"
    if frag:
        new += f"#{frag}"
    return LinkResult(new, "external")


def media_for(guides: list[Guide], src: Path) -> dict[str, str]:
    """Every picture a guide refers to that exists in the repo, and where it goes."""
    media: dict[str, str] = {}
    pat = re.compile(
        r"""(?:!\[[^\]]*\]\(\s*<?([^)\s>]+)|<img[^>]*?\bsrc\s*=\s*["']([^"']+))"""
    )
    for g in guides:
        text = (src / g.source).read_text(encoding="utf-8")
        for m in pat.finditer(text):
            ref = m.group(1) or m.group(2)
            if urlsplit(ref).scheme:
                continue
            ref = unquote(ref)
            if ref.startswith("/"):  # a leading slash means the repo root, as on GitHub
                resolved = posixpath.normpath(ref.lstrip("/"))
            else:
                resolved = posixpath.normpath(
                    posixpath.join(posixpath.dirname(g.source), ref)
                )
            if (
                resolved.startswith("..")
                or Path(resolved).suffix.lower() not in IMAGE_EXT
            ):
                continue
            path = (src / resolved).resolve()
            if path.is_relative_to(src.resolve()) and path.is_file():
                media[resolved] = "media/" + resolved
    return media


_TAG = re.compile(r"<(a|img)\b([^>]*)>", re.IGNORECASE)
_ATTR = re.compile(r"""\b(href|src)\s*=\s*("([^"]*)"|'([^']*)')""", re.IGNORECASE)
# Anything that could run, or load from the network, comes out of a guide:
# first whole elements with their contents, then any stray opening or closing tag.
_DANGER_BLOCK = re.compile(
    r"<(script|style|iframe|object|video|audio)\b.*?</\1\s*>", re.IGNORECASE | re.DOTALL
)
_DANGER_TAG = re.compile(
    r"</?(script|style|iframe|object|embed|link|form|video|audio|source|track|picture|base|meta)\b[^>]*>",
    re.IGNORECASE,
)
_ANY_TAG = re.compile(r"<[a-zA-Z][^>]*>")
# Attributes that could load something or run something. A style attribute goes
# only when it names a url(); tables use style="text-align: ..." for alignment.
_RISKY_ATTR = re.compile(
    r"""\s(?:srcset|poster|background|on[a-z]+)\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)"""
    r"""|\sstyle\s*=\s*(?:"[^"]*url\([^"]*"|'[^']*url\([^']*')""",
    re.IGNORECASE,
)
_TITLE = re.compile(r"^#\s+(.+?)\s*#*\s*$", re.MULTILINE)

NET_MARK = '<span class="net"> (internet)</span>'


def _plain_title(md_title: str) -> str:
    t = re.sub(r"[`*_]", "", md_title)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    # "Security Hardening, dash, SlowBooks Pro 2026" reads as "Security Hardening".
    t = re.split(r"\s+[\u2014\u2013]\s+|\s+-\s+", t)[0]
    return t.strip()


# Sentences in the release's guides that are wrong, with what the disc prints instead.
# Each must be found exactly once in its guide, so a correction can never go stale quietly.
CORRECTIONS: dict[str, list[tuple[str, str]]] = {
    "docs/support.md": [
        (
            "update check against dl.slowbookspro.com, which Settings can turn off.)",
            "update check against dl.slowbookspro.com.)",
        ),
    ],
}


def correct(source: str, text: str) -> str:
    for wrong, right in CORRECTIONS.get(source, []):
        if text.count(wrong) != 1:
            raise ValueError(
                f"{source}: expected the sentence to correct exactly once: {wrong!r}"
            )
        text = text.replace(wrong, right)
    return text


def render_guide(
    g: Guide,
    src: Path,
    guide_pages: dict[str, str],
    media: dict[str, str],
    repo_files: set[str],
    ref: str,
) -> None:
    text = correct(str(g.source), (src / g.source).read_text(encoding="utf-8"))
    m = _TITLE.search(text)
    g.title = _plain_title(m.group(1)) if m else g.slug.replace("-", " ").capitalize()
    md = markdown.Markdown(
        extensions=["extra", "toc", "sane_lists"],
        extension_configs={"toc": {"slugify": gh_slug}},
        output_format="html",
    )
    body = md.convert(text)
    body = _DANGER_BLOCK.sub("", body)
    body = _DANGER_TAG.sub("", body)
    body = _ANY_TAG.sub(lambda t: _RISKY_ATTR.sub("", t.group(0)), body)

    def fix_tag(tm: re.Match) -> str:
        name, attrs = tm.group(1).lower(), tm.group(2)
        external = False
        drop_img_alt = None

        def fix_attr(am: re.Match) -> str:
            nonlocal external, drop_img_alt
            attr = am.group(1).lower()
            raw = html.unescape(am.group(3) if am.group(3) is not None else am.group(4))
            res = rewrite_link(raw, g.source, guide_pages, media, repo_files, ref)
            if res.kind == "external":
                if name == "img":
                    drop_img_alt = res.url
                external = True
            return f'{attr}="{html.escape(res.url, quote=True)}"'

        new_attrs = _ATTR.sub(fix_attr, attrs)
        if name == "img" and drop_img_alt:
            # A picture from the web would be a network request: show a link instead.
            alt = re.search(r"""\balt\s*=\s*["']([^"']*)""", attrs)
            label = alt.group(1) if alt and alt.group(1) else "Picture"
            return (
                f'<a class="ext" href="{html.escape(drop_img_alt, quote=True)}">{label}</a>'
                f"{NET_MARK}"
            )
        if name == "img" and "loading=" not in new_attrs:
            new_attrs += ' loading="lazy"'
        if name == "a" and external:
            return f'<a class="ext"{new_attrs}>'
        return f"<{tm.group(1)}{new_attrs}>"

    body = _TAG.sub(fix_tag, body)
    # Put the "(internet)" mark after the text of every external link.
    body = re.sub(
        r'(<a class="ext"[^>]*>.*?</a>)(?!<span class="net">)',
        r"\1" + NET_MARK,
        body,
        flags=re.DOTALL,
    )
    g.body = body
    g.ids = set(re.findall(r'\bid="([^"]+)"', body))


def group_guides(guides: list[Guide]) -> list[tuple[str, str, list[Guide]]]:
    by_slug = {g.slug: g for g in guides}
    used: set[str] = set()
    out = []
    for key, label, slugs in GROUPS:
        items = [by_slug[s] for s in slugs if s in by_slug]
        used.update(g.slug for g in items)
        if items:
            out.append((key, label, items))
    rest = [g for g in guides if g.slug not in used]
    if rest:
        out.append(("more", "More guides", sorted(rest, key=lambda g: g.title.lower())))
    return out
