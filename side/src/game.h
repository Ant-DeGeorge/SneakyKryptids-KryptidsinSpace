#ifndef GAME_H
#define GAME_H
#include <stdint.h>

// run state shared by the screens
extern uint8_t g_ship, g_stage, g_lives, g_bombs, g_power, g_credits, g_cleared;
extern uint16_t g_score;            // in tens

enum { RES_CLEAR = 1, RES_OVER = 2 };

// bank 1
uint8_t run_stage(void) BANKED;
// bank 2
void run_intro(void) BANKED;
uint8_t run_select(void) BANKED;
uint8_t run_map(void) BANKED;
void run_launch(void) BANKED;
void run_ending(void) BANKED;
void load_font(void);

// sprite ids (OBJ VRAM bank 0)
#define SP_SHIP     0
#define SP_FLAME   18
#define SP_LANCE   22
#define SP_PELLET  24
#define SP_WAVE    26
#define SP_ORB     28
#define SP_ORBBIG  30
#define SP_EXPL    32
#define SP_PICK    48
#define SP_SPARK   60
#define SP_ENEMY   64
#define SP_BIG     96
// OBJ VRAM bank 1
#define S1_DIGIT    0
#define S1_LET     80        // "PUSHTARCONIE?D0123", 2 ids each
#define S1_STAR   116
#endif
