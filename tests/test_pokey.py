"""The example of a POKEY at $0450: finding the chip, and when the firmware raises its line."""

import math

import numpy as np
import pytest

import concerto_patch
from concerto_dev import cart, simulator
from concerto_dev.prosystem import Console
from tests import screens
from tests.test_simulator import START, program

RESULT_ROW, ROUNDS_ROW, ROWS = 4, 6, 18
AUDCTL, RANDOM, SKCTL = 0x08, 0x0A, 0x0F
RUNNING, COUNTER = 0x03, 17  # the bits of SKCTL that let the counter go, and its bits
FETCHED = 0x04  # the last byte of an instruction before it reads
# After the start: LDX #$0F, a store or a load of $045F, and a jump back to that.
PLAIN = START + "a20f{access}4c0ac0"


@pytest.fixture(scope="module", name="example")
def _example(tmp_path_factory):
    """The bytes of the example, built in a directory of its own."""
    return screens.built(cart.build_pokey, tmp_path_factory)


@pytest.fixture(scope="module", name="firmware")
def _firmware():
    """The patched firmware."""
    released = (cart.TOOLS / "hbios_concerto_0.98.bin").read_bytes()
    return concerto_patch.patch(released)


def randoms():
    """What RANDOM is in each cycle after the counter is let go: 8 of its 17 bits, which shift down
    with bits 8 and 13 feeding bit 7, as MAME has it."""
    states = np.empty(2**COUNTER - 1, int)
    state = 2**COUNTER - 1
    for at, _ in enumerate(states):
        states[at] = state
        fed = (state >> 8 ^ state >> 13) & 1
        state = (state >> 1 & ~0x80) | fed << 7 | (state & 1) << COUNTER - 1
    return states >> 8 & 0xFF


RANDOMS = randoms()


class Pokey:
    """A POKEY on the bus of ``mpu``. A share ``failing`` of its reads gives what ``bus`` does."""

    def __init__(self, mpu, failing, bus):
        self.mpu, self.failing, self.bus = mpu, failing, bus
        self.chance = np.random.default_rng(0)
        self.registers, self.since = {}, 0
        mpu.memory.subscribe_to_write(simulator.POKEY_AT, self.write)
        mpu.memory.subscribe_to_read(simulator.POKEY_AT, self.read)

    def write(self, at, value):
        """A write."""
        at -= simulator.POKEY_AT.start
        if at == SKCTL and bool(value & RUNNING) != bool(self.registers.get(at, 0)):
            self.since = self.mpu.access_cycle
        self.registers[at] = value

    def read(self, at):
        """A read."""
        if (
            at != simulator.POKEY_AT.start + RANDOM
            or self.chance.random() < self.failing
        ):
            return self.bus(self.chance)
        cycles = self.mpu.access_cycle - self.since
        if self.registers.get(SKCTL, 0) & RUNNING:
            return int(RANDOMS[cycles % len(RANDOMS)])
        return 0xFF if cycles >= COUNTER else 0


def shown(image, attach):
    """The rows of text when the picture goes on, with ``attach(mpu)`` on the bus from the start."""
    mpu = simulator.Program(image).mpu
    attach(mpu)
    blank = 0
    while mpu.memory[simulator.CTRL] != simulator.DMA_ON:
        blank = (blank + 1) % 64
        mpu.memory[simulator.MSTAT] = 0x80 * (blank < 32)
        mpu.step()
    return screens.rows(bytes(mpu.memory[0x5000:0x5400]), "POKEY AT 0450", ROWS, lead=1)


def test_counter():
    """RANDOM is not $FF for longer than 10 cycles, nor soon after the counter is let go."""
    edges = np.flatnonzero(np.diff(np.concatenate([[0], RANDOMS == 0xFF, [0]])))
    assert np.diff(edges)[::2].max() == 10
    assert (RANDOMS[COUNTER : COUNTER + 5] != 0xFF).all()


@pytest.mark.parametrize("failing", [0, 0.05, 0.2])
@pytest.mark.parametrize("bus", [FETCHED, 0, 0xFF])
def test_found(example, failing, bus):
    """The chip is found though some reads fail, and is silent and running."""
    pokeys = []
    rows = shown(
        example, lambda mpu: pokeys.append(Pokey(mpu, failing, lambda chance: bus))
    )
    assert rows[RESULT_ROW] == "FOUND"
    assert (rows[ROUNDS_ROW] == "ROUNDS 80 OF 80") == (failing == 0)
    del pokeys[0].registers[RANDOM]  # SKREST, which INC writes
    assert pokeys[0].registers == dict.fromkeys(range(AUDCTL + 1), 0) | {SKCTL: RUNNING}


