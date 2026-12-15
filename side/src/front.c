// Front end: intro, fly-by, title, ship select, star map, launch tunnel, ending.
#pragma bank 2
#include <gb/gb.h>
#include <gb/cgb.h>
#include <string.h>
#include "core.h"
#include "gen.h"
#include "game.h"
#include "../../src/sound.h"

static uint8_t skip(void) { input_poll(); return joy_new & (J_START | J_A | J_B); }

static void show_img(const Img *im, uint8_t lcdc) {
    DISPLAY_OFF;
    n_sp_cnt = 0;
    oam_clear();
    load_font();
    ld_img(im, 0);
    n_scx = n_scy = 0; n_wy = 144;
    SCX_REG = SCY_REG = 0;
    fade_lv = 8; fade_to = 0; pal_commit();
    screen_on(lcdc);
}

static void spr_word(uint8_t x, uint8_t y, const char *s, uint8_t pal) {
    static const char L[] = "PUSHTARCONIE?D0123";
    while (*s) {
        uint8_t k = 0;
        if (*s != ' ') { while (L[k] && L[k] != *s) k++; oam_add(x, y, S1_LET + k * 2, 0x08 | pal); }
        x += 8; s++;
    }
}

void run_intro(void) BANKED {
    uint8_t t, k, done = 0;
    uint16_t f;
    // 1. nebula + logo
    show_img(&img_title, LCDC_BASE);
    music_play(MUS_TITLE);
    fade_in(0, 3);
    for (f = 0; f < 200 && !done; f++) { wait_vbl_done(); if (skip()) done = 1; }
    fade_out(0, 3);
    // 2. letterboxed fly-by: the panorama pans past the planet
    if (!done) {
        show_img(&img_cine, LCDC_BASE);
        fade_in(0, 4);
        for (f = 0; f < 300 && !done; f++) {
            wait_vbl_done();
            n_scx = (uint8_t)((f * 5) >> 4);
            if (skip()) done = 1;
        }
        fade_out(0x7FFF, 2);      // white flash
    }
    // 3. title: logo band + warping checkerboard, PUSH START
    show_img(&img_press, LCDC_BASE);
    ld_spr_tiles(BANK_spr_bank1, 1, 0, 118, spr_bank1);
    pal_set_ob(BANK_pal_common, 1, 1, pal_common);
    fade_in(0x7FFF, 2);
    t = 0;
    while (1) {
        wait_vbl_done(); input_poll(); t++;
        // splits: checker lines wobble sideways, the logo band (lines 16..71) holds still
        k = 0;
        {
            uint8_t ln;
            for (ln = 8; ln < 144; ln += 8) {
                n_sp_line[k] = ln;
                if (ln >= 16 && ln < 72) n_sp_scx[k] = 0;
                else n_sp_scx[k] = (uint8_t)(t >> 1) + (uint8_t)(SIN((ln >> 1) + t * 2) >> 3);
                n_sp_scy[k] = 0; n_sp_lcdc[k] = LCDC_BASE;
                k++;
            }
            n_scx = (uint8_t)(t >> 1) + (uint8_t)(SIN(t * 2) >> 3);
            n_sp_cnt = k;
        }
        oam_begin();
        if (t & 32) spr_word(48, 120, "PUSH START", 1);
        oam_end();
        if (joy_new & (J_START | J_A)) break;
    }
    sfx_play(SFX_START);
    for (k = 0; k < 30; k++) { wait_vbl_done(); oam_begin(); if (k & 4) spr_word(48, 120, "PUSH START", 1); oam_end(); }
    fade_out(0, 2);
    n_sp_cnt = 0;
    oam_clear();
}

uint8_t run_select(void) BANKED {
    uint8_t s = g_ship, t = 0;
    show_img(img_ships[s], LCDC_BASE);
    music_play(MUS_BRIEF);
    fade_in(0, 2);
    while (1) {
        wait_vbl_done(); input_poll(); t++;
        if (joy_new & (J_LEFT | J_RIGHT)) {
            sfx_play(SFX_SELECT);
            s = (joy_new & J_RIGHT) ? (s == 2 ? 0 : s + 1) : (s == 0 ? 2 : s - 1);
            fade_out(0x7FFF, 1);
            DISPLAY_OFF;
            ld_img(img_ships[s], 0);
            screen_on(LCDC_BASE);
            fade_in(0x7FFF, 1);
        }
        if (joy_new & (J_A | J_START)) break;
    }
    sfx_play(SFX_START);
    wait_frames(20);
    fade_out(0, 2);
    g_ship = s;
    return s;
}

