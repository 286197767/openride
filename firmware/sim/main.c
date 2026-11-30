/* openride PC simulator (FIRMWARE §5.6).
 *   openride_sim                                  window with the mockup numbers
 *   openride_sim --replay DIR [--speed 4]         window driven by a RECORDING.md replay (unpacked .orrec.zip)
 *   openride_sim --shots DIR                      every page as a 240x320 PNG, named like the mockups
 *   openride_sim --replay DIR --headless --shots DIR   whole replay at full speed, checks the numbers move
 *   openride_sim --make-replay DIR                write the synthetic replay
 *   --layout FILE                                 data pages from a /config/layout.json
 *   --mirror DIR                                  with --shots: also write every flushed rectangle as the board's
 *                                                 USB mirror stream (DIR/stream.bin) and the last screen
 *                                                 (DIR/screen.rgb565), the sample Tools/frame_viewer is tested on
 * Keys: Esc/Q = K1 电源·返回, Up/W = K2 ▲, Down/S = K3 ▼, Enter/Space = K4 开始·确认.
 * Debug: N 配色, U U 盘, B 电量, P 手机连接, A 插件提醒, F 存储故障, M 车动了（唤醒）. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "lvgl.h"
#include "src/libs/lodepng/lodepng.h"
#include "sim.h"
#include "ui_internal.h"
#include "mirror.h"
#ifdef OPENRIDE_SDL
#include <SDL.h>
#endif
#ifdef _WIN32
#include <direct.h>
#define mkdir(d) _mkdir(d)
#else
#include <sys/stat.h>
#define mkdir(d) mkdir(d, 0777)
#endif

static ui_model_t m;
static rec_t rec;
static ui_t *u;
static lv_display_t *disp;
static uint16_t fb[UI_W * UI_H];
static uint32_t vt;                       /* virtual clock for headless runs */
static uint32_t save_due;
static bool quit;
static sim_replay_t *rp;

static uint32_t vtick(void) { return vt; }
static FILE *mirror_out;
static uint32_t mirror_seq;

/* Headless rendering is DIRECT into fb: the flushed area is the part of fb that changed. It goes out in
 * 40-line bands, as the device's partial render buffers send it (services/svc_ui.c). */
static void flush(lv_display_t *d, const lv_area_t *a, uint8_t *px)
{
    for (int y0 = a->y1; mirror_out && y0 <= a->y2; y0 += 40) {
        static uint16_t rect[UI_W * 40];
        int w = lv_area_get_width(a), h = a->y2 - y0 + 1 < 40 ? a->y2 - y0 + 1 : 40;
        bool last = lv_display_flush_is_last(d) && y0 + h > a->y2;
        mirror_rect_t r = { mirror_seq, (uint16_t)a->x1, (uint16_t)y0, (uint16_t)w, (uint16_t)h, MIRROR_RGB565,
                            last ? MIRROR_LAST : 0, (uint32_t)w * h * 2 };
        uint8_t hdr[MIRROR_HDR];
        for (int y = 0; y < h; y++) memcpy(&rect[y * w], &fb[(y0 + y) * UI_W + a->x1], (size_t)w * 2);
        mirror_header(hdr, &r);
        fwrite(hdr, 1, sizeof hdr, mirror_out);
        fwrite(rect, 2, (size_t)w * h, mirror_out);
        if (last) mirror_seq++;
    }
    lv_display_flush_ready(d);
}

static bool save_png(const char *dir, const char *name)
{
    static uint8_t rgb[UI_W * UI_H * 3];
    char path[512];
    for (int i = 0; i < UI_W * UI_H; i++) {
        uint16_t p = fb[i];
        rgb[3 * i] = (uint8_t)((p >> 11) * 255 / 31);
        rgb[3 * i + 1] = (uint8_t)(((p >> 5) & 63) * 255 / 63);
        rgb[3 * i + 2] = (uint8_t)((p & 31) * 255 / 31);
    }
    snprintf(path, sizeof path, "%s/%s.png", dir, name);
    unsigned char *png;
    size_t n;
    unsigned e = lodepng_encode24(&png, &n, rgb, UI_W, UI_H);   /* LVGL's lodepng writes files through lv_fs: encode to memory */
    FILE *f = e ? NULL : fopen(path, "wb");
    bool ok = f && fwrite(png, 1, n, f) == n;
    if (f) fclose(f);
    if (!e) lv_free(png);
    if (ok) printf("wrote %s\n", path); else fprintf(stderr, "%s: %s\n", path, e ? lodepng_error_text(e) : "cannot write");
    return ok;
}

