/* fs thread (FIRMWARE §3.2 rule 3, §10): the only user of the data disk. Runs the storage state machine
 * (core/storage.c) and performs its actions: mount with DFS + elm FatFs, the DRAINING steps, the MSC ready flag.
 * Steps of DRAINING that belong to services not wired yet (transfers, map files, FIT closing, AGENTS.md)
 * are logged instead. */
#include <dfs_fs.h>
#include <string.h>
#include "svc.h"
#include "hal_block.h"
#include "hal_usb_msc.h"

#define FREE_MIN_BYTES (64u * 1024 * 1024)   /* under this READY is reported as full (threshold not decided yet) */

static storage_t st;
static bool mounted;

static void on_usb(hal_usb_event_t e) { uint8_t d = (uint8_t)e; svc_post(SVC_FS, MSG_USB, &d, 1); }

static void publish(void)
{
    svc_storage_view_t v = { st.state, false, 0 };
    struct statfs sfs;
    if (mounted && dfs_statfs("/", &sfs) == 0) {
        uint64_t free_b = (uint64_t)sfs.f_bfree * sfs.f_bsize;
        v.free_gb = (float)(free_b / 1e9);
        v.full = free_b < FREE_MIN_BYTES;
    }
    snap_publish(&svc_snap_storage, &v, sizeof v);
}

static void step(storage_event_t e);

static void do_mount(void)
{
    mounted = dfs_mount("sd0", "/", "elm", 0, 0) == 0;
    rt_kprintf("fs: mount %s\n", mounted ? "ok" : "failed");
    step(mounted ? STO_EV_MOUNT_OK : STO_EV_FAILED);
}

static void do_unmount(void)
{
    if (mounted) dfs_unmount("/");
    mounted = false;
}

/* FIRMWARE §10.2 DRAINING, steps 1-6, in order. */
static void drain(void)
{
    publish();                                                   /* 1. DeviceStatus{USB_MODE} */
    rt_kprintf("fs: drain: cancel disk transfers, release map files, close FIT, write AGENTS.md (not wired)\n");
    hal_block_sync(HAL_PART_DATA);                               /* 5. sync and unmount */
    do_unmount();
    step(STO_EV_DRAINED);                                        /* 6. GNSS off is the gnss thread's (not wired) */
}

static void apply(const storage_actions_t *a)
{
    if (a->unreachable) rt_kprintf("fs: unreachable event in state %d\n", st.state);
    if (a->msc_ready) hal_usb_msc_set_ready(true);
    if (a->msc_not_ready) hal_usb_msc_set_ready(false);
    if (a->msc_no_medium) hal_usb_msc_set_present(false);
    if (a->lose_disk || a->abort_drain || a->unmount) do_unmount();
    if (a->scan) rt_kprintf("fs: scan unfinished activities and /.incoming (W7)\n");
    if (a->remount_checks) rt_kprintf("fs: reload layout, rescan maps, look in /firmware/ (W7)\n");
    if (a->sleep_rejected) rt_kprintf("fs: stay powered (ride open or request in flight)\n");
    publish();
    if (a->drain) drain();
    else if (a->mount) do_mount();
}

static void step(storage_event_t e)
{
    storage_actions_t a;
    rec_state_t r = REC_IDLE;
    snap_read(&svc_snap_rec, &r, sizeof r);
    st.can_sleep = r == REC_IDLE;
    st.block_ok = hal_block_present(HAL_PART_DATA);
    storage_step(&st, e, &a);
    apply(&a);
}

void svc_fs(void *arg)
{
    bool present = hal_block_present(HAL_PART_DATA);
    storage_init(&st, present);
    rt_kprintf("fs: data disk %s, %u blocks\n", present ? "found" : "missing", (unsigned)hal_block_count(HAL_PART_DATA));
    publish();
    hal_usb_msc_start(on_usb);          /* the capacity is read here, so after the card is open */
    if (present) do_mount();
    svc_msg_t m;
    for (;;) {
        bool exported = st.state == STO_EXPORTED;
        if (!svc_recv(SVC_FS, &m, exported ? 200 : -1)) {
            if (exported && hal_usb_msc_popup()) step(STO_EV_HOST_EJECT);   /* polled: CherryUSB has no eject callback */
            continue;
        }
        if (m.type == MSG_USB) {
            static const storage_event_t ev[] = { [HAL_USB_CONFIGURED] = STO_EV_USB_CONFIGURED,
                [HAL_USB_SUSPEND] = STO_EV_USB_SUSPEND, [HAL_USB_DISCONNECTED] = STO_EV_VBUS_OFF,
                [HAL_USB_EJECTED] = STO_EV_HOST_EJECT };
            step(ev[m.data[0]]);
        } else if (m.type == MSG_FS_SLEEP) step(STO_EV_SLEEP_REQ);
        else if (m.type == MSG_FS_WAKE) step(STO_EV_WAKE);
    }
}
