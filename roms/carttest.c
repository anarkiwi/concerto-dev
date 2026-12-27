// A menu of tests of what a large game needs of a cartridge: 16K of RAM at
// $4000, and SuperGame banks switched by code in every place it may run from.
//
// The program is in every bank, so that it goes on whichever one a faulty
// switch leaves at $C000. What then still crashes ends in a handler in the
// console's RAM, by BRK or because an NMI finds the test overdue; that starts
// the program afresh, which notes the crash and carries on.
#include "screen.h"
#include <stddef.h>

enum {
  BANKS = 8,
  ID = 0xB0,
  PASSES = 8,
  BURST = 32,
  READ_PASSES = 64,
  FILL_PAGE = 0x20,
  ID_PAGE = 0x3E,
  HELD_FRAMES = 8,
  TIMEOUT_FRAMES = 120,
  FIRST_ROW = 2,
  DETAIL_ROW = 17,
  NAME_WIDTH = 13,
};

enum status { NOT_RUN, OK, BAD, BROKE, HUNG };

struct result {
  uint8_t status, detail;
  uint16_t word;
  uint8_t saw[BANKS];
};

enum { TESTS = 15 };

// What outlives a restart. The assembly below knows these addresses.
struct saved {
  uint8_t magic[4];
  uint8_t running;  // $2204
  uint8_t watchdog; // $2205
  uint8_t crash;    // $2206
  uint8_t crash_id; // $2207
  uint16_t pc;      // $2208
  uint8_t now;      // $220A: $8000's bank at once
  uint8_t fixed;    // $220B: $C000's bank
  uint8_t late;     // $220C: $8000's bank some cycles on
  uint8_t test, selected, run_on;
  uint8_t flags; // the processor's, once started
  struct result results[TESTS];
};
#define SAVED ((volatile struct saved *)0x2200)
_Static_assert(offsetof(struct saved, late) == 0x0C, "assembly");
_Static_assert(sizeof(struct saved) <= 0x100, "link.ld");

// In the console's RAM: the handlers, and all that switches banks safely.
asm(".section .data.resident,\"aw\",@progbits\n"
    ".globl on_nmi, on_break, store_bank, restore_bank, peek\n"
    "on_nmi: pha\n"
    "lda 0x2204\nbeq in_time\n"
    "dec 0x2205\nbne in_time\n"
    "lda #4\nbne crashed\n"
    "in_time: pla\nrti\n"
    "on_break: pha\nlda #3\n"
    "crashed: sta 0x2206\n"
    "lda 0xfe00\nsta 0x2207\n"
    "pla\npla\npla\nsta 0x2208\npla\nsta 0x2209\n"
    "lda #0\nsta 0x8000\njmp warm\n"
    "store_bank: sta 0x8000\nrts\n"
    "restore_bank: lda #0\nsta 0x8000\nrts\n"
    "peek: sta 0x8000\nldy #0\nlda (__rc2),y\nsty 0x8000\nrts\n"
    ".text\n");
void store_bank(uint8_t bank);
void restore_bank(void);
uint8_t peek(uint8_t bank, const volatile uint8_t *at);

// Each selects a bank its own way, and reads which banks then show.
#define SWITCH(name, section, store)                                           \
  asm(".section " section "\n.globl " name "\n" name ": " store "\n"           \
      "lda 0xbe00\nsta 0x220a\n"                                               \
      "lda 0xfe00\nsta 0x220b\n"                                               \
      "nop\nnop\nnop\nnop\nnop\nnop\nnop\nnop\n"                               \
      "lda 0xbe00\nsta 0x220c\n"                                               \
      "jmp restore_bank\n" name "_end:\n.text\n")
#define IN_ROM ".text.switch,\"ax\",@progbits"
#define IN_RAM ".data.switch,\"aw\",@progbits"

// The first read is $C000's.
asm(".section .text.switch,\"ax\",@progbits\n"
    ".globl from_rom_fixed\nfrom_rom_fixed: sta 0x8000\n"
    "lda 0xfe00\nsta 0x220b\n"
    "lda 0xbe00\nsta 0x220a\nsta 0x220c\n"
    "jmp restore_bank\n.text\n");

