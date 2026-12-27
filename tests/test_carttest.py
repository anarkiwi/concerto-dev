"""The cartridge test on ProSystem: a good cartridge passes, each fault is reported."""

import subprocess

import numpy as np
import pytest

from concerto_dev import cart as build
from concerto_dev.prosystem import Console

CORE = build.TOOLS / "prosystem/prosystem_libretro.so"
CART_TYPE, TV_TYPE, HEADER = 54, 57, 128
TEXT_ROWS, COLUMNS, FIRST_TEST, DETAIL = 18, 20, 2, 17
BOOTED, ALL_RUN, ONE_RUN = 30, 2400, 400
# RETRO_DEVICE_ID_JOYPAD numbers.
FIRE, SELECT, UP, DOWN, LEFT, RIGHT, RESET = 0, 2, 4, 5, 6, 7, 9
TESTS = [
    "RAM FILL",
    "RAM SHOWN",
    "RAM CODE",
    "MIRROR",
    "CONSOLE BLNK",
    "CONSOLE DRAW",
    "STUB BLANK",
    "STUB DRAW",
    "STUB HOLD",
    "CARTRAM BLNK",
    "ROM BLANK",
    "ROM DRAW",
    "ROM FIXED",
    "READ IRQ OFF",
    "READ IRQ ON",
]
# STA $8000, RTS: how store_bank begins.
STORE_BANK = bytes([0x8D, 0x00, 0x80, 0x60])


@pytest.fixture(scope="module", name="cart")
def built_cart(tmp_path_factory):
    """The built cartridge, made in a directory of its own."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(build, "BUILD", tmp_path_factory.mktemp("build"))
        return build.build_test().read_bytes()


@pytest.fixture(name="play")
def player():
    """Starts a cartridge, optionally with bytes of the file changed."""
    consoles = []

    def play(cart, patch=None):
        image = bytearray(cart)
        for at, value in (patch or {}).items():
            image[at] = value
        consoles.append(Console(CORE, bytes(image)))
        consoles[-1].run(BOOTED)
        return consoles[-1]

    yield play
    for console in consoles:
        console.close()


def press(console, button, times=1):
    """Press and let go of ``button``."""
    for _ in range(times):
        for buttons in ({button}, set()):
            console.pressed = buttons
            console.run(3)


def screen(console):
    """The rows of text on the screen."""
    ram = bytes(console.memory[0x1800:0x2040])
    start = ram.index(bytes((ord(c) - 32) * 2 for c in "CART TEST 4"))
    text = "".join(chr(b // 2 + 32) for b in ram[start : start + TEXT_ROWS * COLUMNS])
    return [text[i : i + COLUMNS].rstrip() for i in range(0, len(text), COLUMNS)]


def results(console):
    """What the screen shows for each test."""
    rows = screen(console)[FIRST_TEST : FIRST_TEST + len(TESTS)]
    assert [row[:13].rstrip() for row in rows] == TESTS
    return dict(zip(TESTS, (row[13:] for row in rows)))


def run_only(console, name):
    """Select ``name`` and run it."""
    press(console, DOWN, TESTS.index(name) + 1)
    press(console, FIRE)


@pytest.mark.parametrize("button", [FIRE, RESET])
def test_good_cartridge(cart, play, button):
    """Run all passes every test."""
    console = play(cart)
    assert set(results(console).values()) == {"-"}
    press(console, button)
    console.run(ALL_RUN)
    assert results(console) == dict.fromkeys(TESTS[:-1], "OK") | {TESTS[-1]: "-"}
    press(console, UP)
    press(console, FIRE)
    console.run(ONE_RUN)
    assert results(console)[TESTS[-1]] == "OK"
    assert screen(console)[0].endswith("NTSC")


def test_pal_console(cart, play):
    """The line count tells PAL."""
    assert screen(play(cart, {TV_TYPE: 1}))[0].endswith(" PAL")


def test_menu(cart, play):
    """Up wraps to the last test, Select moves on, right runs from there on."""
    console = play(cart)
    press(console, UP, 3)
    press(console, RIGHT)
    console.run(2 * ONE_RUN)
    ran = [name for name, result in results(console).items() if result == "OK"]
    assert ran == TESTS[-3:-1]
    press(console, SELECT, 4)
    press(console, FIRE)
    console.run(ONE_RUN)
    assert results(console)["RAM FILL"] == "OK"
    assert results(console)["RAM SHOWN"] == "-"


def test_no_ram(cart, play):
    """Without RAM the fill fails at its first byte, and code there crashes."""
    console = play(cart, {CART_TYPE: build.SUPERGAME})
    press(console, FIRE)
    console.run(ALL_RUN)
    seen = results(console)
    assert seen["RAM FILL"] == seen["RAM SHOWN"] == "XFF4001"
    for name in ("RAM CODE", "CARTRAM BLNK"):
        assert seen[name][0] in "BH"
    assert seen["ROM FIXED"] == seen["MIRROR"] == "OK"


def test_wrong_bank(cart, play):
    """A bank that is another's is named, with the number read in its place."""
    first = HEADER + 3 * build.BANK_SIZE + build.ID_PAGE
    console = play(cart, {first + at: 0xB5 for at in range(256)})
    run_only(console, "ROM BLANK")
    console.run(ONE_RUN)
    assert results(console)["ROM BLANK"] == "X080800"
    assert screen(console)[DETAIL] == "000000B500000000"


