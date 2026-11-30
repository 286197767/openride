/* Drawing helpers, palette, text table and fonts. */
#include <stdlib.h>
#include <string.h>
#include "ui_internal.h"

const char *const ui_text[TX_COUNT] = {
#define T(id, s) s,
#include "text.def"
#undef T
};

LV_FONT_DECLARE(ui_font_num30) LV_FONT_DECLARE(ui_font_num34) LV_FONT_DECLARE(ui_font_num40) LV_FONT_DECLARE(ui_font_num44)
LV_FONT_DECLARE(ui_font_num52) LV_FONT_DECLARE(ui_font_num56) LV_FONT_DECLARE(ui_font_num72) LV_FONT_DECLARE(ui_font_num80)
const lv_font_t *const ui_num[NUM_N] = { &ui_font_num30, &ui_font_num34, &ui_font_num40, &ui_font_num44,
                                         &ui_font_num52, &ui_font_num56, &ui_font_num72, &ui_font_num80 };
const int ui_num_px[NUM_N] = { 30, 34, 40, 44, 52, 56, 72, 80 };
const lv_font_t *ui_cn16;

bool ui_fonts_init(const void *bin, uint32_t size)
{
    ui_cn16 = lv_binfont_create_from_buffer((void *)bin, size);
    return ui_cn16 != NULL;
}

lv_obj_t *ui_box(lv_obj_t *par, int x, int y, int w, int h, lv_color_t c)
{
    lv_obj_t *o = lv_obj_create(par);
    lv_obj_remove_style_all(o);
    lv_obj_set_pos(o, x, y);
    lv_obj_set_size(o, w, h);
    lv_obj_set_style_bg_color(o, c, 0);
    lv_obj_set_style_bg_opa(o, LV_OPA_COVER, 0);
    lv_obj_remove_flag(o, LV_OBJ_FLAG_SCROLLABLE | LV_OBJ_FLAG_CLICKABLE);
    return o;
}

lv_obj_t *ui_frame(lv_obj_t *par, int x, int y, int w, int h, int border, lv_color_t c)
{
    lv_obj_t *o = ui_box(par, x, y, w, h, c);
    lv_obj_set_style_bg_opa(o, LV_OPA_TRANSP, 0);
    lv_obj_set_style_border_width(o, border, 0);
    lv_obj_set_style_border_color(o, c, 0);
    return o;
}

int ui_text_w(const lv_font_t *f, const char *s)
{
    lv_point_t p;
    lv_text_get_size(&p, s, f, 0, 0, LV_COORD_MAX, LV_TEXT_FLAG_NONE);
    return p.x;
}

lv_obj_t *ui_txt(lv_obj_t *par, const lv_font_t *f, lv_color_t c, int x, int base, ui_align_t al, int w, const char *s)
{
    lv_obj_t *l = lv_label_create(par);
    lv_obj_set_style_text_font(l, f, 0);
    lv_obj_set_style_text_color(l, c, 0);
    lv_label_set_long_mode(l, LV_LABEL_LONG_MODE_DOTS);
    lv_label_set_text(l, s);
    int tw = ui_text_w(f, s);
    if (w <= 0) w = tw;
    else lv_obj_set_size(l, w, f->line_height);     /* one line; too long ends in "…" */
    lv_obj_set_style_text_align(l, al == AL_L ? LV_TEXT_ALIGN_LEFT : al == AL_C ? LV_TEXT_ALIGN_CENTER : LV_TEXT_ALIGN_RIGHT, 0);
    int left = al == AL_L ? x : al == AL_C ? x - w / 2 : x - w;
    lv_obj_set_pos(l, left, base - (f->line_height - f->base_line));
    return l;
}

/* Vector shapes: an object covering the screen that draws its primitives on LV_EVENT_DRAW_MAIN. */
typedef struct { bool tri; int n, width; bool round; lv_color_t c; lv_point_precise_t p[]; } shape_t;

static void shape_draw(lv_event_t *e)
{
    lv_obj_t *o = lv_event_get_target(e);
    shape_t *s = lv_obj_get_user_data(o);
    lv_layer_t *layer = lv_event_get_layer(e);
    lv_area_t a;
    lv_obj_get_coords(o, &a);
    int ox = a.x1, oy = a.y1;
    if (s->tri) {
        lv_draw_triangle_dsc_t d;
        lv_draw_triangle_dsc_init(&d);
        d.color = s->c;
        for (int i = 0; i < 3; i++) { d.p[i].x = s->p[i].x + ox; d.p[i].y = s->p[i].y + oy; }
        lv_draw_triangle(layer, &d);
        return;
    }
    lv_draw_line_dsc_t d;
    lv_draw_line_dsc_init(&d);
    d.color = s->c; d.width = s->width; d.round_start = d.round_end = s->round;
    for (int i = 0; i + 1 < s->n; i++) {
        d.p1.x = s->p[i].x + ox; d.p1.y = s->p[i].y + oy;
        d.p2.x = s->p[i + 1].x + ox; d.p2.y = s->p[i + 1].y + oy;
        lv_draw_line(layer, &d);
    }
}

