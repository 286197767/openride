/* rec, nav and log threads (FIRMWARE §3.2, §9). rec performs the recording actions the UI decided; FIT and
 * CSV writing through fs is W7 and not wired yet, so a save completes at once. nav waits for the phone's
 * NavState handling (PROTOCOL §13.3); log leaves ulog on the console until fs writes /logs/. */
#include <string.h>
#include "svc.h"
#include "nav.h"

static void reply(rec_event_t ev) { svc_post(SVC_UI, MSG_REC_EVENT, &ev, sizeof ev); }

void svc_rec(void *arg)
{
    svc_msg_t m;
    for (;;) {
        if (!svc_recv(SVC_REC, &m, 1000) || m.type != MSG_REC_ACTIONS) continue;   /* 1 Hz: one record per second */
        rec_actions_t a;
        memcpy(&a, m.data, sizeof a);
        if (a.start) rt_kprintf("rec: start\n");
        if (a.lap) rt_kprintf("rec: lap\n");
        if (a.save || a.discard) {
            rt_kprintf("rec: %s\n", a.save ? "save" : "discard");
            reply(REC_EV_SAVED);
        }
        if (a.usb) svc_post(SVC_FS, MSG_FS_RIDE_CLOSED, NULL, 0);
        if (a.power_off) rt_kprintf("rec: power off requested (shutdown sequence of FIRMWARE §11.1 not written)\n");
    }
}

void svc_nav(void *arg)
{
    static nav_t n;
    nav_init(&n);
    svc_msg_t m;
    for (;;) svc_recv(SVC_NAV, &m, -1);
}

void svc_log(void *arg)
{
    svc_msg_t m;
    for (;;) svc_recv(SVC_LOG, &m, -1);
}
