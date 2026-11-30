/* sens, gnss and fusion threads (FIRMWARE §3.2, §7): bytes -> nmea -> fusion -> snap_pos_t. */
#include <string.h>
#include "svc.h"
#include "fusion.h"
#include "nmea.h"
#include "hal_sensors.h"
#include "hal_uart_gnss.h"

#define GNSS_SILENT_MS 3000   /* no byte at all: the receiver is gone (FIRMWARE §7.1) */

void svc_sens(void *arg)
{
    bool imu = hal_imu_probe(), baro = hal_baro_probe();
    rt_kprintf("sens: imu %d baro %d fuel %d charger %d\n", imu, baro, hal_fuel_probe(), hal_charger_probe());
    svc_msg_t m;
    for (;;) {
        svc_recv(SVC_SENS, &m, 1000);   /* the IMU FIFO interrupt and baro readings come with the drivers */
    }
}

static void gnss_rx(const uint8_t *b, size_t n, uint32_t t_ms)
{
    while (n) {
        size_t k = n > SVC_MSG_DATA ? SVC_MSG_DATA : n;
        svc_post(SVC_GNSS, MSG_GNSS_BYTES, b, k);
        b += k;
        n -= k;
    }
}

static uint32_t epoch_ms;
static void on_fix(void *ctx, const nmea_fix_t *fix)
{
    nmea_fix_t f = *fix;
    f.mono_ms = epoch_ms;                 /* time the bytes arrived, not the time they were parsed */
    svc_post(SVC_FUSION, MSG_FIX, &f, sizeof f);
}

void svc_gnss(void *arg)
{
    static nmea_t p;
    nmea_init(&p);
    bool uart = hal_gnss_open(115200, gnss_rx);
    if (uart) hal_gnss_power(true);
    rt_kprintf("gnss: %s\n", uart ? OPENRIDE_GNSS_UART : "replay source only");
    uint32_t last_byte = rt_tick_get_millisecond();
    uint8_t restarts = 0;
    svc_msg_t m;
    for (;;) {
        if (svc_recv(SVC_GNSS, &m, 1000) && m.type == MSG_GNSS_BYTES) {
            last_byte = epoch_ms = m.t_ms;
            restarts = 0;
            nmea_feed(&p, m.data, m.len, on_fix, NULL);
        }
        if (uart && rt_tick_get_millisecond() - last_byte > GNSS_SILENT_MS) {
            if (++restarts == 3) rt_kprintf("gnss: receiver silent after 3 power cycles\n");
            hal_gnss_power(false);        /* power cycle, then reconfigure (PAIR commands: LC29H manual pending) */
            rt_thread_mdelay(1000);
            hal_gnss_power(true);
            last_byte = rt_tick_get_millisecond();
        }
    }
}

void svc_fusion(void *arg)
{
    static fusion_t f;
    fusion_params_t prm;
    fusion_default_params(&prm);
    fusion_init(&f, &prm);
    svc_msg_t m;
    for (;;) {
        if (svc_recv(SVC_FUSION, &m, 1000)) {
            if (m.type == MSG_FIX) {
                nmea_fix_t fix;                  /* copied out: m.data is not 8-byte aligned */
                memcpy(&fix, m.data, sizeof fix);
                fusion_on_gnss(&f, &fix);
            }
            else if (m.type == MSG_WHEEL) {
                uint32_t revs;
                uint16_t evt;
                memcpy(&revs, m.data, 4);
                memcpy(&evt, m.data + 4, 2);
                fusion_on_wheel(&f, revs, evt);
            }
        }
        fusion_tick(&f, rt_tick_get_millisecond());
        snap_pos_t pos;
        fusion_get(&f, &pos);
        snap_publish(&svc_snap_pos, &pos, sizeof pos);
    }
}
