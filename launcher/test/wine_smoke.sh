#!/usr/bin/env bash
# Smoke test for the launcher under wine on a virtual X screen.
#
#   make test B=<build dir>
#   xvfb-run -a -s "-screen 0 1280x800x24" test/wine_smoke.sh <build dir> <work dir>
#
# Builds a fake disc tree (a folder name with spaces and non-ASCII letters,
# dummy files where the release files go), then:
#   1. runs the release launcher, takes a screenshot, presses Alt+I and checks
#      that the stand-in installer started from the disc and the launcher closed;
#   2. runs the test build, presses each button by keyboard and records the
#      target each one resolved to;
#   3. runs the test build on a disc with no Guides folder and takes a
#      screenshot of the "missing" message.
# Results land in <work dir>/results/. Nothing outside <work dir> is touched.
set -u
BUILD=$(cd "$1" && pwd)
WORK=$(mkdir -p "$2" && cd "$2" && pwd)
RES="$WORK/results"
mkdir -p "$RES"
export WINEPREFIX="$WORK/prefix"
export WINEDLLOVERRIDES="mscoree,mshtml="
export WINEDEBUG="-all,+debugstr"

DISC="$WORK/fake disc/SlowBooks Pro Disc ü ñ 2.32"
rm -rf "$WORK/fake disc"
mkdir -p "$DISC/Windows" "$DISC/Guides" "$DISC/macOS" "$DISC/Linux"
cp "$BUILD/SlowBooksPro.exe" "$BUILD/SlowBooksPro-test.exe" "$BUILD/disc.ico" "$DISC/"
cp "$BUILD/fake-setup.exe" "$DISC/Windows/SlowBooksPro-Setup-x64.exe"
printf 'PK\005\006%018d' 0 > "$DISC/Windows/SlowBooksPro-windows-x64.zip"
printf '<!doctype html><title>Guides</title><p>Guides\n' > "$DISC/Guides/index.html"
cp "$(dirname "$0")/../autorun.inf" "$DISC/"

wineboot -u >/dev/null 2>&1
wineserver -w

find_window() {   # wait up to 20 s for the launcher window
    for _ in $(seq 1 40); do
        id=$(xdotool search --name "SlowBooks Pro 2.32.0 Install Disc" 2>/dev/null | head -1)
        [ -n "$id" ] && { echo "$id"; return 0; }
        sleep 0.5
    done
    return 1
}

press() {   # press keys on the launcher window
    local id=$1; shift
    xdotool windowactivate --sync "$id" >/dev/null 2>&1 || xdotool windowfocus "$id" >/dev/null 2>&1
    xdotool key --window "$id" "$@"
    sleep 1
}

# 1. Release build.
find "$WINEPREFIX/drive_c/users" -name fake-setup-ran.txt -delete 2>/dev/null
( cd "$WORK" && wine "$DISC/SlowBooksPro.exe" ) > "$RES/release.log" 2>&1 &
id=$(find_window) || { echo "release: window never appeared"; }
sleep 3
import -window root "$RES/release-window.png"
press "$id" alt+i
sleep 3
xdotool search --name "SlowBooks Pro 2.32.0 Install Disc" >/dev/null 2>&1 \
    && echo "release: launcher still open after Install" >> "$RES/summary.txt" \
    || echo "release: launcher closed after Install" >> "$RES/summary.txt"
wineserver -k; wineserver -w

# 2. Test build, every button.
( cd "$WORK" && wine "$DISC/SlowBooksPro-test.exe" ) > "$RES/test.log" 2>&1 &
id=$(find_window)
sleep 2
press "$id" alt+p
import -window root "$RES/test-portable-note.png"
press "$id" alt+r
press "$id" alt+b
press "$id" shift+Tab shift+Tab shift+Tab Return
sleep 2
xdotool search --name "SlowBooks Pro 2.32.0 Install Disc" >/dev/null 2>&1 \
    && echo "test: launcher still open after Enter on Install" >> "$RES/summary.txt" \
    || echo "test: launcher closed after Enter on Install" >> "$RES/summary.txt"
wineserver -k; wineserver -w

# 3. A disc with the guides missing.
mv "$DISC/Guides" "$DISC/Guides.away"
( cd "$WORK" && wine "$DISC/SlowBooksPro-test.exe" ) > "$RES/missing.log" 2>&1 &
id=$(find_window)
sleep 2
press "$id" alt+r
sleep 2
import -window root "$RES/missing-guides.png"
wineserver -k; wineserver -w
mv "$DISC/Guides.away" "$DISC/Guides"

# 4. High contrast and 32-bit Windows (the test build pretends), side by side.
( cd "$WORK" && wine "$DISC/SlowBooksPro-test.exe" --high-contrast --32bit ) > "$RES/hc32.log" 2>&1 &
id=$(find_window)
sleep 3
import -window root "$RES/high-contrast-32bit.png"
press "$id" Tab
import -window root "$RES/high-contrast-32bit-tab.png"
wineserver -k; wineserver -w

# 5. A 2x display (192 dpi).
wine reg add 'HKCU\Control Panel\Desktop' /v LogPixels /t REG_DWORD /d 192 /f >/dev/null 2>&1
wineserver -w
( cd "$WORK" && wine "$DISC/SlowBooksPro.exe" ) > "$RES/dpi192.log" 2>&1 &
id=$(find_window)
sleep 3
import -window root "$RES/dpi192.png"
wineserver -k; wineserver -w
wine reg delete 'HKCU\Control Panel\Desktop' /v LogPixels /f >/dev/null 2>&1
wineserver -w

grep -ah -E '^(LAUNCHER|FAKESETUP) ' "$RES"/*.log >> "$RES/summary.txt"
find "$WINEPREFIX/drive_c/users" -name fake-setup-ran.txt -exec cat {} \; >> "$RES/summary.txt" 2>/dev/null
cat "$RES/summary.txt"
