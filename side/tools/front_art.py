"""Front-end pictures (RGB, converted to CGB later): intro nebula + logo, letterboxed fly-by,
title with the warping checkerboard, ship blueprints, star map, launch tunnel."""
import math, sys, os
import numpy as np
from PIL import Image
from cgb import hx

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from gbart import FONT                                   # the main game's 5x7 font
FONT = dict(FONT)
FONT[':'] = [".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."]
FONT['/'] = ["....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."]
FONT["'"] = [".##..", ".##..", "..#..", ".....", ".....", ".....", "....."]
FONT[','] = [".....", ".....", ".....", ".....", ".##..", "..#..", ".#..."]
FONT['+'] = [".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."]
FONT['('] = ["...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."]
FONT[')'] = [".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."]

BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0

def fbm(w, h, scale, octaves=4, seed=0, period_x=None):
    """fractal value noise in [0,1]; period_x makes it tile horizontally"""
    r = np.random.default_rng(seed)
    out = np.zeros((h, w)); tot = 0; amp = 1.0
    for o in range(octaves):
        s = scale / 2 ** o
        gw = int(math.ceil(w / s)) + 2; gh = int(math.ceil(h / s)) + 2
        if period_x: gw = max(1, int(round(period_x / s)))
        g = r.random((gh + 1, gw + 1))
        if period_x: g[:, -1] = g[:, 0]
        ys, xs = np.mgrid[0:h, 0:w]
        fx = xs / s; fy = ys / s
        if period_x: fx = (xs % period_x) / (period_x / gw)
        ix = np.floor(fx).astype(int); iy = np.floor(fy).astype(int)
        ux = fx - ix; uy = fy - iy
        ux = ux * ux * (3 - 2 * ux); uy = uy * uy * (3 - 2 * uy)
        if period_x:
            ix1 = (ix + 1) % gw; ix = ix % gw
        else:
            ix1 = ix + 1
        v = (g[iy, ix] * (1 - ux) + g[iy, ix1] * ux) * (1 - uy) + (g[iy + 1, ix] * (1 - ux) + g[iy + 1, ix1] * ux) * uy
        out += v * amp; tot += amp; amp *= 0.55
    out /= tot
    return (out - out.min()) / (out.max() - out.min() + 1e-9)

def ramp_img(v, cols, dither=0.5):
    """map a [0,1] field to a colour ramp with ordered dithering between steps"""
    h, w = v.shape
    ys, xs = np.mgrid[0:h, 0:w]
    n = len(cols)
    f = v * (n - 1) + (BAYER[ys % 4, xs % 4] - 0.5) * dither
    idx = np.clip(np.round(f), 0, n - 1).astype(int)
    pal = np.array([hx(c) for c in cols], np.uint8)
    return pal[idx]

def stars(img, n, seed, cols=('#F0F4FF', '#9CE8FF'), big=0.15, period=None):
    r = np.random.default_rng(seed)
    h, w = img.shape[:2]
    for _ in range(n):
        x, y = r.integers(0, w), r.integers(0, h)
        c = hx(cols[r.integers(len(cols))])
        img[y, x] = c
        if r.random() < big:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                xx = (x + dx) % w if period else x + dx
                if 0 <= xx < w and 0 <= y + dy < h: img[y + dy, xx] = (np.array(c) * 0.6).astype(np.uint8)

def text(img, s, x, y, col, scale=1, shadow=None, spacing=1):
    cx = x
    for ch in s:
        if ch == ' ': cx += (5 + spacing) * scale; continue
        g = FONT.get(ch.upper())
        if g is None: cx += 6 * scale; continue
        for gy, row in enumerate(g):
            for gx, c in enumerate(row):
                if c == '#':
                    for sy in range(scale):
                        for sx in range(scale):
                            X, Y = cx + gx * scale + sx, y + gy * scale + sy
                            if shadow is not None and 0 <= Y + 1 < img.shape[0] and 0 <= X + 1 < img.shape[1]:
                                if tuple(img[Y + 1, X + 1]) != hx(col): img[Y + 1, X + 1] = hx(shadow)
                            if 0 <= Y < img.shape[0] and 0 <= X < img.shape[1]: img[Y, X] = hx(col)
        cx += (5 + spacing) * scale
    return cx

