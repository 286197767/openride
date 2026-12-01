#include <string.h>
#include "wifi_msg.h"

static size_t textlen(const char *s)
{
    size_t n = 0;
    while (n < WMSG_ARG_MAX && s[n]) n++;
    return n;
}

static uint16_t crc16(uint16_t c, const uint8_t *p, size_t n)
{
    while (n--) {
        c ^= (uint16_t)(*p++ << 8);
        for (int i = 0; i < 8; i++) c = c & 0x8000 ? (uint16_t)(c << 1 ^ 0x1021) : (uint16_t)(c << 1);
    }
    return c;
}

static void put32(uint8_t *p, uint32_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24); }
static uint32_t get32(const uint8_t *p) { return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }

/* Fixed part of each payload; the rest is text (READY, JOB) or bytes (DATA). 0 = unknown type. */
static size_t fixed(uint8_t type)
{
    switch (type) {
    case WMSG_HELLO: case WMSG_READY: return 4;
    case WMSG_JOB: return 5;
    case WMSG_DONE: return 6;
    case WMSG_NEED: return 12;
    case WMSG_DATA: return 8;
    default: return 0;
    }
}

size_t wmsg_encode(const wmsg_t *m, uint8_t *out, size_t cap)
{
    size_t f = fixed(m->type), tail = 0;
    if (!f) return 0;
    if (m->type == WMSG_READY || m->type == WMSG_JOB) tail = textlen(m->text);
    if (m->type == WMSG_DATA) tail = m->n;
    size_t len = f + tail;
    if (len > WMSG_MAX || cap < len + 6) return 0;
    uint8_t *p = out + 4;
    put32(p, m->gen);
    if (m->type == WMSG_JOB || m->type == WMSG_DONE) p[4] = m->job;
    if (m->type == WMSG_DONE) p[5] = m->code;
    if (m->type == WMSG_NEED || m->type == WMSG_DATA) put32(p + 4, m->offset);
    if (m->type == WMSG_NEED) put32(p + 8, m->max);
    if (m->type == WMSG_DATA && tail) memcpy(p + f, m->data, tail);
    if (m->type == WMSG_READY || m->type == WMSG_JOB) memcpy(p + f, m->text, tail);
    out[0] = WMSG_SYNC;
    out[1] = m->type;
    out[2] = (uint8_t)len;
    out[3] = (uint8_t)(len >> 8);
    uint16_t c = crc16(0xFFFF, out + 1, 3 + len);
    out[4 + len] = (uint8_t)c;
    out[5 + len] = (uint8_t)(c >> 8);
    return len + 6;
}

static bool parse(wmsg_rx_t *r)
{
    const uint8_t *p = r->buf + 3;
    size_t f = fixed(r->buf[0]);
    if (!f || r->len < f) return false;
    wmsg_t *m = &r->m;
    memset(m, 0, sizeof *m);
    m->type = r->buf[0];
    m->gen = get32(p);
    size_t tail = r->len - f;
    switch (m->type) {
    case WMSG_HELLO: case WMSG_NEED: case WMSG_DONE:
        if (tail) return false;
        if (m->type == WMSG_NEED) { m->offset = get32(p + 4); m->max = get32(p + 8); }
        if (m->type == WMSG_DONE) { m->job = p[4]; m->code = p[5]; }
        return true;
    case WMSG_READY: case WMSG_JOB:
        if (tail > WMSG_ARG_MAX) return false;
        if (m->type == WMSG_JOB) m->job = p[4];
        memcpy(m->text, p + f, tail);
        return true;
    case WMSG_DATA:
        m->offset = get32(p + 4);
        m->data = p + f;
        m->n = (uint16_t)tail;
        return true;
    }
    return false;
}

bool wmsg_rx_byte(wmsg_rx_t *r, uint8_t b)
{
    switch (r->st) {
    case 0:
        if (b == WMSG_SYNC) { r->st = 1; r->got = 0; }
        return false;
    case 1:                                            /* type, len lo, len hi into buf[0..2] */
        r->buf[r->got++] = b;
        if (r->got < 3) return false;
        r->len = r->buf[1] | (uint16_t)(r->buf[2] << 8);
        if (r->len > WMSG_MAX || !fixed(r->buf[0])) { r->bad++; r->st = 0; return false; }
        r->st = 2;
        return false;
    default:
        r->buf[r->got++] = b;
        if (r->got < 3u + r->len + 2u) return false;
        r->st = 0;
        uint16_t want = r->buf[3 + r->len] | (uint16_t)(r->buf[4 + r->len] << 8);
        if (crc16(0xFFFF, r->buf, 3u + r->len) != want || !parse(r)) { r->bad++; return false; }
        return true;
    }
}