static void label(uint8_t st) {
    // window rows 0-1: "STAGE n" / name, HUD palette (slot 0 of these pictures)
    txt_fill(0, 0, 20, 2, 0, 0, 1);
    txt_put(1, 0, "STAGE", 1, 0);
    txt_num(7, 0, st + 1, 1, 1, 0);
    if (g_cleared & (1 << st)) txt_put(10, 0, "CLEAR", 1, 0);
    txt_put(1, 1, stage_names[st], 1, 0);
}
static void win_band(void) {
    // window shows lines 0..15 only
    n_wx = 7; n_wy = 0;
    n_sp_line[0] = 16; n_sp_scx[0] = 0; n_sp_scy[0] = 0; n_sp_lcdc[0] = LCDC_BASE;
    n_sp_cnt = 1;
}

uint8_t run_map(void) BANKED {
    uint8_t s = 0, t = 0, cx, cy, tx, ty, i;
    // first mission not yet cleared
    for (i = 0; i < 4; i++) if (!(g_cleared & (1 << i))) { s = i; break; }
    show_img(&img_starmap, LCDC_HUD);
    ld_spr_tiles(BANK_spr_ships, 0, SP_SHIP, 18, spr_ships + (uint16_t)g_ship * 18 * 16);
    ld_spr_tiles(BANK_spr_common, 0, SP_FLAME, 46, spr_common);
    pal_set_ob(BANK_pal_ships, 0, 1, pal_ships + g_ship * 4);
    pal_set_ob(BANK_pal_common, 1, 1, pal_common);
    pal_set_ob(BANK_pal_common, 7, 1, pal_common + 4);
    clear_map(0, 0, 1);
    label(s);
    win_band();
    music_play(MUS_MAP);
    cx = map_pos[s * 2] - 4; cy = map_pos[s * 2 + 1] + 8;
    fade_in(0, 2);
    while (1) {
        wait_vbl_done(); input_poll(); t++;
        win_band();
        if (joy_new & (J_RIGHT | J_DOWN)) { s = (s + 1) & 3; sfx_play(SFX_BLIP); label(s); }
        if (joy_new & (J_LEFT | J_UP)) { s = (s - 1) & 3; sfx_play(SFX_BLIP); label(s); }
        tx = map_pos[s * 2] - 4; ty = map_pos[s * 2 + 1] + 8;
        // glide toward the target
        if (cx < tx) cx += (tx - cx + 3) >> 2; else if (cx > tx) cx -= (cx - tx + 3) >> 2;
        if (cy < ty) cy += (ty - cy + 3) >> 2; else if (cy > ty) cy -= (cy - ty + 3) >> 2;
        oam_begin();
        {   // the chosen ship hovers next to the planet, bobbing
            uint8_t y = cy + (SIN(t * 2) >> 5);
            oam_add(cx, y, 0, 0); oam_add(cx + 8, y, 2, 0); oam_add(cx + 16, y, 4, 0);
            oam_add(cx - 7, y, SP_FLAME + ((t >> 1) & 1) * 2, 1);
        }
        // cleared planets get a blinking marker
        for (i = 0; i < 4; i++) if ((g_cleared & (1 << i)) && (t & 16))
            oam_add(map_pos[i * 2] + 8 - 4, map_pos[i * 2 + 1] + 16 - 4, SP_SPARK, 7);
        oam_end();
        if (joy_new & (J_A | J_START)) break;
    }
    sfx_play(SFX_START);
    wait_frames(20);
    fade_out(0, 2);
    n_sp_cnt = 0;
    g_stage = s;
    return s;
}

