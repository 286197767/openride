/* FIT encoder and crash recovery. Writes ride.fit and recovered.fit plus *.expect files into the
 * working directory; fit_readback.py reads them back with fitdecode (independent parser). */
#include <stdlib.h>
#include <string.h>
#include "check.h"
#include "fit.h"
#include "geo.h"

typedef struct { uint8_t *b; size_t n, cap; } mem_t;

static int mw(void *c, const void *p, size_t n)
{
    mem_t *m = c;
    if (m->n + n > m->cap) {
        m->cap = (m->n + n) * 2;
        m->b = realloc(m->b, m->cap);
    }
    memcpy(m->b + m->n, p, n);
    m->n += n;
    return 0;
}

static int mp(void *c, uint32_t off, const void *p, size_t n)
{
    mem_t *m = c;
    if (off + n > m->n) return -1;
    memcpy(m->b + off, p, n);
    return 0;
}

static size_t mr(void *c, uint32_t off, void *p, size_t n)
{
    mem_t *m = c;
    if (off >= m->n) return 0;
    if (off + n > m->n) n = m->n - off;
    memcpy(p, m->b + off, n);
    return n;
}

static void save(const char *name, const mem_t *m)
{
    FILE *f = fopen(name, "wb");
    fwrite(m->b, 1, m->n, f);
    fclose(f);
}

static const geo_pt_t O = { 30.25, 120.15 };
static const int64_t T0 = 1764547200000LL;   /* 2025-12-01T00:00:00Z */

static void make_record(int t, snap_pos_t *p, snap_sensor_t *s)
{
    geo_pt_t g = geo_offset(O, 0, 8.0 * t);
    memset(p, 0, sizeof *p);
    p->utc_ms = T0 + t * 1000LL;
    p->state = t < 5 ? FUS_NO_FIX : FUS_GNSS;
    p->lat = g.lat;
    p->lon = g.lon;
    p->alt_m = 12.4f;
    p->alt_valid = true;
    p->speed_mps = 8;
    p->dist_m = (uint32_t)(8 * t);
    s->present = SNAP_HAS_HR | SNAP_HAS_POWER | SNAP_HAS_CADENCE;
    s->hr_bpm = (uint16_t)(120 + t % 30);
    s->power_w = t < 300 ? 200 : 250;
    s->cadence_rpm = 85;
}

/* FIT property: running the CRC over the whole file, its own CRC included, gives 0. */
static void check_file(const mem_t *m)
{
    CHECK(m->n > 16);
    CHECK_EQ(fit_crc(0, m->b, m->n), 0);
    CHECK_EQ(fit_crc(0, m->b, 14), 0);
    uint32_t ds = m->b[4] | m->b[5] << 8 | m->b[6] << 16 | (uint32_t)m->b[7] << 24;
    CHECK_EQ(ds, m->n - 16);
}

static void full_ride(void)
{
    mem_t m = { 0 };
    fit_sink_t sink = { mw, mp, &m };
    fit_file_info_t info = { .start_utc_ms = T0, .tz_offset_s = 8 * 3600, .serial = 1234, .product = 1,
                             .sw_version_x100 = 10, .ftp_w = 250 };
    fit_t *e = calloc(1, sizeof *e);
    coach_np_t np;
    coach_np_init(&np);
    CHECK_EQ(fit_begin(e, &info, sink), 0);
    int records = 0;
    for (int t = 0; t < 600; t++) {
        if (t == 200) fit_timer(e, false, T0 + t * 1000LL);
        if (t == 260) fit_timer(e, true, T0 + t * 1000LL);
        if (t >= 200 && t < 260) continue;
        snap_pos_t p;
        snap_sensor_t s;
        make_record(t, &p, &s);
        if (t == 7) p.alt_m = -600;               /* below what the FIT altitude field can hold */
        fit_dev_field_t x = { "com.example.coach", "wbal", "J", (float)(20000 - t) };
        CHECK_EQ(fit_record(e, &p, &s, &x, t >= 100), 0);
        coach_np_add(&np, s.power_w);
        records++;
        if (t == 300) CHECK_EQ(fit_lap(e), 0);
    }
    CHECK_EQ(fit_end(e), 0);
    check_file(&m);
    save("ride.fit", &m);
    double npv = coach_np_get(&np);
    FILE *f = fopen("ride.expect", "w");
    fprintf(f, "records=%d\nlaps=2\ndistance_m=%d\ntimer_s=%d\nnp=%d\nif=%.3f\ntss=%.1f\nftp=250\n",
            records, 8 * 599, 599 - 60, (int)(npv + 0.5), coach_if(npv, 250), coach_tss(npv, 250, (uint32_t)records));
    fclose(f);
    free(e);
    free(m.b);
}

