/* hal_block on the dev board: the data partition is the whole TF card on SPI1 (SDK spi_msd, device "sd0").
 * The card's SPI clock is capped to 16 MHz after every card init: spi_msd picks min(card TRAN_SPEED, 48 MHz),
 * which ends at 24 MHz on SPI1 and hits BeiDou B1I (FIRMWARE §10.1). v0.1 replaces this with SDMMC SD NAND
 * and adds the raw partitions. */
#include <rtthread.h>
#include <rtdevice.h>
#include "spi_msd.h"
#include "hal_block.h"

#define CARD_HZ 16000000

static rt_device_t sd;
static uint32_t blocks;

static bool open_card(void)
{
    extern int rt_spi_msd_init(void);
    if (sd) return true;
    if (!rt_device_find("sd0")) rt_spi_msd_init();
    rt_device_t d = rt_device_find("sd0");
    if (!d || rt_device_open(d, RT_DEVICE_OFLAG_RDWR) != RT_EOK) return false;
    struct rt_spi_configuration cfg = { 0 };          /* as spi_msd.c configures it, only max_hz differs */
    cfg.data_width = 8;
    cfg.mode = RT_SPI_MASTER | RT_SPI_MODE_3 | RT_SPI_MSB;
    cfg.max_hz = CARD_HZ;
    cfg.frameMode = RT_SPI_MOTO;
    rt_spi_configure(((struct msd_device *)d)->spi_device, &cfg);
    struct rt_device_blk_geometry geo = { 0 };
    rt_device_control(d, RT_DEVICE_CTRL_BLK_GETGEOME, &geo);
    if (geo.bytes_per_sector != 512 || !geo.sector_count) {
        rt_device_close(d);
        return false;
    }
    blocks = geo.sector_count;
    sd = d;
    return true;
}

bool hal_block_present(hal_part_t p) { return p == HAL_PART_DATA && open_card(); }
uint32_t hal_block_count(hal_part_t p) { return p == HAL_PART_DATA && open_card() ? blocks : 0; }

int hal_block_read(hal_part_t p, uint32_t lba, void *buf, uint32_t n)
{
    if (p != HAL_PART_DATA || !open_card() || lba >= blocks || n > blocks - lba) return -1;
    return rt_device_read(sd, lba, buf, n) == n ? 0 : -1;
}

int hal_block_write(hal_part_t p, uint32_t lba, const void *buf, uint32_t n)
{
    if (p != HAL_PART_DATA || !open_card() || lba >= blocks || n > blocks - lba) return -1;
    return rt_device_write(sd, lba, buf, n) == n ? 0 : -1;
}

int hal_block_sync(hal_part_t p) { return sd ? (int)rt_device_control(sd, RT_DEVICE_CTRL_BLK_SYNC, NULL) : -1; }
