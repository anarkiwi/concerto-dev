# A patch for Concerto firmware 0.98

Two faults in the Concerto's firmware 0.98 stop 128K games with 16K of RAM at `$4000` on a standard
Concerto. `concerto_patch.py` corrects both in a copy of the firmware that you download.

This is an unofficial patch. Prefer an official release that corrects these faults, if there is one.

## Do you need it?

You may if all of these are so:

- The menu shows firmware 0.98.
- When it starts, it says `Concerto Plus`, but the cartridge is a standard one. A chip in a 40-pin
  socket means that it is standard: the Plus
  [has no socket](https://7800.8bitdev.org/index.php/Concerto#Concerto_Plus).
- A 128K game with RAM at `$4000` stops, for instance at a screen of one colour.

If yours really is a Plus, the patch is not for you: it has not been tried on one.

## Apply it

1. Download [firmware 0.98](https://7800.8bitdev.org/images/1/15/Hbios_concerto_0.98.zip) from the
   [Concerto page](https://7800.8bitdev.org/index.php/Concerto) and unpack it. Keep this file: it is
   also the way back.
2. Download [concerto_patch.py](https://raw.githubusercontent.com/anarkiwi/concerto-dev/main/concerto_patch.py)
   and run it with Python 3:

   ```bash
   python3 concerto_patch.py hbios_concerto_0.98.bin hbios_concerto_0.98Q.bin
   ```

   It refuses any file but the released 0.98. The result has this SHA-256:

   ```
   47b7449f97eecff965c14b3ccee213da3c17c9a56a07dc25414c0b1f21ef5bc9
   ```
3. Load `hbios_concerto_0.98Q.bin` as [flashing.md](flashing.md) describes, over USB and then from the
   SD card. **Do not use `Update BIOS` in the Concerto's menu**: the one time that it was tried with a
   patched file it hung, and the cartridge no longer started until it was restored over USB.
4. Switch the console on. A standard Concerto now says `Standard Concerto`, and the firmware calls
   itself `Concerto PATCHED 0.98Q`.

To go back, load the released file the same way.

## What has been tried

| | |
|---|---|
| Released 0.98, two standard Concertos, NTSC console | both are called a Plus, and 128K programs that draw from a bank other than 0 stop at a blue screen |
| Patched, the first of them, NTSC console | it is called a standard Concerto, and the same programs run without an error |
| Patched, the second, PAL console | the same |

Both cartridges have a POKEY. A Concerto Plus and a cartridge with a CEM have not been tried.

## The faults

Addresses are offsets in `hbios_concerto_0.98.bin`. All of this is from disassembly.

### A standard Concerto is taken for a Plus

This is new in 0.98. The menu's 6502 program looks for a Plus each time that it starts:

```
$4BFB  LDY #$FF
$4BFD  STY $0141
$4C00  LDA $0141,Y      ; up to 256 times
       BPL plus
```

The read ends at `$0240`, where it seems that nothing answers on a standard Concerto, so that the CPU
finds what was last on the bus. The `$FF` in RAM seems meant to be that. But the index crosses a page, and
a 6502 then first reads the address without the carry: `$0140`, not `$0141`. The program does not set
`$0140`, so what is left in RAM decides, and bit 7 clear means a Plus.

The patch stores the `$FF` at `$0140`: `8C 41 01` becomes `8C 40 01` at `$4BFD`.

It matters because 0.98 has another program for the banks of a Plus (at `$54400`, for 64K or more with
RAM at `$4000`). It leaves the lines that select the bank raised, whatever the address, and so seems to
depend on the Plus to ignore them outside `$8000-$BFFF`. On a standard Concerto a bank other than 0
would then also move the RAM at `$4000`.

### The ARM jumps out of its program

This is in 0.97 too. On a standard Concerto the ARM7 watches the console's address bus in a loop, raises
the bank lines while it sees `$8000-$BFFF`, and drops them for all else. While the bus stays in
`$4000-$7FFF` or `$C000-$FFFF`, it runs some 60 copies of one test. The last copy has one more
instruction:

```
$4FBF0  strbne r0, [r5, #0x18]      ; 15C50018
```

If that copy is the one that sees the bus go to `$0000-$3FFF`, it raises the bank lines there. The code
that follows uses them as part of an index into a table of jumps, and with any bank but 0 the index is
past its end. The ARM leaves its program, and the cartridge stops answering.

The patch replaces the instruction with `mov r0, r0` (`E1A00000`). The
[simulator](simulator.md) runs this loop, and shows the released one fail and the patched one go on.

### The name

The patch also changes the text at `$4A28` from `Concerto firmware 0.98` to `Concerto PATCHED 0.98Q`.
