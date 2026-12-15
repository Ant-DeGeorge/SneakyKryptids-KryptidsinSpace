// Gameplay: horizontal scrolling over the stage map, player, weapons, enemies, boss, HUD.
#pragma bank 1
#include <gb/gb.h>
#include <gb/cgb.h>
#include <string.h>
#include "core.h"
#include "gen.h"
#include "game.h"
#include "../../src/sound.h"

#define MAXE 10
#define MAXS 12
#define MAXB 14
#define MAXF 10
#define MAXP 3

enum { B_SINE = 1, B_DART, B_SWOOPT, B_SWOOPB, B_DRIFT, B_TANK, B_BEHIND, B_BIG, B_TURRET, B_LOOP };

static const Stage *SD;
static Stage S;                      // copy of the stage record (ROM0, but keep it local and fast)

// camera
static uint16_t cam_x;               // pixels
static uint8_t cam_frac, scroll_spd; // 8.8 per frame
static uint16_t next_col;            // next map column to draw
static uint8_t colbuf[34];

// script
static uint8_t script[6 * 90];
static uint8_t sc_i, sc_n;

// player
uint8_t px, py;               // OAM coords of the 24x16 sprite
static uint8_t p_tilt, p_tiltc, p_inv, p_dead, p_fire, p_speed;
static uint8_t bomb_t, shake;

// shots
static uint8_t s_x[MAXS], s_y[MAXS], s_t[MAXS];
static int8_t s_vy[MAXS];
static uint8_t s_vx[MAXS];
#define S_NONE 0xFF
// enemies
static uint8_t e_beh[MAXE], e_kind[MAXE], e_hp[MAXE], e_t[MAXE], e_st[MAXE], e_arg[MAXE], e_flash[MAXE], e_by[MAXE], e_fire[MAXE];
static uint16_t e_xs[MAXE], e_ys[MAXE];
static int8_t e_vx[MAXE], e_vy[MAXE];
// bullets
static uint16_t b_xs[MAXB], b_ys[MAXB];
static int8_t b_vx[MAXB], b_vy[MAXB];
static uint8_t b_on[MAXB];
// effects
static uint8_t f_x[MAXF], f_y[MAXF], f_t[MAXF], f_k[MAXF];
// pickups
static uint8_t p_x[MAXP], p_y[MAXP], p_k[MAXP], p_t[MAXP];
static uint8_t pick_toggle;

// boss
uint8_t boss_on, boss_state, boss_tile_state, boss_t, boss_pat, boss_flash, boss_dying, boss_loaded, boss_sway;
uint16_t boss_hp, boss_max;
static uint8_t bload_step;

static uint8_t hud_dirty, frame;
static uint8_t result;

// ------------------------------------------------------------------ helpers
static const uint8_t atan_tab[17] = {0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8};
// angle 0..63 (0 = right, 16 = down) from a vector
static uint8_t angle_of(int16_t dx, int16_t dy) {
    uint16_t ax = dx < 0 ? -dx : dx, ay = dy < 0 ? -dy : dy;
    uint8_t a, r;
    if (ax == 0 && ay == 0) return 32;
    if (ax >= ay) { r = (uint8_t)((ay << 4) / ax); a = atan_tab[r]; }
    else { r = (uint8_t)((ax << 4) / ay); a = 16 - atan_tab[r]; }
    // a: 0..16 within quadrant (0 = along x)
    if (dx >= 0) { if (dy >= 0) return a; return (uint8_t)(64 - a) & 63; }
    if (dy >= 0) return 32 - a;
    return 32 + a;
}

static void fire_bullet(uint8_t ox, uint8_t oy, uint8_t ang, uint8_t spd, uint8_t big) {
    uint8_t i;
    for (i = 0; i < MAXB; i++) if (!b_on[i]) break;
    if (i == MAXB) return;
    b_on[i] = big ? 2 : 1;
    b_xs[i] = (uint16_t)ox << 4; b_ys[i] = (uint16_t)oy << 4;
    b_vx[i] = (int8_t)(((int16_t)COS(ang) * spd) >> 6);
    b_vy[i] = (int8_t)(((int16_t)SIN(ang) * spd) >> 6);
}
// aim from an OAM point (centre of the bullet sprite's 8x8 = ox+4, oy+8) at the player
static uint8_t aim(uint8_t ox, uint8_t oy) {
    return angle_of((int16_t)(px + 12) - (int16_t)(ox + 4), (int16_t)(py + 8) - (int16_t)(oy + 8));
}
static void fx_add(uint8_t x, uint8_t y, uint8_t k) {
    uint8_t i;
    for (i = 0; i < MAXF; i++) if (!f_t[i]) break;
    if (i == MAXF) { i = frame % MAXF; }
    f_x[i] = x; f_y[i] = y; f_t[i] = k ? 8 : 20; f_k[i] = k;
}
static void pickup_drop(uint8_t x, uint8_t y) {
    uint8_t i;
    for (i = 0; i < MAXP; i++) if (!p_t[i]) break;
    if (i == MAXP) return;
    p_x[i] = x; p_y[i] = y; p_t[i] = 1;
    // mostly power, a bomb every third drop, a 1UP rarely
    pick_toggle++;
    p_k[i] = (pick_toggle % 7 == 6) ? 2 : (pick_toggle % 3 == 2) ? 1 : 0;
}
static void score_add(uint16_t v) { if (g_score < 65000) g_score += v; hud_dirty = 1; }

