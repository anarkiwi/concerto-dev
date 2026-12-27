// Looks for a POKEY at $0450, says what it found, and plays a scale on it in
// any case: if that is heard, writes work whatever the search says.
#define DISPLAY_AT 0x5000
#include "pokey.h"
#include "screen.h"

enum { RESULT_ROW = 4, ROUNDS_ROW = 6, NOTE_FRAMES = 25, VOLUME = 8 };

// The program uses no interrupts. A Concerto may give it an IRQ handler.
asm(".globl on_nmi, on_break\non_nmi:\non_break: rti\n");

// C major from C4: a period is 2 * 28 * (divider + 1) of the CPU's cycles.
static const uint8_t scale[] = {121, 108, 96, 91, 81, 72, 64, 60};

int main(void) {
  uint8_t rounds = pokey_rounds();
  BACKGRND = 0x84;
  build_display();
  print(1, 0, "POKEY AT 0450");
  print(RESULT_ROW, 0, rounds > POKEY_ROUNDS / 2 ? "FOUND" : "NOT FOUND");
  print(ROUNDS_ROW, 0, "ROUNDS    OF 80");
  print_byte(ROUNDS_ROW, 7, rounds);
  wait_vblank();
  CTRL = CTRL_DMA_160;
  for (;;)
    for (uint8_t note = 0; note < sizeof scale; note++) {
      wait_vblank();
      pokey_write(POKEY_AUDF1, scale[note]);
      pokey_write(POKEY_AUDC1, POKEY_PURE | VOLUME);
      for (uint8_t frame = 1; frame < NOTE_FRAMES; frame++)
        wait_vblank();
    }
}
