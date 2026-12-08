"""Week 3: scan chain tests (flush, load/unload, capture, RAM safety)."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, Timer

import ref_model as m

L = m.CHAIN_LEN


async def setup(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.go.value, dut.op.value, dut.addr.value, dut.din.value = 0, 0, 0, 0
    dut.se.value, dut.si.value = 0, 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 2)
    dut.rst_n.value = 1                # stays high for the whole scan test
    await FallingEdge(dut.clk)


async def shift_bits(dut, bits):
    """Shift raw bits in, with se=1. Returns the bits seen on scan_out."""
    dut.se.value = 1
    out = []
    for b in bits:
        out.append(int(dut.so.value))  # bit about to leave
        dut.si.value = b
        await FallingEdge(dut.clk)
    return out


async def scan(dut, vec):
    """Load `vec` (chain order) and return the previous contents, same order."""
    out = await shift_bits(dut, list(reversed(vec)))   # farthest flop goes in first
    return list(reversed(out))


def read_vec(dut):
    return m.to_vec(int(dut.state.value), int(dut.acc.value),
                    int(dut.z.value), int(dut.c.value))


async def func_op(dut, op, addr=0, din=0):
    """Functional instruction (se=0), as in test_core."""
    dut.se.value = 0
    dut.op.value, dut.addr.value, dut.din.value, dut.go.value = op, addr, din, 1
    await FallingEdge(dut.clk)
    dut.go.value = 0
    await ClockCycles(dut.clk, 2)
    await FallingEdge(dut.clk)
    dut.op.value = 0


async def preload_ram(dut, ram):
    for a in range(16):
        v = (0x35 * a + 0x11) & 0xFF
        await func_op(dut, m.LDI, din=v)
        await func_op(dut, m.STM, addr=a)
        ram[a] = v


@cocotb.test()
async def test_flush(dut):
    """A pattern with all four transitions comes out exactly L clocks later."""
    await setup(dut)
    pattern = ([0, 0, 1, 1] * 12)[:3 * L]
    out = await shift_bits(dut, pattern)
    for k in range(L, len(pattern)):
        assert out[k] == pattern[k - L], f"bit {k}: chain is not {L} flops long"
    # and the inverse pattern, to catch stuck-at-0 / stuck-at-1 chain bits
    pattern = [1 - b for b in pattern]
    out = await shift_bits(dut, pattern)
    for k in range(L, len(pattern)):
        assert out[k] == pattern[k - L]


@cocotb.test()
async def test_load_sets_every_flop(dut):
    """Bit i of the vector lands in the flop the spec says it does."""
    await setup(dut)
    for hot in range(L):
        vec = [int(i == hot) for i in range(L)]
        await scan(dut, vec)
        assert read_vec(dut) == vec, f"one-hot {hot}: got {read_vec(dut)}"
    await scan(dut, m.to_vec(2, 0xA5, 0, 1))
    assert (int(dut.state.value), int(dut.acc.value),
            int(dut.z.value), int(dut.c.value)) == (2, 0xA5, 0, 1)


@cocotb.test()
async def test_unload_matches_functional_state(dut):
    await setup(dut)
    await func_op(dut, m.LDI, din=0x96)
    await func_op(dut, m.SHL)                       # acc=0x2C, c=1, z=0
    expect = m.to_vec(0, 0x2C, 0, 1)
    assert read_vec(dut) == expect
    got = await scan(dut, [0] * L)
    assert got == expect, f"unloaded {got}, expected {expect}"


@cocotb.test()
async def test_capture_random_patterns(dut):
    await setup(dut)
    ram = {}
    await preload_ram(dut, ram)
    rng = random.Random(2024)
    prev = read_vec(dut)
    exp_out = prev
    for n in range(300):
        vec = [rng.randrange(2) for _ in range(L)]
        got = await scan(dut, vec)             # unload previous result
        assert got == exp_out, f"pattern {n}: unload {got}, expected {exp_out}"
        go, op = rng.randrange(2), rng.randrange(16)
        addr, din = rng.randrange(16), rng.randrange(256)
        dut.go.value, dut.op.value, dut.addr.value, dut.din.value = go, op, addr, din
        dut.se.value = 0
        await Timer(1, unit="ns")             # let the PIs settle
        busy, done = m.outputs(vec)
        assert (int(dut.busy.value), int(dut.done.value)) == (busy, done)
        exp_out = m.capture(vec, go, op, addr, din, ram)
        await FallingEdge(dut.clk)             # the capture clock
        dut.go.value = 0
    got = await scan(dut, [0] * L)
    assert got == exp_out


@cocotb.test()
async def test_shifting_never_writes_ram(dut):
    """op=STM held while the chain shifts through state=EXEC must not write."""
    await setup(dut)
    ram = {}
    await preload_ram(dut, ram)
    rng = random.Random(5)
    dut.op.value = m.STM
    for _ in range(60):
        dut.addr.value = rng.randrange(16)
        await scan(dut, [rng.randrange(2) for _ in range(L)])
    dut.op.value = 0
    dut.se.value = 0
    await scan(dut, m.to_vec(0, 0, 1, 0))      # known idle state
    dut.se.value = 0
    await FallingEdge(dut.clk)
    for a in range(16):
        await func_op(dut, m.LDM, addr=a)
        assert int(dut.acc.value) == ram[a], f"ram[{a}] corrupted by shifting"