// ------------------------------------------------------------------ map streaming
static void draw_col(uint16_t c) {
    uint8_t mx = (uint8_t)c & 31;
    ld_copy(S.map_bank, colbuf, S.map + c * 34, 34);
    set_bkg_tiles(mx, 0, 1, 17, colbuf);
    VBK_REG = 1; set_bkg_tiles(mx, 0, 1, 17, colbuf + 17); VBK_REG = 0;
}

// ------------------------------------------------------------------ HUD (window row 0)
static void hud_draw(void) {
    static uint8_t buf[20];
    uint8_t i;
    buf[0] = T_WEAP; buf[1] = T_WEAP + 1; buf[2] = txt_tile('0' + g_power); buf[3] = 0;
    buf[4] = T_BOMB; buf[5] = txt_tile('0' + g_bombs); buf[6] = 0;
    buf[7] = T_SHIP; buf[8] = T_SHIP + 1; buf[9] = txt_tile('0' + (g_lives > 9 ? 9 : g_lives));
    if (boss_on && !boss_dying) {
        // 4-tile bar: 32 steps
        uint16_t v = boss_max ? (uint16_t)(((uint32_t)boss_hp * 32) / boss_max) : 0;
        for (i = 0; i < 4; i++) {
            uint8_t f = v >= 8 ? 8 : (uint8_t)v;
            buf[10 + i] = T_BAR0 + f; v = v >= 8 ? v - 8 : 0;
        }
    } else { buf[10] = buf[11] = buf[12] = buf[13] = 0; }
    {
        uint16_t s = g_score; int8_t k;
        for (k = 4; k >= 0; k--) { buf[14 + k] = txt_tile('0' + (uint8_t)(s % 10)); s /= 10; }
        buf[19] = txt_tile('0');
    }
    set_win_tiles(0, 0, 20, 1, buf);
    hud_dirty = 0;
}

// ------------------------------------------------------------------ boss tiles
static uint8_t tilebuf[16];
static void boss_set_state(uint8_t s) {
    uint8_t i, vbk, id;
    if (s == boss_tile_state || !S.nvar) return;
    for (i = 0; i < S.nvar; i++) {
        vbk = ld_byte(S.bank, S.var_ids + i * 2); id = ld_byte(S.bank, S.var_ids + i * 2 + 1);
        ld_copy(S.bank, tilebuf, S.states + ((uint16_t)s * S.nvar + i) * 16, 16);
        VBK_REG = vbk; set_bkg_data(id, 1, tilebuf); VBK_REG = 0;
    }
    boss_tile_state = s;
}
static void boss_pal_flash(uint8_t on) {
    static uint16_t save[8];
    uint8_t i;
    if (on) { memcpy(save, bg_pal + 16, 16); for (i = 1; i < 8; i++) if (i != 4) bg_pal[16 + i] = 0x7FFF; }
    else memcpy(bg_pal + 16, save, 16);
    pal_commit();
}
static void boss_clear_tiles(void) {
    uint8_t r, c;
    for (c = 0; c < 8; c++) {
        uint8_t mx = (uint8_t)(S.boss_col + c) & 31;
        for (r = 0; r < S.boss_th; r++) {
            set_bkg_tile_xy(mx, S.boss_row + r, S.void_tile);
            VBK_REG = 1; set_bkg_tile_xy(mx, S.boss_row + r, S.void_attr); VBK_REG = 0;
        }
    }
}

// ------------------------------------------------------------------ enemies
static void spawn(uint8_t beh, uint8_t kind, uint8_t y, uint8_t arg) {
    uint8_t i;
    for (i = 0; i < MAXE; i++) if (!e_beh[i]) break;
    if (i == MAXE) return;
    e_beh[i] = beh; e_kind[i] = kind; e_arg[i] = arg; e_t[i] = 0; e_st[i] = 0; e_flash[i] = 0;
    e_fire[i] = 40 + (rnd() & 31);
    e_by[i] = y + 16;
    e_xs[i] = (uint16_t)176 << 4; e_ys[i] = (uint16_t)(y + 16) << 4;
    e_vx[i] = -20; e_vy[i] = 0;
    e_hp[i] = kind == 0 ? 1 : kind == 1 ? 3 : kind == 2 ? 8 : kind == 3 ? 2 : 60 + g_stage * 15;
    switch (beh) {
    case B_DART: e_vx[i] = -52; break;
    case B_SWOOPT: e_xs[i] = (uint16_t)(130 + (rnd() & 15)) << 4; e_ys[i] = 0; e_vx[i] = -14; e_vy[i] = 34; break;
    case B_SWOOPB: e_xs[i] = (uint16_t)(130 + (rnd() & 15)) << 4; e_ys[i] = (uint16_t)152 << 4; e_vx[i] = -14; e_vy[i] = -34; break;
    case B_DRIFT: e_vx[i] = -9; break;
    case B_TANK: e_vx[i] = -7; break;
    case B_TURRET: e_vx[i] = 0; e_hp[i] = 4; break;
    case B_BEHIND: e_xs[i] = 0; e_vx[i] = 30; break;
    case B_LOOP: e_vx[i] = -30; break;
    case B_BIG: e_xs[i] = (uint16_t)180 << 4; e_vx[i] = -12; break;
    }
}

static void enemy_kill(uint8_t i) {
    uint8_t x = e_xs[i] >> 4, y = e_ys[i] >> 4, k = e_kind[i];
    uint8_t j;
    if (k == 4) {
        for (j = 0; j < 4; j++) fx_add(x + (rnd() & 15), y + (rnd() & 15), 0);
        sfx_play(SFX_EXPL_L); score_add(300);
        pickup_drop(x + 8, y + 8);
    } else {
        fx_add(x, y, 0); sfx_play(SFX_EXPL_S);
        score_add(k == 0 ? 10 : k == 1 ? 20 : k == 2 ? 30 : 15);
        if (e_arg[i] & 0x80) pickup_drop(x, y);
        // storm clouds / cones burst into a ring
        if (k == 2 && e_beh[i] == B_TANK && g_stage >= 1)
            for (j = 0; j < 64; j += 11) fire_bullet(x + 4, y + 4, j, 18, 0);
    }
    e_beh[i] = 0;
}

