/* GNSS fix as produced by the NMEA parser (FIRMWARE §7.1). The parser itself is W5 and not written yet;
 * fusion and the tests only need the type. */
#ifndef OPENRIDE_NMEA_H
#define OPENRIDE_NMEA_H
#include <stdbool.h>
#include <stdint.h>

typedef struct {
    uint32_t mono_ms;      /* local monotonic time of the epoch */
    int64_t  utc_ms;       /* 0 when the receiver has no time yet */
    bool     valid;        /* receiver reports a position fix */
    double   lat, lon;     /* WGS-84 */
    float    alt_m;
    bool     alt_valid;
    float    speed_mps, course_deg;
    float    hdop;
    uint8_t  sats;
    float    cn0_avg;      /* dB-Hz over used satellites */
} nmea_fix_t;

#endif
