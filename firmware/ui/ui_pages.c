/* Ring pages: data cells (ui.md §6), map (§7), climb (§9), laps (§10). */
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "ui_internal.h"

#define DEG (3.14159265358979 / 180)
#define MAP_Y 24
#define POS_X 120
#define POS_Y 225          /* own position on screen (ui.md §7) */

/* ---- data cells ---- */
static int num_for(int n, int row)
{
    switch (n) {
    case 1: return NUM80; case 2: return NUM72; case 3: return NUM56; case 4: return NUM52;
    case 5: return row == 0 ? NUM56 : NUM40; case 6: return NUM44; case 8: return NUM40; default: return NUM30;
    }
}

/* Sensor whose loss blanks the field (ui.md §6.3). Averages and maxima keep their value; cadence can come
 * from the power meter, so it follows neither sensor. */
static int field_sensor(int f)
{
    switch (f) {
    case UI_F_HR: case UI_F_HR_ZONE: return UI_SENS_HR;
    case UI_F_POWER: case UI_F_POWER_3S: case UI_F_POWER_10S: case UI_F_POWER_30S: case UI_F_POWER_ZONE:
    case UI_F_POWER_PER_KG: case UI_F_LR_BALANCE: return UI_SENS_POWER;
    default: return -1;
    }
}

/* "--" with the orange label: a paired source that stopped (sensor not connected, plugin past ttl_s). */
static bool stale(const ui_model_t *m, int f)
{
    if (f >= UI_F_PLUGIN0) return m->plugin_stale >> (f - UI_F_PLUGIN0) & 1;
    int k = field_sensor(f);
    if (k >= 0 && m->sens[k] != UI_SENS_CONNECTED && m->sens[k] != UI_SENS_UNPAIRED) return true;
    return m->stale_mask[f / 32] >> (f % 32) & 1;
}

/* "--" with the normal label: nothing to measure (ui.md §6.3 rows 2, 5, 6). */
static bool no_value(const ui_model_t *m, int f)
{
    if (f >= UI_F_PLUGIN0) return false;
    int k = field_sensor(f);
    if (k >= 0 && m->sens[k] == UI_SENS_UNPAIRED) return true;
    switch (f) {
    case UI_F_DIST_TO_DEST: case UI_F_DIST_TO_TURN: case UI_F_ETA:
        return m->nav == UI_NAV_NONE || m->nav == UI_NAV_PAUSED;
    case UI_F_OFF_ROUTE_DIST:
        return m->nav != UI_NAV_OFF_ROUTE && m->nav != UI_NAV_REROUTING && m->nav != UI_NAV_REROUTE_FAILED && m->nav != UI_NAV_SELF_OFF;
    case UI_F_CLIMB_DIST_LEFT: case UI_F_CLIMB_ASCENT_LEFT: case UI_F_CLIMB_GRADE_LEFT: return m->climb_count == 0;
    case UI_F_HEADING: case UI_F_GPS_ACCURACY: return m->loc == UI_LOC_SEARCH;
    default: return false;
    }
}

static void zone_chip(ui_t *u, lv_obj_t *s, int x, int y, float z)
{
    /* black text on every chip, same in day and night; the number carries the meaning (ui.md §13.3) */
    static const uint32_t zc[] = { 0, 0xBFBFBF, 0x4AA8FF, 0xFFD800, 0xE86A00, 0xFF4A4A, 0xC060FF, 0xC060FF };
    if (isnan(z) || z < 1 || z > 7) return;
    char b[4];
    snprintf(b, sizeof b, "Z%d", (int)z);
    ui_box(s, x, y, 22, 16, lv_color_hex(zc[(int)z]));
    ui_txt(s, &ui_font_lat13, lv_color_black(), x + 11, y + 13, AL_C, 22, b);
}

