# The cartridge test

`build/carttest.a78` is a menu of tests of a cartridge: 16K of RAM at `$4000` that the CPU can write,
read and run code from and that MARIA can display, and SuperGame banks switched by code in each place
that it may run from. It is C, in `roms/carttest.c`, for the target in `roms/a7800.cfg`.

| Control | |
|---|---|
| up, down, Select | choose a test |
| fire, Reset | run it, or all with `RUN ALL` |
| right | run from there to the end |
| left | show what the cartridge changed, and back |

The left screen has the last 128 bytes at `$C000`, eight a row, and under them the first four
addresses below those at which `$C000` differs from the last bank at `$8000`. A Concerto turns
the program's first `SEI` into `CLI` and puts code at `$FF80`; the program therefore turns
interrupts off without `SEI`.

The program is in every bank, so it goes on whichever one shows at `$C000`. A test that breaks,
or hangs for two seconds, restarts it, and the run goes on. Only a CPU that has stopped on an
illegal instruction, or a cartridge that no longer answers, needs the power switch; the screen
then still shows `RUNNING` beside the test.

| Test | |
|---|---|
| `RAM FILL`, `RAM SHOWN` | write and check the RAM, the second while MARIA shows it |
| `RAM CODE` | run code at the start, middle and end of the RAM |
| `MIRROR` | compare the last bank at `$8000` with `$C000` |
| `CONSOLE` | switch banks from code in the console's RAM |
| `STUB` | switch by a subroutine there, called from the cartridge; `HOLD` stays on each bank |
| `CARTRAM` | switch from code in the cartridge RAM |
| `ROM` | switch from code in the cartridge's ROM; `FIXED` reads `$C000` first |
| `READ` | read what differs between the banks from code in the ROM, with interrupts off, then on |

`RUN ALL` leaves out `READ IRQ ON`: a cartridge may use the interrupt itself.

`BLANK` and `BLNK` switch in the vertical blank, `DRAW` while MARIA draws.

| Result | |
|---|---|
| `OK` | passed |
| `Xaabbcc` | banks, a bit each: `aa` not there at once, `bb` nor some cycles later, `cc` that changed `$C000` |
| `Xaapppp` | for `READ`: the banks, and the last page that read wrong |
| `Xnnpppp` | for `RAM` and `MIRROR`: how many bytes were wrong, and where the first was |
| `Bppppii`, `Hppppii` | broke or hung at `pppp`, with `ii` read from `$C000`'s bank; `B7` is right |

The last row is what the chosen test read: the last wrong number for each bank (`B0` to `B7`
are the banks' own), or for `RAM` and `MIRROR` the first four wrong bytes, each before the
right one.
