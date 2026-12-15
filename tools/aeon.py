"""Dense tile-based terrain for the redrawn missions (a late-GBC shmup look: no empty black,
dithered textures, raised plateaus with lit rims, banded depth).

The terrain is an autotile: a height (0..L-1) is chosen at every tile corner, and each 8x8 tile is
drawn from its four corner heights. So the number of different tiles depends on the corner
combinations, not on the level length (a whole section costs ~40-80 tiles).

Every level of one terrain uses ONE palette slot, so one tile never needs two palettes:
  colour 0 = deepest, 1 = dark, 2 = mid, 3 = light.
"""
import math, random
import numpy as np
from paint import Canvas

BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0
def _periodic(seed, amp, waves=2):
    """smooth random field with period 8 in x and y (tiles side by side join without a seam):
    random values blurred with wrap-around."""
    v = np.random.default_rng(seed).random((8, 8))
    for _ in range(waves):
        v = (v + np.roll(v, 1, 0) + np.roll(v, -1, 0) + np.roll(v, 1, 1) + np.roll(v, -1, 1)) / 5
    v = v - v.mean(); v = v / (np.abs(v).max() + 1e-9)
    return v * amp
EDGE_NOISE = _periodic(1234, 0.42) + np.random.default_rng(99).uniform(-0.08, 0.08, (8, 8))

# texture of the inside of each height level: (base colour, speckle colour, speckle density)
TEX = {
    'flat':   [(0, 1, 0.10), (1, 2, 0.28), (2, 3, 0.22)],
    'bright': [(0, 1, 0.18), (2, 1, 0.20), (3, 2, 0.30)],
    'gas':    [(0, 1, 0.14), (1, 2, 0.35), (2, 3, 0.30)],
    'deep':   [(0, 1, 0.06), (1, 0, 0.30), (2, 1, 0.25)],
}

def _fill(level, style, variant):
    """8x8 interior texture of one level: a smooth wavy field, dithered between two colours, so it
    reads as clouds / grain rather than salt and pepper. Several variants break up repetition."""
    base, spk, dens = TEX[style][min(level, len(TEX[style]) - 1)]
    sid = 1000 + level * 37 + variant * 101 + sorted(TEX).index(style) * 7
    v = _periodic(sid, 1.0, 1) * 0.5 + 0.5                      # 0..1
    v = v + np.random.default_rng(sid).uniform(-0.12, 0.12, (8, 8))
    yy, xx = np.mgrid[0:8, 0:8]
    m = v + (BAYER[yy % 4, xx % 4] - 0.5) * 0.35 > 1 - dens
    t = np.full((8, 8), base, np.uint8)
    t[m] = spk
    return t

class Terrain:
    def __init__(self, levels=3, style='flat', rims=True, variants=4):
        self.L, self.style, self.rims, self.nv = levels, style, rims, variants
        self.cache = {}

    def level_px(self, c, ext=1):
        """per-pixel level for a tile with corners c=(tl,tr,bl,br), with an `ext` pixel border."""
        n = 8 + 2 * ext
        out = np.zeros((n, n), np.int8)
        tl, tr, bl, br = c
        for y in range(n):
            for x in range(n):
                u = min(1.0, max(0.0, (x - ext + 0.5) / 8)); v = min(1.0, max(0.0, (y - ext + 0.5) / 8))
                h = (tl * (1 - u) + tr * u) * (1 - v) + (bl * (1 - u) + br * u) * v
                h += EDGE_NOISE[(y - ext) % 8, (x - ext) % 8]
                out[y, x] = int(min(self.L - 1, max(0, math.floor(h + 0.5))))
        return out

    def tile(self, c, variant):
        k = (c, variant if len(set(c)) == 1 else 0)
        if k in self.cache: return self.cache[k]
        if len(set(c)) == 1:
            t = _fill(c[0], self.style, variant)
        else:
            lv = self.level_px(c)
            t = np.zeros((8, 8), np.uint8)
            fills = [_fill(l, self.style, 0) for l in range(self.L)]
            for y in range(8):
                for x in range(8):
                    m = lv[y + 1, x + 1]
                    col = fills[m][y, x]
                    if self.rims and m > 0:
                        if lv[y, x + 1] < m or lv[y + 1, x] < m:          # lit from the top left
                            col = 3 if m == self.L - 1 else 2
                        elif lv[y + 2, x + 1] < m or lv[y + 1, x + 2] < m:  # shadow edge
                            col = 0 if m == 1 else 1
                    t[y, x] = col
        self.cache[k] = t
        return t

def corners(h_tiles, field, levels, seed):
    """(h_tiles+1) x 21 grid of integer heights from field(x, y) in [0, 1) (y = tile row, top = 0)."""
    g = np.zeros((h_tiles + 1, 21), np.int8)
    for y in range(h_tiles + 1):
        for x in range(21):
            g[y, x] = int(min(levels - 1, max(0, field(x, y) * levels)))
    # no jumps of 2 between neighbours (keeps the tile set small and the rims clean)
    for _ in range(3):
        for y in range(h_tiles + 1):
            for x in range(21):
                for dy, dx in ((0, 1), (1, 0)):
                    yy, xx = y + dy, x + dx
                    if yy <= h_tiles and xx < 21 and abs(int(g[y, x]) - int(g[yy, xx])) > 1:
                        g[yy, xx] = g[y, x] + (1 if g[yy, xx] > g[y, x] else -1)
    return g

