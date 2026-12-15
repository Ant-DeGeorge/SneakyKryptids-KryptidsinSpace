"""RGB image -> CGB background: up to 8 palettes of 4 colours, one palette per 8x8 tile.

1. every tile is reduced to at most 4 colours,
2. tiles are clustered into palettes (k-means over tile colour sets, error = per-pixel distance
   after mapping each pixel to the nearest palette colour),
3. pixels are re-mapped to their tile's palette.
Returns an indexed Canvas (slot, colour) ready for cgb.tileize."""
import numpy as np
from PIL import Image
from cgb import Canvas

def _km(pts, k, iters=12, w=None, seed=0):
    pts = np.asarray(pts, float)
    if len(pts) <= k:
        c = list(pts) + [pts[0]] * (k - len(pts))
        return np.array(c)
    r = np.random.default_rng(seed)
    # k-means++ init
    c = [pts[r.integers(len(pts))]]
    for _ in range(1, k):
        d = np.min([((pts - cc) ** 2).sum(1) for cc in c], axis=0)
        if d.sum() == 0: c.append(pts[r.integers(len(pts))]); continue
        c.append(pts[r.choice(len(pts), p=d / d.sum())])
    c = np.array(c)
    for _ in range(iters):
        lab = np.argmin(((pts[:, None] - c[None]) ** 2).sum(2), 1)
        for j in range(k):
            m = lab == j
            if m.any():
                c[j] = np.average(pts[m], axis=0, weights=None if w is None else w[m])
    return c

def tile_colors(t):
    cols, cnt = np.unique(t.reshape(-1, 3), axis=0, return_counts=True)
    return cols, cnt

def convert(img, npal=8, fixed=None, iters=8, seed=1):
    """img: PIL RGB (w, h multiples of 8). fixed: list of palettes (lists of 4 RGB tuples) that
    are kept as they are (e.g. the HUD palette), counted inside npal.
    Returns (Canvas, palettes as lists of 4 RGB tuples)."""
    a = np.array(img.convert('RGB')).astype(int)
    h, w = a.shape[:2]
    th, tw = h // 8, w // 8
    tiles = [a[y * 8:y * 8 + 8, x * 8:x * 8 + 8] for y in range(th) for x in range(tw)]
    # 1. reduce each tile to <= 4 colours
    tsets = []
    for t in tiles:
        cols, cnt = tile_colors(t)
        if len(cols) > 4:
            c = _km(t.reshape(-1, 3), 4, seed=seed)
            cols = np.round(c).astype(int)
            cnt = np.ones(4)
        tsets.append((cols, cnt))
    fixed = fixed or []
    nf = len(fixed)
    nfree = npal - nf
    # 2. initial palettes: cluster tiles by sorted colour signature
    def sig(cols):
        s = sorted(map(tuple, cols), key=lambda c: sum(c))
        s = s + [s[-1]] * (4 - len(s))
        return np.array(s, float).ravel()
    sigs = np.array([sig(c) for c, _ in tsets])
    cent = _km(sigs, nfree, seed=seed)
    pals = [np.array(p, float) for p in fixed] + [c.reshape(4, 3) for c in cent]

    def tile_err(t, p):
        d = ((t.reshape(-1, 1, 3) - p[None]) ** 2).sum(2)
        return d.min(1).sum()

    assign = np.zeros(len(tiles), int)
    for it in range(iters):
        for i, t in enumerate(tiles):
            assign[i] = int(np.argmin([tile_err(t, p) for p in pals]))
        for j in range(nf, npal):
            m = [i for i in range(len(tiles)) if assign[i] == j]
            if not m: continue
            px = np.concatenate([tiles[i].reshape(-1, 3) for i in m])
            # keep exact colours: k-means on the unique colours weighted by count
            u, cnt = np.unique(px, axis=0, return_counts=True)
            if len(u) <= 4:
                p = list(u) + [u[0]] * (4 - len(u))
            else:
                p = _km(u, 4, w=cnt.astype(float), seed=seed + it)
            pals[j] = np.array(p, float)
    pals = [np.round(p).astype(int) for p in pals]
    # order colours dark -> light inside each free palette (colour 0 darkest)
    for j in range(nf, npal):
        pals[j] = pals[j][np.argsort(pals[j].sum(1), kind='stable')]
    cv = Canvas(w, h)
    for i, t in enumerate(tiles):
        p = pals[assign[i]]
        d = ((t.reshape(-1, 1, 3) - p[None]) ** 2).sum(2)
        idx = d.argmin(1).reshape(8, 8)
        y, x = (i // tw) * 8, (i % tw) * 8
        cv.pal[y:y + 8, x:x + 8] = assign[i]
        cv.col[y:y + 8, x:x + 8] = idx
    return cv, [[tuple(int(v) for v in c) for c in p] for p in pals]

def preview(cv, pals, scale=1):
    im = np.zeros((cv.h, cv.w, 3), np.uint8)
    for s, p in enumerate(pals):
        for c in range(4):
            im[(cv.pal == s) & (cv.col == c)] = p[c]
    img = Image.fromarray(im)
    return img.resize((cv.w * scale, cv.h * scale), Image.NEAREST) if scale > 1 else img
