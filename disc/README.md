# The disc image

`build_disc.py` makes the ISO image of the SlowBooks Pro install disc: one CD
that reads on Windows, macOS and Linux (ISO 9660 level 3 with Joliet and Rock
Ridge names, volume label `SLOWBOOKS_2320`).

## What goes on it

```
/autorun.inf               offers the launcher when the disc goes in (Windows)
/SlowBooksPro.exe          the launcher: runs the installer from the disc
/disc.ico                  the disc's icon
/Start Here.html           the page for macOS, Linux and anyone else
/Windows/                  SlowBooksPro-Setup-x64.exe, SlowBooksPro-windows-x64.zip, SHA256SUMS.windows
/macOS/                    SlowBooksPro-macos-arm64.dmg, SHA256SUMS.macos
/Linux/                    SlowBooks-Pro-<version>-source.tar.gz, INSTALL.md, SOURCE.txt
/Guides/index.html         every guide, readable offline (pictures, stylesheet and fonts in Guides/)
/LICENSE.txt               the product's license at the tag
/SHA256SUMS.txt            a checksum for every other file on the disc
/README.txt                fifteen plain lines for a file window
```

- **The installers are the released files**, downloaded from the product's
  GitHub release for the tag and checked against that release's own
  `SHA256SUMS.windows` and `SHA256SUMS.macos`. If a file has no published
  checksum, or its checksum does not match, the build stops before it lays
  out anything. Nothing is rebuilt, and nothing on the disc downloads anything.
- **The Linux source** is `git archive` of the tag from a shallow clone,
  compressed with gzip with no name or time in its header. It is made here
  rather than taken from GitHub's tag tarball because then it comes from the
  tag alone and comes out the same on every build; `Linux/SOURCE.txt` records
  the commit and the tarball's SHA-256.
- **One sentence is corrected.** The support guide at the tag says Settings can turn
  off the update check; there is no such setting, so the disc leaves that clause out
  (`CORRECTIONS` in `guides.py`).
- **The guides** are the product's `INSTALL.md` and `docs/*.md` at the tag,
  rendered with python-markdown. Links between guides become relative links,
  pictures the guides use are copied beside them, and links to anything else
  become full web addresses marked "(internet)". Three working-notes files for
  the people who make the product (`todo.md`, `wiring-audit.md`,
  `release-checklist.md`) stay on the web. The pages load no fonts, scripts
  or pictures from anywhere else, work with JavaScript off, and print black on
  white.
- **Dates.** Every file and every date inside the image is set to the tag's
  commit time, so two builds of the same tag give the same image, byte for byte.

## Build it

Needs Python 3 with `markdown`, plus `git` and `genisoimage`.

```sh
pip install -r disc/requirements.txt
make -C launcher                          # the launcher, see launcher/README.md
python3 disc/build_disc.py --tag v2.32.0
```

The image and its `.sha256` land in `disc/build/`.

Options:

| Option | What it does |
|---|---|
| `--tag` | The release to put on the disc. Default `v2.32.0`. |
| `--launcher`, `--icon`, `--autorun` | The Windows launcher, its icon and `autorun.inf`. Default: `launcher/build/SlowBooksPro.exe` and `launcher/build/disc.ico` (what `make -C launcher` writes) and `launcher/autorun.inf`, when they are there. Without an `autorun.inf` one is written. On the disc, `autorun.inf` always has CRLF line endings. |
| `--no-launcher` | Leave the launcher off even when it is built. |
| `--out` | Where the image goes. Default `disc/build/`. |
| `--cache` | Where downloads are kept. Default `disc/cache/`. A second build reuses them and works with no internet. |
| `--release-date` | The date shown on the disc. Default December 1, 2026 for `v2.32.0`, the commit date for any other tag. |

When the launcher is not there the build still finishes, without
`SlowBooksPro.exe` or `autorun.inf`, and says so in a loud banner. That image
is for checking, not for burning.

At the end it prints the image's size and SHA-256 (also written beside it as
`<image>.sha256`) and fails if the image would not fit on a 700 MB CD.

Check it:

```sh
python3 -m pytest disc/test_build_disc.py      # light tests, no network
python3 disc/check_links.py disc/build/SlowBooks_Pro_2.32.0.iso
```

`check_links.py` reads the pages back out of the image and checks that every
link and picture resolves to a file on the disc, that every #anchor exists,
and that nothing loads from the network.

## Burn it

1. **Print the label first.** Print on the blank disc, let the ink dry, then
   burn (see the label section of the main README).
2. Use any burning program and choose **burn image** (not "data disc", which
   would put the .iso file itself on the disc).
3. Choose **disc-at-once** (sometimes called DAO or SAO) and close the disc.
   A slower speed is kinder to older drives.
4. Turn on **verify after burning** if the program offers it.

On Linux, with `wodim` (the drive may be `/dev/sr1` or another number):

```sh
wodim -v dev=/dev/sr0 -dao -eject disc/build/SlowBooks_Pro_2.32.0.iso
```

To check a burned disc against the image on Linux, read back exactly as many
bytes as the image has:

```sh
head -c "$(stat -c %s disc/build/SlowBooks_Pro_2.32.0.iso)" /dev/sr0 | sha256sum
cat disc/build/SlowBooks_Pro_2.32.0.iso.sha256
```

## Check a disc on any computer

Every file on the disc is listed in `SHA256SUMS.txt` at its top level. Run
these from the disc's top folder.

**Linux** (the disc is usually under `/media/<you>/SLOWBOOKS_2320`):

```sh
sha256sum -c SHA256SUMS.txt
```

**macOS** (Terminal):

```sh
cd /Volumes/SLOWBOOKS_2320
shasum -a 256 -c SHA256SUMS.txt
```

**Windows** (PowerShell; change `D:` to the disc's drive letter):

```powershell
Set-Location D:\
Get-Content .\SHA256SUMS.txt | ForEach-Object {
  $hash, $name = $_ -split '  ', 2
  $got = (Get-FileHash -Algorithm SHA256 -LiteralPath $name).Hash
  if ($got -ieq $hash) { "OK   $name" } else { "BAD  $name" }
}
```

Every line should say OK. The installers' checksums are also the ones on the
release page.
