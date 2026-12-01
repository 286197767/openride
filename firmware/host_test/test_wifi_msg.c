/* core/wifi_msg: frames round-trip, survive being fed byte by byte after garbage, and bad ones are dropped. */
#include <string.h>
#include "check.h"
#include "wifi_msg.h"

static uint8_t buf[WMSG_MAX + 16];

static int feed(wmsg_rx_t *r, const uint8_t *b, size_t n, wmsg_t *last)
{
    int got = 0;
    for (size_t i = 0; i < n; i++)
        if (wmsg_rx_byte(r, b[i])) { *last = r->m; got++; }
    return got;
}

static void round_trip(void)
{
    static const uint8_t body[] = { 1, 2, 3, 0x5A, 0xA5 };
    wmsg_t in[] = {
        { .type = WMSG_HELLO, .gen = 7 },
        { .type = WMSG_READY, .gen = 7, .text = "c3-0.1.0" },
        { .type = WMSG_JOB, .gen = 7, .job = WMSG_JOB_MAP, .text = "cn-zhejiang" },
        { .type = WMSG_NEED, .gen = 7, .offset = 4096, .max = 1000 },
        { .type = WMSG_DATA, .gen = 7, .offset = 99, .data = body, .n = sizeof body },
        { .type = WMSG_DONE, .gen = 7, .job = WMSG_JOB_UPLOAD, .code = WMSG_ERR_SERVER },
    };
    for (size_t i = 0; i < sizeof in / sizeof *in; i++) {
        wmsg_rx_t r = { 0 };
        wmsg_t out;
        size_t n = wmsg_encode(&in[i], buf, sizeof buf);
        CHECK(n > 0);
        CHECK_EQ(feed(&r, buf, n, &out), 1);
        CHECK_EQ(out.type, in[i].type);
        CHECK_EQ(out.gen, 7);
        CHECK_EQ(out.job, in[i].job);
        CHECK_EQ(out.code, in[i].code);
        CHECK_EQ(out.offset, in[i].offset);
        CHECK_EQ(out.max, in[i].max);
        CHECK(!strcmp(out.text, in[i].text));
        CHECK_EQ(out.n, in[i].n);
        if (in[i].n) CHECK(!memcmp(out.data, body, sizeof body));
    }
}

static void garbage_and_bad_crc(void)
{
    wmsg_t m = { .type = WMSG_DONE, .gen = 3, .job = 1 }, out;
    uint8_t s[64];
    size_t n = wmsg_encode(&m, buf, sizeof buf);
    size_t k = 0;
    s[k++] = 0x00; s[k++] = WMSG_SYNC; s[k++] = 0xEE; s[k++] = 0; s[k++] = 0;               /* noise, a stray SYNC with an unknown type */
    memcpy(s + k, buf, n); s[k + n - 1] ^= 1; k += n;                 /* a frame with a broken CRC */
    memcpy(s + k, buf, n); k += n;                                    /* then a good one */
    wmsg_rx_t r = { 0 };
    CHECK_EQ(feed(&r, s, k, &out), 1);
    CHECK_EQ(out.gen, 3);
    CHECK(r.bad >= 2);
}

static void refused(void)
{
    static uint8_t big[WMSG_MAX];
    wmsg_t m = { .type = WMSG_DATA, .data = big, .n = WMSG_MAX };
    CHECK_EQ(wmsg_encode(&m, buf, sizeof buf), 0);                    /* 8 header bytes do not fit next to it */
    m.n = WMSG_MAX - 8;
    CHECK(wmsg_encode(&m, buf, sizeof buf) > 0);
    CHECK_EQ(wmsg_encode(&m, buf, 100), 0);                           /* cap too small */
    wmsg_t u = { .type = 99 };
    CHECK_EQ(wmsg_encode(&u, buf, sizeof buf), 0);
    /* a length over WMSG_MAX is dropped at once instead of swallowing the next frames */
    uint8_t s[] = { WMSG_SYNC, WMSG_DATA, 0xFF, 0xFF };
    wmsg_rx_t r = { 0 };
    wmsg_t out;
    feed(&r, s, sizeof s, &out);
    wmsg_t h = { .type = WMSG_HELLO, .gen = 9 };
    size_t n = wmsg_encode(&h, buf, sizeof buf);
    CHECK_EQ(feed(&r, buf, n, &out), 1);
    CHECK_EQ(r.bad, 1);
}

int main(void)
{
    RUN(round_trip);
    RUN(garbage_and_bad_crc);
    RUN(refused);
    return DONE();
}
