"""Stage maps: biome A terrain, biome B terrain that falls away into the abyss, the boss arena.
Builds the column map (tile id + attribute per 8x8, 17 rows), the VRAM tile allocation and the
boss tile states."""
import sys, os, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools'))
from terrain import Biome, Noise, corner_grid, tex_void
import paint as PT, art_s2, art_s3, art_s4

ROWS = 17
A_W, B_W, FALL = 150, 120, 36

STAGES = [
 dict(name='RIMEVEIL LANE', boss='RIMEMAW', music='STAGE',
      A=dict(pal=['#07162A', '#174A6E', '#4E9AC0', '#CFF0FF'],
             lv=[('ripple', 0, 1), ('scales', 1, 2, 0), ('crack', 2, 1, 3), ('speck', 3, 2, 0.25)]),
      B=dict(pal=['#060818', '#1E3470', '#5A7CC8', '#D8E8FF'],
             lv=[('void', 0, 3), ('crack', 1, 0, 2), ('scales', 2, 3, 1), ('speck', 3, 2, 0.2)]),
      bossfn=lambda e, m: PT.kraken(e, m), bpal=('K0', 'K1'), seed=11),
 dict(name='STORMWALL NEBULA', boss='VOLTWAKE', music='STAGE2',
      A=dict(pal=['#120A26', '#3A1E6A', '#8048B0', '#F0C8FF'],
             lv=[('speck', 0, 1, 0.18), ('scales', 1, 2, 0), ('scales', 2, 3, 1), ('speck', 3, 2, 0.3)]),
      B=dict(pal=['#0A0820', '#262C5A', '#4C78B8', '#B8F0FF'],
             lv=[('void', 0, 3), ('crack', 1, 2, 0), ('scales', 2, 3, 1), ('crack', 3, 2, 2)]),
      bossfn=lambda e, m: art_s2.thunderbird(e, m), bpal=('TB0', 'TB1'), seed=22),
 dict(name='BARRENS BELT', boss='ASHMARE', music='STAGE3',
      A=dict(pal=['#0E1A0E', '#24442A', '#4E8040', '#B8D880'],
             lv=[('speck', 0, 1, 0.22), ('scales', 1, 2, 0), ('scales', 2, 3, 1), ('speck', 3, 2, 0.2)]),
      B=dict(pal=['#060E10', '#4A2E1E', '#8C6040', '#E8C090'],
             lv=[('void', 0, 3), ('dunes', 1, 2), ('crack', 2, 1, 3), ('speck', 3, 2, 0.25)]),
      bossfn=lambda e, m: art_s3.jersey_devil(e, m), bpal=('JD0', 'JD1'), seed=33),
 dict(name='FROSTBITE MOON', boss='MARROW', music='STAGE4',
      A=dict(pal=['#0C1218', '#2C3E4C', '#6E8E9C', '#E0F0F8'],
             lv=[('speck', 0, 1, 0.15), ('dunes', 1, 2), ('crack', 2, 1, 3), ('speck', 3, 2, 0.2)]),
      B=dict(pal=['#0A1020', '#12462A', '#38A058', '#B8FFB8'],
             lv=[('void', 0, 3), ('crack', 1, 2, 0), ('scales', 2, 3, 1), ('crack', 3, 2, 2)]),
      bossfn=lambda e, m: art_s4.wendigo(e, m), bpal=('WEN0', 'WEN1'), seed=44),
]
BOSS_STATES = [('open', 'shut'), ('closed', 'shut'), ('angry', 'open')]

# VRAM: BG ids. Font = bank 0 ids 0-63. Terrain index i -> (bank 0, 64+i) for i < 192, else (bank 1, i-192)
def vram_of(i):
    return (0, 64 + i) if i < 192 else (1, i - 192)
VRAM_MAX = 192 + 256

class Pool:
    """tile pool with flip de-duplication; index = position in the pool"""
    def __init__(self, start=0):
        self.t, self.idx, self.start = [], {}, start
    def add(self, t, flips=True):
        t = np.ascontiguousarray(t, np.uint8)
        k = t.tobytes()
        if k in self.idx: return self.idx[k]
        if flips:
            for f, a in ((1, t[:, ::-1]), (2, t[::-1, :]), (3, t[::-1, ::-1])):
                kk = np.ascontiguousarray(a).tobytes()
                if kk in self.idx:
                    n, f0 = self.idx[kk]; return (n, f0 ^ f)
        n = self.start + len(self.t); self.t.append(t); self.idx[k] = (n, 0)
        return (n, 0)