@pytest.mark.parametrize("ones", [0, 1, 0.25, 0.5, 0.75, FETCHED])
def test_open_bus(example, ones):
    """A bus with nothing on it is no POKEY, whether it holds a byte or changes by chance."""
    chance = np.random.default_rng(0)

    def read(_):
        if ones == FETCHED:
            return FETCHED
        return 0xFF if chance.random() < ones else int(chance.integers(255))

    rows = shown(
        example, lambda mpu: mpu.memory.subscribe_to_read(simulator.POKEY_AT, read)
    )
    assert rows[RESULT_ROW] == "NOT FOUND"


def test_memory(example):
    """Nor is memory."""
    assert shown(example, lambda mpu: None)[RESULT_ROW] == "NOT FOUND"


def test_emulator(example):
    """ProSystem shows the screen. It has no RANDOM, so it finds no chip."""
    image = bytearray(example)
    image[54] |= cart.POKEY_AT_0450
    console = Console(screens.CORE, bytes(image))
    console.run(120)
    ram = bytes(console.memory[0x5000:0x5400])
    console.close()
    assert screens.rows(ram, "POKEY AT 0450", ROWS, lead=1)[RESULT_ROW] == "NOT FOUND"


@pytest.mark.parametrize("mhz", [60, 70, 80])
def test_line_in_time(example, firmware, mhz):
    """The line is up before the cycle that counts of every access, in the search and the scale."""
    cycles = simulator.Program(example).cycles(4 * simulator.FRAME)
    shown_from = (simulator.CTRL, simulator.DMA_ON, True)
    begun = next(at for at, c in enumerate(cycles) if c[:3] == shown_from)
    first = next(at for at, c in enumerate(cycles) if c[0] in simulator.POKEY_AT)
    notes = [
        at
        for at, c in enumerate(cycles)
        if c[2] and c[0] in simulator.POKEY_AT and at > begun
    ]
    assert len(notes) == 2 and all(
        at % simulator.FRAME >= simulator.BLANK for at in notes
    )
    for part in (
        cycles[first - 50 : first + 9000],
        cycles[notes[0] - 200 : notes[1] + 50],
    ):
        found = simulator.pokey_accesses(firmware, part, simulator.Timing(mhz))
        assert any(one.write for one in found)
        assert simulator.pokey_wait(found) < 0


@pytest.mark.parametrize("access", ["8d5f04", "ad5f04"], ids=["store", "load"])
@pytest.mark.parametrize("mhz", [60, 70, 80])
def test_plain_is_late(firmware, access, mhz):
    """With a plain store or load the line comes up only within the cycle that counts."""
    image = bytearray(program(1))
    code = bytes.fromhex(PLAIN.format(bank=1, access=access))
    at = simulator.HEADER + (cart.BANKS - 1) * cart.BANK_SIZE
    image[at : at + len(code)] = code
    cycles = simulator.Program(bytes(image)).cycles(3000)
    found = simulator.pokey_accesses(firmware, cycles, simulator.Timing(mhz))
    assert len(found) > 100 and {one.write for one in found} == {access[0] == "8"}
    wait = simulator.pokey_wait(found[:-1])
    assert math.isnan(wait) or wait > 0.25


def test_lost(firmware):
    """No times for a firmware that leaves its code, and none are needed without a POKEY."""
    released = (cart.TOOLS / "hbios_concerto_0.98.bin").read_bytes()
    cycles = simulator.Program(program(1)).cycles(15000)
    assert not simulator.pokey_accesses(firmware, cycles, simulator.Timing())
    mhz = next(
        mhz
        for mhz in (59, 66, 73.7, 77)
        if simulator.lost(released, cycles, simulator.Timing(mhz)) is not None
    )
    with pytest.raises(ValueError):
        simulator.pokey_edges(released, cycles, simulator.Timing(mhz))


def test_command(example, firmware, tmp_path, monkeypatch, capsys):
    """The command says when the line is up."""
    paths = tmp_path / "firmware.bin", tmp_path / "pokey.a78"
    for path, data in zip(paths, (firmware, example)):
        path.write_bytes(data)
    command = ["simulator", *map(str, paths), "--cycles", "5000", "--mhz", "70"]
    monkeypatch.setattr("sys.argv", command)
    simulator.main()
    assert "POKEY's line is up -" in capsys.readouterr().out