static bool load_font(void)
{
    FILE *f = fopen(CN16_BIN, "rb");
    if (!f) { fprintf(stderr, "missing %s (run firmware/tools/gen_fonts.py)\n", CN16_BIN); return false; }
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    rewind(f);
    void *b = malloc(n);
    size_t got = fread(b, 1, n, f);
    fclose(f);
    return got == (size_t)n && ui_fonts_init(b, (uint32_t)n);
}

static void load_layout(const char *path)
{
    FILE *f = fopen(path, "rb");
    if (!f) { fprintf(stderr, "cannot open %s\n", path); return; }
    static char buf[16384];
    buf[fread(buf, 1, sizeof buf - 1, f)] = 0;
    fclose(f);
    int line;
    if (ui_layout_parse(buf, &m.layout, &line) != UI_LAYOUT_OK) {
        char b[160];
        const char *base = path;
        for (const char *c = path; *c; c++) if (*c == '/' || *c == '\\') base = c + 1;
        snprintf(b, sizeof b, TX(LAYOUT_ERROR), base, line);
        ui_banner(u, SIM_ID_LAYOUT, b, vt);
    }
}

/* The owner side of the recording actions (the rec and fs threads on the device), from the UI or from
 * rec events the simulator raises itself (USB, storage failure, save finished). */
static void apply(rec_actions_t a, uint32_t now)
{
    if (rp) sim_replay_actions(rp, &a, &m, u, now);
    else if (a.lap) {
        char b[32];
        snprintf(b, sizeof b, TX(LAP_BANNER), ++m.n_laps + 1);
        ui_banner(u, SIM_ID_LAP, b, now);
    }
    if (a.save) save_due = (now + 800) | 1;                        /* closing the FIT takes a moment; 0 = none */
    if (a.usb) { m.storage = UI_STO_USB; m.usb_saved_ride = save_due != 0 || a.save; }
    if (a.stopped) ui_storage_stopped(u, now);
    if (a.power_off) { printf("power off\n"); quit = true; }
}

static void rec_event(rec_event_t ev, uint32_t now)
{
    rec_actions_t a;
    if (rec_step(&rec, ev, &a)) apply(a, now);
}

static void owner(uint32_t now)
{
    apply(ui_take_rec_actions(u), now);
    if (ui_take_stop_nav(u)) { m.nav = UI_NAV_NONE; m.route_n = 0; m.turn_dist_m = NAN; }
    if (save_due && (int32_t)(now - save_due) >= 0) {
        rec_event(REC_EV_SAVED, now);                              /* save_due still set: a USB ride counts as saved */
        save_due = 0;
        ui_refresh(u);
    }
}

/* ---- headless helpers ---- */
static void advance(uint32_t ms) { for (uint32_t t = 0; t < ms; t += 50) { vt += 50; ui_tick(u, vt); owner(vt); } }
static void press(ui_key_t k, uint32_t hold) { ui_key(u, k, true, vt); advance(hold); ui_key(u, k, false, vt); owner(vt); advance(100); }
static void tap(ui_key_t k) { press(k, 100); }
static bool shot(const char *dir, const char *name) { ui_refresh(u); lv_refr_now(disp); return save_png(dir, name); }

