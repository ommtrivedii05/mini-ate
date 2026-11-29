import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge, FallingEdge


async def reset(dut):
    dut.en.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 2)
    dut.rst_n.value = 1


@cocotb.test()
async def test_counts(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await reset(dut)
    dut.en.value = 1
    for _ in range(10):
        await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)          # sample away from the active edge
    assert int(dut.q.value) == 10, f"expected 10, got {int(dut.q.value)}"


@cocotb.test()
async def test_hold_when_disabled(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await reset(dut)
    await ClockCycles(dut.clk, 5)
    await FallingEdge(dut.clk)
    assert int(dut.q.value) == 0, "counter moved while en=0"
