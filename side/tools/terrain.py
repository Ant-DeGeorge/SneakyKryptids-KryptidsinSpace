"""Overhead terrain for the side-scroller (Aeon Metal Fighters look: dense dithered textures,
raised plateaus with lit rims and cast shadows).

A terrain ("biome") has 4 height levels, each with its own 16x16 periodic texture, all in ONE
4-colour palette. Heights are chosen at tile corners; a tile is drawn from its 4 corner heights
plus its texture phase (tx&1, ty&1), so a whole stage costs ~150-200 unique tiles."""
import math
import numpy as np

BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0
P = 16  # texture period in pixels

def _blur_wrap(v, n):
    for _ in range(n):
        v = (v * 2 + np.roll(v, 1, 0) + np.roll(v, -1, 0) + np.roll(v, 1, 1) + np.roll(v, -1, 1)) / 6
    return v

def field16(seed, blur=2):
    v = np.random.default_rng(seed).random((P, P))
    v = _blur_wrap(v, blur)
    v = (v - v.min()) / (v.max() - v.min() + 1e-9)
    return v

YY, XX = np.mgrid[0:P, 0:P]

# ------------------------------------------------------------------ textures (16x16, colours 0..3)
def tex_speck(base, spk, dens, seed):
    v = field16(seed, 1) + (BAYER[YY % 4, XX % 4] - 0.5) * 0.5
    t = np.full((P, P), base, np.uint8); t[v > 1 - dens] = spk
    return t

