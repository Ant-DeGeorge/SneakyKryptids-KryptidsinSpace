# Sneaky Kryptid: Side Run

A horizontal (flying right) take on Kryptids in Space, styled after late-era GBC shooters.
Game Boy Color only (CGB double speed), MBC5, 512 KB, no save.

**ROM:** `rom/sneaky_kryptid_side_run.gbc`

## Flow
1. Nebula title -> letterboxed fly-by past a planet -> white flash -> title with the warping checkerboard (PUSH START)
2. Ship select: blueprint screens, LEFT/RIGHT to flip, A to pick
   - NIGHTJAR: fast, twin ion lance
   - MOTHWING: five-way spread
   - BRUTE-K: slow, piercing wave cannon
3. Star map: pick one of the four missions (Rimeveil Lane, Stormwall Nebula, Barrens Belt, Frostbite Moon)
4. Launch tunnel: the big side-view ship blasts down the hangar, then the camera turns overhead
5. Mission: the ship sits left, the terrain scrolls by underneath, the ship banks when you climb or dive.
   Mid-boss halfway, the ground falls away into the abyss, the mission boss waits at the end.
6. Clear all four for the ending. 3 credits; CONTINUE? countdown on game over.

## Controls
A fire (hold) - B bomb (clears bullets, hurts everything) - START pause - D-pad move

## Pickups
P power (4 levels; you lose one when hit), B bomb, 1UP

## Build
Needs GBDK-2020 4.5 (`GBDK_HOME`, default `~/tools/gbdk`). Uses the main game's music and sound engine from `../src`.

    make            # -> build/sneaky_kryptid_side_run.gbc
    make gen        # regenerate the art/maps (Python 3, Pillow, numpy); output in src/gen*.c is committed

`tools/gen.py` builds everything: overhead terrain autotiles (`terrain.py`, `stages.py`), the front-end
pictures (`front_art.py`, converted by `conv.py`), ships (`ships.py`, `small_ships.py`) and sprites
(the main game's enemy art turned to face left, `sprites_side.py`). Bosses are the main game's boss art,
turned to face left and drawn into the background at the end of each stage.
