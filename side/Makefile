# Sneaky Kryptid: Side Run - Game Boy Color (CGB only, MBC5, 512 KB)
# Data is generated: python3 tools/gen.py (needs Python 3, Pillow, numpy); the generated C is committed.
GBDK_HOME ?= $(HOME)/tools/gbdk
LCC = $(GBDK_HOME)/bin/lcc
NAME = sneaky_kryptid_side_run
CFLAGS = -Wm-yC -Wm-yn"SKSIDERUN" -Wm-yo32 -Wm-yt0x19 -I../src -I../src/hUGE -Isrc
SRC = src/main.c src/core.c src/gen_rom0.c src/game.c src/front.c $(wildcard src/gen_b*.c) ../src/sound.c $(wildcard ../src/music/*.c)
OBJ = $(patsubst %.c,build/obj/%.o,$(notdir $(SRC)))
vpath %.c src ../src ../src/music

all: build/$(NAME).gbc

build/obj/%.o: %.c src/gen.h src/core.h src/game.h
	@mkdir -p build/obj
	$(LCC) $(CFLAGS) -c -o $@ $<


build/$(NAME).gbc: $(OBJ)
	$(LCC) $(CFLAGS) -Wl-m -o $@ $(OBJ) ../src/hUGE/hUGEDriver.o

gen:
	python3 tools/gen.py

clean:
	rm -rf build/obj build/*.gbc
.PHONY: all gen clean
