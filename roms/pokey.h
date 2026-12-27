// A POKEY at $0450 on a Concerto: how to write to it, and how to find it.
//
// A Concerto that switches banks in software raises the chip's line in software
// too, once it has seen page $04 on the bus. With a plain access that is late
// in the cycle that has the data. An indexed store or increment that stays in
// its page reads the same address in the cycle before, so the line is up in
// time. MARIA must not come between the two: use these only while she draws
// nothing.
//
// A Concerto gives nothing to read at $0450, so there the search fails though
// the chip plays: let the player choose.
#ifndef POKEY_H
#define POKEY_H
#include <stdbool.h>
#include <stdint.h>

enum {
  POKEY_AUDF1 = 0x00, // the channels' dividers and controls, in turn
  POKEY_AUDC1 = 0x01,
  POKEY_AUDCTL = 0x08,
  POKEY_SKCTL = 0x0F,
  POKEY_PURE = 0xA0, // AUDC: a square wave; the volume is the low four bits
  SKCTL_RESET = 0,
  SKCTL_RUN = 3,
  POKEY_ROUNDS = 128,
};

static inline void pokey_write(uint8_t index, uint8_t value) {
  asm volatile("sta 0x450,x" ::"a"(value), "x"(index));
}

// Writes SKCTL, and says whether RANDOM is $FF 21 cycles later. INC reads it
// with the line up, as LDA would not; what it writes there only clears flags of
// the serial port.
static bool pokey_random_is_full(uint8_t skctl) {
  uint8_t full;
  asm volatile("ldx #0x0f\n"
               "sta 0x450,x\n"
               "php\nplp\nphp\nplp\n"
               "ldx #0x0a\n"
               "ldy #0\n"
               "inc 0x450,x\n"
               "bne 1f\n"
               "iny\n"
               "1:"
               : "=y"(full)
               : "a"(skctl)
               : "x", "p");
  return full;
}

// How many of POKEY_ROUNDS find a POKEY, which more than half of them mean. It
// is silent and running afterwards.
//
// In reset the chip's counter of 17 bits fills with ones, one a cycle, until
// RANDOM is $FF. Let go, it is not $FF for longer than 10 cycles. An open bus
// does not know what was written, and one instruction reads it both times, so
// what it holds is the same. If it changes by chance and is $FF in a share p of
// the reads, p(1 - p) of the rounds are right, a quarter at the most.
static uint8_t pokey_rounds(void) {
  uint8_t right = 0;
  for (uint8_t at = 0; at <= POKEY_AUDCTL; at++)
    pokey_write(at, 0);
  for (uint8_t round = 0; round < POKEY_ROUNDS; round++) {
    bool held = pokey_random_is_full(SKCTL_RESET);
    bool running = !pokey_random_is_full(SKCTL_RUN);
    right += held && running;
  }
  return right;
}

#endif
