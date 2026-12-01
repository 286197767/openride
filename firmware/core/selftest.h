/* Boot self-test (FIRMWARE §13.2, robustness R4): each part is checked on its own; a broken one turns off only what
 * needs it and says so, everything else runs as usual. Storage keeps its own state machine (core/storage.h) and the
 * storage fault banner of ui.md §3.2; it is listed here so the boot log and the feature mask cover it too.
 *
 *   part      check (port)                                  turned off when broken
 *   IMU       WHO_AM_I of LSM6DSV16X                        motion wake, gyro in dead reckoning, brake events
 *   BARO      chip id of BMP581                             barometric altitude, grade and ascent (GNSS altitude instead)
 *   GNSS      NMEA within copro's silence limit after power-on    own position (the phone's PhoneLocation instead)
 *   ANT       startup message of the D52M                   ANT+ sensors (BLE sensors stay)
 *   STORAGE   card answers and sector 0 reads               recording, maps, logs
 * Pure logic. */
#ifndef OPENRIDE_SELFTEST_H
#define OPENRIDE_SELFTEST_H
#include <stdint.h>

typedef enum { ST_IMU, ST_BARO, ST_GNSS, ST_ANT, ST_STORAGE, ST_N } selftest_part_t;

enum {
    FEAT_MOTION_WAKE = 1u << 0, FEAT_DR_GYRO = 1u << 1, FEAT_BRAKE = 1u << 2, FEAT_BARO_ALT = 1u << 3,
    FEAT_GNSS = 1u << 4, FEAT_ANT = 1u << 5, FEAT_RECORD = 1u << 6, FEAT_BLE_SENSORS = 1u << 7,
    FEAT_ALL = (1u << 8) - 1,
};

/* Features left on with the parts in `broken` (bit per selftest_part_t). */
uint32_t selftest_features(uint8_t broken);

#endif
