// ROM0: interrupts, palettes/fades, bank-safe loaders, text, OAM, input.
#include <gb/gb.h>
#include <gb/cgb.h>
#include <string.h>
#include "core.h"
#include "gen.h"
#include "../../src/sound.h"

volatile uint8_t n_lcdc = LCDC_BASE, n_scx, n_scy, n_wx = 7, n_wy = 144;
volatile uint8_t frame_count;
uint8_t n_sp_line[MAXSPLIT], n_sp_scx[MAXSPLIT], n_sp_scy[MAXSPLIT], n_sp_lcdc[MAXSPLIT];
volatile uint8_t n_sp_cnt;
static uint8_t c_line[MAXSPLIT], c_scx[MAXSPLIT], c_scy[MAXSPLIT], c_lcdc[MAXSPLIT], c_cnt, c_i;

uint16_t bg_pal[32], ob_pal[32];
static uint16_t out_bg[32], out_ob[32];
static volatile uint8_t pal_dirty;
uint8_t fade_lv, fade_bg_only;
uint16_t fade_to;

static void vbl_isr(void) {
    uint8_t i;
    LCDC_REG = n_lcdc; SCX_REG = n_scx; SCY_REG = n_scy; WX_REG = n_wx; WY_REG = n_wy;
    if (pal_dirty) {
        const uint8_t *p = (const uint8_t *)out_bg;
        BCPS_REG = 0x80; for (i = 64; i; i--) BCPD_REG = *p++;
        p = (const uint8_t *)out_ob;
        OCPS_REG = 0x80; for (i = 64; i; i--) OCPD_REG = *p++;
        pal_dirty = 0;
    }
    c_cnt = n_sp_cnt;
    for (i = 0; i < c_cnt; i++) { c_line[i] = n_sp_line[i]; c_scx[i] = n_sp_scx[i]; c_scy[i] = n_sp_scy[i]; c_lcdc[i] = n_sp_lcdc[i]; }
    c_i = 0;
    LYC_REG = c_cnt ? c_line[0] - 1 : 200;
    frame_count++;
    sound_update();
}

static void lcd_isr(void) {
    uint8_t i = c_i;
    while (STAT_REG & 3) ;            // HBlank of the line before the split
    LCDC_REG = c_lcdc[i]; SCX_REG = c_scx[i]; SCY_REG = c_scy[i];
    i++; c_i = i;
    LYC_REG = (i < c_cnt) ? c_line[i] - 1 : 200;
}

void isr_install(void) {
    CRITICAL {
        add_VBL(vbl_isr);
        add_LCD(lcd_isr);
        STAT_REG = STATF_LYC;
        LYC_REG = 200;
    }
    set_interrupts(VBL_IFLAG | LCD_IFLAG);
}

// ------------------------------------------------------------------ palettes
static uint16_t blend(uint16_t c, uint16_t t, uint8_t l) {
    uint8_t r = c & 31, g = (c >> 5) & 31, b = (c >> 10) & 31;
    uint8_t tr = t & 31, tg = (t >> 5) & 31, tb = (t >> 10) & 31;
    uint8_t k = 8 - l;
    r = (uint8_t)((uint16_t)(r * k + tr * l) >> 3);
    g = (uint8_t)((uint16_t)(g * k + tg * l) >> 3);
    b = (uint8_t)((uint16_t)(b * k + tb * l) >> 3);
    return r | ((uint16_t)g << 5) | ((uint16_t)b << 10);
}
void pal_commit(void) {
    uint8_t i;
    pal_dirty = 0;
    if (!fade_lv) { memcpy(out_bg, bg_pal, 64); memcpy(out_ob, ob_pal, 64); }
    else for (i = 0; i < 32; i++) { out_bg[i] = blend(bg_pal[i], fade_to, fade_lv); out_ob[i] = fade_bg_only ? ob_pal[i] : blend(ob_pal[i], fade_to, fade_lv); }
    pal_dirty = 1;
}
void pal_set_bg(uint8_t bank, uint8_t first, uint8_t n, const uint16_t *src) { ld_copy(bank, bg_pal + (first << 2), src, (uint16_t)n << 3); }
void pal_set_ob(uint8_t bank, uint8_t first, uint8_t n, const uint16_t *src) { ld_copy(bank, ob_pal + (first << 2), src, (uint16_t)n << 3); }
void fade_out(uint16_t to, uint8_t speed) {
    uint8_t l;
    fade_to = to;
    for (l = 1; l <= 8; l++) { fade_lv = l; pal_commit(); wait_frames(speed); }
}
void fade_in(uint16_t from, uint8_t speed) {
    uint8_t l;
    fade_to = from;
    for (l = 7; l != 0xFF; l--) { fade_lv = l; pal_commit(); wait_frames(speed); }
    fade_lv = 0;
}

