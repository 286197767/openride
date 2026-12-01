/* hal_wifi: the UART named by OPENRIDE_WIFI_UART (empty until the board has the module) and the WIFI_PWR / WIFI_EN
 * rows of board_pins.def. */
#include <rtthread.h>
#include <rtdevice.h>
#include "hal_wifi.h"
#include "board_pins.h"

static hal_wifi_rx_fn on_rx;
static rt_device_t uart;

static rt_err_t rx_ind(rt_device_t dev, rt_size_t size)
{
    static uint8_t buf[128];
    rt_size_t n;
    while ((n = rt_device_read(dev, 0, buf, sizeof buf)) > 0)
        if (on_rx) on_rx(buf, n);
    return RT_EOK;
}

bool hal_wifi_open(hal_wifi_rx_fn fn)
{
    on_rx = fn;
    bp_out(BP_WIFI_PWR, false);                /* off at boot whatever the loader left */
    const char *name = OPENRIDE_WIFI_UART;
    if (!name[0] || !(uart = rt_device_find(name))) return false;
    struct serial_configure cfg = RT_SERIAL_CONFIG_DEFAULT;
    cfg.baud_rate = 921600;                    /* proposal: map packs are tens of MB (FIRMWARE §8.3) */
    rt_device_control(uart, RT_DEVICE_CTRL_CONFIG, &cfg);
    if (rt_device_open(uart, RT_DEVICE_FLAG_DMA_RX) != RT_EOK) {
        uart = NULL;
        return false;
    }
    rt_device_set_rx_indicate(uart, rx_ind);
    return true;
}

void hal_wifi_power(bool on) { bp_out(BP_WIFI_PWR, on); }
void hal_wifi_reset(bool held) { bp_out(BP_WIFI_EN, !held); }
int hal_wifi_write(const void *b, size_t n) { return uart && rt_device_write(uart, 0, b, n) == n ? 0 : -1; }
