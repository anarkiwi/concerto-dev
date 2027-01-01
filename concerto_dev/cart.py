"""Builds the cartridges of roms/ into build/, for flash carts and emulators.

tools.sh installs the compiler and the signing tool.
"""

import re
import subprocess
from pathlib import Path

import numpy as np
from retrochipformat import layout

HERE = Path(__file__).resolve().parent.parent
ROMS, BUILD = HERE / "roms", HERE / "build"
TOOLS = BUILD / "tools"
BANK_SIZE, BANKS = 0x4000, 8
A78 = layout("a78")
SUPERGAME, RAM_AT_4000, POKEY_AT_0450 = (
    A78.bits["cart_type"][bit]
    for bit in ("supergame", "supergame_ram_4000", "pokey_450")
)
JOYSTICK = A78.values["controllers"]["joystick_7800"]
FIRST_GLYPH, GLYPHS = 0x20, 64
# The page that tells the banks apart, and what it is filled with but for the number.
ID_PAGE, ID = 0x3E00, 0xB0
# From here to that page, page p of bank b is filled with b * 32 + p.
FILL = 0x2000
# Where the example's banks have their text.
TEXT = 0x10


def font_pages(glyphs):
    """MARIA's 160A characters from ``glyphs``, 8 rows of 8 bits, leftmost bit lowest.

    A character is two bytes wide, a set pixel colour 3, and its rows lie a page apart,
    the lowest first.
    """
    pixels = np.unpackbits(glyphs.astype(np.uint8), axis=1, bitorder="little")
    rows = np.packbits(pixels.reshape((-1, 8, 8)).repeat(2, axis=2), axis=2)
    pages = np.zeros((8, 256), np.uint8)
    pages[:, : 2 * len(rows)] = rows[:, ::-1].transpose(1, 0, 2).reshape(8, -1)
    return pages


def header(title, size, cart_type):
    """The 128 bytes of an A78 header, version 3."""
    return A78.records["header"].pack(
        version=3,
        title=title.encode("ascii"),
        size=size,
        cart_type=cart_type,
        controllers=(JOYSTICK, JOYSTICK),
        end_magic=b"ACTUAL CART DATA STARTS HERE",
    )


def mark(banks, numbers):
    """Fill what differs between the banks, ``banks`` being rows of bytes."""
    pages = numbers[:, None] * 32 + np.arange(FILL >> 8, ID_PAGE >> 8)
    banks[:, FILL:ID_PAGE] = pages.astype(np.uint8).repeat(256, axis=1)
    banks[:, ID_PAGE : ID_PAGE + 256] = ID | numbers[:, None]


def carttest_banks(program):
    """The ROM of the cartridge test: the program in every bank, each ``mark``ed as its own.

    Whichever bank a cartridge shows at $C000, the program goes on.
    """
    banks = np.tile(np.frombuffer(program, np.uint8), (BANKS, 1))
    mark(banks, np.arange(BANKS))
    return banks.tobytes()


def example_banks(program):
    """The ROM of the example: a number, a text and data in each bank but the last."""
    banks = np.zeros((BANKS, BANK_SIZE), np.uint8)
    for number, bank in enumerate(banks[:-1]):
        text = f"HELLO FROM BANK {number}".encode("ascii")
        bank[0] = number
        bank[TEXT : TEXT + len(text)] = np.frombuffer(text, np.uint8)
        bank[FILL : FILL + 256] = np.arange(number, number + 256)
    banks[-1] = np.frombuffer(program, np.uint8)
    return banks.tobytes()


def read_font():
    """The first ``GLYPHS`` printable glyphs of font8x8_basic.h, a row of bits a byte."""
    text = (ROMS / "font8x8_basic.h").read_text(encoding="utf-8")
    table = text[text.index("= {") :]
    values = [int(value, 16) for value in re.findall(r"0x[0-9A-Fa-f]{2}\b", table)]
    glyphs = np.array(values, np.uint8).reshape(-1, 8)
    return glyphs[FIRST_GLYPH : FIRST_GLYPH + GLYPHS]


def sign(path):
    """Sign the last bank, ``path``: NTSC consoles start only a signed one in 7800 mode."""
    subprocess.run(
        [str(TOOLS / "7800sign"), "-w", str(path)],
        check=True,
        stdout=subprocess.DEVNULL,
    )


def compile_program(name, prepare=lambda program: None):
    """The 16K of roms/``name``.c, compiled for a7800.cfg, ``prepare``d and signed."""
    BUILD.mkdir(exist_ok=True)
    values = ",".join(map(str, font_pages(read_font()).ravel()))
    (BUILD / "font.h").write_text(
        f"_Alignas(256) static const unsigned char font[] = {{{values}}};\n",
        encoding="ascii",
    )
    fixed = BUILD / f"{name}.bin"
    subprocess.run(
        [str(TOOLS / "llvm-mos/bin/mos-common-clang")]
        + ["--config", str(ROMS / "a7800.cfg"), "-Wall", "-Wextra", "-Werror"]
        + ["-I", str(BUILD), "-o", str(fixed), str(ROMS / f"{name}.c")],
        check=True,
    )
    program = np.fromfile(fixed, np.uint8)
    assert len(program) == BANK_SIZE, hex(len(program))
    prepare(program)
    program.tofile(fixed)
    sign(fixed)
    return fixed.read_bytes()


def mark_last(program):
    """``mark`` the cartridge test as the last bank."""
    assert not program[FILL:ID_PAGE].any(), "the program is too long"
    mark(program[None], np.array([BANKS - 1]))


def write(name, title, rom, extra=0):
    """Write build/``name``.a78, a SuperGame with 16K of RAM at $4000 and what ``extra`` adds to its
    type, and return its path."""
    cart = BUILD / f"{name}.a78"
    cart.write_bytes(header(title, len(rom), SUPERGAME | RAM_AT_4000 | extra) + rom)
    return cart


def build_test():
    """The cartridge test."""
    program = compile_program("carttest", mark_last)
    return write("carttest", "Concerto cartridge test", carttest_banks(program))


def build_example():
    """The example of banks."""
    return write("banks", "Concerto banks", example_banks(compile_program("banks")))


def build_pokey():
    """The example of a POKEY at $0450; build/pokey-emulator.a78 has the header emulators need."""
    rom = example_banks(compile_program("pokey"))
    write("pokey-emulator", "Concerto POKEY", rom, POKEY_AT_0450)
    return write("pokey", "Concerto POKEY", rom)


def main():
    """Builds the cartridges."""
    for build in (build_test, build_example, build_pokey):
        print(build())


if __name__ == "__main__":
    main()
