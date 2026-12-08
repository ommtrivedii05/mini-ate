import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

import ref_model as m


async def reset(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.go.value, dut.op.value, dut.addr.value, dut.din.value = 0, 0, 0, 0
    dut.se.value, dut.si.value = 0, 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 2)
    dut.rst_n.value = 1
    await FallingEdge(dut.clk)


async def run(dut, op, addr=0, din=0):
    """Issue one instruction from IDLE; return once the core is IDLE again."""
    dut.op.value, dut.addr.value, dut.din.value, dut.go.value = op, addr, din, 1
    await FallingEdge(dut.clk)         # after the edge that entered EXEC
    dut.go.value = 0                   # op/addr/din stay held through EXEC
    await FallingEdge(dut.clk)         # DONE
    assert int(dut.done.value) == 1
    await FallingEdge(dut.clk)         # back in IDLE
    dut.op.value = 0
    assert int(dut.busy.value) == 0


def check_state(dut, ref, what=""):
    got = (int(dut.acc.value), int(dut.z.value), int(dut.c.value))
    exp = (ref.acc, ref.z, ref.c)
    assert got == exp, f"{what}: expected acc/z/c={exp}, got {got}"


@cocotb.test()
async def test_reset_state(dut):
    await reset(dut)
    assert (int(dut.acc.value), int(dut.z.value), int(dut.c.value)) == (0, 1, 0)
    assert int(dut.busy.value) == 0 and int(dut.done.value) == 0


@cocotb.test()
async def test_timing(dut):
    await reset(dut)
    dut.op.value, dut.din.value, dut.go.value = m.LDI, 0x42, 1
    seen = []
    for _ in range(4):
        await FallingEdge(dut.clk)
        dut.go.value = 0
        seen.append((int(dut.busy.value), int(dut.done.value), int(dut.acc.value)))
    # EXEC edge writes acc: visible in DONE. 3 cycles total, busy then idle.
    assert seen == [(1, 0, 0x00), (1, 1, 0x42), (0, 0, 0x42), (0, 0, 0x42)], seen


@cocotb.test()
async def test_go_ignored_while_busy(dut):
    await reset(dut)
    dut.op.value, dut.din.value, dut.go.value = m.LDI, 0x11, 1
    await FallingEdge(dut.clk)         # EXEC, go still high
    await FallingEdge(dut.clk)         # DONE, go still high: must be ignored
    dut.go.value = 0
    await FallingEdge(dut.clk)         # IDLE
    await ClockCycles(dut.clk, 3)
    assert int(dut.busy.value) == 0, "second instruction was started"
    assert int(dut.acc.value) == 0x11


@cocotb.test()
async def test_ldi_flags(dut):
    await reset(dut)
    ref = m.Core()
    for v in (0x55, 0x00, 0xFF):
        await run(dut, m.LDI, din=v)
        ref.step(m.LDI, din=v)
        check_state(dut, ref, f"LDI {v:#x}")


@cocotb.test()
async def test_stm_ldm_roundtrip(dut):
    await reset(dut)
    ref = m.Core()
    for a in range(16):
        for op, kw in ((m.LDI, dict(din=0x10 + a)), (m.STM, dict(addr=a))):
            await run(dut, op, **kw)
            ref.step(op, **kw)
    await run(dut, m.LDI, din=0x00)
    ref.step(m.LDI, din=0)
    for a in range(16):
        await run(dut, m.LDM, addr=a)
        ref.step(m.LDM, addr=a)
        check_state(dut, ref, f"LDM {a}")
        assert int(dut.acc.value) == 0x10 + a


@cocotb.test()
async def test_stm_keeps_acc_and_flags(dut):
    await reset(dut)
    ref = m.Core()
    await run(dut, m.LDI, din=0x80)
    await run(dut, m.SHL)              # c=1, acc=0, z=1
    ref.step(m.LDI, din=0x80)
    ref.step(m.SHL)
    await run(dut, m.STM, addr=3)
    ref.step(m.STM, addr=3)
    check_state(dut, ref, "after STM")


@cocotb.test()
async def test_every_alu_op_end_to_end(dut):
    await reset(dut)
    for op in m.ALU_OPS:
        for a, b in ((0xFF, 0x01), (0x00, 0x00), (0x7F, 0x80), (0x05, 0x06)):
            ref = m.Core()
            await run(dut, m.LDI, din=b)
            await run(dut, m.STM, addr=7)
            await run(dut, m.LDI, din=a)
            ref.step(m.LDI, din=b)
            ref.step(m.STM, addr=7)
            ref.step(m.LDI, din=a)
            await run(dut, op, addr=7)
            ref.step(op, addr=7)
            check_state(dut, ref, f"op={op:#x} a={a:#x} b={b:#x}")


@cocotb.test()
async def test_reserved_ops_are_nop(dut):
    await reset(dut)
    ref = m.Core()
    await run(dut, m.LDI, din=0x3C)
    ref.step(m.LDI, din=0x3C)
    for op in (0x0, 0xC, 0xD, 0xE, 0xF):
        before = (int(dut.acc.value), int(dut.z.value), int(dut.c.value))
        await run(dut, op, addr=1, din=0xAA)
        assert (int(dut.acc.value), int(dut.z.value), int(dut.c.value)) == before, \
            f"op {op:#x} changed state"


@cocotb.test()
async def test_illegal_state_recovers(dut):
    await reset(dut)
    dut.state.value = 3
    await FallingEdge(dut.clk)         # edge takes 11 -> IDLE
    await FallingEdge(dut.clk)
    assert int(dut.busy.value) == 0 and int(dut.done.value) == 0
    await run(dut, m.LDI, din=0x21)    # still works afterwards
    assert int(dut.acc.value) == 0x21


@cocotb.test()
async def test_short_program(dut):
    """acc = 0x30; mem[1] = acc; acc = 0x12; acc += mem[1]; mem[2] = acc; reload."""
    await reset(dut)
    await run(dut, m.LDI, din=0x30)
    await run(dut, m.STM, addr=1)
    await run(dut, m.LDI, din=0x12)
    await run(dut, m.ADD, addr=1)
    await run(dut, m.STM, addr=2)
    await run(dut, m.LDI, din=0x00)
    await run(dut, m.LDM, addr=2)
    assert int(dut.acc.value) == 0x42
    assert int(dut.z.value) == 0 and int(dut.c.value) == 0


@cocotb.test()
async def test_random_program(dut):
    await reset(dut)
    rng = random.Random(7)
    ref = m.Core()
    written = set()
    for i in range(300):
        op = rng.choice([m.LDI, m.STM, m.NOP] + list(m.ALU_OPS) + [m.LDM])
        addr = rng.randrange(16)
        if op in (m.LDM, *m.ALU_OPS) and op not in (m.SHL, m.SHR, m.NOT) \
                and addr not in written:
            op = m.STM                 # never read an unwritten (X) address
        din = rng.randrange(256)
        if op == m.STM:
            written.add(addr)
        await run(dut, op, addr, din)
        ref.step(op, addr, din)
        check_state(dut, ref, f"step {i} op={op:#x}")