def test_mirror(cart, play):
    """A byte of the last bank that differs from the fixed one is placed."""
    console = play(cart)
    # The core copies the last bank to $C000 only at the start.
    at = 0xFF34
    console.memory[at] ^= 1
    run_only(console, "MIRROR")
    console.run(ONE_RUN)
    assert results(console)["MIRROR"] == "X01BF34"
    assert screen(console)[DETAIL].startswith("FFFE00")


def test_lost_fixed_bank(cart, play):
    """The program goes on from another bank at $C000, and says so."""
    console = play(cart)
    run_only(console, "ROM BLANK")
    bank = np.frombuffer(cart[HEADER + 2 * build.BANK_SIZE :], np.uint8)
    console.memory[0xC000:0x10000] = bank[: build.BANK_SIZE]
    console.run(ONE_RUN)
    assert results(console)["ROM BLANK"] == "X0000FF"
    assert screen(console)[DETAIL] == "B2" * 8


@pytest.mark.parametrize(
    "code, result", [([0x00], "B{:04X}B7"), ([0x4C, None, None], "H{:04X}B7")]
)
def test_crash_is_survived(cart, play, code, result):
    """A break or a hang restarts the program, which goes on to the next test."""
    console = play(cart)
    press(console, FIRE)
    while results(console)["STUB BLANK"] != "RUNNING":
        console.run(1)
    ram = bytes(console.memory[0x2300:0x2800])
    at = 0x2300 + ram.index(STORE_BANK)
    jump = [0x4C, at & 0xFF, at >> 8]
    console.memory[at : at + len(code)] = jump if len(code) == 3 else code
    console.run(ALL_RUN)
    seen = results(console)
    assert seen.pop("STUB BLANK") == result.format(at + (2 if len(code) == 1 else 0))
    assert seen.pop(TESTS[-1]) == "-"
    assert set(seen.values()) == {"OK"}


def test_wrong_byte_in_a_bank(cart, play):
    """The reads name the bank and page of a wrong byte at a page's end."""
    at = HEADER + 4 * build.BANK_SIZE + 0x25FF
    console = play(cart, {at: 0x11})
    run_only(console, "READ IRQ OFF")
    console.run(ONE_RUN)
    assert results(console)["READ IRQ OFF"] == "X10A500"
    assert screen(console)[DETAIL] == "0000000011000000"


def test_patches_are_shown(cart, play):
    """Left shows the end of $C000 as it is and where else it was changed, and back."""
    console = play(cart)
    before = screen(console)
    console.memory[0xFF80:0xFFF8] = np.arange(120)
    changed = [0xC03C, 0xD000]
    console.memory[changed] ^= 0x20
    console.pressed = {LEFT}
    console.run(3)
    console.pressed = set()
    console.run(ONE_RUN)
    ram = bytes(console.memory[0x1800:0x2040])
    text = "".join(chr(b // 2 + 32) for b in ram)
    rows = text[text.index("80 0001020304050607") :]
    assert rows[14 * COLUMNS :].startswith("F0 7071727374757677")
    vectors = cart[-8:].hex().upper()
    assert rows[15 * COLUMNS :].startswith(f"F8 {vectors}")
    assert rows[16 * COLUMNS :].startswith("C03C D000  ")
    console.memory[0xC000:0x10000] = np.frombuffer(cart[-build.BANK_SIZE :], np.uint8)
    press(console, LEFT)
    assert screen(console) == before


@pytest.mark.parametrize("changed", [False, True])
def test_interrupts_stay_off(cart, play, changed):
    """The interrupt flag is set though the program's SEI is made a CLI."""
    program = cart[-build.BANK_SIZE :]
    start = int.from_bytes(program[-4:-2], "little") - 0xC000
    at = program.index(b"\x78\xd8", start)
    assert at - start < 8
    patch = {len(cart) - build.BANK_SIZE + at: 0x58} if changed else {}
    flags = play(cart, patch).memory[0x220F + 1]
    assert flags & 4


def test_strip_is_the_cartridge_ram(cart, play):
    """MARIA shows the cartridge RAM while it is filled, and not after."""
    console = play(cart)
    press(console, DOWN, TESTS.index("RAM SHOWN") + 1)
    empty = console.pixels[-60:].copy()
    press(console, FIRE)
    console.run(30)
    assert len(np.unique(console.pixels)) > len(np.unique(empty)) + 2
    console.run(ONE_RUN)
    assert np.array_equal(console.pixels[-60:-40], empty[:20])


def test_text_is_readable(cart, play):
    """A character is eight pixels wide and shows its glyph's rows from the top."""
    pixels = play(cart).pixels[:, ::2]
    glyph = build.read_font()[ord("C") - build.FIRST_GLYPH]
    want = np.unpackbits(glyph[:, None], axis=1, bitorder="little")
    top = np.flatnonzero((pixels[:, :8] != pixels[0, 0]).any(axis=1))[0]
    assert np.array_equal(pixels[top : top + 8, :8] != pixels[0, 0], want == 1)


def test_signature(cart, tmp_path):
    """The last bank is signed, and the signature covers it."""
    fixed = tmp_path / "fixed.bin"
    for flip, word in ((0, "is valid!"), (1, "is not valid.")):
        program = bytearray(cart[-build.BANK_SIZE :])
        program[0] ^= flip
        fixed.write_bytes(program)
        run = subprocess.run(
            [build.TOOLS / "7800sign", "-t", fixed],
            capture_output=True,
            text=True,
            check=False,
        )
        assert word in run.stdout
