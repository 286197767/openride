/* ble thread (FIRMWARE §3.2, §6, §8): turns hal_ble callbacks into messages, reassembles fragments, decodes
 * PhoneMsg, drains the three send queues, and owns the sensor snapshot. The session state machine of
 * PROTOCOL §10.3 and the message handlers are not written yet: decoded messages are only logged. */
#include <string.h>
#include "svc.h"
#include "frag.h"
#include "link.h"
#include "sensor.h"
#include "txq.h"
#include "hal_ble.h"

#define WHEEL_CIRC_M 2.105f   /* default until Settings carries the user's value */

static void cb_phone_link(bool up, uint16_t mtu)
{
    uint8_t d[3] = { up, (uint8_t)mtu, (uint8_t)(mtu >> 8) };
    svc_post(SVC_BLE, MSG_PHONE_LINK, d, sizeof d);
}
static void cb_phone_rx(const uint8_t *b, size_t n) { svc_post(SVC_BLE, MSG_PHONE_RX, b, n); }
static void cb_passkey(uint32_t k) { svc_post(SVC_UI, MSG_PASSKEY, &k, sizeof k); }
static void cb_sensor_link(hal_sens_kind_t k, bool up) { uint8_t d[2] = { (uint8_t)k, up }; svc_post(SVC_BLE, MSG_SENSOR_LINK, d, 2); }
static void cb_sensor_rx(hal_sens_kind_t k, const uint8_t *b, size_t n)
{
    uint8_t d[64];
    if (n + 1 > sizeof d) return;
    d[0] = (uint8_t)k;
    memcpy(d + 1, b, n);
    svc_post(SVC_BLE, MSG_SENSOR_RX, d, n + 1);
}
static const hal_ble_cb_t cbs = { cb_phone_link, cb_phone_rx, cb_passkey, cb_sensor_link, cb_sensor_rx };

static snap_sensor_t sensor;
static svc_link_view_t link_view;
#define CRANK { .rev16 = true }
static sensor_rate_t wheel_rate, crank_rate[HAL_SENS_KINDS] = { CRANK, CRANK, CRANK };   /* per sensor: counters must not mix */
static int cadence_from = -1;   /* the sensor whose cadence is in the snapshot */

static void on_sensor(hal_sens_kind_t k, const uint8_t *d, size_t n)
{
    sensor_meas_t m;
    uint16_t bpm;
    if (k == HAL_SENS_HR) {
        if (sensor_parse_hr(d, n, &bpm)) return;
        sensor.hr_bpm = bpm;
        sensor.present |= SNAP_HAS_HR;
        return;
    }
    if ((k == HAL_SENS_CSC ? sensor_parse_csc(d, n, &m) : sensor_parse_power(d, n, &m))) return;
    if (m.has_power) {
        sensor.power_w = m.power_w > 0 ? (uint16_t)m.power_w : 0;
        sensor.present |= SNAP_HAS_POWER;
    }
    if (m.has_crank) {
        sensor.cadence_rpm = (uint16_t)(sensor_rate_feed(&crank_rate[k], m.crank_revs, m.crank_evt) + 0.5f);
        sensor.present |= SNAP_HAS_CADENCE;
        cadence_from = k;
    }
    if (m.has_wheel && k == HAL_SENS_CSC) {   /* wheel data of a power meter (rare, 1/2048 s) is not used */
        sensor.wheel_speed_mps = sensor_rate_feed(&wheel_rate, m.wheel_revs, m.wheel_evt) * WHEEL_CIRC_M / 60;
        sensor.present |= SNAP_HAS_SPEED;
        uint8_t w[6];
        memcpy(w, &m.wheel_revs, 4);
        memcpy(w + 4, &m.wheel_evt, 2);
        svc_post(SVC_FUSION, MSG_WHEEL, w, sizeof w);
    }
}

/* A lost sensor's values leave the snapshot (PROTOCOL §13.7: absent, never 0). */
static void on_sensor_link(hal_sens_kind_t k, bool up)
{
    link_view.sensors_up = up ? link_view.sensors_up | 1u << k : link_view.sensors_up & ~(1u << k);
    if (up) {
        link_view.sensors_paired |= 1u << k;
        return;
    }
    static const uint8_t bits[HAL_SENS_KINDS] = { SNAP_HAS_HR, SNAP_HAS_SPEED, SNAP_HAS_POWER };
    sensor.present &= ~bits[k];
    if (cadence_from == (int)k) sensor.present &= ~SNAP_HAS_CADENCE;   /* the other crank sensor's cadence stays */
    if (k == HAL_SENS_CSC) memset(&wheel_rate, 0, sizeof wheel_rate);
    crank_rate[k] = (sensor_rate_t)CRANK;
}

void svc_ble(void *arg)
{
    static frag_rx_t rx;
    static __attribute__((section(".bss.l2_non_ret_bss_txq"))) txq_t txq;   /* 53 KB: PSRAM */
    static openride_link_PhoneMsg msg;
    static uint8_t frag[247];              /* taken from txq but not yet accepted by the stack */
    size_t frag_n = 0;
    uint16_t mtu = 23;
    bool up = false;
    frag_rx_reset(&rx);
    txq_init(&txq);
    int err = hal_ble_init(&cbs, "OpenRide");
    rt_kprintf("ble: init %d\n", err);
    hal_ble_scan_sensors(true);
    svc_msg_t m;
    for (;;) {
        bool got = svc_recv(SVC_BLE, &m, up && (frag_n || !txq_idle(&txq)) ? 20 : -1);
        if (got) switch (m.type) {
        case MSG_PHONE_LINK:
            mtu = (uint16_t)(m.data[1] | m.data[2] << 8);
            if (up == (bool)m.data[0]) break;   /* the MTU grew on the same link: keep the session */
            up = m.data[0];
            frag_rx_reset(&rx);            /* per-connection state goes on connect and disconnect (PROTOCOL §10.4) */
            txq_init(&txq);
            frag_n = 0;
            link_view.phone_up = up;
            link_view.phone_paired |= up;
            break;
        case MSG_PHONE_RX: {
            const uint8_t *b;
            size_t n;
            if (frag_feed(&rx, m.data, m.len, &b, &n) == 1) {
                if (link_decode_phone(b, n, &msg)) rt_kprintf("ble: PhoneMsg body %u req %u\n", (unsigned)msg.which_body, (unsigned)msg.req);
                else rt_kprintf("ble: undecodable PhoneMsg, %u bytes\n", (unsigned)n);
            }
            break;
        }
        case MSG_SENSOR_LINK: on_sensor_link((hal_sens_kind_t)m.data[0], m.data[1]); break;
        case MSG_SENSOR_RX: on_sensor((hal_sens_kind_t)m.data[0], m.data + 1, m.len - 1u); break;
        }
        snap_publish(&svc_snap_sensor, &sensor, sizeof sensor);
        snap_publish(&svc_snap_link, &link_view, sizeof link_view);
        while (up && (frag_n || txq_next_fragment(&txq, mtu, frag, &frag_n) == 1)) {
            if (hal_ble_notify(frag, frag_n)) break;   /* stack buffers full: retry the same fragment next round */
            frag_n = 0;
        }
    }
}
