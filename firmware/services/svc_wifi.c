/* wifi thread (FIRMWARE §3.2, §8.3): the Wi-Fi coprocessor host. core/wifi decides when Wi-Fi may run (never during a
 * ride, never together with GNSS), core/copro powers, resets and watches the chip, core/wifi_msg frames the UART.
 * Order of the two radios: Wi-Fi is switched off before GNSS is allowed again, and switched on only once the gnss
 * thread reports its receiver unpowered.
 * Not written: who asks for a sync (MSG_WIFI_REQUEST has no sender yet: charging, the App, the menu), the job
 * arguments (which map pack, which ride files, the accounts) and moving NEED / DATA bodies to and from fs; the
 * coprocessor's own firmware. */
#include <string.h>
#include "svc.h"
#include "copro.h"
#include "wifi.h"
#include "wifi_msg.h"
#include "hal_wifi.h"

static void on_rx(const uint8_t *b, size_t n)
{
    while (n) {
        size_t k = n > SVC_MSG_DATA ? SVC_MSG_DATA : n;
        svc_post(SVC_WIFI, MSG_WIFI_BYTES, b, k);
        b += k;
        n -= k;
    }
}

static void tx(const wmsg_t *m)
{
    static uint8_t b[WMSG_MAX + 6];
    size_t n = wmsg_encode(m, b, sizeof b);
    if (n) hal_wifi_write(b, n);
}

static bool riding(void)
{
    rec_state_t rs;
    snap_read(&svc_snap_rec, &rs, sizeof rs);
    return rs != REC_IDLE && rs != REC_SAVING;
}

void svc_wifi(void *arg)
{
    static wifi_t w;
    static copro_t cp;
    static wmsg_rx_t rx;
    wifi_init(&w);
    copro_init(&cp, &copro_wifi_cfg);
    bool have = hal_wifi_open(on_rx), was_riding = riding(), hello_sent = false;
    uint8_t sent_job = 0;
    rt_kprintf("wifi: %s\n", have ? OPENRIDE_WIFI_UART : "no coprocessor");
    svc_msg_t m;
    for (;;) {
        uint32_t now = rt_tick_get_millisecond();
        if (svc_recv(SVC_WIFI, &m, 100)) {
            if (m.type == MSG_WIFI_REQUEST && have) {
                wifi_ev_t e = { WIFI_EV_REQUEST, m.data[0], riding(), false, 0 };
                if (!wifi_step(&w, &e)) rt_kprintf("wifi: request refused in state %d\n", w.state);
            } else if (m.type == MSG_WIFI_BYTES) {
                for (int i = 0; i < m.len; i++) {
                    if (!wmsg_rx_byte(&rx, m.data[i])) continue;
                    copro_alive(&cp, now);
                    const wmsg_t *f = &rx.m;
                    if (f->type == WMSG_READY) {
                        wifi_ev_t e = { .type = WIFI_EV_READY, .gen = f->gen };
                        wifi_step(&w, &e);
                    } else if (f->type == WMSG_DONE) {
                        wifi_ev_t e = { WIFI_EV_DONE, f->job, false, f->code == WMSG_OK, f->gen };
                        wifi_step(&w, &e);
                    } else if (f->type == WMSG_NEED || f->type == WMSG_DATA) {
                        rt_kprintf("wifi: %s at %u, not wired to fs yet\n", f->type == WMSG_NEED ? "NEED" : "DATA", (unsigned)f->offset);
                    }
                }
            }
        }
        bool r = riding();
        if (r != was_riding) {
            wifi_ev_t e = { .type = r ? WIFI_EV_RIDE_START : WIFI_EV_RIDE_END };
            wifi_step(&w, &e);
            was_riding = r;
        }
        /* Wi-Fi only after GNSS is really off; GNSS allowed only after Wi-Fi is off */
        svc_gnss_view_t g;
        snap_read(&svc_snap_gnss, &g, sizeof g);
        copro_want(&cp, wifi_power(&w) && !g.powered, now);
        copro_tick(&cp, now);
        if (cp.state == CP_FAILED && wifi_power(&w)) {
            wifi_ev_t e = { .type = WIFI_EV_FAILED, .gen = w.gen };
            wifi_step(&w, &e);
            copro_want(&cp, false, now);
            rt_kprintf("wifi: coprocessor does not answer, jobs dropped\n");
        }
        hal_wifi_reset(copro_in_reset(&cp));
        hal_wifi_power(copro_power(&cp));
        svc_radio_view_t v = { wifi_gnss_allowed(&w) && !copro_power(&cp), (uint8_t)w.state };
        snap_publish(&svc_snap_radio, &v, sizeof v);
        /* HELLO after every power-on and as the probe; the job once ACTIVE picks it */
        if (cp.state != CP_UP) hello_sent = false, sent_job = 0;
        else if (!hello_sent || copro_probe_due(&cp, now)) {
            wmsg_t h = { .type = WMSG_HELLO, .gen = w.gen };
            tx(&h);
            hello_sent = true;
        }
        if (w.state == WIFI_ACTIVE && w.running && w.running != sent_job) {
            wmsg_t j = { .type = WMSG_JOB, .gen = w.gen, .job = w.running };
            tx(&j);
            sent_job = w.running;
        }
        uint8_t failed = wifi_take_failed(&w);
        if (failed) rt_kprintf("wifi: jobs 0x%x did not finish\n", failed);
    }
}
