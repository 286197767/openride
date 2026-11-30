/* Position fusion state machine and dead reckoning, FIRMWARE §7.2.
 * Events: A good GNSS epoch, B bad epoch or 1.5 s without one, C bad for 2 s, D dead reckoning over
 * its limit, E rejoin done, F GNSS and DR disagree during rejoin, G phone location, H phone location
 * stale or gone. Guards: NO_FIX, PHONE and DR_LOST jump straight to GNSS; only DR enters REJOIN. */
#ifndef OPENRIDE_FUSION_H
#define OPENRIDE_FUSION_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "geo.h"
#include "nmea.h"
#include "snap.h"

typedef struct {
    uint32_t t_ms;          /* monotonic */
    float ax, ay, az;       /* m/s^2, includes gravity */
    float gx, gy, gz;       /* rad/s */
} imu_sample_t;

typedef struct {
    uint32_t mono_ms;
    int64_t  utc_ms;
    double   lat, lon;
    float    hacc_m;
} phone_loc_t;

/* Proposals; real thresholds come from field tests (FIRMWARE §7.2, Q7). */
typedef struct {
    float    hdop_max;          /* 2.5 */
    uint8_t  sats_min;          /* 6 */
    float    cn0_min;           /* 25 dB-Hz */
    uint8_t  good_n;            /* 3 consecutive good epochs */
    uint32_t bad_to_dr_ms;      /* 2000 (event C) */
    uint32_t epoch_ms;          /* 1000: GNSS output interval; a missing epoch is bad from when it was due */
    uint32_t epoch_gap_ms;      /* 1500: no epoch for this long counts as B (jitter margin over epoch_ms) */
    float    dr_max_m;          /* 5000 (Q7), waived only while reckoning along the route (on_route) */
    uint32_t dr_nowheel_max_ms; /* 60000: DR on last GNSS speed only */
    uint32_t rejoin_ms;         /* 3000 (T) */
    float    rejoin_diverge_m;  /* 50 (F) */
    float    heading_min_mps;   /* 1.5: below this the heading freezes */
    float    wheel_circ_m;      /* user setting, 2.105 for 700x25c */
    bool     wheel_autocal;     /* calibrate circumference from GNSS distance */
    uint32_t phone_stale_ms;    /* 5000 (H) */
    float    route_snap_m;      /* 30: within this at DR entry -> advance along the route */
} fusion_params_t;

void fusion_default_params(fusion_params_t *p);

typedef struct {
    fusion_params_t prm;
    fusion_state_t state;
    uint32_t now_ms;
    /* published position */
    geo_pt_t pos;
    float    alt_m, speed_mps, hacc_m;
    float    heading_deg;       /* current estimate */
    float    heading_pub;       /* last heading while fast enough; published when frozen */
    bool     alt_valid, heading_valid;
    double   dist_m;
    int64_t  utc_base_ms;
    uint32_t mono_base_ms;
    /* GNSS bookkeeping */
    uint8_t  good_count;
    uint32_t last_epoch_ms, bad_since_ms;
    bool     bad_timing, have_last_fix;
    nmea_fix_t last_fix;
    /* dead reckoning */
    geo_pt_t dr_pos;
    double   dr_dist_m;
    uint32_t dr_start_ms, dr_last_ms;
    float    dr_err_m;
    const route_t *route;
    bool     on_route;
    double   route_along_m;
    uint32_t route_wrong_dir_ms;
    /* rejoin */
    uint32_t rejoin_start_ms;
    /* heading from the gyro */
    float    up[3];
    bool     up_init;
    float    gyro_bias;         /* rad/s about the vertical */
    float    gyro_acc;          /* integrated yaw since the last fix, rad, counterclockwise */
    uint32_t imu_last_ms;
    /* wheel */
    bool     wheel_seen;
    uint32_t wheel_revs, wheel_ms, wheel_rev_ms;
    uint16_t wheel_evt;
    float    wheel_speed;
    double   cal_gnss_m, cal_revs;
    double   wheel_since_fix_m;  /* wheel travel since the last good epoch, replayed when GNSS drops */
    /* phone */
    bool     phone_valid;
    phone_loc_t phone;
} fusion_t;

void fusion_init(fusion_t *f, const fusion_params_t *p);
void fusion_on_gnss(fusion_t *f, const nmea_fix_t *fix);   /* feed invalid epochs too: they drive B and C */
void fusion_on_imu(fusion_t *f, const imu_sample_t *s, size_t n);
void fusion_on_wheel(fusion_t *f, uint32_t cum_revs, uint16_t last_evt_1024s);
void fusion_on_phone(fusion_t *f, const phone_loc_t *loc);  /* NULL: phone location gone (H) */
void fusion_set_route(fusion_t *f, const route_t *r);       /* NULL: no route */
void fusion_tick(fusion_t *f, uint32_t now_ms);             /* at least 1 Hz: epoch gaps, phone staleness, DR without wheel */
fusion_state_t fusion_get(const fusion_t *f, snap_pos_t *out);
/* FIRMWARE §7.2 projection to openride_link_LocationSource. NO_FIX gives UNSPECIFIED: send no DeviceLocation. */
int fusion_location_source(fusion_state_t s);

#endif
