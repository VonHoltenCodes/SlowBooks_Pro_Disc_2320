<p align="center">
  <img src="assets/banner.png" alt="A neon diner sign on black: Open Late. The Midnight Special. SlowBooks Pro, version 2.32.0, on a disc you can hold. First pressing. A guest check lists the Windows installer, the macOS disk image, the Linux source and the guides, all on disc, for a total of $0.00." width="100%">
</p>

<h1 align="center">SlowBooks Pro 2.32.0 · The Install Disc</h1>

<p align="center">
  <b>Served at midnight, December 1, 2026.</b><br>
  One compact disc. Three systems. No internet needed. No account. No bill.
</p>

---

## Tonight's special

[SlowBooks Pro](https://www.slowbookspro.com) is free and source-available accounting
that runs on your own computer. Version 2.32.0 is a midnight release, so we did what
any sensible diner does at that hour: put it on a plate.

This is that plate. A real install disc, the kind that came in a box in 1996, with a
label you can print, a launcher that asks what system you have, and every installer
sitting right there on the disc. Nothing on it phones a server to finish the job.
(One footnote: a Windows PC that lacks Microsoft's WebView2 runtime gets it from
Microsoft during the install. Most already have it.)

```
 ┌────────────────────────────────────────────┐
 │  G U E S T   C H E C K                     │
 │  Table 2.32  ·  12/01/26  ·  12:00 AM      │
 │  - - - - - - - - - - - - - - - - - - - - - │
 │  Windows installer, signed        ON DISC  │
 │  Windows portable                 ON DISC  │
 │  macOS disk image, notarized      ON DISC  │
 │  Linux, from source               ON DISC  │
 │  Every guide, readable offline    ON DISC  │
 │  Checksums for all of it          ON DISC  │
 │  - - - - - - - - - - - - - - - - - - - - - │
 │  TOTAL                              $0.00  │
 │                                            │
 │  Thank you. Come again.                    │
 └────────────────────────────────────────────┘
```

## Kitchen status

| | |
|---|---|
| ✅ | **The label.** Print-ready, in [`label/`](label/). |
| ✅ | **The launcher.** Pick what you want, it runs the installer straight off the disc. Built by this repo, in [`launcher/`](launcher/). |
| ✅ | **The disc builder.** Takes the release files byte for byte, checks them against the release's own checksums, and cuts the image. In [`disc/`](disc/). |
| ✅ | **The disc image.** Cut from the 2.32.0 release files, with a signed launcher. [Download it](https://github.com/VonHoltenCodes/SlowBooks_Pro_Disc_2320/releases/tag/pressing-first) and burn your own. |
| ⏳ | **The first pressing.** A small numbered run, printed and burned by hand. |

When the last box is checked, this repository gets its final commit and is archived.
The disc is 2.32.0 forever. That is the point of a disc.

## The plate

<p align="center">
  <img src="assets/disc-no-1.jpg" alt="A photo of the first printed disc on a dark blue surface: the black neon-sign label, with a hand-written 1 on the No. line." width="560">
  <br>
  <sub>No. 1, straight off the printer.</sub>
</p>

The artwork it was printed from:

<p align="center">
  <img src="label/preview-900.png" alt="The disc label: black, with Open Late in red neon across the top, the SlowBooks Pro turtle logo, The Midnight Special in gold neon script, Version 2.32.0, Install Disc, slowbookspro.com, a neon coffee cup, and a small stub reading No. with a blank line for a hand-written number." width="360">
</p>

The label prints straight onto an inkjet-printable disc. No sticker.

| File | What it is |
|---|---|
| [`label/label-120mm.pdf`](label/label-120mm.pdf) | The print file: a 120 × 120 mm page at 600 dpi |
| [`label/label-120mm.png`](label/label-120mm.png) | The same thing as a picture, 2835 × 2835 px |
| [`label/make_label.py`](label/make_label.py) | Builds the label, in millimeters |
| [`label/render.py`](label/render.py) | Renders it to the PDF and PNG |

The art is a 118 mm circle with a 41 mm hole left bare for the hub, centered on the
page. Every word sits at least 2 mm inside both edges, so a disc that lands a hair
off center still reads right.

**To print it:** use your printer's disc tray, a 120 × 120 mm page, and no scaling.
Print on the blank disc first, let the black dry, then burn. On a Canon PIXMA with a
disc tray, from Linux:

```sh
lp -d YOUR_PRINTER -o media=120x120mm -o InputSlot=Disc \
   -o MediaType=Com.canonMtdisca -o print-scaling=none \
   -o print-color-mode=color -o cupsPrintQuality=High label/label-120mm.pdf
```

The small stub at three o'clock says **No.** and then nothing. That part is yours.
A fine permanent marker does it.

**To rebuild the label** (Python 3 with Playwright's Chromium and Pillow):

```sh
cd label
python3 make_label.py && python3 render.py
```

## Burn your own

The disc image goes up on this repo's
[releases page](https://github.com/VonHoltenCodes/SlowBooks_Pro_Disc_2320/releases)
when it is cut. Once 2.32.0 is released you can also build it yourself:
[`disc/README.md`](disc/README.md) has the steps, from fetching and checking the
release files to writing the image, burning it to a CD and checking a burned disc.

On the disc:

```
autorun.inf          Windows offers to run the launcher
SlowBooksPro.exe     the launcher
Start Here.html      open it in any web browser
Windows/             the installer and the portable zip
macOS/               the disk image, for Apple silicon
Linux/               the source and the install guide
Guides/              every guide, readable offline
LICENSE.txt  README.txt  SHA256SUMS.txt
```

## What's in the repo

| Folder | What it is |
|---|---|
| [`label/`](label/) | The disc label and the scripts that draw it |
| [`launcher/`](launcher/) | The Windows launcher: a small menu board in C, its art and `autorun.inf` |
| [`disc/`](disc/) | The disc builder: release files, offline guides, Start Here, the image |
| [`.github/workflows/`](.github/workflows/) | Checks for every change, and the workflow that signs the launcher and cuts the image |
| [`docs/`](docs/) | How the launcher's code signing is set up |
| [`assets/`](assets/) | The logo, the banner and the photo |
| [`tools/`](tools/) | The fonts, with their licenses, and the banner script |

## What it installs

The same SlowBooks Pro 2.32.0 as the download, because it is the download: the
installers on the disc are the released files, copied, never rebuilt. The checksums
on the disc match the ones on the
[release page](https://github.com/VonHoltenCodes/SlowBooks-Pro-2026/releases).

- **Windows:** the signed installer, and a portable version that needs no install.
- **macOS:** the signed and notarized disk image, for Apple silicon.
- **Linux:** the source at the 2.32.0 tag, with the install guide beside it.

Once it is installed, the program looks after itself. It checks for a newer version
and tells you when there is one.

## Check, please

There isn't one. SlowBooks Pro is free and source-available, and so is this disc:
make one, give one away, keep one on the shelf. The terms are the product's own
[license](https://github.com/VonHoltenCodes/SlowBooks-Pro-2026/blob/main/LICENSE),
which in short says use it, share it, and don't sell it.

The lettering is set in Monoton, Yellowtail and JetBrains Mono. Their licenses ride
along in [`tools/fonts/`](tools/fonts/).

<p align="center">
  <br>
  <b>slowbookspro.com</b><br>
  <sub>Open late. No reservations needed.</sub>
</p>
