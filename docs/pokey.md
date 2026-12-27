# A POKEY on a Concerto

POKEY is Atari's sound chip with four voices. Some 7800 cartridges have one, and a Concerto can have one
fitted. This is how to find it, write to it and test that, in a 128K program with 16K of RAM. `roms/pokey.h`
has the code and `roms/pokey.c` a cartridge that uses it.

Each statement here has one of these sources:

| | |
|---|---|
| **firmware** | the code of firmware 0.98, run by the [simulator](simulator.md) with [the patch](firmware-patch.md) |
| **source** | the source of an emulator or of 7800basic |
| **computed** | follows from the chip's counters |
| **console** | seen on a real one |

**`$0450` in a 128K cartridge with RAM has not been confirmed on a console yet.** What is below about it comes
from the firmware and the simulator.

## Which address

| Address | [Header](https://7800.8bitdev.org/index.php/A78_Header_Specification), bytes 53 and 54 | |
|---|---|---|
| `$4000` | `$0001` | for cartridges without RAM there. A standard Concerto plays such a game (console) |
| `$0450` | `$0040` | leaves `$4000` to the RAM, so the one for 128K with RAM |
| `$0440`, `$0800` | `$0400`, `$8000` | not looked at here |

## The header

The Concerto chooses its program for the bus by the cartridge type. The one for a SuperGame with RAM, type
`$0006`, handles a POKEY at `$0450` whether or not the header has its bit (firmware). What the menu does with
that bit is not known here.

So keep `$0006` for the Concerto if your program works with it, and give emulators a file of their own with
`$0046`. `build_pokey` in `concerto_dev/cart.py` writes both, `pokey.a78` and `pokey-emulator.a78`.

## Writing

With this type the firmware raises the chip's line in software, after it has seen page `$04` on the bus. For a
plain `sta $0450` that is late: a quarter of the cycle or more has gone, and sometimes the line does not come
in that cycle at all (firmware).

An indexed store reads the same address in the cycle before, as long as it stays in the page. That read
raises the line, and the write finds it up:

```
        ldx #1
        sta $0450,x     ; not sta $0451
```

- **Only while MARIA draws nothing.** She may stop the CPU between the two cycles, and then the read does not
  help. Write in the vertical blank, or with DMA off.
- **Write only what changes.** The line stays up for a part of the next cycle (firmware). What the board does
  then is not known.
- The read does no harm on the registers for sound, which are 0 to 8, nor on SKCTL, 15.
- A compiler chooses its own instructions, so use `pokey_write` rather than a pointer in C.

## Reading

A plain `lda $045A` is as late as a plain store. `inc $0450,x` reads the address twice, and the second read
counts. It sets Zero if RANDOM was `$FF`, which is all that finding the chip needs. What it writes goes to
SKREST, which only clears flags of the serial port (source).

## Finding it

`pokey_rounds` does this 128 times, before the picture is on:

1. Write 0 to SKCTL. This holds the chip in reset, and its counter of 17 bits fills with ones, one a cycle.
   Wait for at least 17 cycles. RANDOM is then `$FF`.
2. Write 3 to SKCTL, which lets the counter go, and wait as long. RANDOM is not `$FF` for longer than 10
   cycles in a row (computed), and is not then.
3. Count the round if both were so. More than half of the rounds mean a POKEY.

Why it takes that much:

- **An open bus** holds what was last on it, often the last byte of the instruction. The same instruction
  reads both times, so it gives the same both times, and no round counts.
- **A bus that changes by chance** and is `$FF` in a share *p* of the reads gets *p*(1 - *p*) of the rounds
  right, a quarter at most (computed).
- **A real chip** may lose a read now and then. It is found as long as about 71% of its reads are good
  (computed). A test that asks for every read to be right would miss it.

[7800basic](https://github.com/7800-devtools/7800basic/blob/master/includes/pokeysound.asm) asks for four
reads of `$FF` in reset and then one of four that is not (source). That is shorter, and one bad read in reset
hides the chip.

Let the player change the choice, and play something on the chip when they do. They hear at once if it is
wrong, and you do not depend on the search.

## Pitch

A tone, `$A0` in AUDC with the volume in the low four bits, changes twice in a period. The CPU's clock is
1789773 Hz on NTSC and 1773447 Hz on PAL, so a tune needs a table for each.

| Channel | AUDCTL | Frequency | |
|---|---|---|---|
| 8 bits, a 28th of the clock | `$00` | clock / (56 (*N* + 1)) | four voices, 124 Hz and up. High notes are coarse |
| 16 bits, the clock itself | `$50` for 1 and 2, `$28` for 3 and 4 | clock / (2 (*N* + 7)) | two channels for a voice, which is exact, and goes far below hearing |

For the pair the low byte is in the first channel's AUDF, and the volume and tone in the second's AUDC; leave
the first's volume at 0. The two can be mixed: `$50` gives one exact voice and two of 8 bits.

An 8 bit note is off by at most about 866 / (*N* + 1) cents: 7 for C4, 14 for C5, 29 for C6 (computed).

## Testing

| | A POKEY at `$0450` | RANDOM | Finds the chip |
|---|---|---|---|
| [ProSystem](https://github.com/libretro/prosystem-libretro) | with the header's bit | not emulated | no (run here) |
| [js7800](https://github.com/raz0red/js7800/blob/master/src/js/prosystem/Pokey.js) | with the header's bit | yes, and its reset | should (source) |
| [MAME](https://github.com/mamedev/mame/blob/master/src/devices/sound/pokey.cpp) | has a [board](https://github.com/mamedev/mame/blob/master/src/devices/bus/a7800/rom.cpp) for it | yes, and its reset | should (source) |

In an emulator every store works, plain or indexed. The simulator tells them apart:

```bash
python3 concerto_patch.py build/tools/hbios_concerto_0.98.bin build/hbios.bin
python3 -m concerto_dev.simulator build/hbios.bin build/pokey.a78
```

For each speed of the ARM it prints how far into a cycle the line comes up at the latest, over all accesses.
Below 0 is before the cycle begins, which is what you want; `nan` is an access without the line. It counts the
last cycle of each access, and only what the program does in the time that is run, so give `--cycles` enough
for it to play something. `simulator.pokey_accesses` has the times of each access.

It cannot tell whether a board has its POKEY at `$0450`, or how much of a cycle the chip needs.

## On the console

1. Load `build/pokey.a78`.
2. `FOUND` and a scale: the board answers at `$0450`.
3. `NOT FOUND` and a scale: writes work, and the search is wrong. `ROUNDS` is how many of the 128, `80` in
   hexadecimal, were right.
4. `NOT FOUND` and silence: nothing answers at `$0450`.
