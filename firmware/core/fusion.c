#include "fusion.h"
#include <math.h>
#include <string.h>
#include "proto/openride/link/live.pb.h"

#define PI 3.14159265358979323846
#define WHEEL_FRESH_MS 3000u
#define WHEEL_STOP_MS  2000u

void fusion_default_params(fusion_params_t *p)
{
    *p = (fusion_params_t){
        .hdop_max = 2.5f, .sats_min = 6, .cn0_min = 25.0f, .good_n = 3,
        .bad_to_dr_ms = 2000, .epoch_ms = 1000, .epoch_gap_ms = 1500,
        .dr_max_m = 5000.0f, .dr_nowheel_max_ms = 60000,
        .rejoin_ms = 3000, .rejoin_diverge_m = 50.0f,
        .heading_min_mps = 1.5f, .wheel_circ_m = 2.105f, .wheel_autocal = true,
        .phone_stale_ms = 5000, .route_snap_m = 30.0f,
    };
}

void fusion_init(fusion_t *f, const fusion_params_t *p)
{
    memset(f, 0, sizeof *f);
    if (p) f->prm = *p;
    else fusion_default_params(&f->prm);
    f->state = FUS_NO_FIX;
}

static float wrap360(float d) { d = fmodf(d, 360.0f); return d < 0 ? d + 360.0f : d; }
static float wrap180(float d) { d = wrap360(d); return d > 180.0f ? d - 360.0f : d; }

static bool wheel_fresh(const fusion_t *f) { return f->wheel_seen && f->now_ms - f->wheel_ms <= WHEEL_FRESH_MS; }
static bool dr_family(fusion_state_t s) { return s == FUS_DR || s == FUS_REJOIN || s == FUS_DR_LOST; }

/* Move the published position. Distance counts only while moving and not on a jump from nothing. */
static void move_to(fusion_t *f, geo_pt_t p, bool count)
{
    if (count && f->speed_mps >= 0.5f) f->dist_m += geo_dist_m(f->pos, p);
    f->pos = p;
}

static void refresh(fusion_t *f)
{
    f->heading_valid = f->state != FUS_NO_FIX && f->speed_mps >= f->prm.heading_min_mps;
    if (f->heading_valid) f->heading_pub = f->heading_deg;
}

static bool gnss_good(const fusion_t *f, const nmea_fix_t *x)
{
    return x->valid && x->hdop <= f->prm.hdop_max && x->sats >= f->prm.sats_min && x->cn0_avg >= f->prm.cn0_min;
}

static void gnss_update(fusion_t *f, const nmea_fix_t *x, bool count)
{
    geo_pt_t g = { x->lat, x->lon };
    double step = geo_dist_m(f->pos, g);
    f->speed_mps = x->speed_mps;
    move_to(f, g, count);
    f->alt_m = x->alt_m;
    f->alt_valid = x->alt_valid;
    f->hacc_m = x->hdop * 3.0f;
    bool fast = x->speed_mps >= f->prm.heading_min_mps;

    /* gyro bias about the vertical: compare integrated yaw with the GNSS course change */
    const nmea_fix_t *l = &f->last_fix;
    uint32_t dt = x->mono_ms - l->mono_ms;
    if (f->have_last_fix && f->imu_last_ms && dt > 0 && dt <= 2000) {
        bool last_fast = l->speed_mps >= f->prm.heading_min_mps;
        float expect = NAN;
        if (fast && last_fast) expect = (float)(-wrap180(x->course_deg - l->course_deg) * PI / 180.0);
        else if (x->speed_mps < 0.3f && l->speed_mps < 0.3f) expect = 0;
        if (!isnan(expect)) f->gyro_bias += 0.1f * (f->gyro_acc - expect) / (dt / 1000.0f);
    }
    f->gyro_acc = 0;
    f->wheel_since_fix_m = 0;
    if (fast) f->heading_deg = x->course_deg;

    if (f->prm.wheel_autocal && wheel_fresh(f) && x->speed_mps > 3.0f && count) {
        f->cal_gnss_m += step;
        if (f->cal_gnss_m >= 200.0 && f->cal_revs > 0) {
            double est = f->cal_gnss_m / f->cal_revs, c = f->prm.wheel_circ_m;
            if (fabs(est - c) < 0.1 * c) f->prm.wheel_circ_m = (float)(0.8 * c + 0.2 * est);
            f->cal_gnss_m = f->cal_revs = 0;
        }
    }
}

