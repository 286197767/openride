/* Pieces shared inside port/sifli that are not part of the hal/ interfaces. */
#ifndef OPENRIDE_PORT_H
#define OPENRIDE_PORT_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* USB device: CDC ACM screen mirror, or MSC with OPENRIDE_USB_MSC (usb_dev.c). Started once. */
void port_usb_start(void);
/* Mirror link: blocking write; dropped while no program on the PC has the port open (DTR low). */
bool port_cdc_open(void);
void port_cdc_write(const void *b, size_t n);
/* NMEA bytes the PC sends for the replay source (gnss.c). */
void port_gnss_replay(const uint8_t *b, size_t n);
/* Keys the PC sends (keys.c). */
void port_key(int key, bool down);

#endif
