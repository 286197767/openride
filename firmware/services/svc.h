/* Threads of FIRMWARE §3.2 and the messages between them. Each shared fact has one writer: it publishes a
 * snapshot, the others read copies or get messages. Device-only (RT-Thread). */
#ifndef OPENRIDE_SVC_H
#define OPENRIDE_SVC_H
#include <rtthread.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "snap.h"
#include "rec.h"
#include "storage.h"
#include "audio.h"
#include "cue.h"
#include "event.h"
#include "voice.h"
#include "radar.h"

typedef struct { uint8_t b[96] __attribute__((aligned(8))); } snap_slot_t;
void snap_publish(snap_slot_t *slot, const void *src, size_t n);   /* port/sifli/snap.c */
void snap_read(const snap_slot_t *slot, void *dst, size_t n);

/* Snapshots and their only writer. */
typedef struct { storage_state_t state; bool full; float free_gb; } svc_storage_view_t;   /* fs */
/* ble. Bits per hal_sens_kind_t. "paired" stands for the pairing records (FIRMWARE §8.1) until they exist: connected
 * once since boot, so a link that drops shows as 断开（重连中）, not as 未配对. */
typedef struct { bool phone_up, phone_paired; uint8_t sensors_up, sensors_paired; } svc_link_view_t;
extern snap_slot_t svc_snap_pos;       /* snap_pos_t, fusion */
extern snap_slot_t svc_snap_sensor;    /* snap_sensor_t, sensors */
/* sensors: the radar, near to far (radar_view_t is too big for a slot) */
typedef struct { uint8_t threat, side; uint16_t range_dm; int16_t closing_cm_s; /* -1 unknown */ } svc_radar_car_t;
typedef struct { bool connected; uint8_t threat, n; svc_radar_car_t car[RADAR_MAX]; } svc_radar_view_t;
extern snap_slot_t svc_snap_radar;     /* svc_radar_view_t, sensors */
/* model: the ride model's second (core/model.h) */
typedef struct { uint8_t shift, gear_source, front, rear, zone; uint16_t target_cadence; float wbal_j, target_lo_w, target_hi_w; } svc_model_view_t;
extern snap_slot_t svc_snap_model;     /* svc_model_view_t, model */
extern snap_slot_t svc_snap_storage;   /* svc_storage_view_t, fs */
extern snap_slot_t svc_snap_link;      /* svc_link_view_t, ble */
extern snap_slot_t svc_snap_rec;       /* rec_state_t, ui (the UI steps the recording state on keys, ui.c) */
/* ui: what the screen shows that the phone is told in DeviceStatus */
typedef struct { uint8_t scheme_now; bool map_visible; } svc_ui_view_t;
extern snap_slot_t svc_snap_ui;        /* svc_ui_view_t, ui */
extern snap_slot_t svc_snap_audio;     /* audio_view_t, audio: the barometer skips readings while it sounds */
typedef struct { bool known; uint8_t pct; uint16_t mv; } svc_power_view_t;
extern snap_slot_t svc_snap_power;     /* svc_power_view_t, sens (BQ27220; known = false without a gauge) */

/* VoiceClip hand-off from ble to audio: ble collects into one of two slots and posts MSG_VOICE with the slot's
 * generation; it bumps the generation before it writes into a slot again, so audio drops a copy that a newer clip
 * overwrote while it was copying (workspace rule L3). */
typedef struct { voice_rx_t rx; volatile uint32_t gen; } svc_voice_t;
extern svc_voice_t svc_voice[2];
typedef struct { uint8_t slot, codec, purpose; uint32_t gen, n; } svc_voice_msg_t;

/* Threads, in the order of the FIRMWARE §3.2 table. map_vec and plugin are not created yet. */
typedef enum { SVC_SENS, SVC_GNSS, SVC_FUSION, SVC_BLE, SVC_ANT, SVC_SENSORS, SVC_NAV, SVC_AUDIO, SVC_REC, SVC_MODEL, SVC_FS,
               SVC_UI, SVC_LIGHT, SVC_LOG, SVC_N } svc_id_t;

enum {
    MSG_GNSS_BYTES = 1,   /* gnss: raw receiver bytes */
    MSG_FIX,              /* fusion: nmea_fix_t */
    MSG_WHEEL,            /* fusion: uint32 cum_revs, uint16 last_evt */
    MSG_PHONE_LINK,       /* ble: bool up, uint16 mtu */
    MSG_PHONE_RX,         /* ble: one fragment */
    MSG_SENSOR_LINK,      /* ble, then sensors: kind, up */
    MSG_SENSOR_RX,        /* ble, then sensors: kind, measurement bytes */
    MSG_PASSKEY,          /* ui: uint32 six digits */
    MSG_KEY,              /* ui: key, down */
    MSG_REC_EVENT,        /* ui: svc_rec_event_t from rec (saved) and fs (USB, storage failed) */
    MSG_REC_ACTIONS,      /* rec: svc_rec_actions_t from the UI */
    MSG_USB,              /* fs: hal_usb_event_t */
    MSG_FS_SLEEP,         /* fs: screen off, power the disk down if idle */
    MSG_FS_WAKE,          /* fs: screen on or a file request */
    MSG_FS_RIDE_CLOSED,   /* fs: uint32 drain, from rec: the ride is saved or there was none; DRAINING goes on (FIRMWARE §10.2) */
    MSG_LIGHT_OP,         /* light: cue_light_t from ui */
    MSG_LIGHT_NIGHT,      /* light: bool */
    MSG_PROMPT,           /* audio: uint8 audio_prompt_t, uint8 always */
    MSG_VOICE,            /* audio: svc_voice_msg_t from ble */
    MSG_ALS,              /* ui: uint8 als_event_t, uint8 backlight percent, from light */
    MSG_RIDE_STATE,       /* ble: event_in_t from ui (brake fields unused) */
    MSG_BRAKE,            /* ble: uint8 active, uint32 level, from sens */
    MSG_ANT_BYTES,        /* ant: uint32 session, bytes from the module */
    MSG_ANT_PAGE,         /* sensors: sens_id_t, 8-byte ANT+ page, from ant */
};

/* `drain` is storage_t.drain of the handoff that sent REC_EV_USB, carried through ui and rec back to fs so a late
 * answer of an aborted handoff cannot finish the next one. 0 with the other events. */
typedef struct { rec_event_t ev; uint32_t drain; } svc_rec_event_t;
typedef struct { rec_actions_t a; uint32_t drain; } svc_rec_actions_t;

#define SVC_MSG_DATA 248      /* the largest is a BLE fragment: MTU 247 - 3 */
typedef struct { uint16_t type, len; uint32_t t_ms; uint8_t data[SVC_MSG_DATA]; } svc_msg_t;

/* From any thread or interrupt; false when the queue is full (the message is dropped and counted). */
bool svc_post(svc_id_t to, uint16_t type, const void *data, size_t len);
/* Wait up to timeout_ms for a message; false on timeout. Also tells wdt_mon this thread is alive. */
bool svc_recv(svc_id_t self, svc_msg_t *m, int32_t timeout_ms);

void svc_start(void);
void svc_sens(void *), svc_gnss(void *), svc_fusion(void *), svc_ble(void *), svc_nav(void *),
     svc_rec(void *), svc_fs(void *), svc_ui(void *), svc_log(void *), svc_light(void *), svc_audio(void *), svc_ant(void *),
     svc_sensors(void *), svc_model(void *);

#endif
