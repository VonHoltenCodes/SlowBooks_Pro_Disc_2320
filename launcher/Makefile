# Builds the install disc launcher: build/SlowBooksPro.exe and build/disc.ico.
#
#   make          the launcher, its icon and art
#   make test     also build/SlowBooksPro-test.exe (reports targets instead of opening them)
#                 and build/fake-setup.exe, for test/wine_smoke.sh
#   make clean
#   make EXTRA_CFLAGS=-Werror test    what the Check workflow runs
#
# Needs: i686-w64-mingw32-gcc and -windres, python3 with Playwright (Chromium) and Pillow.

CROSS    ?= i686-w64-mingw32-
CC       := $(CROSS)gcc
WINDRES  := $(CROSS)windres
PYTHON   ?= python3
B        := build

CFLAGS   := -std=gnu11 -Os -Wall -Wextra -municode -DUNICODE -D_UNICODE \
            -D_WIN32_WINNT=0x0601 -DWINVER=0x0601 -fno-ident $(EXTRA_CFLAGS)
LDFLAGS  := -static -static-libgcc -mwindows -municode -s \
            -Wl,--nxcompat -Wl,--dynamicbase -Wl,--tsaware
LIBS     := -lole32 -lshell32 -lgdi32 -luser32

ART      := $(B)/art-1x.png $(B)/art-2x.png $(B)/disc.ico

all: $(B)/SlowBooksPro.exe

$(ART) &: art/render.py art/window.html ../assets/lockup-reversed-no-keyline.svg
	@mkdir -p $(B)
	$(PYTHON) art/render.py $(B)

$(B)/launcher.res.o: src/launcher.rc src/resource.h src/launcher.manifest $(ART)
	cp src/launcher.manifest $(B)/launcher.manifest
	$(WINDRES) -I src -I $(B) --input-format=rc -O coff -o $@ src/launcher.rc

$(B)/SlowBooksPro.exe: src/launcher.c src/resource.h $(B)/launcher.res.o
	$(CC) $(CFLAGS) -o $@ src/launcher.c $(B)/launcher.res.o $(LDFLAGS) $(LIBS)

$(B)/SlowBooksPro-test.exe: src/launcher.c src/resource.h $(B)/launcher.res.o
	$(CC) $(CFLAGS) -DLAUNCHER_TEST -o $@ src/launcher.c $(B)/launcher.res.o $(LDFLAGS) $(LIBS)

$(B)/fake-setup.exe: test/fake_setup.c
	@mkdir -p $(B)
	$(CC) -std=gnu11 -Os -Wall -Wextra $(EXTRA_CFLAGS) -municode -o $@ $< -static -mwindows -municode -s

test: $(B)/SlowBooksPro.exe $(B)/SlowBooksPro-test.exe $(B)/fake-setup.exe

clean:
	rm -rf $(B)

.PHONY: all test clean