static void shape_free(lv_event_t *e) { free(lv_obj_get_user_data(lv_event_get_target(e))); }

static void shape(lv_obj_t *par, shape_t *s)
{
    lv_obj_t *o = lv_obj_create(par);
    lv_obj_remove_style_all(o);
    lv_obj_set_pos(o, 0, 0);
    lv_obj_set_size(o, lv_pct(100), lv_pct(100));
    lv_obj_remove_flag(o, LV_OBJ_FLAG_SCROLLABLE | LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_user_data(o, s);
    lv_obj_add_event_cb(o, shape_draw, LV_EVENT_DRAW_MAIN, NULL);
    lv_obj_add_event_cb(o, shape_free, LV_EVENT_DELETE, NULL);
}

/* Coordinates are relative to the parent's top-left corner. */
void ui_tri(lv_obj_t *par, int x0, int y0, int x1, int y1, int x2, int y2, lv_color_t c)
{
    shape_t *s = malloc(sizeof *s + 3 * sizeof(lv_point_precise_t));
    s->tri = true; s->n = 3; s->c = c;
    s->p[0] = (lv_point_precise_t){ x0, y0 }; s->p[1] = (lv_point_precise_t){ x1, y1 }; s->p[2] = (lv_point_precise_t){ x2, y2 };
    shape(par, s);
}

void ui_line(lv_obj_t *par, const lv_point_precise_t *p, int n, int width, lv_color_t c, bool round)
{
    shape_t *s = malloc(sizeof *s + n * sizeof(lv_point_precise_t));
    s->tri = false; s->n = n; s->width = width; s->round = round; s->c = c;
    memcpy(s->p, p, n * sizeof *p);
    shape(par, s);
}

void ui_tag(lv_obj_t *par, int x, int y, int w, const char *s)
{
    ui_box(par, x, y, w, 24, lv_color_black());
    ui_txt(par, ui_cn16, lv_color_white(), x + w / 2, y + 18, AL_C, w, s);
}

/* Turn arrows on a 48x48 grid around (x, y) = top-left, scaled. Right turn as in the mockups. */
void ui_turn_arrow(lv_obj_t *par, int type, int x, int y, float k, lv_color_t c)
{
#define X(v) (x + (int)((v) * k))
#define Y(v) (y + (int)((v) * k))
    int w = (int)(6 * k + 0.5f);
    if (type == UI_TURN_LEFT || type == UI_TURN_RIGHT) {
        bool r = type == UI_TURN_RIGHT;
        int sx = r ? 19 : 39, hx = r ? 44 : 14, bx = r ? 30 : 28;     /* stem x, head tip x, head base x */
        lv_point_precise_t p[] = { { X(sx), Y(40) }, { X(sx), Y(24) }, { X(bx), Y(24) } };
        ui_line(par, p, 3, w, c, false);
        ui_tri(par, X(bx), Y(8), X(hx), Y(24), X(bx), Y(40), c);
    } else if (type == UI_TURN_UTURN) {
        lv_point_precise_t p[] = { { X(32), Y(40) }, { X(32), Y(14) }, { X(18), Y(14) }, { X(18), Y(26) } };
        ui_line(par, p, 4, w, c, false);
        ui_tri(par, X(8), Y(26), X(28), Y(26), X(18), Y(40), c);
    } else if (type == UI_TURN_ARRIVE) {
        lv_point_precise_t p[] = { { X(16), Y(42) }, { X(16), Y(6) } };
        ui_line(par, p, 2, w, c, false);
        ui_tri(par, X(16), Y(6), X(40), Y(14), X(16), Y(22), c);
    } else {
        lv_point_precise_t p[] = { { X(24), Y(42) }, { X(24), Y(20) } };
        ui_line(par, p, 2, w, c, false);
        ui_tri(par, X(10), Y(22), X(24), Y(4), X(38), Y(22), c);
    }
#undef X
#undef Y
}

const char *ui_turn_text(int type)
{
    switch (type) {
    case UI_TURN_LEFT: return TX(TURN_LEFT);
    case UI_TURN_RIGHT: return TX(TURN_RIGHT);
    case UI_TURN_UTURN: return TX(TURN_UTURN);
    case UI_TURN_ARRIVE: return TX(TURN_ARRIVE);
    default: return TX(TURN_STRAIGHT);
    }
}
