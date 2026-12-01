/* Wi-Fi coprocessor (ESP32-C3 class module), FIRMWARE §4 hal_wifi and §8.3: its own supply switch, its CHIP_EN (reset)
 * and a UART of its own. Raw bytes in both directions; core/wifi_msg.c frames them. Pads in port/sifli/board_pins.def. */
#ifndef OPENRIDE_HAL_WIFI_H
#define OPENRIDE_HAL_WIFI_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef void (*hal_wifi_rx_fn)(const uint8_t *b, size_t n);   /* interrupt context: post, do not block */
/* false when the board has no coprocessor UART (dev boards). */
bool hal_wifi_open(hal_wifi_rx_fn on_rx);
void hal_wifi_power(bool on);
void hal_wifi_reset(bool held);
int hal_wifi_write(const void *b, size_t n);

#endif