void ui_draw_cell(ui_t *u, lv_obj_t *s, int x, int y, int w, int h, int f, int num)
{
    ui_model_t *m = u->m;
    bool plug = f >= UI_F_PLUGIN0;
    int slot = f - UI_F_PLUGIN0;
    const char *name = plug ? m->plugin_label[slot] : ui_fields[f].name;
    const char *unit = plug ? m->plugin_unit[slot] : ui_fields[f].unit;
    float v = plug ? m->plugin_val[slot] : m->val[f];
    bool st = stale(m, f);
    char b[24];
    if (st || no_value(m, f)) v = NAN;
    if (plug) snprintf(b, sizeof b, isnan(v) ? "--" : "%.*f", m->plugin_decimals[slot], v);
    else ui_field_format(f, v, b, sizeof b, &unit);
    lv_color_t label = st ? P(u, C_ORANGE_TXT) : P(u, C_FG2);
    int uw = ui_text_w(ui_cn16, unit), right = x + w - (plug ? 18 : 6);
    int nw = ui_text_w(ui_cn16, name), room = right - (uw ? uw + 4 : 0) - (x + 6);
    ui_txt(s, ui_cn16, label, x + 6, y + 18, AL_L, nw > room ? room : 0, name);
    if (unit[0]) ui_txt(s, ui_cn16, P(u, C_FG2), right, y + 18, AL_R, 0, unit);
    if (plug) ui_tri(s, x + w - 15, y + 2, x + w - 3, y + 2, x + w - 3, y + 14, P(u, C_BLUE));
    int zone = f == UI_F_HR ? UI_F_HR_ZONE
             : f == UI_F_POWER || f == UI_F_POWER_3S || f == UI_F_POWER_10S || f == UI_F_POWER_30S ? UI_F_POWER_ZONE : -1;
    if (zone >= 0 && !isnan(v)) zone_chip(u, s, x + 6 + nw + 6, y + 5, m->val[zone]);   /* no chip beside "--" */
    while (num > 0 && ui_text_w(ui_num[num], b) > w - 8) num--;   /* too wide: one size down, never cut */
    lv_color_t vc = (f == UI_F_GRADE || f == UI_F_CLIMB_GRADE_LEFT) && !isnan(v) ? P(u, C_ORANGE_TXT) : P(u, C_FG);
    ui_txt(s, ui_num[num], vc, x + w / 2, y + h - (h >= 70 ? 8 : 6), AL_C, w, b);
}

/* ui.md §6.1: rows of one or two cells, 2 px lines between, leftover pixels to the last row. */
void ui_draw_cells(ui_t *u, lv_obj_t *s, int x, int y, int w, int h, const uint8_t *fields, int n)
{
    int rows = n <= 4 ? n : n == 5 ? 3 : n / 2;
    int rh = (h - 2 * (rows - 1)) / rows, extra = h - 2 * (rows - 1) - rh * rows, i = 0, cy = y;
    for (int r = 0; r < rows; r++) {
        int hh = rh + (r == rows - 1 ? extra : 0), num = num_for(n, r);
        if (n <= 4 || (n == 5 && r == 0)) ui_draw_cell(u, s, x, cy, w, hh, fields[i++], num);
        else {
            int cw = (w - 2) / 2;
            ui_draw_cell(u, s, x, cy, cw, hh, fields[i++], num);
            ui_box(s, x + cw, cy, 2, hh, P(u, C_LINE));
            ui_draw_cell(u, s, x + cw + 2, cy, w - cw - 2, hh, fields[i++], num);
        }
        if (r < rows - 1) ui_box(s, x, cy + hh, w, 2, P(u, C_LINE));
        cy += hh + 2;
    }
}

/* ---- map ---- */
static uint16_t rgb565(lv_color_t c) { return lv_color_to_u16(c); }

static void fill(hal_img_t *img, uint16_t c)
{
    for (int y = 0; y < img->h; y++) for (int x = 0; x < img->w; x++) img->px[y * img->stride + x] = c;
}

/* East/north metres of p from o (equirectangular, fine for a few km). */
static void en(ui_pt_t o, ui_pt_t p, double *e, double *n)
{
    *e = (p.lon - o.lon) * DEG * 6371000.0 * cos(o.lat * DEG);
    *n = (p.lat - o.lat) * DEG * 6371000.0;
}

/* Screen position of p: own position at (POS_X, POS_Y), `up` is the bearing that points up. */
static lv_point_precise_t project(ui_pt_t pos, float up, float mpp, ui_pt_t p)
{
    double e, n, c = cos(up * DEG), s = sin(up * DEG);
    en(pos, p, &e, &n);
    return (lv_point_precise_t){ POS_X + (e * c - n * s) / mpp, POS_Y - (e * s + n * c) / mpp };
}

static void badge(ui_t *u, lv_obj_t *s, int y, const char *t, bool warn)
{
    const lv_font_t *f = t[0] == 'O' ? &ui_font_lat13 : &ui_font_cn14;
    int w = ui_text_w(f, t) + 12;
    ui_box(s, 228 - w, y, w, 20, warn ? P(u, C_ORANGE) : P(u, C_FG));
    ui_txt(s, f, warn ? lv_color_black() : P(u, C_BG), 228 - w / 2, y + 15, AL_C, w, t);
}