typedef void bank_switch(uint8_t bank);
bank_switch from_console, from_stub, from_rom, from_rom_fixed;
extern const uint8_t from_console_end[];
SWITCH("from_console", IN_RAM, "sta 0x8000");
SWITCH("from_stub", IN_ROM, "jsr store_bank");
SWITCH("from_rom", IN_ROM, "sta 0x8000");
static struct result found;
static bool pal;

static void in_time(void) { SAVED->watchdog = TIMEOUT_FRAMES; }

// detail: the banks not at $8000 at once. word: those not there some cycles
// later, and those with which $C000 changed. saw: the last wrong number read.
static void note_bank(uint8_t bank) {
  uint8_t bit = 1 << bank, want = ID | bank;
  uint8_t now = SAVED->now, fixed = SAVED->fixed, late = SAVED->late;
  if (now != want) {
    found.detail |= bit;
    found.saw[bank] = now;
  }
  if (late != want) {
    found.word |= (uint16_t)bit << 8;
    found.saw[bank] = late;
  }
  if (fixed != (ID | (BANKS - 1))) {
    found.word |= bit;
    found.saw[bank] = fixed;
  }
}

static void try_banks(bank_switch *select, bool drawing) {
  memset(found.saw, 0, sizeof found.saw);
  for (uint8_t pass = 0; pass < PASSES; pass++)
    for (uint8_t bank = 0; bank < BANKS; bank++) {
      in_time();
      wait_vblank();
      if (drawing) {
        while (MSTAT & MSTAT_VBLANK)
          ;
        for (uint8_t line = 60 + pass; line; line--)
          WSYNC = 0;
        for (volatile uint8_t wait = pass; wait; wait--)
          ;
      }
      for (uint8_t n = 0; n < BURST; n++) {
        select(bank);
        note_bank(bank);
      }
    }
}

static void hold_banks(void) {
  for (uint8_t bank = 0; bank < BANKS; bank++) {
    in_time();
    store_bank(bank);
    for (uint8_t frame = 0; frame < HELD_FRAMES; frame++) {
      wait_vblank();
      SAVED->now = SAVED->late = REG(0xBE00);
      SAVED->fixed = REG(0xFE00);
      note_bank(bank);
    }
  }
  restore_bank();
}

// detail: how many bytes read back wrong, to 255. word: the first's address.
// saw: what the first four read as, and what they should.
static void note_byte(const volatile uint8_t *at, uint8_t got, uint8_t want) {
  if (got == want)
    return;
  if (!found.detail)
    found.word = (uintptr_t)at;
  if (found.detail < BANKS / 2) {
    found.saw[2 * found.detail] = got;
    found.saw[2 * found.detail + 1] = want;
  }
  if (found.detail != 0xFF)
    found.detail++;
}

// Every address of a page differs, and every page.
static void fill_ram(void) {
  for (uint8_t flip = 0; flip < 2; flip++)
    for (uint8_t check = 0; check < 2; check++)
      for (uint8_t page = 0; page < 0x40; page++) {
        volatile uint8_t *at = CART_RAM + (page << 8);
        uint8_t i = 0, start = page * 37 ^ -flip;
        in_time();
        do {
          uint8_t value = i ^ start;
          if (check)
            note_byte(at + i, at[i], value);
          else
            at[i] = value;
        } while (++i);
      }
}

static bank_switch *copy_to_ram(uint16_t offset) {
  const uint8_t *from = (const uint8_t *)(uintptr_t)from_console;
  volatile uint8_t *to = CART_RAM + offset;
  uint8_t size = from_console_end - from;
  for (uint8_t i = 0; i < size; i++)
    to[i] = from[i];
  return (bank_switch *)(uintptr_t)to;
}

static void fill_shown_ram(void) {
  show_strip(true);
  fill_ram();
}

// Bank 0 stays, so that this is of the RAM alone.
static void run_ram_code(void) {
  static const uint16_t offsets[] = {0x0000, 0x2000, 0x3FC0};
  for (uint8_t i = 0; i < sizeof offsets / sizeof *offsets; i++) {
    in_time();
    SAVED->now = 0;
    copy_to_ram(offsets[i])(0);
    note_byte(CART_RAM + offsets[i], SAVED->now, ID);
  }
}