static void enemy_hit(uint8_t i, uint8_t dmg) {
    if (e_hp[i] > dmg) { e_hp[i] -= dmg; e_flash[i] = 3; sfx_play(SFX_BOSSHIT); }
    else enemy_kill(i);
}

static void enemies_update(void) {
    uint8_t i, x, y, a;
    for (i = 0; i < MAXE; i++) {
        uint8_t b = e_beh[i];
        if (!b) continue;
        e_t[i]++;
        switch (b) {
        case B_SINE: {
            uint8_t amp = (e_arg[i] & 3) * 8 + 6;
            e_xs[i] += e_vx[i];
            e_ys[i] = (uint16_t)((int16_t)e_by[i] + (((int16_t)SIN(e_t[i] * 2 + i * 8) * amp) >> 6)) << 4;
            if (g_stage >= 2 && e_t[i] == 70 && (rnd() & 3) == 0) fire_bullet(e_xs[i] >> 4, (e_ys[i] >> 4) + 4, aim(e_xs[i] >> 4, (e_ys[i] >> 4) + 4), 22, 0);
            break; }
        case B_DART:
            if (e_st[i] == 0) { e_xs[i] += e_vx[i]; if ((e_xs[i] >> 4) < 132 + (i & 7) * 4) { if (e_vx[i] < -4) e_vx[i] += 4; else { e_vx[i] = 0; e_st[i] = 1; e_t[i] = 0; } } }
            else if (e_st[i] == 1) {
                if (e_t[i] == 16) {
                    x = e_xs[i] >> 4; y = e_ys[i] >> 4; a = aim(x, y + 4);
                    fire_bullet(x, y + 4, a, 24, 0);
                    if (g_stage >= 1) { fire_bullet(x, y + 4, a - 4, 24, 0); fire_bullet(x, y + 4, a + 4, 24, 0); }
                    sfx_play(SFX_SPIT);
                }
                if (e_t[i] > 30) { e_st[i] = 2; e_vy[i] = (e_ys[i] >> 4) < 76 ? -10 : 10; }
            } else { if (e_vx[i] > -60) e_vx[i] -= 3; e_xs[i] += e_vx[i]; e_ys[i] += e_vy[i]; }
            break;
        case B_SWOOPT: case B_SWOOPB:
            e_xs[i] += e_vx[i]; e_ys[i] += e_vy[i];
            y = e_ys[i] >> 4;
            if (e_st[i] == 0 && ((b == B_SWOOPT && y + 4 >= py) || (b == B_SWOOPB && y <= py + 4))) e_st[i] = 1;
            if (e_st[i]) { e_vy[i] = (int8_t)(e_vy[i] - (e_vy[i] >> 3) - (e_vy[i] > 0 ? 1 : e_vy[i] < 0 ? -1 : 0)); if (e_vx[i] > -56) e_vx[i] -= 3; }
            if (e_t[i] == 40 && g_stage >= 1) fire_bullet(e_xs[i] >> 4, y + 4, aim(e_xs[i] >> 4, y + 4), 20, 0);
            break;
        case B_DRIFT:
            e_xs[i] += e_vx[i];
            e_ys[i] = (uint16_t)((int16_t)e_by[i] + (SIN(e_t[i]) >> 3)) << 4;
            if (!--e_fire[i]) {
                e_fire[i] = 90 - g_stage * 12;
                x = e_xs[i] >> 4; y = e_ys[i] >> 4;
                if (x < 168) { fire_bullet(x + 4, y + 4, aim(x + 4, y + 4), 20, 1); sfx_play(SFX_SPIT); }
            }
            break;
        case B_TANK:
            e_xs[i] += e_vx[i];
            e_ys[i] = (uint16_t)((int16_t)e_by[i] + (SIN(e_t[i] >> 1) >> 4)) << 4;
            break;
        case B_TURRET:
            // rides the terrain: moves left at the scroll speed (handled in the scroll step)
            if (!--e_fire[i]) {
                e_fire[i] = 70 - g_stage * 8;
                x = e_xs[i] >> 4; y = e_ys[i] >> 4;
                if (x < 168 && x > 20) { a = aim(x + 4, y + 4); fire_bullet(x + 4, y + 4, a, 22, 0); if (g_stage >= 3) fire_bullet(x + 4, y + 4, a + 3, 22, 0); }
            }
            break;
        case B_BEHIND:
            e_xs[i] += e_vx[i];
            e_ys[i] = (uint16_t)((int16_t)e_by[i] + (SIN(e_t[i] * 3) >> 3)) << 4;
            if (e_st[i] == 0 && (e_xs[i] >> 4) > 130) { e_st[i] = 1; fire_bullet(e_xs[i] >> 4, (e_ys[i] >> 4) + 4, aim(e_xs[i] >> 4, (e_ys[i] >> 4) + 4), 22, 0); }
            if (e_st[i] == 1 && e_vx[i] > -50) e_vx[i] -= 3;
            break;
        case B_LOOP:
            if (e_st[i] == 0) { e_xs[i] += e_vx[i]; if ((e_xs[i] >> 4) < 112) { e_st[i] = 1; e_t[i] = 0; e_arg[i] = (e_arg[i] & 0x80) | 0; } }
            else if (e_st[i] == 1) {
                // one turn around a centre 24 px to the left of where the loop starts
                uint8_t ang = e_t[i];
                int16_t cx = 88, cy = e_by[i];
                e_xs[i] = (uint16_t)(cx + ((COS(ang) * 24) >> 6)) << 4;
                e_ys[i] = (uint16_t)(cy + ((SIN(ang) * 24) >> 6)) << 4;
                if (e_t[i] >= 64) { e_st[i] = 2; e_vx[i] = -40; }
            } else e_xs[i] += e_vx[i];
            break;
        case B_BIG:
            if (e_st[i] == 0) { e_xs[i] += e_vx[i]; if ((e_xs[i] >> 4) <= 128) { e_st[i] = 1; e_t[i] = 0; } }
            else {
                e_ys[i] = (uint16_t)(52 + 16 + (SIN(e_t[i]) * 30 >> 6)) << 4;
                x = (e_xs[i] >> 4); y = (e_ys[i] >> 4) + 8;
                if ((e_t[i] & 63) == 20) { a = aim(x, y); fire_bullet(x, y, a, 22, 1); fire_bullet(x, y, a - 5, 22, 0); fire_bullet(x, y, a + 5, 22, 0); sfx_play(SFX_SPIT); }
                if ((e_t[i] & 127) == 84) { for (a = 0; a < 64; a += 8) fire_bullet(x + 8, y, a, 16, 0); }
                if (e_t[i] > 250 && e_st[i] == 1) { e_st[i] = 2; }
                if (e_st[i] == 2) e_xs[i] -= 20;
            }
            break;
        }
        {   // off screen (16-bit positions wrap below 0)
            uint16_t X = e_xs[i], Y = e_ys[i];
            if (X >= 0xC000 || (X < 32 && (b != B_BEHIND || e_st[i]))) e_beh[i] = 0;
            else if (Y >= 0xC000 || Y > (176 << 4) || (Y < (4 << 4) && e_t[i] > 60)) e_beh[i] = 0;
        }
    }
}

