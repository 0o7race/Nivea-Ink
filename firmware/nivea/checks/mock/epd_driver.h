#pragma once
#include <stdint.h>
#define EPD_WIDTH 960
#define EPD_HEIGHT 540
struct Rect {int w,h;};
bool epd_pipeline_ready();
void epd_init();void epd_poweron();void epd_clear();void epd_poweroff();
Rect epd_full_screen();
void epd_draw_grayscale_image(Rect,uint8_t*);