// ------------------------------------------------------------------ loaders
// set_bkg_data follows LCDC bit 4, which is always "8800" here; ids >= 128 go to 8800-8FFF
void ld_bg_tiles(uint8_t bank, uint8_t vbk, uint8_t first, uint16_t n, const uint8_t *data) {
    uint8_t b = _current_bank, k;
    SWITCH_ROM(bank); VBK_REG = vbk;
    while (n) {
        k = n > 128 ? 128 : (uint8_t)n;
        if ((uint16_t)first + k > 256) k = (uint8_t)(256 - first);
        set_bkg_data(first, k, data);
        data += (uint16_t)k << 4; first += k; n -= k;
    }
    VBK_REG = 0; SWITCH_ROM(b);
}
void ld_spr_tiles(uint8_t bank, uint8_t vbk, uint8_t first, uint16_t n, const uint8_t *data) {
    uint8_t b = _current_bank, k;
    SWITCH_ROM(bank); VBK_REG = vbk;
    while (n) {
        k = n > 128 ? 128 : (uint8_t)n;
        set_sprite_data(first, k, data);
        data += (uint16_t)k << 4; first += k; n -= k;
    }
    VBK_REG = 0; SWITCH_ROM(b);
}
void ld_copy(uint8_t bank, void *dst, const void *src, uint16_t n) {
    uint8_t b = _current_bank; SWITCH_ROM(bank); memcpy(dst, src, n); SWITCH_ROM(b);
}
uint8_t ld_byte(uint8_t bank, const uint8_t *p) { uint8_t v, b = _current_bank; SWITCH_ROM(bank); v = *p; SWITCH_ROM(b); return v; }
uint16_t ld_word(uint8_t bank, const uint16_t *p) { uint16_t v; uint8_t b = _current_bank; SWITCH_ROM(bank); v = *p; SWITCH_ROM(b); return v; }

static uint8_t rowbuf[64];
void ld_screen(uint8_t bank, uint8_t w, uint8_t h, const uint8_t *map, const uint8_t *attr, uint8_t win) {
    uint8_t r, b = _current_bank;
    for (r = 0; r < h; r++) {
        SWITCH_ROM(bank);
        memcpy(rowbuf, map + (uint16_t)r * w, w); memcpy(rowbuf + 32, attr + (uint16_t)r * w, w);
        SWITCH_ROM(b);
        if (win) { set_win_tiles(0, r, w, 1, rowbuf); VBK_REG = 1; set_win_tiles(0, r, w, 1, rowbuf + 32); VBK_REG = 0; }
        else { set_bkg_tiles(0, r, w, 1, rowbuf); VBK_REG = 1; set_bkg_tiles(0, r, w, 1, rowbuf + 32); VBK_REG = 0; }
    }
}
void ld_img(const void *vimg, uint8_t win) {
    const Img *im = (const Img *)vimg;
    if (im->n0) ld_bg_tiles(im->bank, 0, 64, im->n0, im->t0);
    if (im->n1) ld_bg_tiles(im->bank, 1, 0, im->n1, im->t1);
    ld_screen(im->bank, im->w, im->h, im->map, im->attr, win);
    pal_set_bg(im->bank, 0, im->npal, im->pal);
}

// ------------------------------------------------------------------ text
uint8_t txt_tile(char c) {
    uint8_t u = (uint8_t)c;
    if (u >= 'a' && u <= 'z') u -= 32;
    return font_map[u & 0x7F];
}
void txt_put(uint8_t x, uint8_t y, const char *s, uint8_t win, uint8_t attr) {
    uint8_t n = 0;
    while (s[n] && n < 32) { rowbuf[n] = txt_tile(s[n]); rowbuf[32 + n] = attr; n++; }
    if (!n) return;
    if (win) { set_win_tiles(x, y, n, 1, rowbuf); VBK_REG = 1; set_win_tiles(x, y, n, 1, rowbuf + 32); VBK_REG = 0; }
    else { set_bkg_tiles(x, y, n, 1, rowbuf); VBK_REG = 1; set_bkg_tiles(x, y, n, 1, rowbuf + 32); VBK_REG = 0; }
}
void txt_fill(uint8_t x, uint8_t y, uint8_t w, uint8_t h, uint8_t tile, uint8_t attr, uint8_t win) {
    if (win) { fill_win_rect(x, y, w, h, tile); VBK_REG = 1; fill_win_rect(x, y, w, h, attr); VBK_REG = 0; }
    else { fill_bkg_rect(x, y, w, h, tile); VBK_REG = 1; fill_bkg_rect(x, y, w, h, attr); VBK_REG = 0; }
}
void txt_num(uint8_t x, uint8_t y, uint16_t v, uint8_t digits, uint8_t win, uint8_t attr) {
    char s[6]; uint8_t i;
    s[digits] = 0;
    for (i = digits; i; i--) { s[i - 1] = '0' + (uint8_t)(v % 10); v /= 10; }
    txt_put(x, y, s, win, attr);
}