// ------------------------------------------------------------------ player weapons
static void add_shot(uint8_t t, uint8_t x, uint8_t y, int8_t vy) {
    uint8_t i;
    for (i = 0; i < MAXS; i++) if (s_t[i] == S_NONE) break;
    if (i == MAXS) return;
    s_t[i] = t; s_x[i] = x; s_y[i] = y; s_vy[i] = vy;
    s_vx[i] = t == 0 ? 8 : t == 1 ? 6 : 5;
}
static void player_fire(void) {
    uint8_t x = px + 20, y = py;
    if (g_ship == 0) {                        // NIGHTJAR: twin ion lance
        p_fire = g_power >= 3 ? 5 : 6;
        if (g_power == 1) add_shot(0, x, y, 0);
        else if (g_power <= 3) { add_shot(0, x, y - 3, 0); add_shot(0, x, y + 3, 0); }
        else { add_shot(0, x, y - 5, 0); add_shot(0, x + 4, y, 0); add_shot(0, x, y + 5, 0); }
        sfx_play(SFX_SHOT);
    } else if (g_ship == 1) {                 // MOTHWING: spread
        p_fire = g_power >= 4 ? 5 : 7;
        add_shot(1, x, y, 0);
        if (g_power >= 2) { add_shot(1, x, y, -12); add_shot(1, x, y, 12); }
        if (g_power >= 3) { add_shot(1, x, y, -26); add_shot(1, x, y, 26); }
        sfx_play(SFX_SHOT2);
    } else {                                  // BRUTE-K: wave cannon
        p_fire = g_power >= 4 ? 9 : 12;
        add_shot(2, x, y, 0);
        if (g_power >= 2) add_shot(2, x - 4, y - 10, -3);
        if (g_power >= 3) add_shot(2, x - 4, y + 10, 3);
        sfx_play(SFX_SHOT2);
    }
}

static uint8_t sub_y[MAXS];
static void shots_update(void) {
    uint8_t i, j, x, y, t, hit, dmg;
    for (i = 0; i < MAXS; i++) {
        t = s_t[i];
        if (t == S_NONE) continue;
        x = s_x[i] + s_vx[i];
        if (x > 172 || x < s_x[i]) { s_t[i] = S_NONE; continue; }
        s_x[i] = x;
        // vy in 1/16 px
        { int16_t v = (int16_t)sub_y[i] + s_vy[i]; while (v >= 16) { s_y[i]++; v -= 16; } while (v < 0) { s_y[i]--; v += 16; } sub_y[i] = (uint8_t)v; }
        y = s_y[i];
        if (y < 8 || y > 156) { s_t[i] = S_NONE; continue; }
        dmg = t == 2 ? 2 : 1;
        // centre of the 8x16 shot sprite is (x+4, y+8)
        hit = 0;
        for (j = 0; j < MAXE; j++) {
            uint8_t ex, ey, w;
            if (!e_beh[j]) continue;
            ex = e_xs[j] >> 4; ey = e_ys[j] >> 4;
            w = e_kind[j] == 4 ? 30 : 14;
            if ((uint8_t)(x + 6 - ex) < w + 2 && (uint8_t)(y + 8 - ey) < w + (t == 2 ? 8 : 0)) {
                enemy_hit(j, dmg); hit = 1;
                if (t != 2 || (e_beh[j] && e_kind[j] >= 2)) break;
            }
        }
        if (!hit && boss_on && !boss_dying && boss_state >= 1) {
            uint8_t bx = S.hx + 8, by = S.hy + 16 - boss_sway;
            if ((uint8_t)(x + 6 - bx) < S.hw && (uint8_t)(y + 8 - by) < S.hh) {
                hit = 1;
                if (boss_hp > dmg) boss_hp -= dmg; else boss_hp = 0;
                if (!(frame & 3)) sfx_play(SFX_BOSSHIT);
                if (!boss_flash && !(frame & 15)) { boss_pal_flash(1); boss_flash = 2; }
                hud_dirty = 1;
            }
        }
        if (hit) {
            fx_add(x + 2, y, 1);
            if (t != 2 || boss_on) s_t[i] = S_NONE;
        }
    }
}