static void scale_bar(ui_t *u, lv_obj_t *s, float mpp)
{
    static const int steps[] = { 20, 50, 100, 200, 500, 1000, 2000, 5000 };
    int d = steps[0];
    for (unsigned i = 0; i < sizeof steps / sizeof *steps && steps[i] / mpp <= 80; i++) d = steps[i];
    char b[16];
    if (d >= 1000) snprintf(b, sizeof b, "%d km", d / 1000); else snprintf(b, sizeof b, "%d m", d);
    ui_box(s, 8, 236, (int)(d / mpp), 4, P(u, C_FG));
    ui_txt(s, &ui_font_lat13, P(u, C_FG), 8, 230, AL_L, 0, b);
}

static void own_arrow(ui_t *u, lv_obj_t *s, float rot)
{
    /* chevron: tip, right wing, notch, left wing (mockup 05), rotated by rot degrees about the position */
    static const float pts[2][4][2] = { { { 0, -19 }, { 14, 15 }, { 0, 7 }, { -14, 15 } }, { { 0, -24 }, { 17, 18 }, { 0, 11 }, { -17, 18 } } };
    float c = cosf(rot * (float)DEG), sn = sinf(rot * (float)DEG);
    int p[2][4][2];
    for (int k = 0; k < 2; k++)
        for (int i = 0; i < 4; i++) {
            p[k][i][0] = POS_X + (int)lroundf(pts[k][i][0] * c - pts[k][i][1] * sn);
            p[k][i][1] = POS_Y + (int)lroundf(pts[k][i][0] * sn + pts[k][i][1] * c);
        }
    lv_color_t edge = ui_is_night(u) ? lv_color_black() : lv_color_white(), fillc = P(u, C_BLUE);
    if (u->m->dr_lost) { edge = fillc; fillc = P(u, C_BG); }     /* position not trusted: hollow marker */
    for (int k = 1; k >= 0; k--) {
        lv_color_t c2 = k ? edge : fillc;
        ui_tri(s, p[k][0][0], p[k][0][1], p[k][1][0], p[k][1][1], p[k][2][0], p[k][2][1], c2);
        ui_tri(s, p[k][0][0], p[k][0][1], p[k][2][0], p[k][2][1], p[k][3][0], p[k][3][1], c2);
    }
}

