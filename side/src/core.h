// Sneaky Kryptid: Side Run - ROM0 services shared by every bank
#ifndef CORE_H
#define CORE_H
#include <gb/gb.h>
#include <gb/cgb.h>
#include <stdint.h>

// BG tiles at 8800 (signed: ids 0-127 at 9000), OBJ 8x16, BG map 9800, window map 9C00
#define LCDC_BASE (LCDCF_ON | LCDCF_BG8800 | LCDCF_BG9800 | LCDCF_OBJ16 | LCDCF_OBJON | LCDCF_BGON | LCDCF_WIN9C00)
#define LCDC_HUD  (LCDC_BASE | LCDCF_WINON)

extern volatile uint8_t n_lcdc, n_scx, n_scy, n_wx, n_wy;
extern volatile uint8_t frame_count;
// mid-frame register changes: up to 8 per frame, by line (ascending); the main loop fills n_sp_*
// and sets n_sp_cnt; the VBL interrupt latches them for the next frame
#define MAXSPLIT 20
extern uint8_t n_sp_line[MAXSPLIT], n_sp_scx[MAXSPLIT], n_sp_scy[MAXSPLIT], n_sp_lcdc[MAXSPLIT];
extern volatile uint8_t n_sp_cnt;
void isr_install(void);

// palettes: shadow copies, faded into the output buffer, written in VBlank
extern uint16_t bg_pal[32], ob_pal[32];
extern uint8_t fade_lv, fade_bg_only;   // fade_lv 0 = normal, 1..8 toward fade_to (8 = solid)
extern uint16_t fade_to;       // RGB555 target colour (0 black, 0x7FFF white)
void pal_commit(void);         // recompute faded palettes; written at the next VBlank
void pal_set_bg(uint8_t bank, uint8_t first, uint8_t n, const uint16_t *src);
void pal_set_ob(uint8_t bank, uint8_t first, uint8_t n, const uint16_t *src);
void fade_out(uint16_t to, uint8_t speed);
void fade_in(uint16_t from, uint8_t speed);

// bank-safe loaders
void ld_bg_tiles(uint8_t bank, uint8_t vbk, uint8_t first, uint16_t n, const uint8_t *data);
void ld_spr_tiles(uint8_t bank, uint8_t vbk, uint8_t first, uint16_t n, const uint8_t *data);
void ld_copy(uint8_t bank, void *dst, const void *src, uint16_t n);
uint8_t ld_byte(uint8_t bank, const uint8_t *p);
uint16_t ld_word(uint8_t bank, const uint16_t *p);
const void *ld_ptr(uint8_t bank, const void * const *p);
// 20x18 (or w x h) screen image: map + attr arrays (row major) to the BG map at (0,0)
void ld_screen(uint8_t bank, uint8_t w, uint8_t h, const uint8_t *map, const uint8_t *attr, uint8_t win);
// generic image record (see gen.h: Img)
void ld_img(const void *img, uint8_t win);

// text (font = BG tiles 0-63 in VRAM bank 0)
uint8_t txt_tile(char c);
void txt_put(uint8_t x, uint8_t y, const char *s, uint8_t win, uint8_t attr);
void txt_fill(uint8_t x, uint8_t y, uint8_t w, uint8_t h, uint8_t tile, uint8_t attr, uint8_t win);
void txt_num(uint8_t x, uint8_t y, uint16_t v, uint8_t digits, uint8_t win, uint8_t attr);

// OAM builder: entries are spread over rotating slots so overloaded lines flicker evenly
extern uint8_t oam_n;
void oam_begin(void);
void oam_add(uint8_t x, uint8_t y, uint8_t tile, uint8_t prop);   // OAM coords
void oam_end(void);
void oam_clear(void);

// input / misc
extern uint8_t joy, joy_prev, joy_new;
void input_poll(void);
uint8_t rnd(void);
void wait_frames(uint8_t n);
void screen_off(void);
void screen_on(uint8_t lcdc);
void clear_map(uint8_t tile, uint8_t attr, uint8_t win);
void vram_clear_objs(void);
extern const int8_t sin_tab[64];   // sin * 64, 64 steps per turn
#define SIN(a) (sin_tab[(a) & 63])
#define COS(a) (sin_tab[((a) + 16) & 63])

#endif