static int shots(const char *dir)
{
    int bad = 0;
    m.phone = UI_PHONE_DISCONNECTED; m.loc = UI_LOC_SEARCH;
    bad += !shot(dir, "01-boot");
    m.phone = UI_PHONE_CONNECTED; m.loc = UI_LOC_FIX;          /* before boot ends: no 手机已连接 banner */
    ui_boot_done(u, vt);
    tap(UI_K4);                                                    /* start recording */
    bad += !shot(dir, "02-data-4");
    tap(UI_K3);
    bad += !shot(dir, "03-data-8-day");
    m.scheme = UI_SCHEME_NIGHT; m.clock_min = 19 * 60 + 48;
    bad += !shot(dir, "04-data-8-night");
    m.scheme = UI_SCHEME_AUTO; m.clock_min = 14 * 60 + 32;
    tap(UI_K3);
    bad += !shot(dir, "20-data-6");
    tap(UI_K3);                                                    /* map */
    static ui_map_frame_t frame;
    m.pos = (ui_pt_t){ sim_origin.lat + 0.0072, sim_origin.lon + 0.0003 };   /* ~800 m up 科苑路, next turn ahead */
    sim_paint_frame(&frame, (ui_pt_t){ m.pos.lat + 0.002, m.pos.lon }, 4);
    m.frame = &frame;
    m.heading_deg = 18;
    m.nav = UI_NAV_ACTIVE; m.turn_type = UI_TURN_RIGHT; m.turn_dist_m = 350; strcpy(m.next_road, "科苑路");
    m.val[UI_F_SPEED] = 28.4f;
    bad += !shot(dir, "05-map-gaode");
    m.phone = UI_PHONE_DISCONNECTED; m.map_src = UI_MAP_KEPT; m.nav = UI_NAV_SELF; m.turn_dist_m = 1200;
    sim_paint_frame(&frame, (ui_pt_t){ m.pos.lat - 0.012, m.pos.lon }, 4);  /* rode off the kept frame */
    m.map_cells[1] = UI_F_DIST_TO_TURN; m.val[UI_F_DIST_TO_TURN] = 1200; m.heading_deg = 0;
    ui_refresh(u); advance(6000);                                  /* the phone / sensor banner times out */
    bad += !shot(dir, "06-map-fallback");
    m.phone = UI_PHONE_CONNECTED; m.map_src = UI_MAP_OSM_VECTOR; m.nav = UI_NAV_ACTIVE; m.turn_dist_m = NAN;
    m.scheme = UI_SCHEME_NIGHT; m.clock_min = 19 * 60 + 48; m.map_cells[1] = UI_F_HR; m.val[UI_F_HR] = 148; m.heading_deg = 18;
    ui_refresh(u); advance(6000);                                  /* the phone / sensor banner times out */
    bad += !shot(dir, "07-map-osm-night");
    m.scheme = UI_SCHEME_AUTO; m.clock_min = 14 * 60 + 32; m.map_src = UI_MAP_AMAP_SDK; m.val[UI_F_HR] = 152;
    sim_paint_frame(&frame, (ui_pt_t){ m.pos.lat + 0.002, m.pos.lon }, 4);
    m.turn_dist_m = 80; m.heading_deg = 0;
    bad += !shot(dir, "08-turn-card");
    m.turn_dist_m = NAN; m.nav = UI_NAV_REROUTING; m.val[UI_F_SPEED] = 24.0f;
    m.pos = (ui_pt_t){ sim_origin.lat + 0.0072, sim_origin.lon + 0.0012 };   /* 120 m east of 科苑路 */
    m.map_cells[1] = UI_F_OFF_ROUTE_DIST; m.val[UI_F_OFF_ROUTE_DIST] = 120;
    bad += !shot(dir, "09-offroute");
    m.nav = UI_NAV_NONE; m.map_cells[1] = UI_F_DIST_TO_DEST; m.val[UI_F_SPEED] = 32.5f; m.val[UI_F_GRADE] = 8.2f;
    tap(UI_K3);
    bad += !shot(dir, "10-climb");
    m.val[UI_F_GRADE] = 6.4f;
    tap(UI_K3);
    bad += !shot(dir, "11-laps");
    tap(UI_K1);
    bad += !shot(dir, "21-menu");
    tap(UI_K3); tap(UI_K3); tap(UI_K4);                            /* 传感器 */
    m.sens[UI_SENS_POWER] = UI_SENS_SEARCHING; m.val[UI_F_SPEED] = 28.4f;
    tap(UI_K3);
    ui_refresh(u); advance(6000);                                  /* the phone / sensor banner times out */
    bad += !shot(dir, "12-sensors");
    m.sens[UI_SENS_POWER] = UI_SENS_CONNECTED; m.val[UI_F_SPEED] = 32.5f;
    tap(UI_K1); tap(UI_K3); tap(UI_K3); tap(UI_K3); tap(UI_K4);   /* 设置 */
    tap(UI_K3); tap(UI_K3);
    bad += !shot(dir, "13-settings");
    tap(UI_K1); tap(UI_K1);                                        /* back to the ring */
    m.storage = UI_STO_USB; m.usb_saved_ride = true; m.charge = UI_CHG_CHARGING; m.battery_pct = 64;
    bad += !shot(dir, "14-usb");
    m.storage = UI_STO_OK; m.charge = UI_CHG_DISCHARGING; m.battery_pct = 9;
    advance(100);
    bad += !shot(dir, "15-low-battery");
    m.battery_pct = 3;
    advance(12000);
    bad += !shot(dir, "22-battery-3");
    m.battery_pct = 72;
    ui_refresh(u);                                                 /* the cards close: the queued 20 % banner shows */
    advance(6000);                                                 /* and times out */
    tap(UI_K3);                                                    /* laps -> data page 1 */
    ui_plugin_alert(u, 7, UI_ALERT_INFO, "补给提醒", "45 分钟了，吃一条能量胶", 5, vt);
    bad += !shot(dir, "16-alert-plugin");
    advance(6000);
    tap(UI_K4);
    bad += !shot(dir, "17-paused");
    tap(UI_K3);
    bad += !shot(dir, "18-end-ride");
    tap(UI_K3); tap(UI_K4);
    ui_key(u, UI_K2, true, vt);
    advance(700);
    bad += !shot(dir, "19-discard-confirm");
    ui_key(u, UI_K2, false, vt);
    m.storage = UI_STO_FULL;                                       /* the disk fills up: ride stopped, card */
    rec_event(REC_EV_STORAGE_FAIL, vt);
    bad += !shot(dir, "23-storage-stopped");
    return bad;
}