// ------------------------------------------------------------------ player
static void player_die(void) {
    uint8_t k;
    for (k = 0; k < 3; k++) fx_add(px + k * 6, py + (rnd() & 7), 0);
    sfx_play(SFX_HURT);
    p_dead = 90;
    if (g_power > 1) g_power--;
    hud_dirty = 1;
}
static void bomb_go(void) {
    uint8_t i;
    if (!g_bombs || bomb_t) return;
    g_bombs--; hud_dirty = 1;
    bomb_t = 56; shake = 24;
    sfx_play(SFX_BOMB);
    for (i = 0; i < MAXB; i++) b_on[i] = 0;
}

static void player_update(void) {
    uint8_t sp = p_speed, mv = 0;
    if (p_dead) {
        p_dead--;
        if (p_dead == 40) {
            if (!g_lives) { result = RES_OVER; return; }
            g_lives--; hud_dirty = 1;
            px = 8; py = 76; p_inv = 120;
        }
        if (p_dead < 40 && px < 40) px++;
        return;
    }
    sp = g_ship == 0 ? 2 : g_ship == 1 ? ((frame & 1) ? 2 : 1) : ((frame % 3) == 0 ? 2 : 1);
    if (joy & J_UP) { if (py > 16 + sp) py -= sp; else py = 16; mv = 1; }
    if (joy & J_DOWN) { if (py < 132 - sp) py += sp; else py = 132; mv = 2; }
    if (joy & J_LEFT) { if (px > 8 + sp) px -= sp; else px = 8; }
    if (joy & J_RIGHT) { if (px < 140 - sp) px += sp; else px = 140; }
    // banking: hold a direction a few frames to tilt
    if (mv == 1) { if (p_tiltc < 6) p_tiltc++; if (p_tiltc > 3) p_tilt = 1; }
    else if (mv == 2) { if (p_tiltc < 6) p_tiltc++; if (p_tiltc > 3) p_tilt = 2; }
    else { p_tiltc = 0; p_tilt = 0; }
    if (p_fire) p_fire--;
    if ((joy & J_A) && !p_fire) player_fire();
    if (joy_new & J_B) bomb_go();
    if (p_inv) p_inv--;
}

// ------------------------------------------------------------------ bullets / pickups / collisions
static void bullets_update(void) {
    uint8_t i, x, y;
    uint8_t cx = px + 12, cy = py + 8;
    for (i = 0; i < MAXB; i++) {
        if (!b_on[i]) continue;
        b_xs[i] += b_vx[i]; b_ys[i] += b_vy[i];
        x = b_xs[i] >> 4; y = b_ys[i] >> 4;
        if (x > 172 || y > 160 || y < 8) { b_on[i] = 0; continue; }
        if (!p_dead && !p_inv && !bomb_t) {
            // bullet centre (x+4, y+8); player core box 8x4 around (cx, cy)
            if ((uint8_t)(x + 4 - cx + 5) < 10 && (uint8_t)(y + 8 - cy + 3) < 6) { b_on[i] = 0; player_die(); }
        }
    }
}
static void collide_player_enemies(void) {
    uint8_t j;
    if (p_dead || p_inv || bomb_t) return;
    for (j = 0; j < MAXE; j++) {
        uint8_t ex, ey, w;
        if (!e_beh[j]) continue;
        ex = e_xs[j] >> 4; ey = e_ys[j] >> 4;
        w = e_kind[j] == 4 ? 28 : 12;
        if ((uint8_t)(px + 12 - ex - 2) < w && (uint8_t)(py + 8 - ey - 2) < w) {
            if (e_kind[j] < 4) enemy_kill(j);
            player_die();
            return;
        }
    }
    if (boss_on && !boss_dying && px + 20 > S.hx + 8 + 6) { px = S.hx + 8 - 14; }
}
static void pickups_update(void) {
    uint8_t i;
    for (i = 0; i < MAXP; i++) {
        if (!p_t[i]) continue;
        p_t[i]++;
        if (frame & 1) p_x[i]--;
        p_y[i] += (int8_t)(SIN(p_t[i] * 2) >> 5) - (int8_t)(SIN(p_t[i] * 2 - 2) >> 5);
        if (p_x[i] < 4 || p_x[i] > 200) { p_t[i] = 0; continue; }
        if (!p_dead && (uint8_t)(px + 12 - p_x[i] + 2) < 20 && (uint8_t)(py + 8 - p_y[i] + 2) < 20) {
            if (p_k[i] == 0) { if (g_power < 4) { g_power++; sfx_play(SFX_POWER); } else { score_add(100); sfx_play(SFX_PICKUP); } }
            else if (p_k[i] == 1) { if (g_bombs < 5) g_bombs++; sfx_play(SFX_PICKUP); }
            else { if (g_lives < 9) g_lives++; sfx_play(SFX_ONEUP); }
            p_t[i] = 0; hud_dirty = 1;
        }
    }
}