void ui_draw_map(ui_t *u, lv_obj_t *s)
{
    ui_model_t *m = u->m;
    float up = m->heading_up ? m->heading_deg : 0, mpp = m->map_m_per_px > 0 ? m->map_m_per_px : 4;
    hal_img_t *dst = &u->map_img;
    uint16_t bg = rgb565(P(u, C_BG));
    bool raster = m->map_src <= UI_MAP_KEPT, outside = false;
    const char *why = NULL;
    if (raster && m->frame) {
        const ui_map_frame_t *f = m->frame;
        double e, n, c = cos(f->bearing_deg * DEG), sn = sin(f->bearing_deg * DEG);
        en(f->center, m->pos, &e, &n);
        float sx = f->img.w / 2.0f + (float)((e * c - n * sn) / f->m_per_px);
        float sy = f->img.h / 2.0f - (float)((e * sn + n * c) / f->m_per_px);
        outside = sx < 0 || sy < 0 || sx >= f->img.w || sy >= f->img.h;
        u->rotate(&f->img, sx, sy, (int)lroundf((f->bearing_deg - up) * 10), f->m_per_px / mpp, dst, POS_X, POS_Y - MAP_Y, bg);
    } else if (m->map_src == UI_MAP_OSM_VECTOR && u->map_vec) {
        static hal_img_t canvas;
        static uint16_t px[512 * 512];
        canvas = (hal_img_t){ px, 512, 512, 512 };
        if (u->map_vec(u->map_vec_ctx, m->pos, mpp, &canvas))
            u->rotate(&canvas, 256, 256, (int)lroundf(-up * 10), 1, dst, POS_X, POS_Y - MAP_Y, bg);
        else fill(dst, rgb565(P(u, C_MAP_BG)));
    } else if (m->map_src == UI_MAP_OSM_VECTOR) {
        fill(dst, rgb565(P(u, C_MAP_BG)));
        why = TX(VECTOR_TODO);
    } else {
        fill(dst, bg);
        if (m->map_src == UI_MAP_NONE) {
            static const ui_text_id_t r[] = { TX_NOMAP_WAIT_FIX, TX_NOMAP_NO_DATA, TX_NOMAP_LOADING, TX_NOMAP_WAIT_PHONE, TX_NOMAP_VERSION };
            why = ui_text[r[m->nomap]];
        } else why = TX(NOMAP_WAIT_PHONE);
    }
    lv_obj_t *cv = lv_canvas_create(s);
    lv_canvas_set_draw_buf(cv, u->map_buf);
    lv_obj_set_pos(cv, 0, MAP_Y);
    if (m->route_n >= 2) {
        static lv_point_precise_t p[256];
        for (int i = 0; i < m->route_n; i++) p[i] = project(m->pos, up, mpp, m->route[i]);
        ui_line(s, p, m->route_n, 6, P(u, C_MAGENTA), true);
    }
    own_arrow(u, s, m->heading_up ? 0 : m->heading_deg);
    scale_bar(u, s, mpp);
    bool turn = (m->nav == UI_NAV_ACTIVE || m->nav == UI_NAV_SELF) && !isnan(m->turn_dist_m) && m->turn_dist_m <= 500;
    int by = turn ? 84 : 30;
    switch (ui_map_src(m)) {
    case UI_MAP_AMAP_SDK: badge(u, s, by, TX(AMAP), false); break;
    case UI_MAP_AMAP_STATIC: badge(u, s, by, TX(AMAP_STATIC), true); break;
    case UI_MAP_KEPT: badge(u, s, by, TX(MAP_KEPT), true); break;
    case UI_MAP_OSM_RASTER: case UI_MAP_OSM_VECTOR: badge(u, s, by, "OSM", false); break;
    default: break;
    }
    if (!m->heading_up) {                               /* north pointer */
        ui_txt(s, &ui_font_lat18, P(u, C_RED), 222, by + 46, AL_C, 0, "N");
        ui_tri(s, 222, by + 50, 216, by + 64, 228, by + 64, P(u, C_RED));
    }
    if (outside) why = TX(OUTSIDE_MAP);
    if (why) {
        int w = ui_text_w(ui_cn16, why) + 12;
        ui_box(s, 6, by + 24, w, 24, P(u, C_BG));
        ui_txt(s, ui_cn16, P(u, C_FG), 12, by + 42, AL_L, 0, why);
    }
    if (m->map_src == UI_MAP_OSM_RASTER || m->map_src == UI_MAP_OSM_VECTOR)
        ui_txt(s, &ui_font_lat13, P(u, C_FG2), 236, 251, AL_R, 0, "© OpenStreetMap contributors");
    ui_box(s, 0, 256, UI_W, 2, P(u, C_LINE));
    ui_box(s, 0, 258, UI_W, 62, P(u, C_BG));
    ui_draw_cell(u, s, 0, 258, 118, 62, m->map_cells[0], NUM34);
    ui_box(s, 118, 258, 2, 62, P(u, C_LINE));
    ui_draw_cell(u, s, 120, 258, 120, 62, m->map_cells[1], NUM34);
}

/* ---- climb ---- */
static ui_color_t grade_color(float g)
{
    return g < 3 ? C_GREEN : g < 6 ? C_YELLOW : g < 9 ? C_ORANGE : g < 12 ? C_RED : C_PURPLE;
}

