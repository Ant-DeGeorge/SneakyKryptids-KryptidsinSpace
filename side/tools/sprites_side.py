"""Sprite art for the side-scroller. Reuses the main game's enemy art (drawn facing down) turned
90 degrees so it faces left, plus new horizontal shots, pickups and HUD icons."""
import sys, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools'))
import sprites as S0, art_s2 as A2, art_s3 as A3, art_s4 as A4

def arr(rows):
    w = min(len(r) for r in rows) if len(set(len(r) for r in rows)) > 1 else len(rows[0])
    w = 32 if w > 16 else w
    return np.array([[0 if c in '. ' else int(c) for c in r[:w].ljust(w, '.')] for r in rows], np.uint8)

def face_left(rows):
    """art drawn facing down -> facing left (rotate clockwise)"""
    return np.rot90(arr(rows), -1).copy()

def vflip(a): return a[::-1].copy()

# original sprite palettes use 1 = light, 2 = mid, 3 = dark outline
ENEMY_SETS = [
    # stage 1 RIMEVEIL LANE
    dict(kinds=[(S0.KRAKENLING_A, S0.KRAKENLING_B, ['#000000', '#F890C0', '#B83888', '#300820']),
                (S0.JELLY_A, S0.JELLY_B, ['#000000', '#F0F8FF', '#70C8F0', '#183868']),
                (S0.ICE_A, S0.ICE_B, ['#000000', '#E0F4FF', '#6CA8E0', '#1C2C5C']),
                (S0.SKIFF_A, S0.SKIFF_B, ['#000000', '#B8F050', '#3C9030', '#102008'])],
         big=(S0.GUNSHIP_A, None, ['#000000', '#B8F050', '#3C9030', '#102008'])),
    dict(kinds=[(A2.MOTH_A, A2.MOTH_B, ['#000000', '#F0E0A0', '#A08050', '#302010']),
                (A2.EEL_HEAD, None, ['#000000', '#A0F0FF', '#3C80D0', '#101848']),
                (A2.CLOUD_A, A2.CLOUD_B, ['#000000', '#E8E0FF', '#8C7CC8', '#2A1E58']),
                (S0.SKIFF_A, S0.SKIFF_B, ['#000000', '#B8F050', '#3C9030', '#102008'])],
         big=(A2.MOTHMAN, None, ['#000000', '#FF6050', '#7A6A8A', '#140C1C'])),
    dict(kinds=[(A3.IMP_A, A3.IMP_B, ['#000000', '#F8B070', '#B05030', '#300C08']),
                (A3.WISP_A, A3.WISP_B, ['#000000', '#E8FFF4', '#6CE0B0', '#104030']),
                (A3.CONE_A, A3.CONE_B, ['#000000', '#E8C090', '#8C6040', '#2A1408']),
                (S0.SKIFF_A, S0.SKIFF_B, ['#000000', '#B8F050', '#3C9030', '#102008'])],
         big=(S0.GUNSHIP_A, None, ['#000000', '#F8B070', '#B05030', '#300C08'])),
    dict(kinds=[(A4.BAT_A, A4.BAT_B, ['#000000', '#E0F4FF', '#70A8E0', '#182848']),
                (A4.SNAKE_HEAD, None, ['#000000', '#C8FF90', '#58A040', '#102010']),
                (A4.TURRET_A, A4.TURRET_B, ['#000000', '#E0E0E8', '#8890A0', '#202430']),
                (S0.SKIFF_A, S0.SKIFF_B, ['#000000', '#B8F050', '#3C9030', '#102008'])],
         big=(A2.MOTHMAN, None, ['#000000', '#A0E8FF', '#5A6A9A', '#0C1020'])),
]