def text_w(s, scale=1, spacing=1):
    return len(s) * (5 + spacing) * scale - spacing * scale

# ------------------------------------------------------------------ logo
def logo(w=160, h=56, shear=0.25):
    """chunky beveled logo: SNEAKY (2x) over KRYPTID (3x), slanted; returns RGBA array"""
    L = np.zeros((h, w), np.uint8)       # 0 empty, 1 letter
    def put(s, sc, y):
        x0 = (w - text_w(s, sc, 1)) // 2
        cx = x0
        for ch in s:
            g = FONT[ch]
            for gy, row in enumerate(g):
                for gx, c in enumerate(row):
                    if c == '#': L[y + gy * sc:y + gy * sc + sc, cx + gx * sc:cx + gx * sc + sc] = 1
            cx += 6 * sc
    put('SNEAKY', 2, 2)
    put('KRYPTID', 3, 20)
    # slant: shift rows right toward the top
    S = np.zeros_like(L)
    for y in range(h):
        d = int(round((h - y) * shear)) - int(h * shear / 2)
        S[y] = np.roll(L[y], d)
    L = S
    out = np.zeros((h, w, 4), np.uint8)
    grad_top = [hx('#FFFFFF'), hx('#C8FFF8'), hx('#62E6F0'), hx('#2A8CE0'), hx('#2650B8')]
    ys = np.where(L.any(1))[0]
    for y in range(h):
        for x in range(w):
            if L[y, x]:
                # gradient inside each word (by row within the word)
                band = 0 if y < 18 else 1
                y0, y1 = (2, 16) if band == 0 else (20, 41)
                t = min(1, max(0, (y - y0) / (y1 - y0)))
                c = grad_top[min(4, int(t * 4.99))]
                # bevel: top-left edges brighter
                if y > 0 and not L[y - 1, x]: c = hx('#FFFFFF')
                out[y, x, :3] = c; out[y, x, 3] = 255
    # outline + drop shadow
    m = L.astype(bool)
    o = np.zeros_like(m)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            o |= np.roll(np.roll(m, dy, 0), dx, 1)
    edge = o & ~m
    out[edge, :3] = hx('#0A0A28'); out[edge, 3] = 255
    sh = np.roll(np.roll(o, 2, 0), 2, 1) & ~o
    out[sh, :3] = hx('#0A0A28'); out[sh, 3] = 160
    return out

def paste_rgba(img, src, x, y):
    h, w = src.shape[:2]
    for yy in range(h):
        for xx in range(w):
            a = src[yy, xx, 3]
            if a and 0 <= y + yy < img.shape[0] and 0 <= x + xx < img.shape[1]:
                img[y + yy, x + xx] = src[yy, xx, :3] if a == 255 else (img[y + yy, x + xx] * 0.45).astype(np.uint8)

NEB = ['#16166A', '#2C2CA8', '#5C5CDC', '#F0F4FF']