/* The whole replay at full speed with snapshots; fails if the numbers do not move. */
static int replay_check(const char *dir)
{
    ui_boot_done(u, vt);
    int bad = 0;
    bool saw_off = false;
    float d30 = NAN;
    for (int t = 1; sim_replay_run(rp, t, &m, &rec, u, vt); t++) {
        advance(1000);
        if (t == 30) { d30 = m.val[UI_F_DISTANCE]; bad += !shot(dir, "replay-030s-data"); }
        if (t == 31) { tap(UI_K3); tap(UI_K3); tap(UI_K3); }       /* map page */
        if (t == 120) bad += !shot(dir, "replay-120s-map");
        if (!saw_off && (m.nav == UI_NAV_OFF_ROUTE || m.nav == UI_NAV_REROUTING)) { saw_off = true; bad += !shot(dir, "replay-offroute"); }
        if (t % 60 == 0)
            printf("t=%3ds rec=%d dist=%.2f km speed=%.1f km/h hr=%.0f power=%.0f alt=%.0f m laps=%d nav=%d turn=%.0f m\n",
                   t, rec.state, m.val[UI_F_DISTANCE], m.val[UI_F_SPEED], m.val[UI_F_HR], m.val[UI_F_POWER], m.val[UI_F_ALTITUDE],
                   m.n_laps, m.nav, m.turn_dist_m);
    }
    tap(UI_K3);                                                    /* no climb page without a route profile: laps */
    bad += !shot(dir, "replay-end-laps");
    printf("end: dist=%.2f km (at 30 s %.2f), laps=%d, ascent=%.0f m, off route seen=%d\n",
           m.val[UI_F_DISTANCE], d30, m.n_laps, m.val[UI_F_ASCENT], saw_off);
    if (!(d30 > 0.05f) || !(m.val[UI_F_DISTANCE] > 4) || m.n_laps < 3 || !saw_off || isnan(m.val[UI_F_HR]) || !(m.val[UI_F_ASCENT] > 50)) {
        fprintf(stderr, "replay check failed\n");
        bad++;
    }
    return bad;
}

#ifdef OPENRIDE_SDL
static int keyq[32], nkeyq;

static int on_event(void *ud, SDL_Event *e)
{
    if ((e->type != SDL_KEYDOWN && e->type != SDL_KEYUP) || e->key.repeat || nkeyq == 32) return 0;
    keyq[nkeyq++] = (e->type == SDL_KEYDOWN ? 1 : -1) * (int)e->key.keysym.sym;
    return 0;
}

static void debug_key(int sym, uint32_t now)
{
    static const uint8_t levels[] = { 72, 18, 9, 3 };
    static int lv;
    switch (sym) {
    case SDLK_n: m.scheme = (m.scheme + 1) % 3; break;
    case SDLK_u:
        if (m.storage == UI_STO_USB) m.storage = UI_STO_OK; else rec_event(REC_EV_USB, now);
        break;
    case SDLK_b: lv = (lv + 1) % 4; m.battery_pct = levels[lv]; break;
    case SDLK_p: m.phone = m.phone == UI_PHONE_CONNECTED ? UI_PHONE_DISCONNECTED : UI_PHONE_CONNECTED; break;
    case SDLK_f:
        if (m.storage != UI_STO_OK) { m.storage = UI_STO_OK; break; }
        m.storage = UI_STO_FAULT;
        rec_event(REC_EV_STORAGE_FAIL, now);
        break;
    case SDLK_m: ui_wake(u, now); break;
    case SDLK_a: ui_plugin_alert(u, 7, UI_ALERT_INFO, "补给提醒", "45 分钟了，吃一条能量胶", 5, now); break;
    default: return;
    }
    ui_refresh(u);
}

