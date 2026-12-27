# 128K and RAM on a Concerto

A SuperGame cartridge has eight banks of 16K. The last always shows at `$C000`. A write of 0 to 7
anywhere in `$8000-$BFFF` selects the one that shows there. With 16K of RAM at `$4000` this leaves a
large game room for its data and MARIA a place for its lists. The wiki's
[SuperGame page](https://7800.8bitdev.org/index.php/The_SuperGame_Format) and
[banking guide](https://7800.8bitdev.org/index.php/ATARI_7800_BANKSWITCHING_GUIDE) have the format.

| Address | |
|---|---|
| `$1800-$27FF` | the console's 4K of RAM, partly also in pages 0 and 1 |
| `$4000-$7FFF` | the cartridge's RAM |
| `$8000-$BFFF` | bank 0 to 7 |
| `$C000-$FFFF` | bank 7: the start, the interrupts, and graphics that are always needed |

## The file

- The [A78 header](https://7800.8bitdev.org/index.php/A78_Header_Specification) needs type `$0006`:
  SuperGame, and RAM at `$4000`. The Concerto chooses how to switch banks by it.
- The last bank has to be signed, or an NTSC console does not start it as a 7800 cartridge. `7800sign`
  does so.

`concerto_dev/cart.py` does both.

## Rules for any 7800

- MARIA reads the banks that show when she draws. Keep lists and graphics in RAM or the last bank, or
  leave their bank selected until she has done.
- Turn MARIA's DMA on only in the vertical blank. The
  [Software Guide](https://7800.8bitdev.org/index.php/7800_Software_Guide) warns of crashes otherwise.
- An interrupt routine that selects a bank has to put the old one back. The register cannot be read, so
  keep the number in RAM, or have each bank begin with its own.

## What the Concerto changes

A [POKEY at `$0450`](pokey.md) needs indexed stores.

It changes a program as it loads it: the first `SEI` becomes a `CLI`, the IRQ vector is changed, and it
puts code at `$FF80`. Leave the IRQ to it, and `$FF80-$FFF7` alone, which is where the signature is. To
keep interrupts off, set the flag another way, as `roms/screen.h` does.

## Which firmware

| | Any bank, at any time | Bank 0, and others as below |
|---|---|---|
| Standard Concerto, 0.98 with [the patch](firmware-patch.md) | yes | yes |
| Standard Concerto, 0.98 as released | no | yes |
| Concerto Plus, or with a CEM | not tried here | not tried here |

If your game has to run on 0.98 as released, this has worked on two cartridges:

1. Keep bank 0 selected while MARIA draws. That and the last bank are 32K.
2. Select another only in the vertical blank, from code in the console's RAM, or in the bank itself.
3. Until bank 0 is back, use nothing in `$4000-$7FFF`, nor from `$C000`, and keep NMIs from coming.

Otherwise, tell your players which firmware it needs, and point them to the patch.
`concerto_dev.simulator` finds where a program breaks the third rule.

## The example

`roms/banks.c` reads a line of text from each bank and checks 256 bytes of it, over and over, while
MARIA draws from the cartridge's RAM. `ERRORS` counts what was wrong. It breaks the rules for 0.98 as
released, on purpose. It has been tried in an emulator and the simulator, not on a cartridge.
