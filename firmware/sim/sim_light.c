/* The light edge drawn around the screen, the way docs/design/light-preview.html draws it: the device front in the
 * preview's units (464 x 780, screen at 34,206 size 396x528), the physical LEDs spread along each zone's light guide
 * with the json's Gaussian kernel (sigma, zone leak, seam dimming), a smoked cover, a bright core, a soft band and a
 * halo. Scaled so the screen is exactly 240 x 320 pixels and the LVGL frame is copied in 1:1. */
#include <math.h>
#include <string.h>
#include "sim.h"

#define S (240.0f / 396.0f)            /* preview units -> pixels */
#define OX 50.0f                       /* margin around the device, preview units */
#define OY 50.0f
#define STOPS 64

static const float P[4][2] = { { 0, 176 }, { 118, 0 }, { 346, 0 }, { 464, 176 } };
static const float BODY[6][2] = { { 0, 176 }, { 118, 0 }, { 346, 0 }, { 464, 176 }, { 464, 780 }, { 0, 780 } };
static const float PLATE[4][2] = { { 62, 162 }, { 140, 44 }, { 324, 44 }, { 402, 162 } };

typedef struct { float r, g, b, ve; } stop_t;

static float seg_dist(float px, float py, const float *a, const float *b, float *t)
{
    float dx = b[0] - a[0], dy = b[1] - a[1], u = ((px - a[0]) * dx + (py - a[1]) * dy) / (dx * dx + dy * dy);
    u = u < 0 ? 0 : u > 1 ? 1 : u;
    if (t) *t = u;
    float x = a[0] + u * dx - px, y = a[1] + u * dy - py;
    return sqrtf(x * x + y * y);
}

static bool inside(const float (*poly)[2], int n, float x, float y)
{
    bool in = false;
    for (int i = 0, j = n - 1; i < n; j = i++)
        if ((poly[i][1] > y) != (poly[j][1] > y) && x < (poly[j][0] - poly[i][0]) * (y - poly[i][1]) / (poly[j][1] - poly[i][1]) + poly[i][0])
            in = !in;
    return in;
}

static float poly_dist(const float (*poly)[2], int n, float x, float y)
{
    float d = 1e9f;
    for (int i = 0; i < n; i++) d = fminf(d, seg_dist(x, y, poly[i], poly[(i + 1) % n], NULL));
    return d;
}

/* Colour and level along each zone (light-preview buildLayout + paint). */
static void soft(const light_px_t *ph, int layout, float scale, stop_t st[3][STOPS])
{
    const light_layout_t *L = &light_def.layouts[layout];
    float len[3], s0[3] = { 0 };
    int per[3] = { 0 }, zone[LIGHT_MAX_PHYS], k[LIGHT_MAX_PHYS];
    for (int z = 0; z < 3; z++) len[z] = hypotf(P[z + 1][0] - P[z][0], P[z + 1][1] - P[z][1]);
    s0[1] = len[0]; s0[2] = len[0] + len[1];
    for (int i = 0; i < L->n; i++) {
        int first = 0;
        while (!(L->map[i] >> first & 1)) first++;
        zone[i] = light_def.zone_of[first];
        k[i] = per[zone[i]]++;
    }
    for (int z = 0; z < 3; z++)
        for (int j = 0; j < STOPS; j++) {
            float t = (float)j / (STOPS - 1), s = s0[z] + t * len[z], norm = 0, a = 0, rgb[3] = { 0 };
            for (int i = 0; i < L->n; i++) {
                int zi = zone[i];
                float pitch = len[zi] / (float)per[zi], ps = s0[zi] + ((float)k[i] + 0.5f) / (float)per[zi] * len[zi];
                float sg = light_def.soft_sigma * pitch, g = expf(-(s - ps) * (s - ps) / (2 * sg * sg));
                if (zi == z) norm += g; else g *= light_def.soft_leak;
                float q = g * ph[i].v;
                a += q; rgb[0] += q * ph[i].r; rgb[1] += q * ph[i].g; rgb[2] += q * ph[i].b;
            }
            float e = fminf(1, fminf(t, 1 - t) * (float)per[z] / 0.5f), sm = e * e * (3 - 2 * e);
            float taper = 1 - light_def.soft_seam * (1 - sm);
            st[z][j].ve = fminf(1, norm > 0 ? a / norm * taper * scale : 0);
            st[z][j].r = a > 1e-6f ? rgb[0] / a : 0; st[z][j].g = a > 1e-6f ? rgb[1] / a : 0; st[z][j].b = a > 1e-6f ? rgb[2] / a : 0;
        }
}

