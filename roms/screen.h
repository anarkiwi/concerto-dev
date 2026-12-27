// The startup, and a screen of text over a strip that lies in the cartridge
// RAM.
#ifndef SCREEN_H
#define SCREEN_H
#include "font.h"
#include "maria.h"
#include <stdbool.h>
#include <string.h>

enum { COLUMNS = 20, TEXT_ZONES = 18, STRIP_ZONES = 4, STRIP_BYTES = 40 };

struct zone {
  uint8_t offset, high, low;
};

// Laid out in the RAM below the zero page mirror, unless a program says where.
struct display {
  struct zone zones[2 + TEXT_ZONES + STRIP_ZONES + 8];
  uint8_t blank[2];
  uint8_t text_list[TEXT_ZONES][7];
  uint8_t strip_list[STRIP_ZONES][10];
  uint8_t text[TEXT_ZONES][COLUMNS];
};
#ifndef DISPLAY_AT
#define DISPLAY_AT 0x1800
#endif
#define DISPLAY ((struct display *)DISPLAY_AT)
#define CART_RAM ((volatile uint8_t *)0x4000)

// Sets the interrupt flag without SEI, which a cartridge may look for and
// change.
#define DISABLE_INTERRUPTS "php\npla\nora #4\npha\nplp\n"
static inline void disable_interrupts(void) {
  asm volatile(DISABLE_INTERRUPTS ::: "a", "p");
}

// A restart after a crash enters at warm, past the write that is only for a
// console that has just started.
asm(".section .init.10,\"ax\",@progbits\n"
    "lda #7\nsta 1\n"
    ".globl warm\nwarm: sei\ncld\n"
    "lda #0x7f\nsta 0x3c\n"
    "lda #0\nsta 0x38\n"
    "ldx #0xff\ntxs\n" DISABLE_INTERRUPTS ".text\n");

__attribute__((unused)) static void print(uint8_t row, uint8_t column,
                                          const char *s) {
  uint8_t *out = &DISPLAY->text[row][column];
  while (*s)
    *out++ = (uint8_t)(*s++ - ' ') << 1;
}

__attribute__((unused)) static void print_byte(uint8_t row, uint8_t column,
                                               uint8_t value) {
  static const char digits[] = "0123456789ABCDEF";
  char s[3] = {digits[value >> 4], digits[value & 15], 0};
  print(row, column, s);
}

__attribute__((unused)) static void print_hex(uint8_t row, uint8_t column,
                                              uint16_t value) {
  print_byte(row, column, value >> 8);
  print_byte(row, column + 2, (uint8_t)value);
}

__attribute__((unused)) static void colour_row(uint8_t row, uint8_t palette) {
  DISPLAY->text_list[row][3] = PALETTE_WIDTH(palette, COLUMNS);
}

__attribute__((unused)) static void wait_vblank(void) {
  while (MSTAT & MSTAT_VBLANK)
    ;
  while (!(MSTAT & MSTAT_VBLANK))
    ;
}

__attribute__((unused)) static void set_zone(struct zone *at, uint8_t lines,
                                             const void *list) {
  *at =
      (struct zone){lines - 1, (uintptr_t)list >> 8, (uint8_t)(uintptr_t)list};
}

// Shows the first 2K of the cartridge RAM, 40 bytes of each page a zone.
__attribute__((unused)) static void show_strip(bool on) {
  struct display *d = DISPLAY;
  for (uint8_t i = 0; i < STRIP_ZONES; i++)
    set_zone(&d->zones[2 + TEXT_ZONES + i], 8,
             on ? d->strip_list[i] : d->blank);
}

__attribute__((unused)) static void build_display(void) {
  struct display *d = DISPLAY;
  memset(d, 0, sizeof *d);
  for (uint8_t i = 0; i < sizeof d->zones / sizeof *d->zones; i++)
    set_zone(&d->zones[i], 16, d->blank);
  for (uint8_t i = 0; i < TEXT_ZONES; i++) {
    uint8_t *list = d->text_list[i];
    list[0] = (uint8_t)(uintptr_t)d->text[i];
    list[1] = MODE_CHARACTERS;
    list[2] = (uintptr_t)d->text[i] >> 8;
    colour_row(i, 0);
    set_zone(&d->zones[2 + i], 8, list);
  }
  for (uint8_t i = 0; i < STRIP_ZONES; i++) {
    uint8_t *list = d->strip_list[i];
    list[0] = i * STRIP_BYTES;
    list[1] = list[5] = PALETTE_WIDTH(2, STRIP_BYTES / 2);
    list[2] = list[6] = (uintptr_t)CART_RAM >> 8;
    list[4] = list[0] + STRIP_BYTES / 2;
    list[7] = 80;
  }
  show_strip(false);
  d->zones[2 + TEXT_ZONES + STRIP_ZONES].offset |= ZONE_INTERRUPT;
  DPPH = (uintptr_t)d->zones >> 8;
  DPPL = (uint8_t)(uintptr_t)d->zones;
  CHARBASE = (uintptr_t)font >> 8;
  for (uint8_t i = 1; i < 4; i++) {
    PALETTE(0, i) = 0x0F;
    PALETTE(1, i) = 0x1C;
  }
  PALETTE(2, 1) = 0xC6;
  PALETTE(2, 2) = 0x1A;
  PALETTE(2, 3) = 0x0F;
}

#endif