// ------------------------------------------------------------------ boss
static void boss_update(void) {
    uint8_t mx, my, a, k;
    if (!boss_on) return;
    if (boss_state == 0) {                  // arrived: roar
        boss_t++;
        if (boss_t == 1) { music_play(S.boss_music); sfx_play(SFX_ROAR); boss_set_state(2); hud_dirty = 1; }
        if (boss_t == 40) boss_set_state(0);
        if (boss_t > 60) { boss_state = 1; boss_t = 0; boss_pat = 0; }
        return;
    }
    if (boss_dying) {
        boss_dying--;
        if ((boss_dying & 3) == 0) { fx_add(S.hx + 8 + (rnd() % S.hw), S.hy + 16 + (rnd() % S.hh) - boss_sway, 0); sfx_play(SFX_EXPL_S); }
        if ((boss_dying & 15) == 0) sfx_play(SFX_EXPL_L);
        if (boss_flash) { boss_flash = 0; boss_pal_flash(0); }
        if (boss_dying == 48) { fade_to = 0x7FFF; }
        if (boss_dying <= 48 && boss_dying > 40) { fade_lv = 48 - boss_dying; pal_commit(); }
        if (boss_dying == 40) boss_clear_tiles();
        if (boss_dying < 40 && boss_dying >= 32) { fade_lv = boss_dying - 32; pal_commit(); }
        if (boss_dying == 1) result = RES_CLEAR;
        return;
    }
    boss_sway = (uint8_t)(4 + (SIN(boss_t >> 1) >> 4));
    boss_t++;
    mx = S.mx + 8; my = S.my + 16 - boss_sway;
    k = boss_hp < boss_max / 2 ? 1 : 0;      // angrier below half health
    switch (boss_pat) {
    case 0:                                  // spit fans from the mouth
        if (boss_t == 10) boss_set_state(2);
        if (boss_t >= 20 && boss_t <= 80 && (boss_t % (k ? 12 : 20)) == 0) {
            a = angle_of((int16_t)(px + 12) - mx, (int16_t)(py + 8) - my);
            fire_bullet(mx - 4, my - 8, a, 22, 1);
            fire_bullet(mx - 4, my - 8, a - 5, 22, 0); fire_bullet(mx - 4, my - 8, a + 5, 22, 0);
            if (k) { fire_bullet(mx - 4, my - 8, a - 10, 20, 0); fire_bullet(mx - 4, my - 8, a + 10, 20, 0); }
            sfx_play(SFX_SPIT);
        }
        if (boss_t == 90) boss_set_state(0);
        if (boss_t > 110) { boss_pat = 1; boss_t = 0; }
        break;
    case 1:                                  // eye flare: rings
        if (boss_t == 8) boss_set_state(1);
        if (boss_t == 20 || boss_t == 50 || (k && boss_t == 35)) {
            boss_set_state(0);
            for (a = boss_t; a < boss_t + 64; a += k ? 6 : 8) fire_bullet(S.ex + 4, S.ey + 8 - boss_sway, a, 15, 0);
            sfx_play(SFX_THUNDER);
        }
        if (boss_t > 90) { boss_pat = 2; boss_t = 0; }
        break;
    case 2:                                  // call minions
        if (boss_t == 10 || boss_t == 30 || boss_t == 50) { spawn(B_SINE, 0, 20 + (rnd() & 63), 2); spawn(B_SWOOPT + (boss_t & 1), 0, 0, 0); }
        if (boss_t > 80) { boss_pat = 3; boss_t = 0; }
        break;
    default:                                 // sweeping stream
        if (boss_t == 4) boss_set_state(2);
        if ((boss_t & (k ? 3 : 5)) == 0 && boss_t < 70) {
            a = 32 + (SIN(boss_t * 2) >> 3);
            fire_bullet(mx - 4, my - 8, a, 26, 0);
        }
        if (boss_t == 76) boss_set_state(0);
        if (boss_t > 100) { boss_pat = 0; boss_t = 0; }
        break;
    }
    if (boss_flash) { boss_flash--; if (!boss_flash) boss_pal_flash(0); }
    if (!boss_hp) {
        boss_dying = 150; boss_set_state(2);
        score_add(2000);
        for (k = 0; k < MAXB; k++) b_on[k] = 0;
        for (k = 0; k < MAXE; k++) if (e_beh[k]) enemy_kill(k);
        music_stop(); sfx_play(SFX_EXPL_L);
        hud_dirty = 1;
    }
}

