"""Redrawn backgrounds for missions 1-4 (Dec 2026): dense dithered terrain under every section,
the old objects (stations, tankers, clouds, islands, domes) drawn on top. Section lengths are the
same as before, so the enemy scripts (keyed to section rows) are unchanged.

Every function returns a Canvas of the requested height.
"""
import random
import numpy as np
import paint as PT
from paint import Canvas, BG_PALS
import aeon as A
import art_s2, art_s3, art_s4

BG_PALS.update({
    # mission 1: violet gas of the Rimeveil Lane, the frozen sheet in the ice field
    'GAS1':   [PT.SPACE, '#1C1240', '#3A2270', '#6E42A0'],
    'ICEF':   ['#060E22', '#12305A', '#22568A', '#5C9CCC'],
    # mission 2: storm-lit gas behind the cloud banks
    'GAS2':   [art_s2.STORM_SPACE, '#181036', '#30226A', '#5A46A0'],
    # mission 3: the dark canopy far below the floating islands
    'FOREST3': [art_s3.BAR_SPACE, '#0A1E16', '#163A26', '#2E5E36'],
    # mission 4: tech blocks of the mining colony (city tiles share the dome palette)
})

def objects_only(cv, keep):
    """clear every pixel whose palette slot is not in keep (drops old stars / old ground)."""
    m = ~np.isin(cv.pal, list(keep))
    cv.col[m] = 0; cv.pal[m] = 0
    return cv

def lane(seed, amp=3.0):
    r = random.Random(seed); ph = r.uniform(0, 6.28); per = r.uniform(30, 50)
    return lambda y: amp * np.sin(ph + y * 6.283 / per)

