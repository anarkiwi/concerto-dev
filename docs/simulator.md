# The simulator

`concerto_dev/simulator.py` takes the code with which a standard Concerto switches the banks of a
SuperGame with RAM out of a firmware file, and runs it against the bus cycles of a program.

```bash
python3 -m concerto_dev.simulator FIRMWARE CART... [--cycles N] [--mhz MHZ...]
```

For each cartridge it prints:

- the longest run of CPU cycles at `$4000-$7FFF` or from `$C000` with a bank other than 0, which is what
  the [second fault](firmware-patch.md#the-arm-jumps-out-of-its-program) needs. With 0 it cannot happen;
- for each speed of the ARM, `lost at cycle N` where the firmware left its own code, or `keeps going`;
- if the program uses a [POKEY at `$0450`](pokey.md#testing), when the firmware has its line up.

The ARM's speed is not known, and whether the fault strikes depends on it, so try several, and some
hundred thousand cycles.

## What it leaves out

- It cannot show that a program works on a Concerto, only that it meets this fault.
- It knows nothing of how 0.98 finds a Plus, nor of the code for a Plus or a CEM.
- The bus timing is an estimate, and MARIA's reads are a fixed pattern in whole CPU cycles.
- Only `STA`, `STX` and `STY` select banks. There is no joystick, sound or picture.

It is written for firmware 0.97 and 0.98, which have this code at the same place.
