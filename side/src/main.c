// Sneaky Kryptid: Side Run - a horizontal take on Kryptids in Space (GBC, CGB only)
#include <gb/gb.h>
#include <gb/cgb.h>
#include <string.h>
#include "core.h"
#include "gen.h"
#include "game.h"
#include "../../src/sound.h"

uint8_t g_ship, g_stage, g_lives, g_bombs, g_power, g_credits, g_cleared;
uint16_t g_score;

void load_font(void) { ld_bg_tiles(BANK_font_tiles, 0, 0, 64, font_tiles); }

static void new_game(void) {
    g_lives = 2; g_bombs = 2; g_power = 1; g_credits = 3; g_cleared = 0; g_score = 0;
}

void main(void) {
    DISPLAY_OFF;
    if (_cpu == CGB_TYPE) cpu_fast();
    LCDC_REG = LCDC_BASE & ~LCDCF_ON;
    VBK_REG = 1; fill_bkg_rect(0, 0, 32, 32, 0); VBK_REG = 0;
    sound_init();
    isr_install();
    SPRITES_8x16;
    g_ship = 0;
    while (1) {
        run_intro();
        new_game();
        run_select();
        while (1) {
            uint8_t r;
            run_map();
            run_launch();
            r = run_stage();
            if (r == RES_OVER) break;
            if (g_cleared == 15) { run_ending(); break; }
        }
    }
}
