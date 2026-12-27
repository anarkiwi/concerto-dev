"""The example of banks on ProSystem."""

import pytest

from concerto_dev import cart
from concerto_dev.prosystem import Console

CORE = cart.TOOLS / "prosystem/prosystem_libretro.so"
FIRST_ROW, ERROR_ROW = 4, 14
ROWS, COLUMNS = 18, 20


@pytest.fixture(scope="module", name="example")
def _example(tmp_path_factory):
    """The bytes of the example, built in a directory of its own."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(cart, "BUILD", tmp_path_factory.mktemp("build"))
        return cart.build_example().read_bytes()


def show(image):
    """The rows of text after two seconds, and the picture."""
    console = Console(CORE, image)
    console.run(120)
    ram = bytes(console.memory[0x5000:0x5400])
    start = ram.index(bytes((ord(c) - 32) * 2 for c in "CONCERTO BANKS")) - COLUMNS
    text = "".join(chr(b // 2 + 32) for b in ram[start : start + ROWS * COLUMNS])
    pixels = console.pixels.copy()
    console.close()
    return [
        text[i : i + COLUMNS].rstrip() for i in range(0, len(text), COLUMNS)
    ], pixels


def test_banks_are_shown(example):
    """Each line comes from its bank, and the picture has them."""
    rows, pixels = show(example)
    assert rows[FIRST_ROW : FIRST_ROW + 7] == [f"HELLO FROM BANK {n}" for n in range(7)]
    assert rows[ERROR_ROW] == "ERRORS 0000"
    assert len(set(pixels[80].tolist())) > 1


@pytest.mark.parametrize("at", [0, cart.FILL + 255])
def test_wrong_bank_is_counted(example, at):
    """A bank with a wrong byte is not shown, and counts."""
    image = bytearray(example)
    image[128 + 3 * cart.BANK_SIZE + at] ^= 0x80
    rows, _ = show(bytes(image))
    assert rows[FIRST_ROW + 3] == ""
    assert rows[FIRST_ROW + 4] == "HELLO FROM BANK 4"
    assert int(rows[ERROR_ROW].split()[1], 16) > 0
