/* hal_keys: on the dev board the four keys come from the PC keyboard over the mirror link (usb_dev.c).
 * v0.1 adds GPIO K1 PA34, K2-K4 PA24-PA26 here (FIRMWARE §4). */
#include "hal_keys.h"
#include "port.h"

static hal_key_fn on_key;

void hal_keys_init(hal_key_fn fn)
{
    on_key = fn;
    port_usb_start();
}
void port_key(int key, bool down) { if (on_key) on_key(key, down); }