static int interactive(double speed)
{
    SDL_AddEventWatch(on_event, NULL);
    uint32_t t0 = SDL_GetTicks();
    bool booted = false;
    while (!quit) {
        uint32_t now = SDL_GetTicks();
        if (!booted && now - t0 > 1500) { ui_boot_done(u, now); booted = true; ui_refresh(u); }
        if (rp && booted) sim_replay_run(rp, (now - t0 - 1500) / 1000.0 * speed, &m, &rec, u, now);
        for (int i = 0; i < nkeyq; i++) {
            int sym = abs(keyq[i]);
            bool down = keyq[i] > 0;
            int k = sym == SDLK_ESCAPE || sym == SDLK_q ? UI_K1 : sym == SDLK_UP || sym == SDLK_w ? UI_K2
                  : sym == SDLK_DOWN || sym == SDLK_s ? UI_K3 : sym == SDLK_RETURN || sym == SDLK_SPACE ? UI_K4 : -1;
            if (k >= 0) ui_key(u, (ui_key_t)k, down, now);
            else if (down) debug_key(sym, now);
        }
        nkeyq = 0;
        ui_tick(u, now);
        owner(now);
        lv_timer_handler();
        SDL_Delay(10);
    }
    return 0;
}
#endif

int main(int argc, char **argv)
{
    const char *shots_dir = NULL, *replay = NULL, *layout = NULL, *make = NULL, *mirror = NULL;
    bool headless = false;
    double speed = 1;
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--shots") && i + 1 < argc) shots_dir = argv[++i];
        else if (!strcmp(argv[i], "--replay") && i + 1 < argc) replay = argv[++i];
        else if (!strcmp(argv[i], "--layout") && i + 1 < argc) layout = argv[++i];
        else if (!strcmp(argv[i], "--make-replay") && i + 1 < argc) make = argv[++i];
        else if (!strcmp(argv[i], "--mirror") && i + 1 < argc) mirror = argv[++i];
        else if (!strcmp(argv[i], "--speed") && i + 1 < argc) speed = atof(argv[++i]);
        else if (!strcmp(argv[i], "--headless")) headless = true;
        else { fprintf(stderr, "usage: see the comment at the top of firmware/sim/main.c\n"); return 2; }
    }
    if (make) { mkdir(make); return sim_write_replay(make) == 0 ? 0 : 1; }
    headless |= shots_dir != NULL;
    lv_init();
    if (!load_font()) return 1;
    if (headless) {
        lv_tick_set_cb(vtick);
        disp = lv_display_create(UI_W, UI_H);
        lv_display_set_color_format(disp, LV_COLOR_FORMAT_RGB565);
        lv_display_set_buffers(disp, fb, NULL, sizeof fb, LV_DISPLAY_RENDER_MODE_DIRECT);
        lv_display_set_flush_cb(disp, flush);
    } else {
#ifdef OPENRIDE_SDL
        disp = lv_sdl_window_create(UI_W, UI_H);
        lv_sdl_window_set_zoom(disp, 2);
        lv_sdl_window_set_title(disp, "openride");
#endif
    }
    sim_fixture(&m);
    rec_init(&rec);
    u = ui_create(disp, &m, &rec);
    if (replay) {
        if (!(rp = sim_replay_open(replay))) return 1;
        /* replay starts from a clean ride: no mockup numbers */
        for (int i = 0; i < UI_F_COUNT; i++) m.val[i] = NAN;
        memset(m.stale_mask, 0, sizeof m.stale_mask);
        m.n_laps = 0; m.climb_count = 0;
        ui_layout_default(&m.layout);
        m.nav = UI_NAV_ACTIVE;
    }
    if (layout) load_layout(layout);
    ui_refresh(u);
    if (headless) {
        if (!shots_dir) { fprintf(stderr, "--headless needs --shots DIR\n"); return 2; }
        mkdir(shots_dir);
        char path[512];
        if (mirror) {
            mkdir(mirror);
            snprintf(path, sizeof path, "%s/stream.bin", mirror);
            if (!(mirror_out = fopen(path, "wb"))) { fprintf(stderr, "cannot write %s\n", path); return 1; }
        }
        int bad = rp ? replay_check(shots_dir) : shots(shots_dir);
        if (mirror_out) {
            fclose(mirror_out);
            snprintf(path, sizeof path, "%s/screen.rgb565", mirror);
            FILE *f = fopen(path, "wb");
            bad |= !f || fwrite(fb, sizeof fb, 1, f) != 1;
            if (f) fclose(f);
        }
        return bad ? 1 : 0;
    }
#ifdef OPENRIDE_SDL
    return interactive(speed);
#else
    return 0;
#endif
}
