"""Runs the bus loop of the Concerto's firmware against programs, as released and patched."""

import numpy as np
import pytest

import concerto_patch
from concerto_dev import cart, simulator

MHZ = (59, 66, 73.7, 77)
# From $C000: DMA on, a bank, then runs of NOPs of many lengths, each before a zero page store.
START = "a9508d3c00a9{bank:02x}8d0080"
RUNS = "".join("ea" * run + "8580" for run in range(4, 20)) + "4c0ac0"


@pytest.fixture(scope="module", name="firmware")
def _firmware():
    """The released firmware, which tools.sh gets from its own site."""
    return (cart.TOOLS / "hbios_concerto_0.98.bin").read_bytes()


def program(bank):
    """A cartridge that stays in ``bank`` and leaves $C000 for the zero page again and again."""
    banks = np.zeros((cart.BANKS, cart.BANK_SIZE), np.uint8)
    code = np.frombuffer(bytes.fromhex(START.format(bank=bank) + RUNS), np.uint8)
    banks[-1, : code.size] = code
    banks[-1, 0x100] = 0x40  # rti
    banks[-1, -6:] = 0x00, 0xC1, 0x00, 0xC0, 0x00, 0xC1
    return bytes(simulator.HEADER) + banks.tobytes()


@pytest.mark.parametrize("bank", [0, 1, 6])
def test_fault(firmware, bank):
    """Any bank but 0 loses the firmware at some speed, and one instruction less at none."""
    cycles = simulator.Program(program(bank)).cycles(15000)
    fixed = concerto_patch.patch(firmware)
    lost = [simulator.lost(firmware, cycles, simulator.Timing(mhz)) for mhz in MHZ]
    assert any(at is not None for at in lost) == (bank != 0)
    for mhz in MHZ:
        assert simulator.lost(fixed, cycles, simulator.Timing(mhz)) is None
    assert (simulator.exposed(cycles) > 8) == (bank != 0)


@pytest.fixture(scope="module", name="example")
def _example(tmp_path_factory):
    """The example, built in a directory of its own."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(cart, "BUILD", tmp_path_factory.mktemp("build"))
        yield cart.build_example()


def test_example_needs_the_patch(firmware, example):
    """The example loses the released firmware at some speed, and the patched at none."""
    cycles = simulator.Program(example.read_bytes()).cycles(60000)
    assert {cycle[3] for cycle in cycles} >= {0, 1, 2}
    timings = [simulator.Timing(mhz) for mhz in MHZ]
    assert any(simulator.lost(firmware, cycles, one) for one in timings)
    fixed = concerto_patch.patch(firmware)
    assert not any(simulator.lost(fixed, cycles, one) for one in timings)


def test_command(firmware, example, tmp_path, monkeypatch, capsys):
    """The command says when a cartridge loses the firmware."""
    image = tmp_path / "firmware.bin"
    image.write_bytes(firmware)
    command = ["simulator", str(image), str(example), "--cycles", "9000", "--mhz", "70"]
    monkeypatch.setattr("sys.argv", command)
    simulator.main()
    assert "70 MHz: " in capsys.readouterr().out


def test_patch(firmware, tmp_path, monkeypatch):
    """Only the instruction and the version change, and only in the released firmware."""
    source, target = tmp_path / "in.bin", tmp_path / "hbios.bin"
    source.write_bytes(firmware)
    monkeypatch.setattr("sys.argv", ["patch", str(source), str(target)])
    concerto_patch.main()
    changed = [i for i, old in enumerate(firmware) if target.read_bytes()[i] != old]
    assert len(target.read_bytes()) == len(firmware)
    assert b"0.98Q" in target.read_bytes()
    assert {at for at in changed if at >= 0x8000} == {0x4FBF0, 0x4FBF2, 0x4FBF3}
    menu = {at for at in changed if at < 0x8000}
    assert {at for at in menu if not 0x4A28 <= at < 0x4A3E} == {0x4BFE}
    with pytest.raises(ValueError):
        concerto_patch.patch(target.read_bytes())


@pytest.mark.parametrize("name, wrong", [("patched.bin", 0), ("hbios.bin", 1)])
def test_patch_refuses(firmware, tmp_path, monkeypatch, name, wrong):
    """A name that the loader would not find, or another firmware, writes nothing."""
    source, target = tmp_path / "in.bin", tmp_path / name
    source.write_bytes(firmware[wrong:])
    monkeypatch.setattr("sys.argv", ["patch", str(source), str(target)])
    with pytest.raises(SystemExit):
        concerto_patch.main()
    assert not target.exists()