def attr(slot, n, f):
    b, tid = vram_of(n)
    return tid, slot | (b << 3) | ((f & 1) << 5) | ((f >> 1) << 6)

def rot_boss(cv):
    """boss canvas (facing down) -> facing left: rotate clockwise. returns (pal, col) arrays"""
    return np.rot90(cv.pal, -1).copy(), np.rot90(cv.col, -1).copy()

def build(si):
    S = STAGES[si]
    seed = S['seed']
    bA = Biome('A', S['A']['pal'], S['A']['lv'], seed=seed)
    bB = Biome('B', S['B']['pal'], S['B']['lv'], seed=seed + 1)
    # boss canvases
    states = []
    for e, m in BOSS_STATES:
        p, c = rot_boss(S['bossfn'](e, m))
        states.append((p, c))
    bh, bw = states[0][1].shape          # rotated: width 64, height 96..128
    assert bw == 64, bw
    bt_h = bh // 8
    boss_row = max(0, (136 - bh) // 2 // 8)
    boss_col = A_W + B_W + FALL
    ncols = boss_col + 10
    W = ncols
    # ---- height fields
    nA = Noise(seed, 13, 8); nB = Noise(seed + 5, 11, 7)
    def fA(x, y):
        v = (nA(x, y) - 0.27) / 0.5
        return min(0.999, max(0.0, v))
    def fB(x, y):
        v = (nB(x, y) - 0.25) / 0.5
        # fall away into the abyss over the last FALL columns, flat abyss in the arena
        k = (x - (A_W + B_W)) / FALL
        if k > 0: v = v * max(0.0, 1 - k) - 0.25 * k
        # first columns of B start high (cliffs rising out of A)
        return min(0.999, max(0.0, v))
    gA = corner_grid(A_W + 8, ROWS, fA, 4)
    gB = corner_grid(W - A_W + 8, ROWS, lambda x, y: fB(x + A_W - 4, y), 4)
    # boundary between A and B: per tile row, around column A_W
    rb = Noise(seed + 9, 5, 3)
    border = [A_W - 3 + int(rb(0, y) * 6) for y in range(ROWS)]
    # ---- tiles
    poolB = Pool(0)                      # B (+ the plain void tile) comes first: shared by everything
    VOID = np.zeros((8, 8), np.uint8)
    void_id = poolB.add(VOID, flips=False)
    tilesB = {}; tilesA = {}
    MAP = np.zeros((W, ROWS, 2), np.uint8)
    useA = []
    for x in range(W):
        for y in range(ROWS):
            if x < border[y]:
                g = gA; gx = x
                c = (int(g[y, gx]), int(g[y, gx + 1]), int(g[y + 1, gx]), int(g[y + 1, gx + 1]))
                useA.append((x, y, bA.tile(c, ((x & 1) * 8, (y & 1) * 8))))
            else:
                g = gB; gx = x - A_W + 4
                c = (int(g[y, gx]), int(g[y, gx + 1]), int(g[y + 1, gx]), int(g[y + 1, gx + 1]))
                t = bB.tile(c, ((x & 1) * 8, (y & 1) * 8))
                in_boss = boss_col <= x < boss_col + 8 and boss_row <= y < boss_row + bt_h
                if x >= A_W + B_W + FALL - 2:
                    # arena: keep the abyss plain around the boss (no stars in boss tiles)
                    if in_boss: t = VOID
                n, f = poolB.add(t)
                MAP[x, y] = attr(2, n, f)
    nB_tiles = len(poolB.t)
    poolA = Pool(nB_tiles)
    for x, y, t in useA:
        n, f = poolA.add(t)
        MAP[x, y] = attr(0, n, f)
    nA_tiles = len(poolA.t)
    # ---- boss tiles: ids from nB_tiles up (re-using biome A's VRAM once A has scrolled away)
    key_ids = {}
    bstates = [[] for _ in states]
    boss_pos = {}
    for ty in range(bt_h):
        for tx in range(8):
            ts = []
            for p, c in states:
                ts.append(c[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8].copy())
            if all(not t.any() for t in ts):
                continue
            k = b''.join(t.tobytes() for t in ts)
            P0 = states[0][0][ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
            C0 = ts[0] if ts[0].any() else ts[2]
            vals, cnt = np.unique(states[0][0][ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8][C0 > 0], return_counts=True)
            slot_src = int(vals[cnt.argmax()]) if len(vals) else 6
            slot = 4 if slot_src == 6 else 5
            if k not in key_ids:
                key_ids[k] = nB_tiles + len(key_ids)
                for si2, t in enumerate(ts): bstates[si2].append(t)
            n = key_ids[k]
            tid, a = attr(slot, n, 0)
            boss_pos[(tx, ty)] = (tid, a)
            MAP[boss_col + tx, boss_row + ty] = (tid, a)
    nboss = len(key_ids)
    assert nB_tiles + nA_tiles <= VRAM_MAX, ('A+B', nB_tiles, nA_tiles)
    assert nB_tiles + nboss <= VRAM_MAX, ('B+boss', nB_tiles, nboss)
    # which boss ids change between states
    var = [i for i in range(nboss) if any(not np.array_equal(bstates[0][i], bstates[s][i]) for s in range(1, len(states)))]
    # boss palettes: slot 6 -> 4, slot 7 -> 5 (colour 0 = abyss colour)
    bp = [list(PT.BG_PALS[S['bpal'][0]]), list(PT.BG_PALS[S['bpal'][1]])]
    bp[0][0] = bp[1][0] = S['B']['pal'][0]
    # hit box / emitters (screen coordinates once the scroll stops with the boss at x = 92)
    bx0 = 92
    c0 = states[0][1]; ys, xs = np.nonzero(c0)
    hit = (bx0 + int(xs.min()) + 4, boss_row * 8 + int(ys.min()) + 6, int(xs.max() - xs.min()) - 8, int(ys.max() - ys.min()) - 12)
    d_mouth = np.argwhere(states[0][1] != states[2][1])
    my, mx = (d_mouth.mean(0) if len(d_mouth) else (bh / 2, 8))
    # emit from the left-most changed pixels (the mouth faces left)
    if len(d_mouth):
        lm = d_mouth[d_mouth[:, 1] <= d_mouth[:, 1].min() + 6]
        my, mx = lm.mean(0)
    d_eye = np.argwhere(states[0][1] != states[1][1])
    ey, ex = d_eye.mean(0) if len(d_eye) else (bh / 3, 20)
    info = dict(ncols=W, boss_col=boss_col, boss_row=boss_row, boss_tw=8, boss_th=bt_h,
                stop_cam=boss_col * 8 - bx0, boss_load_col=A_W + 6,
                hit=hit, mouth=(bx0 + int(mx), boss_row * 8 + int(my)), eye=(bx0 + int(ex), boss_row * 8 + int(ey)),
                void=attr(2, void_id[0], 0))
    pals = [S['A']['pal'], S['A']['pal'], S['B']['pal'], S['B']['pal'], bp[0], bp[1],
            ['#0C0E18', '#2C3448', '#48E0C8', '#F8F8F8'], ['#FFFFFF', '#E8F8FF', '#B0E8FF', '#78C8F8']]
    return dict(map=MAP, tilesB=poolB.t, tilesA=poolA.t, boss_tiles=bstates, nB=nB_tiles, nA=nA_tiles,
                nboss=nboss, var=var, pals=pals, info=info, border=border)

def preview(st, cols=None):
    """RGB preview of the whole stage map (for checking)"""
    from cgb import hx
    from PIL import Image
    M = st['map']; W = M.shape[0]
    alltiles = {}
    for i, t in enumerate(st['tilesB'] + st['tilesA']): alltiles[vram_of(i)] = t
    bosst = {vram_of(st['nB'] + i): t for i, t in enumerate(st['boss_tiles'][0])}
    img = np.zeros((ROWS * 8, W * 8, 3), np.uint8)
    for x in range(W):
        for y in range(ROWS):
            tid, a = M[x, y]
            slot = a & 7; b = (a >> 3) & 1
            src = bosst if slot in (4, 5) else alltiles
            t = src[(b, int(tid))]
            if a & 0x20: t = t[:, ::-1]
            if a & 0x40: t = t[::-1]
            pal = st['pals'][slot]
            for k in range(4): img[y * 8:y * 8 + 8, x * 8:x * 8 + 8][t == k] = hx(pal[k])
    return Image.fromarray(img)
