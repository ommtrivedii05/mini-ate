import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge


async def start(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.we.value, dut.addr.value, dut.din.value = 0, 0, 0
    await FallingEdge(dut.clk)


async def write(dut, addr, data):
    dut.we.value, dut.addr.value, dut.din.value = 1, addr, data
    await FallingEdge(dut.clk)
    dut.we.value = 0


async def read(dut, addr):
    dut.addr.value = addr
    await FallingEdge(dut.clk)
    return int(dut.dout.value)


@cocotb.test()
async def test_write_then_read_all(dut):
    await start(dut)
    for a in range(16):
        await write(dut, a, 0xA0 ^ (a * 7) & 0xFF)
    for a in range(16):
        assert await read(dut, a) == (0xA0 ^ (a * 7)) & 0xFF, f"addr {a}"


@cocotb.test()
async def test_no_crosstalk(dut):
    await start(dut)
    for a in range(16):
        await write(dut, a, 0x00)
    for target in range(16):
        await write(dut, target, 0xFF)
        for a in range(16):
            expect = 0xFF if a == target else 0x00
            assert await read(dut, a) == expect, f"wrote {target}, read {a}"
        await write(dut, target, 0x00)


@cocotb.test()
async def test_overwrite_and_we_low(dut):
    await start(dut)
    await write(dut, 5, 0x11)
    await write(dut, 5, 0x22)
    assert await read(dut, 5) == 0x22
    dut.din.value = 0x99               # we is low: must not write
    await FallingEdge(dut.clk)
    assert await read(dut, 5) == 0x22


@cocotb.test()
async def test_random(dut):
    await start(dut)
    rng = random.Random(99)
    shadow = {}
    for a in range(16):
        shadow[a] = rng.randrange(256)
        await write(dut, a, shadow[a])
    for _ in range(200):
        a = rng.randrange(16)
        if rng.random() < 0.5:
            shadow[a] = rng.randrange(256)
            await write(dut, a, shadow[a])
        else:
            assert await read(dut, a) == shadow[a]