def tex_ripple(base, line, seed, dens=0.5):
    """water: short wavy horizontal dashes"""
    t = np.full((P, P), base, np.uint8)
    r = np.random.default_rng(seed)
    for row in (1, 6, 11):
        x0 = r.integers(0, P)
        for k in range(r.integers(5, 9)):
            x = (x0 + k) % P
            y = (row + (1 if (k // 3) % 2 else 0)) % P
            t[y, x] = line
        x1 = (x0 + 9) % P
        for k in range(r.integers(3, 5)):
            t[(row + 3) % P, (x1 + k) % P] = line
    v = field16(seed + 5, 1)
    t[(v > 1 - dens * 0.25) & (t == base)] = line if dens > 0.6 else t[(v > 1 - dens * 0.25) & (t == base)]
    return t

def tex_scales(body, hi, sh, seed, r=3.4, step=8, rows=4):
    """canopy / scales: offset rows of round bumps, lit from the top left"""
    t = np.full((P, P), sh, np.uint8)
    rng = np.random.default_rng(seed)
    centres = []
    dy_step = P // rows
    for j in range(rows):
        cy = j * dy_step + rng.uniform(-0.4, 0.4)
        off = step / 2 if j % 2 else 0
        for k in range(-1, P // step + 1):
            centres.append((k * step + off + rng.uniform(-0.7, 0.7), cy))
    for cx, cy in sorted(centres, key=lambda c: c[1]):
        for yy in range(int(cy) - 6, int(cy) + 7):
            for xx in range(int(cx) - 6, int(cx) + 7):
                ddx, ddy = xx + 0.5 - cx - 0.5, yy + 0.5 - cy - 0.5
                d = math.hypot(ddx, ddy * 1.2)
                if d <= r:
                    lit = -(ddx * 0.8 + ddy) / r
                    t[yy % P, xx % P] = hi if (lit > 0.35) else body
                elif d <= r + 1.0 and ddy > 0.5:
                    t[yy % P, xx % P] = sh
    return t

def tex_crack(base, line, spk, seed, n=3):
    """veins / ice cracks: meandering lines that wrap around the 16x16 tile"""
    t = tex_speck(base, spk, 0.08, seed)
    r = np.random.default_rng(seed)
    for _ in range(n):
        x, y = float(r.integers(0, P)), float(r.integers(0, P))
        ang = r.uniform(0, 2 * math.pi)
        for _ in range(r.integers(10, 18)):
            t[int(y) % P, int(x) % P] = line
            ang += r.uniform(-0.7, 0.7)
            x += math.cos(ang); y += math.sin(ang)
            if r.random() < 0.12:   # short branch
                bx, by, ba = x, y, ang + r.choice([-1.2, 1.2])
                for _ in range(3):
                    bx += math.cos(ba); by += math.sin(ba); t[int(by) % P, int(bx) % P] = line
    return t

def tex_dunes(base, line, seed):
    """diagonal wind streaks (sand / snow drifts)"""
    t = np.full((P, P), base, np.uint8)
    v = field16(seed, 1)
    m = (((XX + 2 * YY) % 8) < 2) & (v > 0.35)
    t[m] = line
    return t

def tex_void(base, star, seed, n=3):
    t = np.full((P, P), base, np.uint8)
    r = np.random.default_rng(seed)
    for _ in range(n):
        t[r.integers(0, P), r.integers(0, P)] = star
    return t

def make_tex(spec, seed):
    kind = spec[0]; a = spec[1:]
    return {'speck': tex_speck, 'ripple': tex_ripple, 'scales': tex_scales, 'crack': tex_crack,
            'dunes': tex_dunes, 'void': tex_void}[kind](*a, seed)

# ------------------------------------------------------------------ autotile
EDGE = (field16(4242, 2) - 0.5) * 0.85 + (np.random.default_rng(77).random((P, P)) - 0.5) * 0.18

class Biome:
    def __init__(self, name, pal, levels, rim_lit=3, rim_dark=0, seed=0):
        """levels: list of 4 texture specs (lowest first). rim colours: lit top-left edge of a
        raised level, shadow cast onto the lower level (down-right)."""
        self.name, self.pal = name, pal
        self.tex = [make_tex(s, seed * 31 + i * 7 + 1) for i, s in enumerate(levels)]
        self.L = len(levels)
        self.rim_lit, self.rim_dark = rim_lit, rim_dark

    def tile(self, c, phase):
        """c = (tl, tr, bl, br) corner heights; phase = (px, py) in {0,8}. Returns 8x8."""
        px, py = phase
        if len(set(c)) == 1:
            return self.tex[c[0]][py:py + 8, px:px + 8].copy()
        E = 2
        n = 8 + 2 * E
        lv = np.zeros((n, n), np.int8)
        tl, tr, bl, br = c
        for y in range(n):
            for x in range(n):
                u = (x - E + 0.5) / 8; v = (y - E + 0.5) / 8
                u = min(1.0, max(0.0, u)); v = min(1.0, max(0.0, v))
                h = (tl * (1 - u) + tr * u) * (1 - v) + (bl * (1 - u) + br * u) * v
                h += EDGE[(py + y - E) % P, (px + x - E) % P]
                lv[y, x] = int(min(self.L - 1, max(0, math.floor(h + 0.5))))
        t = np.zeros((8, 8), np.uint8)
        for y in range(8):
            for x in range(8):
                m = lv[y + E, x + E]
                col = self.tex[m][(py + y) % P, (px + x) % P]
                up, left = lv[y + E - 1, x + E], lv[y + E, x + E - 1]
                if m > 0 and (up < m or left < m):
                    col = self.rim_lit if m >= 2 else max(2, self.rim_lit - 1)
                else:
                    # cast shadow: a higher level 1-2 px up-left of this pixel
                    if lv[y + E - 1, x + E - 1] > m or lv[y + E - 2, x + E - 1] > m or lv[y + E - 1, x + E - 2] > m:
                        col = self.rim_dark
                t[y, x] = col
        return t

# ------------------------------------------------------------------ height fields
class Noise:
    def __init__(self, seed, sx, sy, octaves=3):
        r = np.random.default_rng(seed)
        self.tabs = [r.random((96, 96)) for _ in range(octaves)]
        self.sx, self.sy, self.o = sx, sy, octaves
    def __call__(self, x, y):
        v, a, tot = 0.0, 1.0, 0.0
        for o in range(self.o):
            fx, fy = x / (self.sx / 2 ** o), y / (self.sy / 2 ** o)
            ix, iy = int(math.floor(fx)), int(math.floor(fy)); ux, uy = fx - ix, fy - iy
            ux, uy = ux * ux * (3 - 2 * ux), uy * uy * (3 - 2 * uy)
            T = self.tabs[o]
            a00, a10 = T[iy % 96, ix % 96], T[iy % 96, (ix + 1) % 96]
            a01, a11 = T[(iy + 1) % 96, ix % 96], T[(iy + 1) % 96, (ix + 1) % 96]
            v += a * ((a00 * (1 - ux) + a10 * ux) * (1 - uy) + (a01 * (1 - ux) + a11 * ux) * uy)
            tot += a; a *= 0.5
        return v / tot

def corner_grid(W, H, fn, L):
    g = np.zeros((H + 1, W + 1), np.int8)
    for y in range(H + 1):
        for x in range(W + 1):
            g[y, x] = int(min(L - 1, max(0, fn(x, y) * L)))
    for _ in range(4):           # no height jumps of 2 between neighbouring corners
        ch = False
        for y in range(H + 1):
            for x in range(W + 1):
                for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
                    yy, xx = y + dy, x + dx
                    if yy <= H and 0 <= xx <= W and abs(int(g[y, x]) - int(g[yy, xx])) > 1:
                        g[yy, xx] = g[y, x] + (1 if g[yy, xx] > g[y, x] else -1); ch = True
        if not ch: break
    return g