static void dr_advance(fusion_t *f, double d);

/* First bad epoch in GNSS: start reckoning from the last good fix, replaying the wheel travel since.
 * The state stays GNSS until C, but the position keeps moving instead of freezing for 2 s. */
static void dr_begin(fusion_t *f)
{
    f->dr_pos = f->pos;
    f->dr_dist_m = 0;
    f->dr_start_ms = f->now_ms;
    f->dr_last_ms = f->have_last_fix ? f->last_fix.mono_ms : f->now_ms;
    f->dr_err_m = f->hacc_m;
    f->on_route = false;
    geo_match_t m;
    if (f->route && geo_match(f->route, f->pos, &m) == 0 && m.off_m <= f->prm.route_snap_m) {
        f->on_route = true;
        f->route_along_m = m.along_m;
        f->route_wrong_dir_ms = 0;
    }
    double replay = f->wheel_since_fix_m;
    f->wheel_since_fix_m = 0;
    if (replay > 0) { dr_advance(f, replay); f->dr_last_ms = f->now_ms; }
}

static bool dr_active(const fusion_t *f) { return dr_family(f->state) || (f->state == FUS_GNSS && f->bad_timing); }

static void check_limit(fusion_t *f)   /* event D */
{
    if (f->state != FUS_DR || f->on_route) return;
    bool far = f->dr_dist_m > f->prm.dr_max_m;
    bool blind = !wheel_fresh(f) && f->now_ms - f->dr_start_ms > f->prm.dr_nowheel_max_ms;
    if (far || blind) f->state = FUS_DR_LOST;
}

static void dr_advance(fusion_t *f, double d)
{
    if (d <= 0) return;
    geo_pt_t p;
    if (f->on_route) {
        double brg;
        f->route_along_m += d;
        p = geo_along(f->route, f->route_along_m, &brg);
        /* leave the route when the gyro heading disagrees with it for 5 s */
        if (fabsf(wrap180(f->heading_deg - (float)brg)) > 90.0f) {
            if (!f->route_wrong_dir_ms) f->route_wrong_dir_ms = f->now_ms ? f->now_ms : 1;
            else if (f->now_ms - f->route_wrong_dir_ms >= 5000) f->on_route = false;
        } else {
            f->route_wrong_dir_ms = 0;
        }
    } else {
        double h = f->heading_deg * PI / 180.0;
        p = geo_offset(f->dr_pos, d * cos(h), d * sin(h));
    }
    f->dr_pos = p;
    f->dr_dist_m += d;
    f->dr_err_m += (float)(d * (f->on_route ? 0.01 : wheel_fresh(f) ? 0.03 : 0.1));
    if (f->state != FUS_REJOIN) {        /* REJOIN blends dr_pos into the next GNSS epoch instead */
        move_to(f, p, true);
        f->hacc_m = f->dr_err_m;
    }
    check_limit(f);
}

static void ev_good(fusion_t *f, const nmea_fix_t *x)   /* A, plus E and F during REJOIN */
{
    f->bad_timing = false;
    if (f->good_count < 255) f->good_count++;
    bool enough = f->good_count >= f->prm.good_n;
    switch (f->state) {
    case FUS_NO_FIX: case FUS_PHONE: case FUS_DR_LOST:
        if (enough) { gnss_update(f, x, false); f->state = FUS_GNSS; }   /* jump, no REJOIN */
        break;
    case FUS_GNSS:
        gnss_update(f, x, true);
        break;
    case FUS_DR:
        if (enough) { f->state = FUS_REJOIN; f->rejoin_start_ms = f->now_ms; }
        break;
    case FUS_REJOIN: {
        geo_pt_t g = { x->lat, x->lon };
        if (geo_dist_m(f->dr_pos, g) > f->prm.rejoin_diverge_m) {          /* F */
            f->state = FUS_DR;
            f->good_count = 0;
            break;
        }
        float k = (float)(f->now_ms - f->rejoin_start_ms) / (float)f->prm.rejoin_ms;
        if (k >= 1.0f) { gnss_update(f, x, true); f->state = FUS_GNSS; break; }   /* E */
        geo_pt_t p = { f->dr_pos.lat + k * (g.lat - f->dr_pos.lat), f->dr_pos.lon + k * (g.lon - f->dr_pos.lon) };
        f->speed_mps = x->speed_mps;
        move_to(f, p, true);
        f->hacc_m = (1 - k) * f->dr_err_m + k * x->hdop * 3.0f;
        break;
    }
    }
}

