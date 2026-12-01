/* core/selftest: a broken part turns off only what needs it (R4). */
#include "check.h"
#include "selftest.h"

static void each_part_alone(void)
{
    CHECK_EQ(selftest_features(0), FEAT_ALL);
    CHECK_EQ(selftest_features(1u << ST_IMU), FEAT_ALL & ~(FEAT_MOTION_WAKE | FEAT_DR_GYRO | FEAT_BRAKE));
    CHECK_EQ(selftest_features(1u << ST_BARO), FEAT_ALL & ~FEAT_BARO_ALT);
    CHECK_EQ(selftest_features(1u << ST_GNSS), FEAT_ALL & ~FEAT_GNSS);
    CHECK_EQ(selftest_features(1u << ST_ANT), FEAT_ALL & ~FEAT_ANT);
    CHECK_EQ(selftest_features(1u << ST_STORAGE), FEAT_ALL & ~FEAT_RECORD);
}

/* No part takes another's features, and with everything broken BLE sensors still work. */
static void parts_do_not_overlap(void)
{
    uint32_t seen = 0;
    for (int i = 0; i < ST_N; i++) {
        uint32_t off = FEAT_ALL & ~selftest_features((uint8_t)(1u << i));
        CHECK(off != 0);
        CHECK_EQ(off & seen, 0);
        seen |= off;
    }
    CHECK(selftest_features(0x1F) & FEAT_BLE_SENSORS);
    CHECK_EQ(selftest_features(0x1F), FEAT_BLE_SENSORS);
}

int main(void)
{
    RUN(each_part_alone);
    RUN(parts_do_not_overlap);
    return DONE();
}