def enemy_frames(st):
    """-> list of 4 kinds x 2 frames (16x16) + big 2 frames (32x32), palettes"""
    out = []
    for a, b, pal in ENEMY_SETS[st]['kinds']:
        fa = face_left(a)
        fb = face_left(b) if b is not None else vflip(fa)
        out.append((fa, fb, pal))
    a, b, pal = ENEMY_SETS[st]['big']
    fa = face_left(a)
    big = np.zeros((32, 32), np.uint8)
    big[(32 - fa.shape[0]) // 2:(32 - fa.shape[0]) // 2 + fa.shape[0], (32 - fa.shape[1]) // 2:(32 - fa.shape[1]) // 2 + fa.shape[1]] = fa
    bigb = big.copy()
    # second frame: one pixel bob of the lower half for a pulse
    bigb[17:] = np.roll(big[17:], 1, axis=0)
    return out, (big, bigb, pal)

# ------------------------------------------------------------------ player shots (FX: 1 white, 2 light, 3 deep)
LANCE = arr([
"........",
"........",
"........",
"........",
"........",
"33333333",
"22222222",
"11111111",
"22222222",
"33333333",
"........",
"........",
"........",
"........",
"........",
"........"])
PELLET = arr([
"........",
"........",
"........",
"........",
"..3333..",
".322223.",
"32211123",
"32111113",
"32211123",
".322223.",
"..3333..",
"........",
"........",
"........",
"........",
"........"])
WAVE = arr([
"..33....",
"..323...",
"...323..",
"...3213.",
"....3213",
"....3213",
"....3113",
"....3113",
"....3113",
"....3113",
"....3213",
"....3213",
"...3213.",
"...323..",
"..323...",
"..33....",
])
FLAME_A = arr([
"........",
"........",
"........",
"........",
"........",
"...3333.",
".3322223",
"33221111",
".3322223",
"...3333.",
"........",
"........",
"........",
"........",
"........",
"........"])
FLAME_B = arr([
"........",
"........",
"........",
"........",
"........",
"....333.",
"..332223",
"33322111",
"..332223",
"....333.",
"........",
"........",
"........",
"........",
"........",
"........"])
# enemy bullets (FX palette: 1 white, 2 yellow, 3 orange) - pink/white orbs read best on terrain
ORB = arr([
"........",
"........",
"........",
"........",
"..3333..",
".322223.",
".321123.",
".321123.",
".322223.",
"..3333..",
"........",
"........",
"........",
"........",
"........",
"........"])
ORB_BIG = arr([
"........",
"........",
"........",
"..3333..",
".322223.",
"32211223",
"32111123",
"32111123",
"32211223",
".322223.",
"..3333..",
"........",
"........",
"........",
"........",
"........"])
SPARK_A = arr(["........"] * 4 + ["...1....", "..121...", ".12321..", "..121...", "...1...."] + ["........"] * 7)
SPARK_B = arr(["........"] * 3 + ["..1.1...", "...2....", "1.232.1.", "...2....", "..1.1..."] + ["........"] * 8)

def explosion_frames():
    return [arr(f) for f in S0.EXPL]

def pickups():
    """P (power), B (bomb), 1UP; 16x16 capsules in the FX palette"""
    def cap(letter):
        g = {'P': ["#####.", "##..##", "#####.", "##....", "##...."],
             'B': ["#####.", "##..##", "#####.", "##..##", "#####."],
             '1': ["..##..", ".###..", "..##..", "..##..", ".####."]}[letter]
        rows = [
        "................",
        "....33333333....",
        "...3222222223...",
        "..321111111123..",
        ".32111111111123.",
        ]
        for r in g:
            rows.append(".3211" + "".join('3' if c == '#' else '1' for c in r) + "11123."[:5])
        rows += [
        ".32111111111123.",
        "..321111111123..",
        "...3222222223...",
        "....33333333....",
        "................",
        "................",
        ]
        rows = [r[:16].ljust(16, '.') for r in rows][:16]
        return arr(rows)
    return [cap('P'), cap('B'), cap('1')]

# ------------------------------------------------------------------ HUD icons (HUD palette: 1 dark, 2 teal, 3 white)
ICONS = {
 'weapon0': ["........", "..3.....", ".3223333", "32222222", ".3223333", "..3.....", "........", "........"],
 'weapon1': ["........", "........", "3333....", "2222....", "3333....", "........", "........", "........"],
 'bomb':    ["....3.1.", "...3....", "..333...", ".32223..", ".32223..", ".32223..", "..333...", "........"],
 'ship0':   ["........", "33......", "323.....", "322333..", "32222223", "33333333", "........", "........"],
 'ship1':   ["........", "........", "........", "3.......", "333.....", "3.......", "........", "........"],
 'arrowL':  ["....3...", "...33...", "..323...", ".3223...", "..323...", "...33...", "....3...", "........"],
 'arrowR':  ["...3....", "...33...", "...323..", "...3223.", "...323..", "...33...", "...3....", "........"],
 'heart':   ["........", ".33.33..", "3223223.", "3222223.", ".32223..", "..323...", "...3....", "........"],
 'x':       ["........", "........", ".3...3..", "..3.3...", "...3....", "..3.3...", ".3...3..", "........"],
}
def icon(name): return arr(ICONS[name])

def bar_tile(n):
    """boss / stat bar piece with n of 8 columns filled"""
    t = np.zeros((8, 8), np.uint8)
    t[1] = 1; t[6] = 1
    t[2:6, :] = 1
    t[2:6, :n] = 3
    t[2, :n] = 3
    t[5, :n] = 2
    return t