// ------------------------------------------------------------------ OAM
uint8_t oam_n;
static uint8_t oam_rot;
static uint8_t obuf[40 * 4], *ow;
void oam_begin(void) { oam_n = 0; ow = obuf; }
void oam_add(uint8_t x, uint8_t y, uint8_t tile, uint8_t prop) {
    uint8_t *w;
    if (oam_n >= 40) return;
    w = ow; *w++ = y; *w++ = x; *w++ = tile; *w++ = prop; ow = w;
    oam_n++;
}
// entry i lands in slot (rot + i) % 40; the rest are hidden. Entries added first keep priority
// only when the frame is not overloaded, so the player is always added first and rot is applied
// to the others only (slot 0-3 stay the first four entries).
void oam_end(void) {
    uint8_t i, s, first, n;
    uint8_t *p;
    p = &shadow_OAM[0].y;
    for (i = 40; i; i--) { *p = 0; p += 4; }
    n = oam_n;
    if (n <= 4) { memcpy(&shadow_OAM[0], obuf, (uint16_t)n << 2); return; }
    memcpy(&shadow_OAM[0], obuf, 16);
    n -= 4;
    oam_rot += 7; if (oam_rot >= 36) oam_rot -= 36;
    s = oam_rot; first = 36 - s;
    if (n <= first) memcpy(&shadow_OAM[4 + s], obuf + 16, (uint16_t)n << 2);
    else {
        memcpy(&shadow_OAM[4 + s], obuf + 16, (uint16_t)first << 2);
        memcpy(&shadow_OAM[4], obuf + 16 + ((uint16_t)first << 2), (uint16_t)(n - first) << 2);
    }
}
void oam_clear(void) { uint8_t i; for (i = 0; i < 40; i++) shadow_OAM[i].y = 0; oam_n = 0; ow = obuf; }

// ------------------------------------------------------------------ input / misc
uint8_t joy, joy_prev, joy_new;
void input_poll(void) { joy_prev = joy; joy = joypad(); joy_new = joy & ~joy_prev; }

static uint8_t rnd_a = 0x5A, rnd_b = 0x13;
uint8_t rnd(void) {
    uint8_t x = rnd_a;
    x ^= x << 3; x ^= x >> 5; x ^= x << 1;
    if (!x) x = 0x5A;
    rnd_a = x; rnd_b += 0x3B;
    return x ^ rnd_b;
}
void wait_frames(uint8_t n) { while (n--) wait_vbl_done(); }
void screen_off(void) { wait_vbl_done(); DISPLAY_OFF; n_sp_cnt = 0; }
void screen_on(uint8_t lcdc) { n_lcdc = lcdc; LCDC_REG = lcdc; }
void clear_map(uint8_t tile, uint8_t attr, uint8_t win) {
    if (win) { fill_win_rect(0, 0, 32, 32, tile); VBK_REG = 1; fill_win_rect(0, 0, 32, 32, attr); VBK_REG = 0; }
    else { fill_bkg_rect(0, 0, 32, 32, tile); VBK_REG = 1; fill_bkg_rect(0, 0, 32, 32, attr); VBK_REG = 0; }
}

const int8_t sin_tab[64] = {
    0, 6, 12, 19, 24, 30, 36, 41, 45, 49, 53, 56, 59, 61, 63, 64,
    64, 64, 63, 61, 59, 56, 53, 49, 45, 41, 36, 30, 24, 19, 12, 6,
    0, -6, -12, -19, -24, -30, -36, -41, -45, -49, -53, -56, -59, -61, -63, -64,
    -64, -64, -63, -61, -59, -56, -53, -49, -45, -41, -36, -30, -24, -19, -12, -6};