/* B, and C once it has lasted since `since`: the bad epoch itself, or for a missing epoch the time it was due. */
static void ev_bad(fusion_t *f, uint32_t since)
{
    f->good_count = 0;
    bool first = !f->bad_timing;
    if (first) { f->bad_timing = true; f->bad_since_ms = since; }
    if (f->state == FUS_REJOIN) {
        f->state = FUS_DR;
        f->dr_pos = f->pos;        /* go on from the blended position */
    } else if (f->state == FUS_GNSS) {
        if (first) dr_begin(f);
        if (f->now_ms - f->bad_since_ms >= f->prm.bad_to_dr_ms) f->state = FUS_DR;
    }
}

void fusion_on_gnss(fusion_t *f, const nmea_fix_t *x)
{
    f->now_ms = x->mono_ms;
    f->last_epoch_ms = x->mono_ms;
    if (x->utc_ms) { f->utc_base_ms = x->utc_ms; f->mono_base_ms = x->mono_ms; }
    bool good = gnss_good(f, x);
    if (good) ev_good(f, x);
    else ev_bad(f, f->now_ms);
    f->last_fix = *x;
    f->have_last_fix = good;
    refresh(f);
}

void fusion_on_imu(fusion_t *f, const imu_sample_t *s, size_t n)
{
    for (size_t i = 0; i < n; i++, s++) {
        float norm = sqrtf(s->ax * s->ax + s->ay * s->ay + s->az * s->az);
        if (norm > 1.0f) {
            float a[3] = { s->ax / norm, s->ay / norm, s->az / norm };
            float w = f->up_init ? 0.02f : 1.0f;
            for (int k = 0; k < 3; k++) f->up[k] += w * (a[k] - f->up[k]);
            float un = sqrtf(f->up[0] * f->up[0] + f->up[1] * f->up[1] + f->up[2] * f->up[2]);
            for (int k = 0; k < 3; k++) f->up[k] /= un;
            f->up_init = true;
        }
        if (f->imu_last_ms && s->t_ms > f->imu_last_ms && s->t_ms - f->imu_last_ms < 500 && f->up_init) {
            float dt = (s->t_ms - f->imu_last_ms) / 1000.0f;
            float yaw = s->gx * f->up[0] + s->gy * f->up[1] + s->gz * f->up[2] - f->gyro_bias;   /* ccw */
            f->heading_deg = wrap360(f->heading_deg - (float)(yaw * dt * 180.0 / PI));
            f->gyro_acc += yaw * dt;
        }
        f->imu_last_ms = s->t_ms;
        if ((int32_t)(s->t_ms - f->now_ms) > 0) f->now_ms = s->t_ms;
    }
    refresh(f);
}

void fusion_on_wheel(fusion_t *f, uint32_t cum_revs, uint16_t evt)
{
    if (!f->wheel_seen || !wheel_fresh(f)) {   /* first notification or reconnect: no delta */
        f->wheel_seen = true;
        f->wheel_revs = cum_revs;
        f->wheel_evt = evt;
        f->wheel_ms = f->wheel_rev_ms = f->now_ms;
        return;
    }
    uint32_t revs = cum_revs - f->wheel_revs;
    uint16_t dt = (uint16_t)(evt - f->wheel_evt);
    f->wheel_ms = f->now_ms;
    if (revs && dt) {
        f->wheel_speed = (float)(revs * f->prm.wheel_circ_m / (dt / 1024.0));
        f->wheel_rev_ms = f->now_ms;
    } else if (f->now_ms - f->wheel_rev_ms >= WHEEL_STOP_MS) {
        f->wheel_speed = 0;
    }
    f->wheel_revs = cum_revs;
    f->wheel_evt = evt;
    double d = revs * (double)f->prm.wheel_circ_m;
    if (dr_active(f)) {
        f->speed_mps = f->wheel_speed;
        f->dr_last_ms = f->now_ms;
        dr_advance(f, d);
    } else if (f->state == FUS_GNSS) {
        f->wheel_since_fix_m += d;
        if (f->speed_mps > 3.0f) f->cal_revs += revs;
    }
    refresh(f);
}

