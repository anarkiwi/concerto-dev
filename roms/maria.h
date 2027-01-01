// Atari 7800 registers and the fields of MARIA's display lists.
#ifndef MARIA_H
#define MARIA_H
#include "a7800.h"
#include <stdint.h>

#define REG(address) (*(volatile uint8_t *)(address))
#define INPT4 REG(A7800_INPT4)
#define SWCHA REG(A7800_SWCHA)
#define SWCHB REG(A7800_SWCHB)
#define BACKGRND REG(A7800_BACKGRND)
#define PALETTE(p, c) REG(A7800_BACKGRND + 4 * (p) + (c))
#define WSYNC REG(A7800_WSYNC)
#define MSTAT REG(A7800_MSTAT)
#define DPPH REG(A7800_DPPH)
#define DPPL REG(A7800_DPPL)
#define CHARBASE REG(A7800_CHARBASE)
#define CTRL REG(A7800_CTRL)
#define BANK REG(0x8000)

enum {
  INPT4_UP = 0x80,
  // DMA on, two-byte characters, 160A/B
  CTRL_DMA_160 = CTRL_DMA_ON | CTRL_WIDE_CHARACTERS,
  ZONE_INTERRUPT = 0x80,  // first byte of a zone: NMI when it is done
  MODE_CHARACTERS = 0x60, // second byte of a five-byte header, 160A
};

#define PALETTE_WIDTH(palette, bytes) ((palette) << 5 | (-(bytes) & 0x1F))

#endif