// ------------------------------------------------------------------ drawing
static void draw_all(void) {
    uint8_t i, x, y, t, pr;
    oam_begin();
    // player (first: keeps fixed priority slots)
    if (!p_dead && !(p_inv & 2)) {
        t = SP_SHIP + p_tilt * 6;
        oam_add(px, py, t, 0); oam_add(px + 8, py, t + 2, 0); oam_add(px + 16, py, t + 4, 0);
        oam_add(px - 7, py, SP_FLAME + ((frame >> 1) & 1) * 2, 1);
    } else { oam_add(0, 0, 0, 0); oam_add(0, 0, 0, 0); oam_add(0, 0, 0, 0); oam_add(0, 0, 0, 0); }
    // enemies
    for (i = 0; i < MAXE; i++) {
        uint8_t k;
        if (!e_beh[i]) continue;
        x = e_xs[i] >> 4; y = e_ys[i] >> 4; k = e_kind[i];
        pr = e_flash[i] ? 7 : 2 + k;
        if (e_flash[i]) e_flash[i]--;
        if (k < 4) {
            t = SP_ENEMY + k * 8 + ((e_t[i] >> 3) & 1) * 4;
            oam_add(x, y, t, pr); oam_add(x + 8, y, t + 2, pr);
        } else {
            pr = e_flash[i] ? 7 : 6;
            oam_add(x, y, SP_BIG, pr); oam_add(x + 8, y, SP_BIG + 2, pr); oam_add(x + 16, y, SP_BIG + 4, pr); oam_add(x + 24, y, SP_BIG + 6, pr);
            oam_add(x, y + 16, SP_BIG + 8, pr); oam_add(x + 8, y + 16, SP_BIG + 10, pr); oam_add(x + 16, y + 16, SP_BIG + 12, pr); oam_add(x + 24, y + 16, SP_BIG + 14, pr);
        }
    }
    // enemy bullets
    for (i = 0; i < MAXB; i++) if (b_on[i]) oam_add(b_xs[i] >> 4, b_ys[i] >> 4, b_on[i] == 2 ? SP_ORBBIG : SP_ORB + ((frame >> 2) & 1) * 0, 7);
    // shots
    for (i = 0; i < MAXS; i++) {
        t = s_t[i];
        if (t == S_NONE) continue;
        if (t == 0) { oam_add(s_x[i], s_y[i], SP_LANCE, 1); oam_add(s_x[i] - 8, s_y[i], SP_LANCE, 1); }
        else oam_add(s_x[i], s_y[i], t == 1 ? SP_PELLET : SP_WAVE, 1);
    }
    // pickups
    for (i = 0; i < MAXP; i++) if (p_t[i]) {
        t = SP_PICK + p_k[i] * 4;
        pr = (p_t[i] & 8) ? 7 : 1;
        oam_add(p_x[i], p_y[i], t, pr); oam_add(p_x[i] + 8, p_y[i], t + 2, pr);
    }
    // effects
    for (i = 0; i < MAXF; i++) if (f_t[i]) {
        if (f_k[i]) { oam_add(f_x[i], f_y[i], SP_SPARK + (f_t[i] < 4 ? 2 : 0), 7); }
        else {
            t = SP_EXPL + ((20 - f_t[i]) / 5) * 4;
            oam_add(f_x[i], f_y[i], t, 7); oam_add(f_x[i] + 8, f_y[i], t + 2, 7);
        }
        f_t[i]--;
        if (!(frame & 1) && !boss_on) f_x[i]--;
    }
    oam_end();
}

// ------------------------------------------------------------------ continue
static void spr_text(uint8_t x, uint8_t y, const char *s) {
    static const char L[] = "PUSHTARCONIE?D0123";
    while (*s) {
        uint8_t k = 0;
        if (*s != ' ') { while (L[k] && L[k] != *s) k++; oam_add(x, y, S1_LET + k * 2, 0x08 | 1); }
        x += 8; s++;
    }
}
static uint8_t do_continue(void) {
    uint8_t n = 9, t = 0, i, r = 0;
    music_play(MUS_OVER);
    fade_bg_only = 1; fade_to = 0; fade_lv = 5; pal_commit();
    while (1) {
        wait_vbl_done(); input_poll();
        oam_begin();
        spr_text(48, 60, "CONTINUE?");
        // big digit
        oam_add(76, 76, S1_DIGIT + n * 8, 0x08 | 1); oam_add(84, 76, S1_DIGIT + n * 8 + 4, 0x08 | 1);
        oam_add(76, 92, S1_DIGIT + n * 8 + 2, 0x08 | 1); oam_add(84, 92, S1_DIGIT + n * 8 + 6, 0x08 | 1);
        if (g_credits) { char c[9] = "CREDIT 0"; c[7] = '0' + g_credits; spr_text(52, 116, c); }
        oam_end();
        if (g_credits && (joy_new & (J_START | J_A))) {
            g_credits--; g_lives = 2; g_bombs = 2; g_power = 2; g_score = 0;
            sfx_play(SFX_START); hud_dirty = 1;
            music_play(boss_on ? S.boss_music : S.music);
            r = 1; break;
        }
        if (++t >= 50 || (joy_new & J_B)) { t = 0; if (n == 0 || !g_credits) break; n--; sfx_play(SFX_TICK); }
        (void)i;
    }
    fade_bg_only = 0; fade_lv = 0; pal_commit();
    return r;
}

// ------------------------------------------------------------------ stage setup
static void stage_load(void) {
    uint16_t c;
    SD = stages[g_stage];
    memcpy(&S, SD, sizeof(Stage));
    // VRAM: font, terrain, sprites
    load_font();
    ld_bg_tiles(S.bank, 0, 64, S.n0, S.t0);
    if (S.n1) ld_bg_tiles(S.bank, 1, 0, S.n1, S.t1);
    ld_spr_tiles(BANK_spr_ships, 0, SP_SHIP, 18, spr_ships + (uint16_t)g_ship * 18 * 16);
    ld_spr_tiles(BANK_spr_common, 0, SP_FLAME, 46, spr_common);
    ld_spr_tiles(S.bank, 0, SP_ENEMY, 48, S.spr);
    ld_spr_tiles(BANK_spr_bank1, 1, 0, 118, spr_bank1);
    pal_set_bg(S.bank, 0, 8, S.bg_pals);
    pal_set_ob(BANK_pal_ships, 0, 1, pal_ships + g_ship * 4);
    pal_set_ob(BANK_pal_common, 1, 1, pal_common);
    pal_set_ob(BANK_pal_common, 7, 1, pal_common + 4);
    pal_set_ob(S.bank, 2, 5, S.obj_pals);
    // map: first 21 columns
    for (c = 0; c < 21; c++) draw_col(c);
    next_col = 21;
    cam_x = 0; cam_frac = 0; scroll_spd = 0xC0;
    sc_n = S.nscript; ld_copy(S.bank, script, S.script, (uint16_t)sc_n * 6); sc_i = 0;
    // window HUD
    clear_map(0, 6, 1);
    hud_draw();
}

