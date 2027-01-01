"""Runs the Concerto's own bus loop against a cartridge's bus cycles.

For SuperGame with RAM its ARM7 does not latch the bank: a loop raises the bank lines when it sees
$8000-$BFFF on the bus and drops them for all else. This finds when a fault in it loses the ARM.
"""

import argparse
import re
import struct
from collections import namedtuple
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

import capstone
import numpy as np
from jennings import MPU  # pylint: disable=no-name-in-module
from retrochipmap import atari7800
from tqdm import tqdm

HEADER, BANK = 128, 0x4000
CPU_CYCLE = 1e9 / (atari7800.NTSC_COLOUR_HZ // 2)
LISTS = 0x40F0
MSTAT, CTRL = atari7800.MSTAT, atari7800.CTRL
DMA_ON = atari7800.CTRL_DMA_ON | atari7800.CTRL_WIDE_CHARACTERS
INPUTS = atari7800.INPT4, atari7800.SWCHA, atari7800.SWCHB
# In CPU cycles from the first line shown: a frame, its vertical blank, the interrupts.
LINE, VIEW = 113.5, range(44, 236)
FRAME, BLANK, INTERRUPTS = (
    int(263 * LINE),
    int(243 * LINE),
    [int(line * LINE) for line in (237, 241)],
)

# The scheme for SuperGame with RAM at $4000: where the image has it, and where it runs.
SCHEME, SCHEME_SIZE, SCHEME_AT = 0x4F400, 0x1000, 0x40000000
ENTRY, PORTS = 0x40000370, 0x3FFFC000
PIN, SET, CLR, MASK = (PORTS + at for at in (0x14, 0x18, 0x1C, 0x10))
LINES, POKEY, MEMORY = 0x70, 1 << 7, 1 << 29
WRITE, IN_WINDOW = 1 << 30, 1 << 2
POKEY_AT = range(0x0450, 0x0460)
# An access to it in cycle ``cycle``, and when its line went up and down, in cycles from the start
# of that one. NaN if the line is not up when the cycle ends, or not down when the record does.
Access = namedtuple("Access", "cycle address write up down")

CONDITIONS = {
    "": lambda n, z, c: True,
    "eq": lambda n, z, c: z,
    "ne": lambda n, z, c: not z,
    "mi": lambda n, z, c: n,
    "pl": lambda n, z, c: not n,
}
REGISTERS = {f"r{i}": i for i in range(16)} | {"sb": 9, "sl": 10, "fp": 11}
REGISTERS |= {"ip": 12, "sp": 13, "lr": 14, "pc": 15}


@dataclass
class Timing:
    """The buses, in nanoseconds from the start of a CPU cycle, and the ARM's clock."""

    arm_mhz: float = 70.0
    address: float = 100.0
    read_data: float = 300.0
    write_data: float = 380.0
    gated: bool = True  # the write line falls only for writes to $8000 up


def load_loop(firmware):
    """``(code, words)``: the decoded instructions and the words of the scheme, by address."""
    image = firmware[SCHEME : SCHEME + SCHEME_SIZE]
    words = {
        SCHEME_AT + at: struct.unpack_from("<I", image, at)[0]
        for at in range(0, len(image) - 3, 4)
    }
    decoder = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    decoder.skipdata = True
    code = {}
    for one in decoder.disasm(image, SCHEME_AT):
        name, text = one.mnemonic, one.op_str
        match = re.fullmatch(
            r"(ldrb|ldr|strb|str|mov|mvn|cmp|tst|eors|orr|bic|and|lsl|b)(eq|ne|mi|pl)?",
            name,
        )
        if match:
            with suppress(KeyError, ValueError):  # data among the code
                condition = CONDITIONS[match[2] or ""]
                code[one.address] = (match[1], condition, operands(text))
    return code, words


def operands(text):
    """The operands: registers as ``("r", n, rotation)``, numbers as ``("n", value)``."""
    parts = [part.strip("[] ") for part in text.split(",")]
    found = []
    for part in parts:
        shift = re.fullmatch(r"(ror|lsl) #(\w+)", part)
        if shift:
            found[-1] = ("r", found[-1][1], (shift[1], int(shift[2], 0)))
        elif part.startswith("#"):
            value = int(part[1:], 0)
            if found and found[-1][0] == "n":
                value, turn = found.pop()[1], value
                value = (value >> turn | value << (32 - turn)) & 0xFFFFFFFF
            found.append(("n", value))
        else:
            found.append(("r", REGISTERS[part], None))
    return found


def ror(value, turn):
    """``value`` rotated right."""
    return (value >> turn | value << (32 - turn)) & 0xFFFFFFFF


class Loop:  # pylint: disable=too-many-instance-attributes
    """The firmware's loop, on a processor that has just its instructions."""

    def __init__(self, firmware, pins):
        self.code, self.words = load_loop(firmware)
        self.pins, self.time = pins, 0  # in ARM cycles
        self.regs = [0] * 16
        self.negative = self.zero = False
        self.mask, self.out = 0, MEMORY
        self.regs[5], self.regs[15] = PORTS, ENTRY

    def value(self, operand):
        """What an operand is."""
        if operand[0] == "n":
            return operand[1]
        value = self.regs[operand[1]]
        if operand[2]:
            kind, by = operand[2]
            value = ror(value, by) if kind == "ror" else value << by & 0xFFFFFFFF
        return value

    def write(self, at, value, size):
        """A store to the ports; a byte's lane is that of its address."""
        lane = at & 3
        at &= ~3
        value = (value & 0xFF) << 8 * lane if size == 1 else value
        touched = 0xFF << 8 * lane if size == 1 else 0xFFFFFFFF
        if at == MASK:
            self.mask = self.mask & ~touched | value
            return
        free = ~self.mask & touched & 0xFFFFFFFF
        if at == PIN:
            out = self.out & ~free | value & free
        elif at == SET:
            out = self.out | value & free
        else:
            out = self.out & ~(value & free)
        self.out = out & (LINES | POKEY | MEMORY)

    def read(self, at, size):
        """A load from the ports or the scheme's words."""
        if at & ~3 == PIN:
            word = (self.pins(self.time) | self.out) & ~self.mask & 0xFFFFFFFF
            return word >> 8 * (at & 3) & 0xFF if size == 1 else word
        return self.words[at]

    def step(self):
        """One instruction."""
        pc = self.regs[15]
        name, condition, args = self.code[pc]
        self.regs[15] = pc + 4
        if not condition(self.negative, self.zero, False):
            self.time += 1
            return
        if name == "b":
            self.time += 3
            self.regs[15] = args[0][1]
            return
        if name in ("ldr", "ldrb", "str", "strb"):
            self.transfer(name, args, pc)
            return
        self.time += 1
        self.compute(name, args)

    def transfer(self, name, args, pc):
        """A load or a store."""
        base = pc + 8 if args[1][1] == 15 else self.regs[args[1][1]]
        at = base + (self.value(args[2]) if len(args) > 2 else 0) & 0xFFFFFFFF
        size = 1 if name.endswith("b") else 4
        self.time += 1
        if name.startswith("str"):
            self.write(at, self.regs[args[0][1]], size)
            self.time += 1
            return
        self.regs[args[0][1]] = self.read(at, size)
        self.time += 4 if args[0][1] == 15 else 2

    def compute(self, name, args):
        """An instruction on registers."""
        last = self.value(args[-1])
        first = self.value(args[-2])
        if name in ("cmp", "tst", "eors"):
            result = {
                "cmp": first - last,
                "tst": first & last,
                "eors": first ^ last,
            }[name] & 0xFFFFFFFF
            self.negative, self.zero = bool(result >> 31), result == 0
            if name != "eors":
                return
        elif name == "mov":
            result = last
        else:
            result = {
                "orr": first | last,
                "bic": first & ~last,
                "and": first & last,
                "lsl": first << (last & 31),
                "mvn": ~last,
            }[name] & 0xFFFFFFFF
        self.regs[args[0][1]] = result


class Program:  # pylint: disable=too-few-public-methods
    """A cartridge on a bare CPU, as the reads and writes of each of its cycles."""

    def __init__(self, cart):
        rom = cart[HEADER:]
        self.banks = [list(rom[at : at + BANK]) for at in range(0, len(rom), BANK)]
        self.mpu, self.bank, self.into = MPU(), 0, 0
        memory = self.mpu.memory
        memory[0x8000:0xC000], memory[0xC000:0x10000] = self.banks[0], self.banks[-1]
        for at in INPUTS:
            memory[at] = 0xFF
        self.mpu.pc = memory[0xFFFC] | memory[0xFFFD] << 8

    def cycles(self, count):
        """``count`` cycles as ``(address, data, write, bank)``."""
        found, mpu = [], self.mpu
        with tqdm(total=count, unit="cycle", desc="6502") as progress:
            while len(found) < count:
                began = len(found)
                into = began % FRAME
                mpu.memory[MSTAT] = 0x80 * (into >= BLANK)
                due = any(self.into < at <= into for at in INTERRUPTS)
                line = int(into / LINE)
                if line != int(self.into / LINE) and line in VIEW:
                    self.draw(found, line)
                self.into = into
                if due and mpu.memory[CTRL] == DMA_ON:
                    self.interrupt(found)
                self.instruction(found)
                progress.update(len(found) - began)
        return found[:count]

    def draw(self, found, line):
        """MARIA's reads of a line, if it is on: a list, then graphics, from cartridge RAM."""
        memory = self.mpu.memory
        if memory[CTRL] == DMA_ON:
            line -= VIEW.start
            pixels = 0x4000 + (line // 48) * 0x800 + (7 - line % 8) * 256
            lists = [LISTS + by for by in range(6)]
            for at in lists + list(range(pixels, pixels + 30)):
                found.append((at, memory[at], False, self.bank))

    def interrupt(self, found):
        """An NMI, and its cycles."""
        mpu, memory = self.mpu, self.mpu.memory
        found += [(mpu.pc, memory[mpu.pc], False, self.bank)] * 2
        for value in (mpu.pc >> 8, mpu.pc & 255, mpu.p):
            at = 0x100 + mpu.sp
            memory[at] = value
            found.append((at, value, True, self.bank))
            mpu.sp = mpu.sp - 1 & 0xFF
        found += [(at, memory[at], False, self.bank) for at in (0xFFFA, 0xFFFB)]
        mpu.pc = memory[0xFFFA] | memory[0xFFFB] << 8

    def instruction(self, found):  # pylint: disable=too-many-locals
        """One instruction, and its cycles."""
        mpu, memory = self.mpu, self.mpu.memory
        pc, x, y, sp, before = mpu.pc, mpu.x, mpu.y, mpu.sp, mpu.processorCycles
        code = memory[pc]
        mode = mpu.instruct[code].__name__, mpu.disassemble[code][1]
        low, high = memory[pc + 1 & 0xFFFF], memory[pc + 2 & 0xFFFF]
        name = mpu.disassemble[code][0]
        plan = bus_plan(name, mode[1], (low, high), (x, y, sp), memory)
        reads = [(pc, False)] + plan(pc)
        old = [memory[at] for at, _ in reads]
        bank = self.bank
        if name in ("STA", "STX", "STY") and 0x8000 <= reads[-1][0] < 0xC000:
            value = {"STA": mpu.a, "STX": x, "STY": y}[name]
            mpu.pc = pc + 3 & 0xFFFF
            mpu.processorCycles += len(reads)
            self.bank = value & 7
            memory[0x8000:0xC000] = self.banks[self.bank]
            old[-1] = value
        else:
            mpu.step()
        took = mpu.processorCycles - before
        while len(reads) < took:
            reads.insert(-1 if len(reads) > 1 else 1, (reads[-1][0], False))
            old.insert(-1 if len(old) > 1 else 1, old[-1])
        for (at, write), was in zip(reads[:took], old[:took]):
            data = memory[at] if write and not 0x8000 <= at < 0xC000 else was
            found.append((at, data, write, bank))


def bus_plan(name, mode, operand, registers, memory):  # pylint: disable=too-many-locals
    """What gives an instruction's cycles after the fetch, as ``(address, write)``."""
    low, high = operand
    x, y, sp = registers
    word = low | high << 8
    store = name in ("STA", "STX", "STY")
    modify = name in ("INC", "DEC", "ASL", "LSR", "ROL", "ROR") and mode != "acc"
    stack = [0x100 + (sp + by & 0xFF) for by in range(-3, 4)]

    def access(at):
        if modify:
            return [(at, False), (at, True), (at, True)]
        return [(at, store)]

    def indexed(base, by):
        at = base + by & 0xFFFF
        wrong = base & 0xFF00 | at & 0xFF
        early = [(wrong, False)] if store or modify or wrong != at else []
        return early + access(at)

    def pointer(at):
        return memory[at & 0xFF] | memory[at + 1 & 0xFF] << 8

    def plan(pc):
        one, two = (pc + 1 & 0xFFFF, False), (pc + 2 & 0xFFFF, False)
        special = {
            "JSR": [one, (stack[3], False), (stack[3], True), (stack[2], True), two],
            "RTS": [one]
            + [(at, False) for at in stack[3:6]]
            + [(memory[stack[4]] | memory[stack[5]] << 8, False)],
            "PHA": [one, (stack[3], True)],
            "PHP": [one, (stack[3], True)],
            "PLA": [one, (stack[3], False), (stack[4], False)],
            "PLP": [one, (stack[3], False), (stack[4], False)],
        }
        if name in special:
            return special[name]
        if name == "JMP":
            where = [] if mode == "abs" else [(word, False), (word + 1, False)]
            return [one, two] + where
        return [one] + {
            "zpg": lambda: access(low),
            "zpx": lambda: [(low, False)] + access(low + x & 0xFF),
            "zpy": lambda: [(low, False)] + access(low + y & 0xFF),
            "abs": lambda: [two] + access(word),
            "abx": lambda: [two] + indexed(word, x),
            "aby": lambda: [two] + indexed(word, y),
            "iny": lambda: [(low, False), (low + 1 & 0xFF, False)]
            + indexed(pointer(low), y),
            "inx": lambda: [(low, False)]
            + [(low + x + by & 0xFF, False) for by in (0, 1)]
            + access(pointer(low + x)),
        }.get(mode, lambda: [])()

    return plan


def watch(cycles, timing):
    """What the ARM sees of the buses, by its own time."""
    scale = CPU_CYCLE * timing.arm_mhz / 1000
    ready = timing.address * timing.arm_mhz / 1000
    data_at = [t * timing.arm_mhz / 1000 for t in (timing.read_data, timing.write_data)]

    def lines(index):
        at, _, write, _ = cycles[index]
        written = write and (at >= 0x8000 or not timing.gated)
        return (
            (at >> 13 & 1)
            | (at >> 14 & 1) << 1
            | (at >> 15 & 1) << 2
            | (at & 0x1FFF) << 16
            | (0 if written else WRITE)
        )

    def sample(time):
        index = min(int(time / scale), len(cycles) - 1)
        into = time - index * scale
        word = lines(index if into >= ready else max(index - 1, 0))
        late = into < data_at[cycles[index][2]]
        return word | cycles[max(index - 1, 0) if late else index][1] << 8

    return sample


def running(firmware, cycles, timing):
    """``(loop, scale)``: the firmware's loop on the buses, and its cycles in one of the CPU's."""
    loop, sample = Loop(firmware, None), watch(cycles, timing)

    def pins(time):
        word = sample(time)
        return word ^ IN_WINDOW if loop.out & POKEY else word

    loop.pins = pins
    return loop, CPU_CYCLE * timing.arm_mhz / 1000


def lost(firmware, cycles, timing):
    """The CPU cycle at which the firmware jumps out of its own code, or None."""
    loop, scale = running(firmware, cycles, timing)
    end = len(cycles) * scale
    with tqdm(total=int(end), unit="cycle", desc="ARM", mininterval=1) as progress:
        while loop.time < end:
            before = loop.time
            for _ in range(500):
                if loop.regs[15] not in loop.code:
                    return int(loop.time / scale)
                loop.step()
            progress.update(loop.time - before)
    return None


def pokey_edges(firmware, cycles, timing):
    """``(ups, downs)``: when the firmware raises and drops POKEY's line, in CPU cycles.

    ValueError if the firmware is lost.
    """
    loop, scale = running(firmware, cycles, timing)
    up, found = 0, ([], [])
    with tqdm(total=len(cycles), unit="cycle", desc="POKEY", mininterval=1) as progress:
        while loop.time < len(cycles) * scale:
            if loop.regs[15] not in loop.code:
                raise ValueError(f"the firmware is lost at cycle {loop.time / scale}")
            loop.step()
            if (loop.out & POKEY) != up:
                up ^= POKEY
                found[0 if up else 1].append(loop.time / scale)
                progress.update(int(loop.time / scale) - progress.n)
    return tuple(np.array(times) for times in found)


def pokey_accesses(firmware, cycles, timing):
    """An ``Access`` for each of ``cycles`` that has one of POKEY's addresses."""
    found = [
        (at, *cycle[:3]) for at, cycle in enumerate(cycles) if cycle[0] in POKEY_AT
    ]
    if not found:
        return []
    ups, downs = (
        np.append(times, np.nan) for times in pokey_edges(firmware, cycles, timing)
    )
    begins = np.array([at for at, *_ in found])
    last = np.searchsorted(ups[:-1], begins + 1) - 1  # -1, which is NaN, for none
    down = downs[np.searchsorted(downs[:-1], np.nan_to_num(ups[last]))]
    held = ~(down < begins + 1)
    up, down = (np.where(held, times, np.nan) - begins for times in (ups[last], down))
    return [
        Access(at, address, write, *times)
        for (at, address, _, write), *times in zip(found, up.tolist(), down.tolist())
    ]


def pokey_wait(accesses):
    """How far into the cycle that counts, the last of a run at one address, the line comes up at
    the latest. NaN if it does not in one."""
    following = accesses[1:] + [None]
    return np.max(
        [
            one.up
            for one, after in zip(accesses, following)
            if after is None or after[:2] != (one.cycle + 1, one.address)
        ]
    )


def exposed(cycles):
    """The most cycles in a row at $4000-$7FFF or $C000 up with a bank that is not 0."""
    longest = run = 0
    for address, _, _, bank in cycles:
        run = run + 1 if bank and address & 0x4000 else 0
        longest = max(longest, run)
    return longest


def main():
    """Checks cartridges at some speeds of the ARM."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    parser.add_argument("firmware", type=Path)
    parser.add_argument("carts", nargs="+", type=Path)
    parser.add_argument("--cycles", type=int, default=100000)
    parser.add_argument("--mhz", type=float, nargs="+", default=[60, 70, 80])
    options = parser.parse_args()
    firmware = options.firmware.read_bytes()
    for name in options.carts:
        cycles = Program(name.read_bytes()).cycles(options.cycles)
        print(f"{name}: at most {exposed(cycles)} cycles exposed")
        for mhz in options.mhz:
            at = lost(firmware, cycles, Timing(mhz))
            print(f"  {mhz:g} MHz:", f"lost at cycle {at}" if at else "keeps going")
            found = [] if at else pokey_accesses(firmware, cycles, Timing(mhz))
            if found:
                print(
                    f"    POKEY's line is up {pokey_wait(found):.2f} into a cycle at the latest"
                )


if __name__ == "__main__":
    main()