def nebula(w, h, seed, period=None):
    v = fbm(w, h, 48, 5, seed, period)
    m = fbm(w, h, 24, 3, seed + 9, period)
    f = np.clip(v * 0.75 + m * 0.35 - 0.15, 0, 1) ** 1.35
    img = ramp_img(f, NEB[:3], 1.0)
    stars(img, w * h // 90, seed + 3, cols=('#F0F4FF',), big=0.0, period=period)
    return img

# ------------------------------------------------------------------ pictures
def title_img():
    img = nebula(160, 144, 11)
    # darker vignette band behind the logo for contrast
    lg = logo()
    paste_rgba(img, lg, 0, 34)
    text(img, 'KRYPTIDS IN SPACE', (160 - text_w('KRYPTIDS IN SPACE')) // 2, 96, '#F8E070', shadow='#0A0A28')
    text(img, 'AGD PRESENTS', (160 - text_w('AGD PRESENTS')) // 2, 128, '#9CE8FF', shadow='#0A0A28')
    return Image.fromarray(img)

def planet(img, cx, cy, r, cols, seed, light=(-0.6, -0.5), ring=None):
    h, w = img.shape[:2]
    ys, xs = np.mgrid[0:h, 0:w]
    dx, dy = (xs - cx) / r, (ys - cy) / r
    d2 = dx * dx + dy * dy
    m = d2 <= 1
    nz = np.sqrt(np.clip(1 - d2, 0, 1))
    lit = -(dx * light[0] + dy * light[1]) * 0.8 + nz * 0.55
    tex = fbm(w, h, max(6, r / 2.5), 4, seed)
    f = np.clip(lit * 0.75 + (tex - 0.5) * 0.55 + 0.1, 0, 1)
    pc = ramp_img(f, cols, 0.8)
    img[m] = pc[m]
    # atmosphere rim
    rim = (d2 <= 1) & (d2 > 0.86)
    img[rim & (lit > 0.2)] = hx(cols[-1])

def cine_img():
    """256x144 fly-by: letterbox bars, a big planet at the left, a moon to the right (BG scrolls)"""
    W = 256
    img = nebula(W, 144, 23, period=W)
    planet(img, 18, 82, 74, ['#0E3A5A', '#2A7A94', '#6CC8C8', '#E8FFF8'], 5)
    planet(img, 214, 70, 15, ['#1E3A4A', '#4E8A88', '#A8E0C8', '#F0F4FF'], 8)
    img[:24] = hx(NEB[0]); img[120:] = hx(NEB[0])
    img[24] = hx(NEB[1]); img[119] = hx(NEB[1])
    return Image.fromarray(img)

def press_img():
    """256x144: pink diamond checkerboard (period 32) with the logo on a dark band (rows 2-8)"""
    W = 256
    ys, xs = np.mgrid[0:144, 0:W]
    u = ((xs + ys) % 32) < 16
    v = ((xs - ys) % 32) < 16
    chk = u ^ v
    # light ramp per diamond for a 3D feel
    lu = ((xs + ys) % 16) / 16.0
    img = np.zeros((144, W, 3), np.uint8)
    A = [hx('#F07CA8'), hx('#C84C84'), hx('#FFC8DC')]
    B = [hx('#2A0C3A'), hx('#3E1650'), hx('#160626')]
    img[chk & (lu < 0.75)] = A[0]; img[chk & (lu >= 0.75)] = A[1]; img[chk & (lu < 0.12)] = A[2]
    img[~chk & (lu < 0.8)] = B[0]; img[~chk & (lu >= 0.8)] = B[2]; img[~chk & (lu < 0.15)] = B[1]
    # band rows 16..71 (screen rows 2..8 of tiles), logo inside
    band = slice(16, 72)
    img[band] = hx('#0C0626')
    img[16] = hx('#F07CA8'); img[71] = hx('#F07CA8')
    lg = logo()
    paste_rgba(img[:, :160], lg, 0, 17)
    return Image.fromarray(img)

def blueprint_img(name, ship_shapes, blurb, stats, idx):
    """Aeon-style blueprint: blue grid, cyan wireframe of the ship with callouts, data panel"""
    BG, GRID, LINE, HI = '#1C2890', '#2838B0', '#6CF0DC', '#E8FFF8'
    img = np.zeros((144, 160, 3), np.uint8); img[:] = hx(BG)
    for x in range(0, 160, 8): img[:, x] = hx(GRID)
    for y in range(0, 144, 8): img[y, :] = hx(GRID)
    # wireframe: draw polygon outlines, scaled 64x24 -> 2x
    from PIL import ImageDraw
    pim = Image.fromarray(img); d = ImageDraw.Draw(pim)
    ox, oy, s = 14, 12, 2.05
    for col, pts in ship_shapes:
        q = [(ox + x * s, oy + y * s) for x, y in pts]
        d.polygon(q, outline=hx(LINE) if col != 3 else hx(HI))
    # panel lines inside the hull for detail
    for k in range(5):
        x = ox + (14 + k * 8) * s
        d.line([(x, oy + 10 * s), (x, oy + 16 * s)], fill=hx(LINE))
    # callouts
    labels = [('ENGINE', 10, 13, 4, 4), ('COCKPIT', 46, 8, 86, 2), ('CANNON', 60, 14, 118, 66)]
    for lb, px, py, tx, ty in labels:
        X, Y = ox + px * s, oy + py * s
        d.line([(X, Y), (X, ty + 4)], fill=hx(HI)); d.line([(X, ty + 4), (tx + len(lb) * 4, ty + 4)], fill=hx(HI))
    img = np.array(pim)
    for lb, px, py, tx, ty in labels:
        text(img, lb, tx, ty, HI)
    # arrows
    for k in range(4):
        img[34 - k:36 + k, 4 + k] = hx(HI); img[34 - k:36 + k, 155 - k] = hx(HI)
    # data panel
    P0 = 74
    img[P0:] = hx('#1A5A78')
    for x in range(0, 160, 6): img[P0:, x] = hx('#2A7A90')
    for y in range(P0, 144, 6): img[y, :] = hx('#2A7A90')
    img[P0] = hx(HI); img[P0 + 1] = hx('#0A1A40')
    text(img, name, 6, P0 + 6, '#FFFFFF', scale=2, shadow='#0A1A40')
    for i, line in enumerate(blurb):
        text(img, line, 6, P0 + 26 + i * 10, '#E8FFF8', shadow='#0A1A40')
    # stat bars on the right half? (below text) - three rows of bars
    names = ['SPD', 'PWR', 'ARM']
    cols = ['#6CF0DC', '#FFFFFF', '#F07CA8']
    for i, (nm, v) in enumerate(zip(names, stats)):
        y = 128 + (i % 3) * 0
    bx = 100
    for i, (nm, v) in enumerate(zip(names, stats)):
        y = P0 + 28 + i * 10
        text(img, nm, bx, y, '#E8FFF8', shadow='#0A1A40')
        for k in range(6):
            c = cols[i] if k < v else '#0A2A48'
            img[y:y + 6, bx + 20 + k * 6:bx + 24 + k * 6] = hx(c)
    # ship number
    text(img, '%d/3' % (idx + 1), 136, 4, HI)
    return Image.fromarray(img)

def map_img(chart_png):
    """star map: swirling nebula, the four mission planets cut from the main game's star chart"""
    img = nebula(160, 144, 41)
    # darken a little so the planets pop
    ch = np.array(Image.open(chart_png).convert('RGB'))
    bgc = ch[2, 2].astype(int)
    def cut(x0, y0, x1, y1, dx, dy):
        part = ch[y0:y1, x0:x1].astype(int)
        for yy in range(part.shape[0]):
            for xx in range(part.shape[1]):
                p = part[yy, xx]
                if np.abs(p - bgc).sum() > 60 and (p.sum() > 150):
                    img[dy + yy, dx + xx] = p
    # (crop boxes in the 160x144 chart, destination)
    POS = [(5, 19, 40, 40, 8, 70), (47, 39, 77, 63, 44, 30), (84, 13, 119, 37, 90, 14), (126, 35, 152, 58, 124, 50)]
    for x0, y0, x1, y1, dx, dy in POS: cut(x0, y0, x1, y1, dx, dy)
    # dotted route
    cs = [(25 + 10 - 14, 76), (58, 42), (106, 26), (136, 64)]
    return Image.fromarray(img), POS

def tunnel_img():
    """256x144 launch tunnel, side view: panelled walls top and bottom, dark lane with light strips.
    Repeats every 64 px so it can scroll forever."""
    W = 256
    img = np.zeros((144, W, 3), np.uint8)
    PINK, PDARK, WHITE, BLUE, BDARK, NAVY = hx('#E88CB0'), hx('#9C4C7C'), hx('#F8F0FF'), hx('#8C9CF0'), hx('#4C58B8'), hx('#141850')
    img[:] = NAVY
    for x in range(W):
        p = x % 64
        # top wall 0..39, bottom wall 104..143 (mirror)
        for y in range(40):
            c = BLUE
            if y < 6: c = PINK if (p // 4) % 2 == 0 else WHITE
            elif y < 10: c = PDARK
            elif y < 30:
                c = BDARK if (p % 16 in (0, 15)) or y in (10, 29) else BLUE
                if 40 <= p < 56 and 14 <= y < 26: c = PDARK if (y + p) % 3 else PINK
                if (p % 16 == 7) and 12 <= y < 28: c = NAVY
            elif y < 34: c = WHITE if p % 8 < 6 else BDARK
            else: c = BDARK if (p % 32) < 28 else NAVY
            img[y, x] = c
            img[143 - y, x] = c
        # lane light strips
        if (p % 32) < 12:
            img[70:74, x] = hx('#6CF0DC'); img[71:73, x] = hx('#E8FFF8')
        if p % 64 in (20, 21, 22):
            img[40:104, x] = hx('#1E2468')
    return Image.fromarray(img)
