/* Shared between the UI files only. */
#ifndef OPENRIDE_UI_INTERNAL_H
#define OPENRIDE_UI_INTERNAL_H
#include <math.h>
#include "ui.h"
#include "key5.h"

/* User-visible text: one table (text.def), also the source of the Chinese font subsets (ui.md §14.3). */
typedef enum {
#define T(id, s) TX_##id,
#include "text.def"
#undef T
    TX_COUNT
} ui_text_id_t;
extern const char *const ui_text[TX_COUNT];
#define TX(id) ui_text[TX_##id]

/* Palette, ui.md §13. Indices into theme_day / theme_night. */
typedef enum { C_BG, C_FG, C_FG2, C_LINE, C_RED, C_BLUE, C_GREEN, C_ORANGE, C_ORANGE_TXT, C_YELLOW, C_PURPLE,
               C_MAGENTA, C_MAP_BG, C_N } ui_color_t;

/* Fonts, ui.md §14.1. Digits are bold condensed; Latin likewise; Chinese has one weight. */
enum { NUM30, NUM34, NUM40, NUM44, NUM52, NUM56, NUM72, NUM80, NUM_N };
extern const lv_font_t *const ui_num[NUM_N];
extern const lv_font_t ui_font_lat13, ui_font_lat14, ui_font_lat16, ui_font_lat18;
extern const lv_font_t ui_font_cn14, ui_font_cn20, ui_font_cn24;

typedef enum { AL_L, AL_C, AL_R } ui_align_t;

/* Overlays. Priority, higher first (ui.md §11); a plugin WARNING queues before an INFO. */
enum { PRIO_PLUGIN_INFO, PRIO_PLUGIN_WARNING, PRIO_NOTIFICATION, PRIO_DEVICE, PRIO_TURN, PRIO_SAFETY };
typedef struct {
    uint32_t id;
    uint8_t prio;
    bool card;
    char title[49], text[193];
    uint32_t show_ms;             /* banners: how long to stay once shown; cards: 0 = until a key */
    uint32_t until_ms;            /* set when first drawn, so a queued banner still gets its full time */
    uint32_t left_s;              /* countdown last drawn */
    bool plugin;
} ui_item_t;

#define UI_QUEUE 8
#define UI_DISMISSED 8

struct ui {
    lv_display_t *disp;
    ui_model_t *m;
    rec_t *rec;
    rec_actions_t pending;
    ui_rotate_fn rotate;
    ui_map_vec_fn map_vec;
    void *map_vec_ctx;
    ui_screen_t scr;
    int page;                     /* ring index */
    int cursor, scroll;           /* lists */
    bool booted;
    rec_state_t last_rec;         /* to follow recording state changes (sync_screen) */
    ui_screen_t menu_from;        /* where K1 in the quick menu goes back to */
    bool stop_nav;                /* quick menu asked to stop navigation, for the owner */
    uint32_t now;
    /* keys */
    uint32_t down_ms[UI_KEYS];
    bool down[UI_KEYS], long_fired[UI_KEYS];
    uint32_t repeat_ms[UI_KEYS];
    key5_t k5;                    /* K5 goes through its own short / double / long classifier */
    int key_action;               /* K5 action for the owner (ui_take_key_action) */
    /* overlays */
    ui_item_t queue[UI_QUEUE];
    int n_queue;
    uint32_t dismissed[UI_DISMISSED];
    int n_dismissed;
    /* model changes that raise banners by themselves (follow_model) */
    ui_phone_t last_phone;
    ui_sens_state_t last_sens[UI_SENS_N];
    ui_nav_t last_nav;
    /* screen sleep (ui.md §3.2) */
    uint32_t input_ms;            /* last key or wake */
    uint32_t off_ms;              /* when the screen went off */
    uint32_t last_card;           /* a new card wakes the screen, the same one does not */
    uint32_t low3_since;          /* 3 % countdown start, 0 = not running */
    bool low3_fired;
    bool warned20;
    /* map */
    lv_draw_buf_t *map_buf;
    hal_img_t map_img;
    const lv_color_t *pal;
};

/* Drawing helpers, all in screen coordinates. txt takes the baseline y like the mockup SVGs. */
lv_obj_t *ui_box(lv_obj_t *par, int x, int y, int w, int h, lv_color_t c);
lv_obj_t *ui_frame(lv_obj_t *par, int x, int y, int w, int h, int border, lv_color_t c);
lv_obj_t *ui_txt(lv_obj_t *par, const lv_font_t *f, lv_color_t c, int x, int base, ui_align_t al, int w, const char *s);
void ui_tri(lv_obj_t *par, int x0, int y0, int x1, int y1, int x2, int y2, lv_color_t c);
void ui_line(lv_obj_t *par, const lv_point_precise_t *p, int n, int width, lv_color_t c, bool round);
void ui_tag(lv_obj_t *par, int x, int y, int w, const char *s);       /* inverse key label */
int ui_text_w(const lv_font_t *f, const char *s);

/* Pages */
void ui_draw_status(ui_t *u, lv_obj_t *scr);
void ui_draw_cells(ui_t *u, lv_obj_t *scr, int x, int y, int w, int h, const uint8_t *fields, int n);
void ui_draw_map(ui_t *u, lv_obj_t *scr);
void ui_draw_climb(ui_t *u, lv_obj_t *scr);
void ui_draw_laps(ui_t *u, lv_obj_t *scr);
void ui_turn_arrow(lv_obj_t *par, int type, int x, int y, float scale, lv_color_t c);
const char *ui_turn_text(int type);

/* Base map on screen: a phone frame is a kept one once the phone is gone (ui.md §3.2 手机断开). */
static inline ui_map_src_t ui_map_src(const ui_model_t *m)
{
    return m->phone != UI_PHONE_CONNECTED && m->map_src <= UI_MAP_OSM_RASTER ? UI_MAP_KEPT : m->map_src;
}

/* Off route in any form; one episode for the off-route card and the 离路线 field (ui.md §8). */
static inline bool ui_off_route(const ui_model_t *m)
{
    return m->nav == UI_NAV_OFF_ROUTE || m->nav == UI_NAV_REROUTING || m->nav == UI_NAV_REROUTE_FAILED || m->nav == UI_NAV_SELF_OFF;
}

/* Following a route with the next maneuver within d metres (turn card 100 m, turn banner 500 m, ui.md §8). */
#define UI_TURN_CARD_M   100
#define UI_TURN_BANNER_M 500
static inline bool ui_turn_within(const ui_model_t *m, float d)
{
    return (m->nav == UI_NAV_ACTIVE || m->nav == UI_NAV_SELF) && !isnan(m->turn_dist_m) && m->turn_dist_m <= d;
}

static inline lv_color_t P(const ui_t *u, ui_color_t c) { return u->pal[c]; }
bool ui_is_night(const ui_t *u);

#endif
