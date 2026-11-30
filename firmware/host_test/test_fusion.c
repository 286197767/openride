/* FIRMWARE §7.2: state x event cells, one test per guard, and synthetic tunnel rides
 * (no phone recording of a tunnel exists yet; RECORDING.md replays replace these when one does). */
#include <string.h>
#include "check.h"
#include "fusion.h"
#include "proto/openride/link/live.pb.h"

#define PI 3.14159265358979323846
static const geo_pt_t O = { 30.25, 120.15 };
static fusion_t f;

static nmea_fix_t fix(uint32_t t, geo_pt_t p, float v, float course, bool good)
{
    nmea_fix_t x = { .mono_ms = t, .utc_ms = 1764547200000LL + t, .valid = good, .lat = p.lat, .lon = p.lon,
                     .alt_m = 10, .alt_valid = good, .speed_mps = v, .course_deg = course,
                     .hdop = good ? 0.9f : 99.0f, .sats = good ? 12 : 0, .cn0_avg = good ? 40.0f : 0 };
    return x;
}

static void good(uint32_t t, geo_pt_t p) { nmea_fix_t x = fix(t, p, 8, 90, true); fusion_on_gnss(&f, &x); }
static void bad(uint32_t t) { nmea_fix_t x = fix(t, O, 0, 0, false); fusion_on_gnss(&f, &x); }

static uint32_t to_gnss(void)
{
    fusion_init(&f, NULL);
    for (uint32_t t = 1000; t <= 3000; t += 1000) good(t, O);
    return 3000;
}

static uint32_t to_dr(void)
{
    uint32_t t = to_gnss();
    bad(t + 1000);
    bad(t + 2000);
    bad(t + 3000);
    return t + 3000;
}

static void no_fix_needs_n_good(void)
{
    fusion_init(&f, NULL);
    good(1000, O);
    good(2000, O);
    CHECK_EQ(f.state, FUS_NO_FIX);
    bad(3000);                                   /* B resets the count */
    good(4000, O);
    good(5000, O);
    CHECK_EQ(f.state, FUS_NO_FIX);
    good(6000, O);
    CHECK_EQ(f.state, FUS_GNSS);
    snap_pos_t s;
    CHECK_EQ(fusion_get(&f, &s), FUS_GNSS);
    CHECK_NEAR(s.lat, O.lat, 1e-9);
}

static void phone_in_and_out(void)
{
    fusion_init(&f, NULL);
    phone_loc_t p = { .mono_ms = 100, .lat = O.lat, .lon = O.lon, .hacc_m = 15 };
    fusion_on_phone(&f, &p);
    CHECK_EQ(f.state, FUS_PHONE);
    fusion_on_phone(&f, NULL);
    CHECK_EQ(f.state, FUS_NO_FIX);
    fusion_on_phone(&f, &p);
    fusion_tick(&f, 5099);
    CHECK_EQ(f.state, FUS_PHONE);
    fusion_tick(&f, 5100);                       /* H: 5 s without an update */
    CHECK_EQ(f.state, FUS_NO_FIX);
    snap_pos_t s;
    fusion_get(&f, &s);
    CHECK_EQ(s.state, FUS_NO_FIX);
}

/* Guard: PHONE -> GNSS directly, never REJOIN. */
static void phone_to_gnss_direct(void)
{
    fusion_init(&f, NULL);
    phone_loc_t p = { .mono_ms = 0, .lat = O.lat, .lon = O.lon, .hacc_m = 15 };
    fusion_on_phone(&f, &p);
    good(500, geo_offset(O, 100, 0));
    good(1000, geo_offset(O, 100, 0));
    CHECK_EQ(f.state, FUS_PHONE);
    good(1500, geo_offset(O, 100, 0));
    CHECK_EQ(f.state, FUS_GNSS);
    CHECK_EQ((int)f.dist_m, 0);                  /* the jump is not ridden distance */
}

