/* Frames on the UART between the SF32 and the Wi-Fi coprocessor (FIRMWARE §8.3). Our own small protocol, not a
 * public contract: both ends ship in the same firmware package.
 *
 *   0x5A | type | len (2, LE) | payload (len <= WMSG_MAX) | CRC-16/CCITT-FALSE over type, len and payload (2, LE)
 *
 * Every message after HELLO carries the gen of HELLO (core/wifi.h), so answers of an earlier power-on are told apart.
 *   host -> C3   HELLO gen                              after power-on
 *                JOB gen, job, arg (text)               MAP: pack id; UPLOAD: file name in /rides/; OTA: entry only
 *                DATA gen, offset, bytes                upload body, as NEED asked for
 *   C3 -> host   READY gen, version (text)              booted and answering
 *                NEED gen, offset, max                  upload: send this part of the file
 *                DATA gen, offset, bytes                download body (map pack), written to /maps/ by fs
 *                DONE gen, job, code                    0 = ok
 * The coprocessor side is not written yet; WMSG_JOB_OTA is only reserved (the coprocessor answers DONE with
 * WMSG_ERR_UNSUPPORTED). */
#ifndef OPENRIDE_WIFI_MSG_H
#define OPENRIDE_WIFI_MSG_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define WMSG_SYNC 0x5A
#define WMSG_MAX 1024
#define WMSG_ARG_MAX 96

enum { WMSG_HELLO = 1, WMSG_READY, WMSG_JOB, WMSG_NEED, WMSG_DATA, WMSG_DONE };
enum { WMSG_JOB_MAP = 1, WMSG_JOB_UPLOAD = 2, WMSG_JOB_OTA = 4 };        /* = core/wifi.h WIFI_JOB_* */
enum { WMSG_OK = 0, WMSG_ERR_NETWORK = 1, WMSG_ERR_SERVER = 2, WMSG_ERR_UNSUPPORTED = 3 };

typedef struct {
    uint8_t type;
    uint32_t gen;
    uint8_t job, code;            /* JOB, DONE */
    uint32_t offset, max;         /* NEED, DATA */
    char text[WMSG_ARG_MAX + 1];  /* JOB arg, READY version; NUL-terminated */
    const uint8_t *data;          /* DATA: points into the receiver's buffer or the caller's */
    uint16_t n;
} wmsg_t;

/* Frame m into out. Bytes written, 0 when it does not fit in cap or the payload exceeds WMSG_MAX. */
size_t wmsg_encode(const wmsg_t *m, uint8_t *out, size_t cap);

/* Byte-by-byte receiver. A bad CRC, an unknown type, a short payload or an oversize length drop the frame and hunt for
 * the next SYNC; `bad` counts them. */
typedef struct {
    uint8_t st;
    uint16_t len, got, crc;
    uint8_t buf[3 + WMSG_MAX + 2];
    wmsg_t m;
    uint32_t bad;
} wmsg_rx_t;
/* true when r->m holds a complete, valid message (its data points into r->buf until the next byte). */
bool wmsg_rx_byte(wmsg_rx_t *r, uint8_t b);

#endif
