"""Shared helpers for the side-scroller art: an indexed canvas (palette slot + colour 0-3 per pixel),
tile conversion with flip de-duplication, and C emitters."""
import numpy as np
from PIL import Image

def hx(h):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def rgb555(c):
    r, g, b = hx(c) if isinstance(c, str) else c
    return (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)

class Canvas:
    def __init__(self, w, h, slot=0, col=0):
        self.w, self.h = w, h
        self.pal = np.full((h, w), slot, np.uint8)
        self.col = np.full((h, w), col, np.uint8)
    def px(self, x, y, slot, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.pal[y, x] = slot; self.col[y, x] = c
    def rect(self, x0, y0, x1, y1, slot, c):
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(self.w, x1), min(self.h, y1)
        if x1 > x0 and y1 > y0:
            self.pal[y0:y1, x0:x1] = slot; self.col[y0:y1, x0:x1] = c
    def mask(self, m, slot, c):
        self.pal[m] = slot; self.col[m] = c
    def blit(self, src, x, y, transparent0=True):
        for yy in range(src.h):
            Y = y + yy
            if not 0 <= Y < self.h: continue
            for xx in range(src.w):
                X = x + xx
                if not 0 <= X < self.w: continue
                if transparent0 and src.col[yy, xx] == 0: continue
                self.pal[Y, X] = src.pal[yy, xx]; self.col[Y, X] = src.col[yy, xx]
    def preview(self, pals, scale=1):
        im = np.zeros((self.h, self.w, 3), np.uint8)
        for s, p in pals.items():
            for c in range(4):
                im[(self.pal == s) & (self.col == c)] = hx(p[c])
        img = Image.fromarray(im)
        return img.resize((self.w * scale, self.h * scale), Image.NEAREST) if scale > 1 else img

def tile_bytes(t):
    out = []
    for y in range(8):
        lo = hi = 0
        for x in range(8):
            c = int(t[y][x]); lo |= (c & 1) << (7 - x); hi |= ((c >> 1) & 1) << (7 - x)
        out += [lo, hi]
    return out

class TileSet:
    """Unique 8x8 tiles (as colour-index arrays), de-duplicated with H/V flips."""
    def __init__(self, flips=True, reserve=None):
        self.tiles = []
        self.index = {}
        self.flips = flips
        for t in (reserve or []): self.add(t)
    def add(self, t):
        t = np.asarray(t, np.uint8)
        k = t.tobytes()
        if k in self.index: return self.index[k]
        if self.flips:
            for f, a in ((1, t[:, ::-1]), (2, t[::-1, :]), (3, t[::-1, ::-1])):
                kk = np.ascontiguousarray(a).tobytes()
                if kk in self.index:
                    n, f0 = self.index[kk]
                    return (n, f0 ^ f)
        n = len(self.tiles); self.tiles.append(t)
        self.index[k] = (n, 0)
        return (n, 0)
    def __len__(self): return len(self.tiles)

def tileize(cv, ts, base=0, bank_split=None):
    """Returns (tile map, attr map) as lists of rows. Tile n of the set becomes VRAM tile id
    base+n in bank 0; when bank_split is set, tiles n >= bank_split go to bank 1 as base+n-bank_split.
    attr = palette | bank<<3 | hflip<<5 | vflip<<6."""
    th, tw = cv.h // 8, cv.w // 8
    tm = [[0] * tw for _ in range(th)]; am = [[0] * tw for _ in range(th)]
    for ty in range(th):
        for tx in range(tw):
            P = cv.pal[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
            C = cv.col[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
            vals, cnt = np.unique(P[C > 0], return_counts=True)
            slot = int(vals[cnt.argmax()]) if len(vals) else int(np.bincount(P.ravel()).argmax())
            n, f = ts.add(C)
            bank = 0
            if bank_split is not None and n >= bank_split: n -= bank_split; bank = 1
            tm[ty][tx] = (base + n) & 0xFF
            am[ty][tx] = slot | (bank << 3) | ((f & 1) << 5) | ((f >> 1) << 6)
    return tm, am

def c_bytes(name, data, per=16, static=False):
    s = ('static ' if static else '') + f'const uint8_t {name}[{len(data)}] = {{\n'
    for i in range(0, len(data), per):
        s += '    ' + ','.join(f'0x{b:02X}' for b in data[i:i + per]) + ',\n'
    return s + '};\n'

def c_words(name, data, per=8):
    s = f'const uint16_t {name}[{len(data)}] = {{\n'
    for i in range(0, len(data), per):
        s += '    ' + ','.join(f'0x{w:04X}' for w in data[i:i + per]) + ',\n'
    return s + '};\n'

def pal_words(pals):
    """list of 4-colour palettes -> list of RGB555 words"""
    return [rgb555(c) for p in pals for c in p]

def tiles_data(tiles):
    out = []
    for t in tiles: out += tile_bytes(t)
    return out

def flat(rows):
    return [v for r in rows for v in r]
