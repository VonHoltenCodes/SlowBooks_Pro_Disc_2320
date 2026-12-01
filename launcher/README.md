# The launcher

The small program that greets you when the disc goes into a Windows computer.
It is a neon menu board with five buttons on it:

| Button | What it does |
|---|---|
| **Install SlowBooks Pro** | Runs `Windows\SlowBooksPro-Setup-x64.exe` straight off the disc, then gets out of the way. |
| **Portable version** | Opens the `Windows` folder with `SlowBooksPro-windows-x64.zip` selected. Copy the zip to your computer and extract it. It runs without installing. |
| **Read the guides** | Opens `Guides\index.html` in your web browser. |
| **Browse the disc** | Opens the disc in File Explorer. |
| **Close** | Closes the window. |

Install is the default button. Tab and Shift+Tab move between the buttons,
Enter presses the one with the gold ring, Esc closes the window, and Alt with the
underlined letter presses a button directly (Alt+I, Alt+P, Alt+R, Alt+B, Alt+C).
Each button's name is its label, so screen readers read it as written. When high
contrast is on, the window drops the neon and uses plain buttons in your system
colors.

SlowBooks Pro is a 64-bit x64 program. On Windows that cannot run x64 programs
(32-bit Windows, or Windows 10 on ARM) the Install and Portable buttons are turned
off and the window says why; the guides and the disc are still there to read.

## What it does not do

It writes nothing, anywhere. It makes no network calls. It does not ask for
administrator rights; the installer asks for itself, when it starts. It finds
every file by its place next to the launcher, so it works from any drive letter
and from a folder whose name has spaces or accented letters. If a file it needs
is not there, it says so in one plain sentence, for example: "This disc looks
incomplete: Guides\index.html is missing."

It is a 32-bit program, so it starts on any Windows from 7 on, 32-bit or 64-bit.
It needs nothing beyond what Windows already has.

## On the disc

The disc builder puts these three files at the root of the disc:

| File | From |
|---|---|
| `SlowBooksPro.exe` | `build/SlowBooksPro.exe` |
| `disc.ico` | `build/disc.ico` |
| `autorun.inf` | [`autorun.inf`](autorun.inf), as is |

and expects these beside them:

```
Windows\SlowBooksPro-Setup-x64.exe
Windows\SlowBooksPro-windows-x64.zip
Guides\index.html
```

`autorun.inf` gives the disc its name and icon in File Explorer and offers the
launcher when the disc goes in.

## Building it

You need `i686-w64-mingw32-gcc` and `i686-w64-mingw32-windres` (MinGW-w64), and
Python 3 with Playwright's Chromium and Pillow for the art.

```sh
cd launcher
make
```

That makes, in `build/`:

- `art-1x.png` and `art-2x.png`: the window art, drawn from
  [`art/window.html`](art/window.html) by [`art/render.py`](art/render.py) at
  normal size and double size. Both go inside the program; it shows the one that
  suits the screen.
- `disc.ico`: the turtle on a black tile at 16, 32, 48 and 256 pixels. The turtle
  is taken as it is from `assets/lockup-reversed-no-keyline.svg`.
- `SlowBooksPro.exe`: the launcher, with the icon, the art, the version details
  (SlowBooks Pro Install Disc, 2.32.0.0) and its manifest built in.

`make B=/some/other/folder` builds somewhere else. `make clean` removes `build/`.

The copy of `SlowBooksPro.exe` on the released disc is code-signed before the disc
image is made.

## Trying it without Windows

`make test` also builds `SlowBooksPro-test.exe`, which reports where each button
points instead of opening it, and a stand-in installer. Then, with wine,
`xvfb-run` and `xdotool`:

```sh
xvfb-run -a -s "-screen 0 1600x1000x24" test/wine_smoke.sh build /tmp/launcher-smoke
```

It makes a pretend disc in that folder, presses the buttons from the keyboard,
and leaves screenshots and a summary in `results/`.

## Files

| File | What it is |
|---|---|
| [`src/launcher.c`](src/launcher.c) | The program |
| [`src/launcher.rc`](src/launcher.rc) | Icon, art, version details and manifest |
| [`src/launcher.manifest`](src/launcher.manifest) | Runs as the current user, sharp on high-DPI screens, current button styles |
| [`art/window.html`](art/window.html) | The window art |
| [`art/render.py`](art/render.py) | Draws the art and the icon |
| [`autorun.inf`](autorun.inf) | For the root of the disc |
| [`test/`](test/) | The stand-in installer and the wine test |
