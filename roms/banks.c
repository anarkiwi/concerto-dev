// All eight banks of a SuperGame cartridge, used while MARIA draws from the
// cartridge's RAM: each line on the screen comes from the bank that it names.
//
// The program is in the last bank, which always shows at $C000. The others show
// at $8000, one at a time, and hold what BANK_* describe.
#define DISPLAY_AT 0x5000
#include "screen.h"

enum { SWITCHED = 7, FIRST_ROW = 4, ERROR_ROW = 14, PALETTE_BAD = 1 };

#define BANK_NUMBER REG(0x8000)
#define BANK_TEXT ((const char *)0x8010)
#define BANK_DATA ((const volatile uint8_t *)0xA000)

// The program uses no interrupts. A Concerto may give it an IRQ handler.
asm(".globl on_nmi, on_break\non_nmi:\non_break: rti\n");

// The bank's first page of data counts up from its number.
static bool bank_is_right(uint8_t bank) {
  if (BANK_NUMBER != bank)
    return false;
  uint8_t at = 0;
  do
    if (BANK_DATA[at] != (uint8_t)(at + bank))
      return false;
  while (++at);
  return true;
}

int main(void) {
  uint16_t errors = 0;
  BACKGRND = 0x84;
  build_display();
  print(1, 0, "CONCERTO BANKS");
  print(ERROR_ROW, 0, "ERRORS");
  CTRL = CTRL_DMA_160;
  for (;;)
    for (uint8_t bank = 0; bank < SWITCHED; bank++) {
      BANK = bank;
      if (bank_is_right(bank))
        print(FIRST_ROW + bank, 0, BANK_TEXT);
      else {
        colour_row(FIRST_ROW + bank, PALETTE_BAD);
        errors += errors != 0xFFFF;
      }
      print_hex(ERROR_ROW, 7, errors);
    }
}
