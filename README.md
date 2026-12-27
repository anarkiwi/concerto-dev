# concerto-dev

Tools and notes for writing Atari 7800 games and applications that run on a
[Concerto](https://7800.8bitdev.org/index.php/Concerto) flash cartridge.

**128K game with RAM crashes or shows a blank screen on a Concerto with firmware 0.98?** See
[the firmware patch](docs/firmware-patch.md).

| | |
|---|---|
| [docs/firmware-patch.md](docs/firmware-patch.md) | two faults in firmware 0.98, and a patch for them |
| [docs/flashing.md](docs/flashing.md) | load firmware over USB, or restore a Concerto that no longer starts |
| [docs/banking.md](docs/banking.md) | write a 128K program with 16K of RAM for a Concerto |
| [docs/pokey.md](docs/pokey.md) | find a POKEY at `$0450` and play on it |
| [docs/simulator.md](docs/simulator.md) | run a program against the firmware's own code |
| [docs/cartridge-test.md](docs/cartridge-test.md) | a menu of tests of a cartridge's RAM and banks |
| [docs/references.md](docs/references.md) | 7800 documents, tools and emulators |

## Use

Patching the firmware needs only Python 3 and `concerto_patch.py`. For the rest, on Linux with a C
compiler, git and curl:

```bash
pip install -r requirements.txt
./tools.sh                      # llvm-mos, 7800sign, a test emulator and firmware 0.98, in build/tools
python3 -m concerto_dev.cart    # banks.a78, carttest.a78 and pokey.a78, signed, in build
python3 -m concerto_dev.simulator build/tools/hbios_concerto_0.98.bin build/banks.a78
```

`roms/banks.c` is a small example that uses all eight banks while the picture is drawn. To start a
program of your own, copy it and `build_example` in `concerto_dev/cart.py`.

## Test

```bash
docker build -t concerto-dev . && docker run --rm concerto-dev
```

This is not a project of the Concerto's author. The firmware is not in this repository: the tools get
it from its own site. The code is under the [Apache License 2.0](LICENSE), but for
`roms/font8x8_basic.h`, Daniel Hepper's public domain font.
