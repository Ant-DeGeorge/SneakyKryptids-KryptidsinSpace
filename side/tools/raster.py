"""Tiny polygon rasterizer for pixel art: shapes are drawn in a design space, scaled to a pixel
size, with an automatic dark outline."""
import numpy as np
from PIL import Image, ImageDraw

def render(shapes, design_w, design_h, out_w, out_h, ss=4, outline=1, rot=0.0, cx=None, cy=None, shear=0.0):
    """shapes: list of (colour 1..3, [(x,y),...]) in design units, drawn in order.
    rot: degrees (positive = nose up), shear: pixels of vertical shift per design unit of x.
    Returns uint8 array out_h x out_w with colours 0..3 (0 transparent)."""
    W, H = out_w * ss, out_h * ss
    sx, sy = W / design_w, H / design_h
    im = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(im)
    import math
    cx = design_w / 2 if cx is None else cx; cy = design_h / 2 if cy is None else cy
    ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    for col, pts in shapes:
        q = []
        for x, y in pts:
            dx, dy = x - cx, y - cy
            x2 = cx + dx * ca + dy * sa
            y2 = cy - dx * sa + dy * ca + shear * (x - cx)
            q.append((x2 * sx, y2 * sy))
        d.polygon(q, fill=col)
    a = np.array(im)
    # downsample: majority of non-zero sub-pixels decides coverage, then most common colour
    a = a.reshape(out_h, ss, out_w, ss).transpose(0, 2, 1, 3).reshape(out_h, out_w, ss * ss)
    out = np.zeros((out_h, out_w), np.uint8)
    for y in range(out_h):
        for x in range(out_w):
            v = a[y, x]; nz = v[v > 0]
            if len(nz) * 2 >= ss * ss * 0.9:
                out[y, x] = np.bincount(nz).argmax()
    if outline:
        m = out > 0
        o = np.zeros_like(m)
        o[1:] |= m[:-1]; o[:-1] |= m[1:]; o[:, 1:] |= m[:, :-1]; o[:, :-1] |= m[:, 1:]
        edge = o & ~m
        # inner outline: colour-1 border just inside the silhouette reads better at small sizes
        inner = m & ~(np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1))
        if outline == 2: out[edge] = 1
        else: out[inner] = 1
    return out

def from_strings(rows):
    return np.array([[0 if ch == '.' else int(ch) for ch in r] for r in rows], np.uint8)

def show(arrs, cols, scale=8):
    """quick preview of several sprites side by side (cols: list of 4 hex colours)"""
    from cgb import hx
    h = max(a.shape[0] for a in arrs); w = sum(a.shape[1] + 2 for a in arrs)
    im = np.full((h, w, 3), 40, np.uint8)
    x = 0
    for a in arrs:
        for c in range(1, 4):
            im[:a.shape[0], x:x + a.shape[1]][a == c] = hx(cols[c])
        x += a.shape[1] + 2
    return Image.fromarray(im).resize((w * scale, h * scale), Image.NEAREST)