static void recover_truncated(void)
{
    mem_t raw = { 0 }, fixed = { 0 };
    fit_sink_t sink = { mw, mp, &raw };
    fit_file_info_t info = { .start_utc_ms = T0, .serial = 1, .product = 1, .sw_version_x100 = 10 };
    fit_t *e = calloc(1, sizeof *e);
    fit_begin(e, &info, sink);
    for (int t = 0; t < 120; t++) {
        snap_pos_t p;
        snap_sensor_t s;
        make_record(t, &p, &s);
        fit_record(e, &p, &s, NULL, 0);
        if (t == 60) fit_lap(e);
    }
    raw.n -= 7;                                   /* power cut in the middle of the last record */
    fit_source_t src = { mr, &raw };
    fit_sink_t out = { mw, mp, &fixed };
    CHECK_EQ(fit_recover(src, out, 250), 0);
    check_file(&fixed);
    save("recovered.fit", &fixed);
    FILE *f = fopen("recovered.expect", "w");
    fprintf(f, "records=119\nlaps=2\ndistance_m=%d\ntimer_s=118\nftp=250\n", 8 * 118);
    fclose(f);

    /* recovering an already recovered file keeps the records and stays valid */
    mem_t again = { 0 };
    fit_source_t src2 = { mr, &fixed };
    fit_sink_t out2 = { mw, mp, &again };
    CHECK_EQ(fit_recover(src2, out2, 250), 0);
    check_file(&again);

    mem_t junk = { (uint8_t *)"not a fit file at all", 21, 21 }, sink3 = { 0 };
    fit_source_t src3 = { mr, &junk };
    fit_sink_t out3 = { mw, mp, &sink3 };
    CHECK(fit_recover(src3, out3, 0) < 0);
    free(e);
    free(raw.b);
    free(fixed.b);
    free(again.b);
    free(sink3.b);
}

/* A cut-off file whose last definition claims more developer fields than any file of ours has:
 * recovery stops before it instead of reading the field list into its buffer. */
static void recover_bad_dev_count(void)
{
    mem_t raw = { 0 }, fixed = { 0 };
    fit_sink_t sink = { mw, mp, &raw };
    fit_file_info_t info = { .start_utc_ms = T0, .product = 1 };
    fit_t *e = calloc(1, sizeof *e);
    fit_begin(e, &info, sink);
    for (int t = 0; t < 10; t++) {
        snap_pos_t p;
        snap_sensor_t s;
        make_record(t, &p, &s);
        fit_record(e, &p, &s, NULL, 0);
    }
    size_t clean = raw.n;
    uint8_t def[] = { 0x60 | 2, 0, 0, 20, 0, 1, 253, 4, 0x86, 250 };   /* record def, 250 dev fields */
    mw(&raw, def, sizeof def);
    uint8_t junk[1024] = { 0 };
    mw(&raw, junk, sizeof junk);
    fit_source_t src = { mr, &raw };
    fit_sink_t out = { mw, mp, &fixed };
    CHECK_EQ(fit_recover(src, out, 0), 0);
    check_file(&fixed);
    /* same result as recovering the file cut just before the bad definition */
    mem_t cut = { raw.b, clean, clean }, ref = { 0 };
    fit_source_t src2 = { mr, &cut };
    fit_sink_t out2 = { mw, mp, &ref };
    CHECK_EQ(fit_recover(src2, out2, 0), 0);
    CHECK(fixed.n == ref.n && !memcmp(fixed.b, ref.b, ref.n));
    free(e);
    free(raw.b);
    free(fixed.b);
    free(ref.b);
}

/* Plugin fields beyond FIT_MAX_DEV are dropped without breaking the file. */
static void too_many_dev_fields(void)
{
    mem_t m = { 0 };
    fit_sink_t sink = { mw, mp, &m };
    fit_file_info_t info = { .start_utc_ms = T0 };
    fit_t *e = calloc(1, sizeof *e);
    fit_begin(e, &info, sink);
    char keys[20][8];
    fit_dev_field_t x[20];
    for (int i = 0; i < 20; i++) {
        snprintf(keys[i], sizeof keys[i], "k%d", i);
        x[i] = (fit_dev_field_t){ "src", keys[i], "", (float)i };
    }
    snap_pos_t p;
    snap_sensor_t s;
    make_record(10, &p, &s);
    CHECK_EQ(fit_record(e, &p, &s, x, 20), 0);
    CHECK_EQ(e->n_dev, FIT_MAX_DEV);
    CHECK_EQ(fit_end(e), 0);
    check_file(&m);
    free(e);
    free(m.b);
}

int main(void)
{
    RUN(full_ride);
    RUN(recover_truncated);
    RUN(recover_bad_dev_count);
    RUN(too_many_dev_fields);
    return DONE();
}