void ui_draw_climb(ui_t *u, lv_obj_t *s)
{
    ui_model_t *m = u->m;
    char b[48];
    snprintf(b, sizeof b, TX(CLIMB_N), m->climb_idx, m->climb_count);
    ui_txt(s, ui_cn16, P(u, C_FG), 8, 46, AL_L, 0, b);
    snprintf(b, sizeof b, TX(CLIMB_SUMMARY), m->climb_len_m / 1000, m->climb_avg_grade);
    ui_txt(s, &ui_font_cn14, P(u, C_FG), 232, 46, AL_R, 0, b);
    int n = m->profile_n;
    if (n >= 2) {
        float lo = m->profile[0], hi = lo, seg = m->climb_len_m / (n - 1);
        for (int i = 1; i < n; i++) { lo = fminf(lo, m->profile[i]); hi = fmaxf(hi, m->profile[i]); }
        float k = hi > lo ? 100 / (hi - lo) : 0, dx = 224.0f / (n - 1);
        lv_point_precise_t edge[UI_MAX_PROFILE];
        for (int i = 0; i < n; i++) edge[i] = (lv_point_precise_t){ 8 + i * dx, 166 - (m->profile[i] - lo) * k };
        for (int i = 0; i + 1 < n; i++) {
            lv_color_t c = P(u, grade_color((m->profile[i + 1] - m->profile[i]) / seg * 100));
            int x0 = (int)edge[i].x, x1 = (int)edge[i + 1].x, y0 = (int)edge[i].y, y1 = (int)edge[i + 1].y;
            ui_tri(s, x0, 170, x0, y0, x1, y1, c);
            ui_tri(s, x0, 170, x1, y1, x1, 170, c);
            lv_point_precise_t v[] = { { x1, 170 }, { x1, y1 } };
            ui_line(s, v, 2, 1, P(u, C_FG), false);
        }
        ui_line(s, edge, n, 2, P(u, C_FG), false);
        int px = 8 + (int)(224 * fminf(m->climb_done_m / m->climb_len_m, 1));
        lv_point_precise_t mk[] = { { px, 170 }, { px, 64 } };
        ui_line(s, mk, 2, 2, P(u, C_FG), false);
        ui_tri(s, px - 9, 151, px + 9, 151, px, 134, lv_color_white());
        ui_tri(s, px - 8, 150, px + 8, 150, px, 136, P(u, C_BLUE));
    }
    ui_box(s, 8, 170, 224, 2, P(u, C_FG));
    ui_box(s, 0, 178, UI_W, 2, P(u, C_LINE));
    ui_draw_cell(u, s, 0, 180, 118, 68, UI_F_CLIMB_DIST_LEFT, NUM34);
    ui_draw_cell(u, s, 120, 180, 120, 68, UI_F_CLIMB_ASCENT_LEFT, NUM34);
    ui_box(s, 0, 248, UI_W, 2, P(u, C_LINE));
    ui_draw_cell(u, s, 0, 250, 118, 70, UI_F_GRADE, NUM34);
    ui_draw_cell(u, s, 120, 250, 120, 70, UI_F_CLIMB_GRADE_LEFT, NUM34);
    ui_box(s, 118, 180, 2, 140, P(u, C_LINE));
}

/* ---- laps ---- */
void ui_draw_laps(ui_t *u, lv_obj_t *s)
{
    ui_model_t *m = u->m;
    lv_color_t fg = P(u, C_FG);
    char b[32];
    snprintf(b, sizeof b, TX(LAP_HEAD), m->n_laps + 1);
    ui_txt(s, ui_cn16, P(u, C_FG2), 6, 42, AL_L, 0, b);
    ui_field_format(UI_F_LAP_TIME, m->val[UI_F_LAP_TIME], b, sizeof b, NULL);
    ui_txt(s, ui_num[NUM52], fg, 120, 90, AL_C, 236, b);
    ui_box(s, 0, 98, UI_W, 2, P(u, C_LINE));
    ui_draw_cell(u, s, 0, 100, 118, 64, UI_F_LAP_DISTANCE, NUM34);
    ui_box(s, 118, 100, 2, 64, P(u, C_LINE));
    ui_draw_cell(u, s, 120, 100, 120, 64, UI_F_LAP_AVG_POWER, NUM34);
    ui_box(s, 0, 164, UI_W, 2, P(u, C_LINE));
    ui_box(s, 0, 166, UI_W, 24, fg);
    lv_color_t inv = P(u, C_BG);
    ui_txt(s, &ui_font_cn14, inv, 20, 184, AL_C, 30, TX(COL_LAP));
    ui_txt(s, &ui_font_cn14, inv, 86, 184, AL_R, 50, TX(COL_TIME));
    ui_txt(s, &ui_font_cn14, inv, 150, 184, AL_R, 50, TX(COL_DIST));
    ui_txt(s, &ui_font_cn14, inv, 232, 184, AL_R, 60, TX(COL_AVG_POWER));
    for (int i = 0; i < 5 && i < m->n_laps; i++) {
        const ui_lap_t *l = &m->laps[m->n_laps - 1 - i];
        int base = 212 + 26 * i;
        snprintf(b, sizeof b, "%d", m->n_laps - i);
        ui_txt(s, &ui_font_lat18, fg, 20, base, AL_C, 30, b);
        snprintf(b, sizeof b, "%u:%02u", (unsigned)(l->time_s / 60), (unsigned)(l->time_s % 60));
        ui_txt(s, &ui_font_lat18, fg, 86, base, AL_R, 60, b);
        snprintf(b, sizeof b, "%.2f", l->dist_m / 1000);
        ui_txt(s, &ui_font_lat18, fg, 150, base, AL_R, 60, b);
        snprintf(b, sizeof b, "%.0f", l->avg_power_w);
        ui_txt(s, &ui_font_lat18, fg, 232, base, AL_R, 60, b);
        if (i < 4) ui_box(s, 0, base + 7, UI_W, 2, P(u, C_LINE));
    }
}
