/* Panel output, FIRMWARE §4 hal_display. Implementations: port/sifli/display_mirror.c (dev board without a
 * panel: rectangles go to the PC over USB CDC) and port/sifli/display_lcd.c (ST7789 over 8080, off by default,
 * Kconfig OPENRIDE_DISPLAY_LCD). The simulator draws into an SDL window instead. */
#ifndef OPENRIDE_HAL_DISPLAY_H
#define OPENRIDE_HAL_DISPLAY_H
#include <stdbool.h>
#include <stdint.h>

bool hal_display_init(void);
/* Blocking: px (RGB565, w*h, row-major) may be reused when it returns. `last` ends a frame. */
void hal_display_flush(int x, int y, int w, int h, const uint16_t *px, bool last);
void hal_display_set_backlight(uint8_t pct);   /* 0..100 */
void hal_display_sleep(bool sleep);

#endif