static float clamp01(float x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
static void mixc(float *o, float r, float g, float b, float a) { o[0] += (r - o[0]) * a; o[1] += (g - o[1]) * a; o[2] += (b - o[2]) * a; }

void sim_light_render(const light_px_t f[LIGHT_NL], int layout, float scale, bool night, const uint16_t *screen, uint8_t *rgb)
{
    light_px_t ph[LIGHT_MAX_PHYS];
    stop_t st[3][STOPS];
    light_phys(f, layout, ph);
    soft(ph, layout, scale, st);
    const float bg[3] = { night ? 18 : 232, night ? 19 : 230, night ? 23 : 225 };
    const float base[3] = { night ? 0x12 : 0x3b, night ? 0x13 : 0x3e, night ? 0x17 : 0x45 };   /* smoked cover */
    float halo = night ? 1.0f : 0.5f;
    for (int py = 0; py < SIM_LIGHT_H; py++)
        for (int px = 0; px < SIM_LIGHT_W; px++) {
            float x = (float)px / S - OX, y = (float)py / S - OY, o[3] = { bg[0], bg[1], bg[2] };
            if (inside(BODY, 6, x, y) || poly_dist(BODY, 6, x, y) <= 17) { o[0] = 0x2b; o[1] = 0x2e; o[2] = 0x34; }
            if (inside(PLATE, 4, x, y)) mixc(o, 0xc9, 0x8a, 0x4b, 0.85f);
            if (hypotf(x - 232, y - 72) <= 7) { o[0] = o[1] = o[2] = 17; }
            /* nearest point on the light guide */
            float best = 1e9f, bt = 0;
            int bz = 0;
            for (int z = 0; z < 3; z++) {
                float t, d = seg_dist(x, y, P[z], P[z + 1], &t);
                if (d < best) { best = d; bt = t; bz = z; }
            }
            if (best <= 15) { o[0] = base[0]; o[1] = base[1]; o[2] = base[2]; }
            if (best < 70) {
                float jf = bt * (STOPS - 1);
                int j = (int)jf;
                if (j >= STOPS - 1) j = STOPS - 2;
                float u = jf - (float)j;
                const stop_t *a = &st[bz][j], *b = &st[bz][j + 1];
                float ve = a->ve + (b->ve - a->ve) * u, c[3] = { a->r + (b->r - a->r) * u, a->g + (b->g - a->g) * u, a->b + (b->b - a->b) * u };
                float band = clamp01((13 - best) / 5 * 0.5f + 0.5f) * clamp01(ve * 1.7f);
                float core = clamp01((4.5f - best) / 2.5f * 0.5f + 0.5f) * clamp01(ve * 1.3f);
                float bloom = expf(-best * best / (2 * 26.0f * 26.0f)) * halo * clamp01(ve * 1.7f);
                mixc(o, c[0], c[1], c[2], band);
                mixc(o, c[0] + (255 - c[0]) * 0.55f * ve, c[1] + (255 - c[1]) * 0.55f * ve, c[2] + (255 - c[2]) * 0.55f * ve, core);
                for (int k = 0; k < 3; k++) o[k] = 255 - (255 - o[k]) * (1 - c[k] / 255 * bloom);   /* screen blend */
            }
            uint8_t *d = &rgb[3 * (py * SIM_LIGHT_W + px)];
            for (int k = 0; k < 3; k++) d[k] = (uint8_t)(o[k] < 0 ? 0 : o[k] > 255 ? 255 : o[k] + 0.5f);
        }
    /* the screen, 1:1 */
    int sx = (int)lroundf((34 + OX) * S), sy = (int)lroundf((206 + OY) * S);
    for (int y = 0; y < 320; y++)          /* the 2.8" screen of the preview body, 1:1 */
        for (int x = 0; x < 240; x++) {
            uint8_t *d = &rgb[3 * ((sy + y) * SIM_LIGHT_W + sx + x)];
            if (!screen) { d[0] = d[1] = d[2] = 10; continue; }
            uint16_t p = screen[y * 240 + x];
            d[0] = (uint8_t)((p >> 11) * 255 / 31); d[1] = (uint8_t)(((p >> 5) & 63) * 255 / 63); d[2] = (uint8_t)((p & 31) * 255 / 31);
        }
}