static void compare_mirror(void) {
  const volatile uint8_t *at = &REG(0x8000);
  for (uint8_t page = 0; page < 0x40; page++) {
    uint8_t i = 0;
    in_time();
    do {
      note_byte(at, peek(BANKS - 1, at), at[0x4000]);
      at++;
    } while (++i);
  }
}

static void console_blank(void) { try_banks(from_console, false); }
static void console_draw(void) { try_banks(from_console, true); }
static void stub_blank(void) { try_banks(from_stub, false); }
static void stub_draw(void) { try_banks(from_stub, true); }
static void cart_ram_blank(void) { try_banks(copy_to_ram(0), false); }
static void rom_blank(void) { try_banks(from_rom, false); }
static void rom_draw(void) { try_banks(from_rom, true); }
static void rom_fixed(void) { try_banks(from_rom_fixed, false); }

// Reads what differs between the banks, both ends of each page, from code on
// the cartridge. detail: the banks that read wrong. saw: the last wrong value.
static void read_banks(void) {
  for (uint8_t pass = 0; pass < READ_PASSES; pass++)
    for (uint8_t bank = 0; bank < BANKS; bank++) {
      in_time();
      BANK = bank;
      for (uint8_t page = FILL_PAGE; page < ID_PAGE; page++) {
        const volatile uint8_t *at = &REG(0x8000) + (page << 8);
        uint8_t want = bank * 32 + page, first = at[0], last = at[0xFF];
        if (first != want || last != want) {
          found.detail |= 1 << bank;
          found.word = (uintptr_t)at;
          found.saw[bank] = first != want ? first : last;
        }
      }
    }
  restore_bank();
}

static void read_interrupted(void) {
  asm volatile("cli");
  read_banks();
  disable_interrupts();
}

// Those known to work first. The last is not for RUN ALL: a cartridge may take
// the interrupt for its own.
static const struct {
  char name[NAME_WIDTH];
  void (*run)(void);
} tests[TESTS] = {
    {"RAM FILL", fill_ram},
    {"RAM SHOWN", fill_shown_ram},
    {"RAM CODE", run_ram_code},
    {"MIRROR", compare_mirror},
    {"CONSOLE BLNK", console_blank},
    {"CONSOLE DRAW", console_draw},
    {"STUB BLANK", stub_blank},
    {"STUB DRAW", stub_draw},
    {"STUB HOLD", hold_banks},
    {"CARTRAM BLNK", cart_ram_blank},
    {"ROM BLANK", rom_blank},
    {"ROM DRAW", rom_draw},
    {"ROM FIXED", rom_fixed},
    {"READ IRQ OFF", read_banks},
    {"READ IRQ ON", read_interrupted},
};

static void show_result(uint8_t test) {
  volatile struct result *r = &SAVED->results[test];
  uint8_t row = FIRST_ROW + test;
  static const char marks[][8] = {"-      ", "OK     ", "X      ", "B      ",
                                  "H      "};
  print(row, 0, tests[test].name);
  print(row, NAME_WIDTH, marks[r->status]);
  if (r->status == BAD) {
    print_byte(row, NAME_WIDTH + 1, r->detail);
    print_hex(row, NAME_WIDTH + 3, r->word);
  } else if (r->status > BAD) {
    print_hex(row, NAME_WIDTH + 1, r->word);
    print_byte(row, NAME_WIDTH + 5, r->detail);
  }
}

// Row 0 is all of them.
static void select_row(uint8_t selected) {
  colour_row(FIRST_ROW - 1 + SAVED->selected, 0);
  SAVED->selected = selected;
  colour_row(FIRST_ROW - 1 + selected, 1);
  print(DETAIL_ROW, 0,
        selected ? "                    " : "LEFT SHOWS PATCHES  ");
  if (selected && SAVED->results[selected - 1].status == BAD)
    for (uint8_t i = 0; i < BANKS; i++)
      print_byte(DETAIL_ROW, 2 * i, SAVED->results[selected - 1].saw[i]);
}

static void run_test(uint8_t test) {
  SAVED->test = test;
  print(FIRST_ROW + test, NAME_WIDTH, "RUNNING");
  memset(&found, 0, sizeof found);
  wait_vblank();
  in_time();
  SAVED->running = 1;
  tests[test].run();
  SAVED->running = 0;
  show_strip(false);
  found.status = found.detail || found.word ? BAD : OK;
  SAVED->results[test] = found;
  show_result(test);
}

