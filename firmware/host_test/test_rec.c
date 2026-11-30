/* ui.md §3.2 记录状态 × 事件, row by row, plus the three guards. */
#include "check.h"
#include "rec.h"

static rec_t r;
static rec_actions_t a;
static bool ev(rec_event_t e) { return rec_step(&r, e, &a); }
static void in(rec_state_t s) { rec_init(&r); r.state = s; }

static void row_idle(void)
{
    in(REC_IDLE);
    CHECK(ev(REC_EV_K4_LONG) && r.state == REC_IDLE && !a.lap);
    CHECK(ev(REC_EV_SLOW) && r.state == REC_IDLE);
    CHECK(ev(REC_EV_MOVING) && r.state == REC_IDLE);
    CHECK(!ev(REC_EV_END) && !ev(REC_EV_SAVE) && !ev(REC_EV_DISCARD) && !ev(REC_EV_BACK) && !ev(REC_EV_SAVED));
    CHECK(ev(REC_EV_USB) && a.usb && !a.save && r.state == REC_IDLE);
    CHECK(ev(REC_EV_POWER_OFF) && a.power_off && !a.save);
    CHECK(ev(REC_EV_K4_SHORT) && a.start && r.state == REC_ACTIVE);
}

static void row_active(void)
{
    in(REC_ACTIVE);
    CHECK(ev(REC_EV_K4_LONG) && a.lap && r.state == REC_ACTIVE);
    CHECK(ev(REC_EV_MOVING) && r.state == REC_ACTIVE);
    CHECK(!ev(REC_EV_END) && !ev(REC_EV_SAVE) && !ev(REC_EV_DISCARD));
    CHECK(ev(REC_EV_SLOW) && r.state == REC_AUTO_PAUSED);
    in(REC_ACTIVE);
    CHECK(ev(REC_EV_K4_SHORT) && r.state == REC_PAUSED && !a.start);
    in(REC_ACTIVE);
    CHECK(ev(REC_EV_USB) && a.save && !a.usb && r.state == REC_SAVING);
    CHECK(ev(REC_EV_SAVED) && a.usb && r.state == REC_IDLE);
    in(REC_ACTIVE);
    CHECK(ev(REC_EV_POWER_OFF) && a.save && r.state == REC_SAVING);
    CHECK(ev(REC_EV_SAVED) && a.power_off && !a.usb);
    in(REC_ACTIVE);
    CHECK(ev(REC_EV_STORAGE_FAIL) && a.stopped && r.state == REC_IDLE);
}

static void row_auto_paused(void)
{
    in(REC_AUTO_PAUSED);
    CHECK(ev(REC_EV_K4_LONG) && !a.lap);
    CHECK(ev(REC_EV_SLOW) && r.state == REC_AUTO_PAUSED);
    CHECK(!ev(REC_EV_END));
    CHECK(ev(REC_EV_MOVING) && r.state == REC_ACTIVE);
    in(REC_AUTO_PAUSED);
    CHECK(ev(REC_EV_K4_SHORT) && r.state == REC_PAUSED);
}

static void row_paused(void)
{
    in(REC_PAUSED);
    CHECK(ev(REC_EV_K4_LONG) && !a.lap && r.state == REC_PAUSED);
    CHECK(ev(REC_EV_MOVING) && r.state == REC_PAUSED);    /* no automatic resume after a manual pause */
    CHECK(ev(REC_EV_SLOW) && r.state == REC_PAUSED);
    CHECK(!ev(REC_EV_SAVE));
    CHECK(ev(REC_EV_K4_SHORT) && r.state == REC_ACTIVE);
    in(REC_PAUSED);
    CHECK(ev(REC_EV_END) && r.state == REC_PENDING_SAVE);
}

static void row_pending_save(void)
{
    in(REC_PENDING_SAVE);
    CHECK(ev(REC_EV_K4_SHORT) && r.state == REC_PENDING_SAVE);   /* the cursor decides, via SAVE / DISCARD */
    CHECK(ev(REC_EV_K4_LONG) && !a.lap);
    CHECK(ev(REC_EV_BACK) && r.state == REC_PAUSED);
    in(REC_PENDING_SAVE);
    CHECK(ev(REC_EV_SAVE) && a.save && r.state == REC_SAVING);
    CHECK(ev(REC_EV_SAVED) && !a.usb && !a.power_off && r.state == REC_IDLE);
    in(REC_PENDING_SAVE);
    CHECK(ev(REC_EV_DISCARD) && a.discard && !a.save && r.state == REC_IDLE);
}

static void row_saving(void)
{
    in(REC_SAVING);
    for (rec_event_t e = REC_EV_K4_SHORT; e <= REC_EV_MOVING; e++)
        CHECK(ev(e) && r.state == REC_SAVING && !a.save && !a.lap && !a.start);
    CHECK(!ev(REC_EV_SAVE) && !ev(REC_EV_DISCARD));
    CHECK(ev(REC_EV_POWER_OFF) && !a.power_off && !a.save && r.state == REC_SAVING);   /* waits for the save */
    CHECK(ev(REC_EV_SAVED) && a.power_off && r.state == REC_IDLE);
}

/* Guard 1: K4 while saving never triggers a second save. */
static void guard_no_second_save(void)
{
    in(REC_PENDING_SAVE);
    ev(REC_EV_SAVE);
    CHECK(ev(REC_EV_K4_SHORT) && !a.save && r.state == REC_SAVING);
    CHECK(!ev(REC_EV_SAVE));
}

/* Guard 2: holding K4 laps only while recording. */
static void guard_lap_only_active(void)
{
    rec_state_t s[] = { REC_IDLE, REC_AUTO_PAUSED, REC_PAUSED, REC_PENDING_SAVE, REC_SAVING };
    for (unsigned i = 0; i < sizeof s / sizeof s[0]; i++) { in(s[i]); CHECK(ev(REC_EV_K4_LONG) && !a.lap); }
}

/* Guard 3: power off or USB on the end-ride page saves, never discards. */
static void guard_leave_saves(void)
{
    in(REC_PENDING_SAVE);
    CHECK(ev(REC_EV_POWER_OFF) && a.save && !a.discard && r.state == REC_SAVING);
    in(REC_PENDING_SAVE);
    CHECK(ev(REC_EV_USB) && a.save && !a.discard && r.state == REC_SAVING);
    CHECK(ev(REC_EV_SAVED) && a.usb);
}

static void link_projection(void)
{
    CHECK_EQ(rec_link_state(REC_IDLE), 0);
    CHECK_EQ(rec_link_state(REC_ACTIVE), 1);
    CHECK_EQ(rec_link_state(REC_AUTO_PAUSED), 3);
    CHECK_EQ(rec_link_state(REC_PENDING_SAVE), 2);
    CHECK_EQ(rec_link_state(REC_SAVING), 2);
}

int main(void)
{
    RUN(row_idle); RUN(row_active); RUN(row_auto_paused); RUN(row_paused); RUN(row_pending_save); RUN(row_saving);
    RUN(guard_no_second_save); RUN(guard_lap_only_active); RUN(guard_leave_saves); RUN(link_projection);
    return DONE();
}