void fusion_on_phone(fusion_t *f, const phone_loc_t *loc)
{
    if (!loc) {                                      /* H */
        f->phone_valid = false;
        if (f->state == FUS_PHONE) f->state = FUS_NO_FIX;
        refresh(f);
        return;
    }
    f->phone = *loc;
    f->phone_valid = true;
    if ((int32_t)(loc->mono_ms - f->now_ms) > 0) f->now_ms = loc->mono_ms;
    geo_pt_t p = { loc->lat, loc->lon };
    bool take = f->state == FUS_NO_FIX || f->state == FUS_PHONE ||
                (f->state == FUS_DR_LOST && loc->hacc_m < f->dr_err_m);   /* G */
    if (take) {
        move_to(f, p, f->state == FUS_PHONE);
        f->hacc_m = loc->hacc_m;
        if (f->state != FUS_PHONE) { f->speed_mps = 0; f->alt_valid = false; }
        if (loc->utc_ms && !f->utc_base_ms) { f->utc_base_ms = loc->utc_ms; f->mono_base_ms = loc->mono_ms; }
        f->state = FUS_PHONE;
    }
    refresh(f);
}

void fusion_set_route(fusion_t *f, const route_t *r)
{
    f->route = r && r->n >= 2 ? r : NULL;
    if (!f->route) f->on_route = false;
}

void fusion_tick(fusion_t *f, uint32_t now)
{
    f->now_ms = now;
    if (now - f->last_epoch_ms > f->prm.epoch_gap_ms) ev_bad(f, f->last_epoch_ms + f->prm.epoch_ms);
    if (f->phone_valid && now - f->phone.mono_ms >= f->prm.phone_stale_ms) fusion_on_phone(f, NULL);
    if (f->wheel_seen && now - f->wheel_rev_ms >= WHEEL_STOP_MS) f->wheel_speed = 0;
    if (dr_active(f)) {
        if (!wheel_fresh(f)) dr_advance(f, f->speed_mps * (now - f->dr_last_ms) / 1000.0);
        else f->speed_mps = f->wheel_speed;
        f->dr_last_ms = now;
        check_limit(f);
    }
    refresh(f);
}

fusion_state_t fusion_get(const fusion_t *f, snap_pos_t *o)
{
    memset(o, 0, sizeof *o);
    o->state = f->state;
    o->utc_ms = f->utc_base_ms ? f->utc_base_ms + (int32_t)(f->now_ms - f->mono_base_ms) : 0;
    o->dist_m = (uint32_t)f->dist_m;
    if (f->state == FUS_NO_FIX) return f->state;
    o->lat = f->pos.lat;
    o->lon = f->pos.lon;
    o->alt_m = f->alt_m;
    o->alt_valid = f->alt_valid;
    o->speed_mps = f->speed_mps;
    o->hacc_m = f->hacc_m;
    o->heading_valid = f->heading_valid;
    o->heading_deg = f->heading_valid ? f->heading_deg : f->heading_pub;
    return f->state;
}

int fusion_location_source(fusion_state_t s)
{
    switch (s) {
    case FUS_PHONE:   return openride_link_LocationSource_LOCATION_PHONE;
    case FUS_GNSS:    return openride_link_LocationSource_LOCATION_GNSS;
    case FUS_DR:
    case FUS_DR_LOST: return openride_link_LocationSource_LOCATION_DEAD_RECKONING;   /* DR_LOST: hacc is the error bound */
    case FUS_REJOIN:  return openride_link_LocationSource_LOCATION_FUSED;
    default:          return openride_link_LocationSource_LOCATION_SOURCE_UNSPECIFIED;
    }
}
