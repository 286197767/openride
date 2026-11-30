/* LVGL 9.4 configuration for the PC simulator. Only differences from lv_conf_template.h are listed;
 * the device build uses the SDK's Kconfig instead. Colour depth matches the RGB565 panel. */
#ifndef LV_CONF_H
#define LV_CONF_H

#define LV_COLOR_DEPTH 16
#define LV_USE_STDLIB_MALLOC LV_STDLIB_CLIB
#define LV_USE_STDLIB_STRING LV_STDLIB_CLIB
#define LV_USE_STDLIB_SPRINTF LV_STDLIB_CLIB
#define LV_USE_FLOAT 1
#define LV_USE_FONT_COMPRESSED 1
#define LV_FONT_MONTSERRAT_14 0
#define LV_FONT_DEFAULT &ui_font_lat14
#define LV_FONT_CUSTOM_DECLARE LV_FONT_DECLARE(ui_font_lat14)
#define LV_USE_FS_MEMFS 1               /* lv_binfont_create_from_buffer reads the 16 px font through it */
#define LV_FS_MEMFS_LETTER 'M'
#define LV_USE_LODEPNG 1                /* only its PNG encoder is used, for screenshots */
#define LV_USE_THEME_DEFAULT 0
#define LV_BUILD_EXAMPLES 0
#define LV_BUILD_DEMOS 0
#ifdef OPENRIDE_SDL
#define LV_USE_SDL 1
#define LV_SDL_INCLUDE_PATH <SDL.h>
#define LV_SDL_RENDER_MODE LV_DISPLAY_RENDER_MODE_DIRECT
#define LV_SDL_BUF_COUNT 1
#define LV_SDL_ACCELERATED 1
#define LV_SDL_FULLSCREEN 0
#define LV_SDL_DIRECT_EXIT 1
#define LV_SDL_MOUSEWHEEL_MODE LV_SDL_MOUSEWHEEL_MODE_ENCODER
#endif

#endif