void run_launch(void) BANKED {
    uint16_t t;
    uint8_t spd = 1, x, y, k, sc = 0, sub = 0;
    uint8_t base;
    show_img(&img_tunnel, LCDC_HUD);
    // big + mid ship into OBJ bank 1 (over the digits; the stage reloads them)
    ld_spr_tiles(BANK_spr_launch, 1, 0, 42, spr_launch + (uint16_t)g_ship * 42 * 16);
    ld_spr_tiles(BANK_spr_ships, 0, SP_SHIP, 18, spr_ships + (uint16_t)g_ship * 18 * 16);
    ld_spr_tiles(BANK_spr_common, 0, SP_FLAME, 46, spr_common);
    pal_set_ob(BANK_pal_ships, 0, 1, pal_ships + g_ship * 4);
    pal_set_ob(BANK_pal_common, 1, 1, pal_common);
    pal_set_ob(BANK_pal_common, 7, 1, pal_common + 4);
    clear_map(0, 0, 1);
    label(g_stage);
    music_play(MUS_WARN);
    fade_in(0, 2);
    for (t = 0; t < 250; t++) {
        wait_vbl_done(); input_poll();
        win_band();
        if (t < 90 && (t & 15) == 0 && spd < 6) spd++;
        sc += spd; n_scx = sc;
        // ship path: slide in, hold with a shiver, boost
        if (t < 60) x = (uint8_t)(t * 3 / 2) - 40;
        else if (t < 170) x = 50 + ((t & 4) ? 1 : 0);
        else x = 50 + (uint8_t)((t - 170) * 2);
        y = 64 + 16 + (SIN(t * 3) >> 5);
        oam_begin();
        if (t < 200) {
            // big ship 64x32: 8 columns x 2 rows of 8x16
            for (k = 0; k < 8; k++) {
                oam_add(x + k * 8, y - 16, k * 2, 0x08);
                oam_add(x + k * 8, y, 16 + k * 2, 0x08);
            }
            base = SP_FLAME + ((t >> 1) & 1) * 2;
            oam_add(x - 7, y - 8, base, 1); oam_add(x - 13, y - 8, base, 1);
            if (t >= 170) { oam_add(x - 21, y - 8, base, 1); oam_add(x - 29, y - 8, base, 1); }
        } else if (t < 220) {
            // the turn: the camera swings overhead, the ship shrinks
            x = 120 - (uint8_t)((t - 200) * 2);
            for (k = 0; k < 5; k++) oam_add(x + k * 8, y - 8, 32 + k * 2, 0x08);
            oam_add(x - 7, y - 8, SP_FLAME, 1);
        } else {
            x = 80 - (uint8_t)((t - 220));
            oam_add(x, y - 8, 0, 0); oam_add(x + 8, y - 8, 2, 0); oam_add(x + 16, y - 8, 4, 0);
            oam_add(x - 7, y - 8, SP_FLAME + ((t >> 1) & 1) * 2, 1);
        }
        oam_end();
        if (t == 170) sfx_play(SFX_WHOOSH);
        if (t >= 196 && t < 228) { fade_to = 0x7FFF; fade_lv = (uint8_t)((t - 196) >> 2); pal_commit(); }
        if (t == 228) { fade_lv = 8; pal_commit(); }
        (void)sub;
    }
    n_sp_cnt = 0;
    music_stop();
}

void run_ending(void) BANKED {
    uint16_t f;
    show_img(&img_starmap, LCDC_BASE);
    music_play(MUS_END);
    txt_fill(1, 5, 18, 8, 0, 0, 0);
    txt_put(3, 6, "MISSION COMPLETE", 0, 0);
    txt_put(3, 8, "ALL KRYPTIDS", 0, 0);
    txt_put(3, 9, "BAGGED. THANKS", 0, 0);
    txt_put(3, 10, "FOR PLAYING!", 0, 0);
    txt_put(3, 12, "SCORE", 0, 0);
    txt_num(10, 12, g_score, 5, 0, 0); txt_put(15, 12, "0", 0, 0);
    fade_in(0, 4);
    for (f = 0; f < 900; f++) { wait_vbl_done(); input_poll(); if (f > 120 && (joy_new & (J_START | J_A))) break; }
    fade_out(0, 4);
}
