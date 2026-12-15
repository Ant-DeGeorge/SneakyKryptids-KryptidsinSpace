"""Stage 3: the Barrens Belt (Nubs Mk II mid-boss, Jersey Devil boss)."""
import paint as PT
import art_s3 as A
import sprites as S
import art_dex as X
import aeon_levels as AL

NAME = "BARRENS BELT"

def build(sb):
    base = sb.slots({0: 'SPACE3', 1: 'FOREST3', 2: 'ROCK', 3: 'PINE', 6: 'CABIN', 7: 'WISPBG'})
    lair = sb.slots({0: 'SPACE3', 1: 'FOREST3', 2: 'ROCK', 3: 'PINE', 6: 'JD0', 7: 'JD1'})
    sb.lib.add('JD0HIT'); sb.lib.add('VOID3')

    # Dec 2026 redraw: dense terrain under every section (tools/aeon_levels.py)
    sb.section('edge0', AL.m3_islands(8 * 48, 301, density=0.5), base)
    sb.section('forest0', AL.m3_islands(8 * 136, 302, density=1.0), base)
    sb.section('cabins0', AL.m3_islands(8 * 96, 303, cabins=True, density=0.9), base)
    sb.section('bog0', AL.m3_islands(8 * 120, 304, density=0.6), base)
    sb.section('approach0', AL.m3_approach(8 * 40), base)
    jd = X.jersey_devil_boss()
    jd[3] = ('fire', jd[3][1])
    sb.boss_image(jd[0][1], jd, lair, stars_seed=306)
    sb.checkpoint(1, sb.sections['cabins0'] - 18 + 20)
    sb.checkpoint(2, sb.sections['approach0'] + 6)

    sb.enemy_pals(['#000000', '#FFF8C0', '#F89020', '#801808'],
                  ['#000000', '#A8A8B4', '#5A6448', '#0A0A08'],     # pukwudgie, Nubs Mk II
                  ['#000000', '#41EEF6', '#D5C5AC', '#3A1E36'],     # devil's eggs, devil's tail
                  ['#000000', '#D5FFF6', '#41EEF6', '#081010'])     # will-o'-the-wisp
    sb.sprite("IMP_A", X.PUK_A, 16, pal=1)
    sb.sprite("IMP_B", X.PUK_B, 16, pal=1)
    sb.sprite("CONE_A", X.EGG_A, 16, pal=2)
    sb.sprite("CONE_B", X.EGG_B, 16, pal=2)
    sb.sprite("WISP_A", X.wisp(True), 16, pal=3)
    sb.sprite("WISP_B", X.wisp(False), 16, pal=3)
    sb.sprite("GUN", S.GUNSHIP_A + ['.' * 32] * 8, 32, 32, pal=1)
    sb.sprite("TAIL_SEG", A.TAIL_SEG, 8, pal=1)
    sb.sprite("TAIL_TIP", A.TAIL_TIP, 8, pal=1)
    return 'JD0HIT'
