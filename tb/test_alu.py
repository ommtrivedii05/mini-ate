import random

import cocotb
from cocotb.triggers import Timer

import ref_model as m

EDGES = [0x00, 0x01, 0x7F, 0x80, 0xFF]


async def check(dut, op, a, b):
    dut.op.value, dut.a.value, dut.b.value = op, a, b
    await Timer(1, unit="ns")
    y, c = m.alu(op, a, b)
    got = (int(dut.y.value), int(dut.c_out.value))
    assert got == (y, c), (
        f"op={op:#x} a={a:#04x} b={b:#04x}: expected y={y:#04x} c={c}, "
        f"got y={got[0]:#04x} c={got[1]}")


@cocotb.test()
async def test_edge_values(dut):
    for op in m.ALU_OPS:
        for a in EDGES:
            for b in EDGES:
                await check(dut, op, a, b)


@cocotb.test()
async def test_carry_and_borrow(dut):
    await check(dut, m.ADD, 0xFF, 0x01)    # carry set, y = 0
    await check(dut, m.ADD, 0x7F, 0x01)    # no carry
    await check(dut, m.SUB, 0x00, 0x01)    # borrow set, y = 0xFF
    await check(dut, m.SUB, 0x05, 0x05)    # equal: no borrow
    await check(dut, m.SUB, 0x06, 0x05)    # no borrow


@cocotb.test()
async def test_shifts(dut):
    for a in (0x80, 0x01, 0x00, 0xFF):
        await check(dut, m.SHL, a, 0)
        await check(dut, m.SHR, a, 0)


@cocotb.test()
async def test_random(dut):
    rng = random.Random(1234)
    for _ in range(500):
        await check(dut, rng.choice(list(m.ALU_OPS)),
                    rng.randrange(256), rng.randrange(256))
