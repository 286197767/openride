#include "selftest.h"

static const uint32_t needs[ST_N] = {
    [ST_IMU] = FEAT_MOTION_WAKE | FEAT_DR_GYRO | FEAT_BRAKE,
    [ST_BARO] = FEAT_BARO_ALT,
    [ST_GNSS] = FEAT_GNSS,
    [ST_ANT] = FEAT_ANT,
    [ST_STORAGE] = FEAT_RECORD,
};

uint32_t selftest_features(uint8_t broken)
{
    uint32_t f = FEAT_ALL;
    for (int i = 0; i < ST_N; i++)
        if (broken >> i & 1) f &= ~needs[i];
    return f;
}