static void gnss_holds_then_dr(void)
{
    uint32_t t = to_gnss();
    bad(t + 1000);
    CHECK_EQ(f.state, FUS_GNSS);                 /* B: hold the last position, start timing */
    bad(t + 2000);
    CHECK_EQ(f.state, FUS_GNSS);
    bad(t + 3000);
    CHECK_EQ(f.state, FUS_DR);                   /* C after 2 s */
}

static void silence_counts_as_bad(void)
{
    uint32_t t = to_gnss();
    fusion_tick(&f, t + 1000);
    CHECK_EQ(f.state, FUS_GNSS);                 /* on-time 1 Hz epoch is not a gap */
    fusion_tick(&f, t + 1600);                   /* B: the epoch due at t + 1000 is missing */
    fusion_tick(&f, t + 2999);
    CHECK_EQ(f.state, FUS_GNSS);
    fusion_tick(&f, t + 3000);                   /* C 2 s after the missing epoch was due, same as bad epochs */
    CHECK_EQ(f.state, FUS_DR);
}

/* Guard: GNSS never enters REJOIN; only DR does. */
static void gnss_good_stays_gnss(void)
{
    uint32_t t = to_gnss();
    for (int i = 1; i <= 10; i++) good(t + 1000u * i, O);
    CHECK_EQ(f.state, FUS_GNSS);
}

static void dr_rejoin_then_gnss(void)
{
    uint32_t t = to_dr();
    good(t + 1000, O);
    good(t + 2000, O);
    CHECK_EQ(f.state, FUS_DR);
    good(t + 3000, O);
    CHECK_EQ(f.state, FUS_REJOIN);
    good(t + 4000, O);
    good(t + 5000, O);
    CHECK_EQ(f.state, FUS_REJOIN);
    good(t + 6000, O);                           /* E after rejoin_ms */
    CHECK_EQ(f.state, FUS_GNSS);
}

static void rejoin_bad_back_to_dr(void)
{
    uint32_t t = to_dr();
    for (int i = 1; i <= 3; i++) good(t + 1000u * i, O);
    CHECK_EQ(f.state, FUS_REJOIN);
    bad(t + 4000);
    CHECK_EQ(f.state, FUS_DR);
}

static void rejoin_diverge_back_to_dr(void)
{
    uint32_t t = to_dr();
    for (int i = 1; i <= 3; i++) good(t + 1000u * i, O);
    good(t + 4000, geo_offset(O, 200, 0));       /* F: 200 m away from the reckoned position */
    CHECK_EQ(f.state, FUS_DR);
    CHECK_EQ(f.good_count, 0);                   /* recount from zero */
}

static void ride_dr(uint32_t *t, double metres, float v)
{
    /* wheel revolutions at speed v, 1 Hz notifications, heading east (gyro still) */
    static double revs = 0;
    for (double done = 0; done < metres; done += v) {
        *t += 1000;
        bad(*t);
        revs += v / 2.105;
        fusion_on_wheel(&f, (uint32_t)revs, (uint16_t)(uint32_t)(*t * 1.024));
        fusion_tick(&f, *t);
    }
}

/* Guard: DR without a route goes to DR_LOST after 5 km; DR_LOST jumps to GNSS without REJOIN. */
static void dr_lost_then_gnss_direct(void)
{
    uint32_t t = to_dr();
    fusion_on_wheel(&f, 0, 0);
    ride_dr(&t, 5200, 10);
    CHECK_EQ(f.state, FUS_DR_LOST);
    snap_pos_t s;
    fusion_get(&f, &s);
    CHECK(s.hacc_m > 100);                       /* error bound reported */
    for (int i = 1; i <= 3; i++) good(t + 1000u * i, O);
    CHECK_EQ(f.state, FUS_GNSS);
}

static void dr_with_route_has_no_limit(void)
{
    geo_pt_t pts[2] = { O, geo_offset(O, 0, 20000) };
    route_t r = { pts, 2 };
    fusion_init(&f, NULL);
    fusion_set_route(&f, &r);
    for (uint32_t t = 1000; t <= 3000; t += 1000) good(t, O);
    uint32_t t = 3000;
    bad(t + 1000); bad(t + 2000); bad(t + 3000);
    t += 3000;
    CHECK(f.on_route);
    fusion_on_wheel(&f, 0, 0);
    ride_dr(&t, 6000, 10);
    CHECK_EQ(f.state, FUS_DR);
}