def ground(h_px, slot, style, seed, sx=9, sy=7, lo=0.3, hi=0.72, lane_w=0.3, lane_d=0.45, levels=3,
           rims=True, ramp=None, objs=None, grow=1):
    f = A.stretch(A.noise2(seed, sx, sy), lo, hi)
    if lane_w: f = A.canyon(f, lane_w, lane_d, lane(seed))
    if ramp: f = A.ramp(f, h_px // 8, *ramp)
    plain = A.footprint(objs, grow) if objs is not None else None
    cv = A.section(h_px, slot, style, f, levels, seed=seed, rims=rims, plain=plain)
    if objs is not None: A.overlay(cv, objs)
    return cv

# ======================================================================= mission 1
def m1_station(h):
    st = objects_only(PT.station_canvas(h, seed=11), {2, 3})
    PT.launch_bay(st)
    return ground(h, 1, 'flat', 111, lane_w=0.45, lane_d=0.6, objs=st, grow=0)

def m1_open(h):
    return ground(h, 1, 'flat', 141, sx=10, sy=8)

def m1_ice(h):
    """frozen sheet: dark water cracks, thin ice, thick plates with lit rims. The sheet and the gas
    use the same tiles in two palettes, so the ragged edge between them costs no extra tiles."""
    cv = ground(h, 6, 'flat', 121, sx=6, sy=5, lo=0.25, hi=0.7, lane_w=0.25, lane_d=0.35)
    gas = ground(h, 1, 'flat', 122)
    edge = A.noise2(77, 3, 2)
    th = h // 8
    for ty in range(th):
        d = min(ty, th - 1 - ty)                 # tiles from the top / bottom of the section
        for tx in range(20):
            if d < 7 and edge(tx, ty) * 7 > d:   # ragged edge: gas reaches 0-7 tiles into the ice
                cv.pal[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8] = gas.pal[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
                cv.col[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8] = gas.col[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
    return cv

def m1_gap(h):
    return ground(h, 1, 'flat', 151)

def m1_convoy(h):
    return ground(h, 1, 'flat', 181, objs=objects_only(PT.convoy_canvas(h, seed=81), {2, 6, 7}))

def m1_wreck(h):
    return ground(h, 1, 'flat', 131, lo=0.32, hi=0.8, objs=objects_only(PT.wreck_canvas(h, seed=31), {2, 6, 7}))

def m1_approach(h):
    # the gas thins out into open space just before the Kraken's lair
    return ground(h, 1, 'flat', 161, ramp=(0.0, 1.0))

# ======================================================================= mission 2
def m2_open(h):
    return ground(h, 1, 'flat', 201, ramp=(1.0, 0.5))

def m2_storm(h, seed, density, lit_frac, pylons=False):
    obj = objects_only(art_s2.storm_canvas(h, seed, density=density, lit_frac=lit_frac, pylons=pylons), {2, 3, 6, 7})
    return ground(h, 1, 'flat', seed + 20, sx=8, sy=6, lane_w=0.35, lane_d=0.5, objs=obj)

def m2_approach(h):
    return ground(h, 1, 'flat', 205, ramp=(0.0, 1.0))

# ======================================================================= mission 3
def m3_islands(h, seed, cabins=False, density=1.0):
    obj = objects_only(art_s3.barrens_canvas(h, seed, cabins=cabins, density=density), {2, 3, 6, 7})
    return ground(h, 1, 'flat', seed + 30, sx=7, sy=6, lo=0.28, hi=0.75, lane_w=0.0, objs=obj)

def m3_approach(h):
    return ground(h, 1, 'flat', 305, ramp=(0.0, 1.0), lane_w=0.0)

# ======================================================================= mission 4
def tech_column(cv, x0, y0, w, h, seed, D=2, L=3):
    """a block of the mining colony seen from above: panels, tanks, pipes, lit windows.
    Built on the 8px grid so the blocks repeat as whole tiles."""
    r = random.Random(seed)
    cv.rect(x0, y0, x0 + w, y0 + h, D, 1)
    cv.rect(x0, y0, x0 + w, y0 + 1, D, 3); cv.rect(x0, y0, x0 + 1, y0 + h, D, 3)
    cv.rect(x0, y0 + h - 1, x0 + w, y0 + h, D, 0 + 1)
    y = y0 + 2
    while y < y0 + h - 8:
        kind = r.choice(['tank', 'panel', 'vent', 'tank', 'panel'])
        if kind == 'tank':                       # cylinder seen from above: lit disc
            for cx in range(x0 + 4, x0 + w - 4, 8):
                for dy in range(8):
                    for dx in range(8):
                        d = ((dx - 3.5) ** 2 + (dy - 3.5) ** 2) ** 0.5
                        if d < 3.6:
                            c = 3 if (dx + dy) < 6 else 2
                            if d > 2.8: c = 1
                            cv.px(cx - 4 + dx, y + dy, D, c)
            y += 8
        elif kind == 'panel':
            cv.rect(x0 + 2, y, x0 + w - 2, y + 7, D, 2)
            warm = r.random() < 0.3                  # a row of lit windows: one of two looks per row
            for px in range(x0 + 3, x0 + w - 3, 4):
                cv.px(px, y + 2, L, 3 if warm else 2)
                cv.px(px + 1, y + 2, L, 2)
            cv.rect(x0 + 2, y + 6, x0 + w - 2, y + 7, D, 1)
            y += 8
        else:
            for px in range(x0 + 2, x0 + w - 2, 2):
                cv.rect(px, y + 1, px + 1, y + 6, D, 1)
            y += 8

def m4_ground(h, seed, domes, lakes, cracks, ridges, city=False):
    old = art_s4.moon_canvas(h, seed, domes=domes, lakes=lakes, cracks=cracks, ridges=ridges)
    obj = objects_only(old, {2, 3})                       # the domes; ice cracks are now terrain
    if city:
        r = random.Random(seed)
        y = 16
        while y < h - 64:
            hh = r.choice([40, 48, 56, 64])
            for side in (0, 1):
                if r.random() < 0.8:
                    w = r.choice([24, 32])
                    x0 = 0 if side == 0 else 160 - w
                    tech_column(obj, x0, y + side * 16, w, hh, r.randrange(999))
            y += hh + r.choice([16, 24, 32])
    return ground(h, 0, 'flat', seed + 40, sx=7, sy=6, lo=0.25, hi=0.75, lane_w=0.3, lane_d=0.35, objs=obj)