uint8_t run_stage(void) BANKED {
    uint8_t i;
    DISPLAY_OFF;
    n_sp_cnt = 0;
    memset(e_beh, 0, sizeof e_beh); memset(b_on, 0, sizeof b_on); memset(f_t, 0, sizeof f_t); memset(p_t, 0, sizeof p_t);
    memset(s_t, S_NONE, sizeof s_t); memset(sub_y, 0, sizeof sub_y);
    boss_on = boss_state = boss_dying = boss_loaded = boss_flash = boss_sway = 0; boss_tile_state = 0; bload_step = 0;
    stage_load();
    px = 24; py = 76; p_tilt = 0; p_tiltc = 0; p_inv = 60; p_dead = 0; p_fire = 0; bomb_t = 0; shake = 0;
    p_speed = ship_stats[g_ship * 3] >= 4 ? 2 : 1;
    result = 0; frame = 0;
    n_scx = 0; n_scy = 0; n_wx = 7; n_wy = 136;
    fade_lv = 8; fade_to = 0x7FFF; pal_commit();
    oam_clear();
    screen_on(LCDC_HUD); n_lcdc = LCDC_HUD;
    music_play(S.music);
    fade_in(0x7FFF, 2);

    while (!result) {
        wait_vbl_done();
        frame++;
        input_poll();
        if (joy_new & J_START) {      // pause
            sfx_play(SFX_SELECT);
            do { wait_vbl_done(); input_poll(); } while (!(joy_new & J_START));
        }
        // scroll
        if (!boss_on) {
            uint16_t acc = (uint16_t)cam_frac + scroll_spd;
            uint8_t step = acc >> 8;
            cam_frac = (uint8_t)acc;
            if (step) {
                cam_x += step;
                // ground turrets ride the terrain
                for (i = 0; i < MAXE; i++) if (e_beh[i] == B_TURRET) e_xs[i] -= (uint16_t)step << 4;
                for (i = 0; i < MAXP; i++) if (p_t[i] && (frame & 1)) {}
            }
            if (cam_x >= S.stop_cam) { cam_x = S.stop_cam; boss_on = 1; boss_state = 0; boss_t = 0; boss_hp = boss_max = S.boss_hp; }
            while (next_col < S.ncols && ((uint16_t)next_col << 3) < cam_x + 168) { draw_col(next_col); next_col++; }
            // swap biome A's tiles for the boss once A has scrolled away (a few tiles per frame)
            if (!boss_loaded && (cam_x >> 3) >= S.boss_load_col) {
                uint8_t k = bload_step;
                uint16_t n0 = S.bn0, n1 = S.bn1, a = (uint16_t)k * 12;
                if (a < n0) ld_bg_tiles(S.bank, 0, S.bfirst0 + (uint8_t)a, n0 - a > 12 ? 12 : n0 - a, S.bt0 + a * 16);
                else if (a - n0 < n1) { a -= n0; ld_bg_tiles(S.bank, 1, S.bfirst1 + (uint8_t)a, n1 - a > 12 ? 12 : n1 - a, S.bt1 + a * 16); }
                else boss_loaded = 1;
                bload_step++;
            }
            // script
            while (sc_i < sc_n) {
                uint8_t *e = script + sc_i * 6;
                uint16_t col = e[0] | ((uint16_t)e[1] << 8);
                if ((cam_x >> 3) < col) break;
                spawn(e[2], e[3], e[4], e[5]);
                sc_i++;
            }
        }
        player_update();
        if (result == RES_OVER) {
            if (do_continue()) { result = 0; p_dead = 0; px = 8; py = 76; p_inv = 120; hud_draw(); }
            else break;
        }
        shots_update();
        enemies_update();
        bullets_update();
        collide_player_enemies();
        pickups_update();
        boss_update();
        if (bomb_t) {
            bomb_t--;
            if ((bomb_t & 7) == 0) for (i = 0; i < MAXE; i++) if (e_beh[i]) enemy_hit(i, e_kind[i] == 4 ? 12 : 20);
            if ((bomb_t & 7) == 0 && boss_on && boss_state && !boss_dying) { boss_hp = boss_hp > 24 ? boss_hp - 24 : 0; hud_dirty = 1; }
            fade_to = (bomb_t & 4) ? 0x7FFF : 0x7F8C; fade_lv = bomb_t > 40 ? 6 : bomb_t > 20 ? 4 : bomb_t > 4 ? 2 : 0;
            pal_commit();
            if ((bomb_t & 3) == 0) fx_add(16 + (rnd() & 127), 24 + (rnd() & 63) + (rnd() & 31), 0);
        }
        if (shake) shake--;
        n_scx = (uint8_t)cam_x + ((shake & 2) ? 2 : 0);
        n_scy = boss_sway + ((shake & 4) ? 2 : 0);
        if (p_dead == 1 && result == 0 && g_lives == 0) {}
        draw_all();
        if (hud_dirty) hud_draw();
    }
    if (result == RES_CLEAR) {
        uint8_t mxc = (uint8_t)((cam_x >> 3) + 3) & 31;
        music_play(MUS_CLEAR);
        txt_put(mxc, 6, "MISSION CLEAR", 0, 6);
        txt_put(mxc, 8, "BONUS  5000", 0, 6);
        score_add(500); hud_draw();
        for (i = 0; i < 200; i++) {
            wait_vbl_done(); frame++;
            if (px < 168) px += (i > 60) ? 3 : 0;
            draw_all();
        }
        g_cleared |= 1 << g_stage;
    }
    fade_out(result == RES_CLEAR ? 0x7FFF : 0, 3);
    oam_clear();
    return result;
}