/* Q7: the limit is waived only while reckoning along the route; a route we are not on does not count. */
static void dr_off_route_has_limit(void)
{
    geo_pt_t pts[2] = { geo_offset(O, 500, 0), geo_offset(O, 500, 20000) };   /* 500 m away */
    route_t r = { pts, 2 };
    fusion_init(&f, NULL);
    fusion_set_route(&f, &r);
    for (uint32_t t = 1000; t <= 3000; t += 1000) good(t, O);
    uint32_t t = 3000;
    bad(t + 1000); bad(t + 2000); bad(t + 3000);
    t += 3000;
    CHECK(!f.on_route);
    fusion_on_wheel(&f, 0, 0);
    ride_dr(&t, 5200, 10);
    CHECK_EQ(f.state, FUS_DR_LOST);
}

static void location_source_projection(void)
{
    CHECK_EQ(fusion_location_source(FUS_NO_FIX), openride_link_LocationSource_LOCATION_SOURCE_UNSPECIFIED);
    CHECK_EQ(fusion_location_source(FUS_PHONE), openride_link_LocationSource_LOCATION_PHONE);
    CHECK_EQ(fusion_location_source(FUS_GNSS), openride_link_LocationSource_LOCATION_GNSS);
    CHECK_EQ(fusion_location_source(FUS_DR), openride_link_LocationSource_LOCATION_DEAD_RECKONING);
    CHECK_EQ(fusion_location_source(FUS_REJOIN), openride_link_LocationSource_LOCATION_FUSED);
    CHECK_EQ(fusion_location_source(FUS_DR_LOST), openride_link_LocationSource_LOCATION_DEAD_RECKONING);
}

static void dr_lost_phone_if_better(void)
{
    uint32_t t = to_dr();
    fusion_on_wheel(&f, 0, 0);
    ride_dr(&t, 5200, 10);
    CHECK_EQ(f.state, FUS_DR_LOST);
    phone_loc_t p = { .mono_ms = t, .lat = O.lat, .lon = O.lon, .hacc_m = 1e6f };
    fusion_on_phone(&f, &p);
    CHECK_EQ(f.state, FUS_DR_LOST);
    p.hacc_m = 20;
    fusion_on_phone(&f, &p);
    CHECK_EQ(f.state, FUS_PHONE);
}

static void phone_ignored_in_dr_and_gnss(void)
{
    to_dr();
    phone_loc_t p = { .mono_ms = 7000, .lat = O.lat + 0.01, .lon = O.lon, .hacc_m = 5 };
    fusion_on_phone(&f, &p);
    CHECK_EQ(f.state, FUS_DR);
    to_gnss();
    fusion_on_phone(&f, &p);
    CHECK_EQ(f.state, FUS_GNSS);
}

/* Synthetic tunnel ride: truth follows a route at 8 m/s; GNSS drops out for `gap` seconds.
 * IMU at 10 Hz (gravity on z, yaw rate from the truth), wheel and GNSS at 1 Hz. */
