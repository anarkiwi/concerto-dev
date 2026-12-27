// Atari 7800 registers and the fields of MARIA's display lists.
#ifndef MARIA_H
#define MARIA_H
#include <stdint.h>

#define REG(address) (*(volatile uint8_t *)(address))
#define INPT4 REG(0x0C)
#define SWCHA REG(0x280)
#define SWCHB REG(0x282)
#define BACKGRND REG(0x20)
#define PALETTE(p, c) REG(0x20 + 4 * (p) + (c))
#define WSYNC REG(0x24)
#define MSTAT REG(0x28)
#define DPPH REG(0x2C)
#define DPPL REG(0x30)
#define CHARBASE REG(0x34)
#define CTRL REG(0x3C)
#define BANK REG(0x8000)

enum {
  INPT4_UP = 0x80,
  SWCHA_RIGHT = 0x80,
  SWCHA_LEFT = 0x40,
  SWCHA_DOWN = 0x20,
  SWCHA_UP = 0x10,
  SWCHB_RESET = 0x01,
  SWCHB_SELECT = 0x02,
  MSTAT_VBLANK = 0x80,
  CTRL_DMA_160 = 0x50, // DMA on, two-byte characters, 160A/B
  CTRL_DMA_OFF = 0x60,
  ZONE_INTERRUPT = 0x80,  // first byte of a zone: NMI when it is done
  MODE_CHARACTERS = 0x60, // second byte of a five-byte header, 160A
};

#define PALETTE_WIDTH(palette, bytes) ((palette) << 5 | (-(bytes) & 0x1F))

#endif
