"""How the tests build the cartridges and read the text they show."""

import numpy as np
import pytest

from concerto_dev import cart

CORE = cart.TOOLS / "prosystem/prosystem_libretro.so"
COLUMNS = 20


def built(make, tmp_path_factory):
    """The bytes of the cartridge ``make`` builds, in a directory of its own."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(cart, "BUILD", tmp_path_factory.mktemp("build"))
        return make().read_bytes()


def text(ram):
    """The characters of screen memory."""
    codes = np.frombuffer(ram, np.uint8) // 2 + cart.FIRST_GLYPH
    return codes.tobytes().decode("latin-1")


def rows(ram, title, count, lead=0):
    """``count`` rows of text, starting ``lead`` rows before the row ``title`` begins."""
    codes = (np.frombuffer(title.encode("ascii"), np.uint8) - cart.FIRST_GLYPH) * 2
    start = ram.index(codes.tobytes()) - lead * COLUMNS
    shown = text(ram[start : start + count * COLUMNS])
    return [shown[i : i + COLUMNS].rstrip() for i in range(0, len(shown), COLUMNS)]