def paint_terrain(cv, slot, terr, grid, y0=0, seed=0, mask=None, plain=None):
    """Draw the autotiled terrain into cv (rows y0.. in pixels). mask(tx, ty) -> False skips a tile."""
    rng = random.Random(seed)
    h_tiles = grid.shape[0] - 1
    for ty in range(h_tiles):
        for tx in range(20):
            if mask is not None and not mask(tx, ty): continue
            c = (int(grid[ty, tx]), int(grid[ty, tx + 1]), int(grid[ty + 1, tx]), int(grid[ty + 1, tx + 1]))
            v = rng.randrange(terr.nv)
            t = terr.tile(c, 0 if plain is not None and plain[ty, tx] else v)
            Y = y0 + ty * 8
            if Y + 8 > cv.h: continue
            cv.pal[Y:Y + 8, tx * 8:tx * 8 + 8] = slot
            cv.col[Y:Y + 8, tx * 8:tx * 8 + 8] = t

# ---------------------------------------------------------------- fields
def noise2(seed, sx, sy, octaves=3):
    """smooth value noise on the tile grid; sx/sy = feature size in tiles."""
    r = np.random.default_rng(seed)
    tabs = [r.random((64, 64)) for _ in range(octaves)]
    def f(x, y):
        v, a, tot = 0.0, 1.0, 0.0
        for o in range(octaves):
            fx, fy = x / (sx / 2 ** o), y / (sy / 2 ** o)
            ix, iy = int(math.floor(fx)), int(math.floor(fy)); ux, uy = fx - ix, fy - iy
            ux, uy = ux * ux * (3 - 2 * ux), uy * uy * (3 - 2 * uy)
            T = tabs[o]
            a00, a10 = T[iy % 64, ix % 64], T[iy % 64, (ix + 1) % 64]
            a01, a11 = T[(iy + 1) % 64, ix % 64], T[(iy + 1) % 64, (ix + 1) % 64]
            v += a * ((a00 * (1 - ux) + a10 * ux) * (1 - uy) + (a01 * (1 - ux) + a11 * ux) * uy)
            tot += a; a *= 0.5
        return v / tot
    return f

def stretch(f, lo=0.3, hi=0.7):
    """map the useful middle of a noise field to 0..1 so all levels show up."""
    return lambda x, y: min(0.999, max(0.0, (f(x, y) - lo) / (hi - lo)))

def ramp(f, h_tiles, top, bottom):
    """multiply a field by a vertical ramp (value at the top row .. at the bottom row)."""
    return lambda x, y: f(x, y) * (top + (bottom - top) * y / max(1, h_tiles))

def canyon(f, width=0.28, depth=0.55, wobble=None):
    """lower the middle columns (a clear flying lane) - width in fraction of the screen."""
    def g(x, y):
        cx = 10 + (wobble(y) if wobble else 0)
        d = abs(x - cx) / 10.0
        k = max(0.0, 1 - d / width)
        return f(x, y) * (1 - depth * k * k * (3 - 2 * k))
    return g

def overlay(cv, src, x=0, y=0):
    """copy src pixels with colour > 0 over cv (objects drawn on the terrain)."""
    h = min(src.h, cv.h - y); w = min(src.w, cv.w - x)
    sx0 = max(0, -x); sy0 = max(0, -y)
    sp = src.pal[sy0:h, sx0:w]; sc = src.col[sy0:h, sx0:w]
    m = sc > 0
    cv.pal[y + sy0:y + h, x + sx0:x + w][m] = sp[m]
    cv.col[y + sy0:y + h, x + sx0:x + w][m] = sc[m]

def footprint(obj, grow=1):
    """tile mask [ty, tx] of where an object canvas has pixels, grown by `grow` tiles."""
    th, tw = obj.h // 8, obj.w // 8
    m = obj.col[:th * 8, :tw * 8].reshape(th, 8, tw, 8).max(axis=(1, 3)) > 0
    for _ in range(grow):
        g = m.copy()
        g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]
        m = g
    return m

def section(h_px, slot, style, field, levels=3, seed=0, rims=True, plain=None):
    """plain: tile mask where the terrain is kept at its lowest level with one fixed tile (under
    objects, so the object tiles repeat exactly as they did over empty space)."""
    cv = Canvas(160, h_px)
    g = corners(h_px // 8, field, levels, seed)
    if plain is not None:
        th = h_px // 8
        for ty in range(th):
            for tx in range(20):
                if plain[ty, tx]:
                    g[ty, tx] = g[ty, tx + 1] = g[ty + 1, tx] = g[ty + 1, tx + 1] = 0
    paint_terrain(cv, slot, Terrain(levels, style, rims), g, seed=seed, plain=plain)
    return cv
