/* Recording state machine, ui.md §3.2 "记录状态 × 事件". The ui thread steps it on keys and owns it, the rec thread
 * performs the actions (FIRMWARE §3.2 实现现状).
 * Pure logic: rec_step only changes the state and fills the actions, the caller performs them. */
#ifndef OPENRIDE_REC_H
#define OPENRIDE_REC_H
#include <stdbool.h>

typedef enum { REC_IDLE, REC_ACTIVE, REC_AUTO_PAUSED, REC_PAUSED, REC_PENDING_SAVE, REC_SAVING } rec_state_t;

typedef enum {
    REC_EV_K4_SHORT,     /* start / pause / resume */
    REC_EV_K4_LONG,      /* lap */
    REC_EV_SLOW,         /* speed under the auto-pause threshold (only sent while auto pause is on) */
    REC_EV_MOVING,       /* speed back over it */
    REC_EV_END,          /* pause page K3: go to the end-ride page */
    REC_EV_BACK,         /* end-ride page K1: back to the pause page */
    REC_EV_SAVE,         /* end-ride page: save */
    REC_EV_DISCARD,      /* discard confirmed (held K2 for 2 s) */
    REC_EV_USB,          /* a computer enumerated the USB device */
    REC_EV_POWER_OFF,    /* K1 held 3 s, or the 3 % countdown ran out */
    REC_EV_SAVED,        /* the file is closed */
    REC_EV_STORAGE_FAIL, /* write error or storage full while recording */
} rec_event_t;

typedef enum { REC_THEN_NONE, REC_THEN_USB, REC_THEN_OFF } rec_then_t;

typedef struct {
    bool start, lap, save, discard, stopped;   /* stopped: storage failed, the part written stays */
    bool usb, power_off;                       /* do it now */
} rec_actions_t;

typedef struct {
    rec_state_t state;
    rec_then_t then;                           /* what to do once SAVING finishes */
} rec_t;

void rec_init(rec_t *r);
/* false for the "不可达" cells: nothing changes. "无动作" cells return true with no actions. */
bool rec_step(rec_t *r, rec_event_t ev, rec_actions_t *out);
/* RecordingState on the link: PENDING_SAVE and SAVING report PAUSED (ui.md §3.1). */
int rec_link_state(rec_state_t s);

#endif
