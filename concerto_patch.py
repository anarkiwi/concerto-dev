#!/usr/bin/env python3
"""Corrects how a copy of the Concerto's firmware 0.98 finds a Plus and switches 128K with RAM."""

import argparse
import hashlib
from pathlib import Path

ORIGINAL = "5e81eb3487d492ade5494a2d8e24506eed148ec7197440032e81590ace0ead46"
CHANGES = {
    0x4FBF0: (
        bytes.fromhex("1800c515"),
        bytes.fromhex("0000a0e1"),
    ),  # strbne to mov r0, r0
    0x4A28: (b"Concerto firmware 0.98", b"Concerto PATCHED 0.98Q"),
    0x4BFD: (
        bytes.fromhex("8c4101"),
        bytes.fromhex("8c4001"),
    ),  # sty $0141 to sty $0140
}


def patch(firmware):
    """The firmware corrected and renamed; ValueError if it is not 0.98 as released."""
    if hashlib.sha256(firmware).hexdigest() != ORIGINAL:
        raise ValueError("this is not the released hbios_concerto_0.98.bin")
    for at, (old, new) in CHANGES.items():
        assert firmware[at : at + len(old)] == old and len(new) == len(old)
        firmware = firmware[:at] + new + firmware[at + len(old) :]
    return firmware


def main():
    """Patches a file into another."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("firmware", type=Path, help="hbios_concerto_0.98.bin")
    parser.add_argument("patched", type=Path, help="its name has to begin with hbios")
    options = parser.parse_args()
    if not options.patched.name.lower().startswith("hbios"):
        parser.error("the patched file's name has to begin with hbios")
    try:
        options.patched.write_bytes(patch(options.firmware.read_bytes()))
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