static double tunnel(const route_t *r, bool give_route, uint32_t gap_from, uint32_t gap_to, uint32_t end_s, double *max_jump)
{
    const double v = 8, circ = 2.105;
    fusion_init(&f, NULL);
    if (give_route) fusion_set_route(&f, r);
    double revs = 0, worst = 0, prev_brg = 0;
    geo_pt_t last = { 0, 0 };
    *max_jump = 0;
    for (uint32_t ms = 100; ms <= end_s * 1000; ms += 100) {
        double s = v * ms / 1000.0, brg;
        geo_pt_t p = geo_along(r, s, &brg);
        double dh = brg - prev_brg;
        if (dh > 180) dh -= 360;
        if (dh < -180) dh += 360;
        prev_brg = brg;
        imu_sample_t im = { .t_ms = ms, .az = 9.81f, .gz = (float)(-dh * PI / 180.0 / 0.1) };
        fusion_on_imu(&f, &im, 1);
        if (ms % 1000) continue;
        uint32_t sec = ms / 1000;
        revs += v / circ;
        fusion_on_wheel(&f, (uint32_t)revs, (uint16_t)(uint32_t)(ms * 1.024));
        bool ok = sec < gap_from || sec >= gap_to;
        nmea_fix_t x = fix(ms, p, (float)v, (float)brg, ok);
        fusion_on_gnss(&f, &x);
        fusion_tick(&f, ms);
        snap_pos_t o;
        if (fusion_get(&f, &o) == FUS_NO_FIX) continue;
        geo_pt_t cur = { o.lat, o.lon };
        if (last.lat != 0) {
            double j = geo_dist_m(last, cur) - v;
            if (j > *max_jump) *max_jump = j;
        }
        last = cur;
        double e = geo_dist_m(cur, p);
        if (sec > 5 && e > worst) worst = e;
    }
    return worst;
}

static void tunnel_straight(void)
{
    geo_pt_t pts[2] = { O, geo_offset(O, 0, 5000) };
    route_t r = { pts, 2 };
    double jump, err = tunnel(&r, false, 60, 120, 180, &jump);
    CHECK_EQ(f.state, FUS_GNSS);
    CHECK(err < 5);
    CHECK(jump < 10);                            /* no visible jump at entry or exit */
}

static void tunnel_with_bend_on_route(void)
{
    geo_pt_t pts[3] = { O, geo_offset(O, 0, 600), geo_offset(O, 2000, 600) };   /* east 600 m, then north */
    route_t r = { pts, 3 };
    double jump, err = tunnel(&r, true, 40, 160, 220, &jump);
    CHECK_EQ(f.state, FUS_GNSS);
    CHECK(err < 5);
    CHECK(jump < 10);
}

static void tunnel_with_bend_gyro_only(void)
{
    geo_pt_t pts[3] = { O, geo_offset(O, 0, 600), geo_offset(O, 2000, 600) };
    route_t r = { pts, 3 };
    double jump, err = tunnel(&r, false, 40, 160, 220, &jump);
    CHECK_EQ(f.state, FUS_GNSS);
    CHECK(err < 20);                             /* 2D reckoning with a perfect gyro and calibrated wheel */
    CHECK(jump < 15);
}

static void heading_freezes_when_slow(void)
{
    fusion_init(&f, NULL);
    for (uint32_t t = 1000; t <= 3000; t += 1000) { nmea_fix_t x = fix(t, O, 5, 45, true); fusion_on_gnss(&f, &x); }
    nmea_fix_t x = fix(4000, O, 1.0f, 200, true);
    fusion_on_gnss(&f, &x);
    snap_pos_t s;
    fusion_get(&f, &s);
    CHECK(!s.heading_valid);
    CHECK_NEAR(s.heading_deg, 45, 1e-3);
}

int main(void)
{
    RUN(no_fix_needs_n_good);
    RUN(phone_in_and_out);
    RUN(phone_to_gnss_direct);
    RUN(gnss_holds_then_dr);
    RUN(silence_counts_as_bad);
    RUN(gnss_good_stays_gnss);
    RUN(dr_rejoin_then_gnss);
    RUN(rejoin_bad_back_to_dr);
    RUN(rejoin_diverge_back_to_dr);
    RUN(dr_lost_then_gnss_direct);
    RUN(dr_with_route_has_no_limit);
    RUN(dr_off_route_has_limit);
    RUN(location_source_projection);
    RUN(dr_lost_phone_if_better);
    RUN(phone_ignored_in_dr_and_gnss);
    RUN(tunnel_straight);
    RUN(tunnel_with_bend_on_route);
    RUN(tunnel_with_bend_gyro_only);
    RUN(heading_freezes_when_slow);
    return DONE();
}