static void run_from(uint8_t test) {
  SAVED->run_on = 1;
  for (; test < TESTS - 1; test++)
    run_test(test);
  SAVED->run_on = 0;
}

// The last 128 bytes at $C000, where a cartridge may have put code of its own,
// and the first places below where the last bank differs at $8000.
static void show_patches(void) {
  uint8_t shown = 0;
  memset(DISPLAY->text, 0, sizeof DISPLAY->text);
  for (uint8_t i = 0; i < 128; i++) {
    uint8_t row = i / 8;
    if (!(i % 8))
      print_byte(row, 0, 0x80 + i);
    print_byte(row, 3 + i % 8 * 2, REG(0xFF80 + i));
  }
  for (uint16_t at = 0x8000; at < 0xBF80 && shown < 4; at++)
    if (peek(BANKS - 1, &REG(at)) != REG(at + 0x4000))
      print_hex(16, 5 * shown++, at + 0x4000);
  print(DETAIL_ROW, 0, "LEFT FOR MENU");
}

static void show_menu(void) {
  memset(DISPLAY->text, 0, sizeof DISPLAY->text);
  print(0, 0, "CART TEST 4");
  print(0, 16, pal ? "PAL" : "NTSC");
  print(1, 0, "RUN ALL");
  for (uint8_t i = 0; i < TESTS; i++)
    show_result(i);
  select_row(SAVED->selected);
}

static bool is_pal(void) {
  uint16_t lines = 0;
  wait_vblank();
  while (MSTAT & MSTAT_VBLANK)
    ;
  while (!(MSTAT & MSTAT_VBLANK)) {
    WSYNC = 0;
    lines++;
  }
  return lines > 265;
}

enum { UP = 1, DOWN = 2, RUN = 4, RUN_ON = 8, PATCHES = 16 };

static uint8_t read_controls(void) {
  uint8_t stick = ~SWCHA, console = ~SWCHB;
  return (stick & SWCHA_UP ? UP : 0) |
         (stick & SWCHA_DOWN || console & SWCHB_SELECT ? DOWN : 0) |
         (!(INPT4 & INPT4_UP) || console & SWCHB_RESET ? RUN : 0) |
         (stick & SWCHA_RIGHT ? RUN_ON : 0) |
         (stick & SWCHA_LEFT ? PATCHES : 0);
}

int main(void) {
  static const uint8_t magic[4] = {'S', 'N', 'T', '4'};
  bool restarted = true;
  for (uint8_t i = 0; i < sizeof magic; i++)
    restarted &= SAVED->magic[i] == magic[i];
  restarted &= SAVED->running == 1 && SAVED->test < TESTS;
  if (!restarted) {
    memset((void *)SAVED, 0, sizeof *SAVED);
    for (uint8_t i = 0; i < sizeof magic; i++)
      SAVED->magic[i] = magic[i];
  } else {
    volatile struct result *r = &SAVED->results[SAVED->test];
    r->status = SAVED->crash;
    r->detail = SAVED->crash_id;
    r->word = SAVED->pc;
    SAVED->running = 0;
  }
  uint8_t flags;
  asm volatile("php\npla" : "=a"(flags));
  SAVED->flags = flags;
  BACKGRND = 0x84;
  build_display();
  CTRL = CTRL_DMA_160;
  pal = is_pal();
  show_menu();
  if (restarted && SAVED->run_on)
    run_from(SAVED->test + 1);

  // Controls held since before do nothing.
  uint8_t held = 0xFF;
  bool patches = false;
  for (;;) {
    wait_vblank();
    uint8_t controls = read_controls(), pressed = controls & ~held;
    uint8_t selected = SAVED->selected;
    held = controls;
    if (pressed & PATCHES) {
      patches = !patches;
      if (patches)
        show_patches();
      else
        show_menu();
    } else if (patches)
      continue;
    else if (pressed & UP)
      select_row(selected ? selected - 1 : TESTS);
    else if (pressed & DOWN)
      select_row(selected < TESTS ? selected + 1 : 0);
    else if (pressed & (RUN | RUN_ON)) {
      if (!selected || pressed & RUN_ON)
        run_from(selected ? selected - 1 : 0);
      else
        run_test(selected - 1);
      select_row(selected);
    }
  }
}
