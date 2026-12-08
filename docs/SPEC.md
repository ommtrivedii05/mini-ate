# Core Logic Specification (Week 2)

Status: **DRAFT v0.1**. Decisions marked **[OPEN]** need a call before RTL starts.

The core is the "chip" the rest of the project tests. It is deliberately small
(the FPGA has roughly 1K LUTs) and deliberately simple, so scan insertion,
fault simulation and ATPG in weeks 3-7 stay tractable. It must contain
combinational logic (ALU), sequential logic (accumulator, flags, FSM) and
memory (16x8 RAM).

## 1. Design rules

These exist so later DFT work does not require rewriting the core.

- One clock domain (`clk`). No gated or derived clocks.
- All state is flip-flops with a reset, except the RAM array.
- Reset is asynchronous, active-low (`rst_n`), matching `rtl/counter.v`.
- No latches, no tri-states, no combinational loops.
- All flip-flops are written as a single `always @(posedge clk or negedge rst_n)`
  style, so week 3 can swap them for scan flops mechanically.
- Inputs are sampled only while the FSM is in `IDLE` (see section 5), so the
  tester does not need to hold them stable afterwards.

## 2. Block diagram

```
          op[3:0] addr[3:0] din[7:0] go
             |       |        |      |
             v       v        v      v
        +---------------------------------+
        |              FSM                |--> busy, done
        |   IDLE -> EXEC -> DONE -> IDLE  |
        +---------------------------------+
           | ram_we | acc_we | flag_we
           v        v        v
   +---------+  +-------+  +--------+
   | RAM     |->|  ALU  |->|  ACC   |--> acc[7:0]
   | 16 x 8  |  |       |  | 8 flops|
   +---------+  +-------+  +--------+
       ^            |          |
       +---- acc ---+     +--------+
                          | Z , C  |--> z, c
                          +--------+
```

## 3. Ports (`module core`)

| Port      | Dir | Width | Description |
|-----------|-----|-------|-------------|
| `clk`     | in  | 1     | Clock |
| `rst_n`   | in  | 1     | Async reset, active low. Must stay high during scan. |
| `se`      | in  | 1     | Scan enable (week 3): 1 = shift, 0 = functional/capture |
| `si`      | in  | 1     | Scan in |
| `go`      | in  | 1     | Start an instruction. Ignored unless FSM is `IDLE`. |
| `op`      | in  | 4     | Opcode (section 4) |
| `addr`    | in  | 4     | RAM address |
| `din`     | in  | 8     | Immediate data for `LDI` |
| `acc`     | out | 8     | Accumulator |
| `z`       | out | 1     | Zero flag |
| `c`       | out | 1     | Carry / borrow / shifted-out flag |
| `busy`    | out | 1     | High while an instruction executes |
| `done`    | out | 1     | One-cycle pulse when an instruction finishes |
| `so`      | out | 1     | Scan out (week 3) |

Primary inputs: 17 (`go`, `op`, `addr`, `din`, `se`, `si`). Primary outputs: 13.
The count is large for the FPGA header, so the Shrike top level will multiplex
or serialize these. That is a week 4 problem and must not change this module.

## 4. Instruction set

`acc` is the only register. "mem" means `ram[addr]`.

| `op`  | Mnemonic | Operation                     | Z | C |
|-------|----------|-------------------------------|---|---|
| 0x0   | `NOP`    | no change                     | - | - |
| 0x1   | `LDI`    | `acc <= din`                  | Z | - |
| 0x2   | `LDM`    | `acc <= mem`                  | Z | - |
| 0x3   | `STM`    | `mem <= acc`                  | - | - |
| 0x4   | `ADD`    | `acc <= acc + mem`            | Z | carry out |
| 0x5   | `SUB`    | `acc <= acc - mem`            | Z | borrow (1 if `acc < mem`) |
| 0x6   | `AND`    | `acc <= acc & mem`            | Z | 0 |
| 0x7   | `OR`     | `acc <= acc \| mem`           | Z | 0 |
| 0x8   | `XOR`    | `acc <= acc ^ mem`            | Z | 0 |
| 0x9   | `SHL`    | `acc <= {acc[6:0], 1'b0}`     | Z | `acc[7]` before shift |
| 0xA   | `SHR`    | `acc <= {1'b0, acc[7:1]}`     | Z | `acc[0]` before shift |
| 0xB   | `NOT`    | `acc <= ~acc`                 | Z | 0 |
| 0xC-F | reserved | behave as `NOP`               | - | - |

Notes:
- `Z` is `1` when the new `acc` is zero. `-` means unchanged.
- `STM` does not touch `acc` or the flags.
- Reserved opcodes are defined as `NOP` so the ALU has no unspecified
  behaviour. This avoids X-propagation in the fault simulator.

## 5. FSM

Three states, 2-bit encoding. Instructions take 3 cycles from `go` to idle.

| State  | Code | Behaviour |
|--------|------|-----------|
| `IDLE` | 00   | `busy=0`. If `go`, go to `EXEC`. |
| `EXEC` | 01   | `busy=1`. Decode `op`, update `acc`/flags or write RAM. Go to `DONE`. |
| `DONE` | 10   | `busy=1`, `done=1`. Go to `IDLE`. |
| (illegal) | 11 | Go to `IDLE`. |

Timing:

```
clk    _/-\_/-\_/-\_/-\_/-\
go     ___/-----\__________     (sampled on the edge that leaves IDLE)
state  IDLE  EXEC  DONE  IDLE
busy   ___________/-----\___
done   ________________/-\__
acc    old   old   new   new    (new value visible after EXEC edge)
```

`op`, `addr` and `din` are used during `EXEC` only. **[OPEN]** The simplest
choice is to require the tester to hold them through `EXEC`. The alternative
is 16 extra instruction-register flops, which would enlarge the scan chain.
Default for v0.1: hold-through-`EXEC`, no instruction register.

State `11` is unreachable in normal operation. Faults that only affect it are
likely to show up as untestable in week 6. That is expected and should be
reported, not "fixed".

## 6. RAM

- 16 words x 8 bits, `ram[0..15]`.
- Write: synchronous, on `clk`, when `ram_we` (`STM` in `EXEC`).
- Read: asynchronous (combinational) on `addr`.
- Not reset. Contents are undefined until written, so tests must write before
  reading. **[OPEN]** Synthesis may map this to flops rather than block RAM,
  which is about 128 flops plus read mux. Check `yosys stat` early; if it does
  not fit, reduce depth first (8x8), not the DFT logic.
- Implemented as its own module (`ram16x8`) so MBIST (week 9) can add a test
  port without touching the core.
- The RAM array is **not** part of the scan chain. It is tested by MBIST.

## 7. State elements (scan chain preview)

Flip-flops that become the week 3 scan chain:

| Register   | Bits | Notes |
|------------|------|-------|
| `acc`      | 8    | |
| `z`, `c`   | 2    | |
| `state`    | 2    | |
| **Total**  | **12** | RAM excluded |

The chain order is fixed in week 3 and documented there. Bit positions in the
vector files depend on it.

## 8. Files

| File | Contents |
|------|----------|
| `rtl/alu.v`    | Combinational ALU: `a`, `b`, `alu_op` to `y`, `c_out` |
| `rtl/ram16x8.v`| RAM |
| `rtl/core.v`   | FSM, accumulator, flags, instantiates ALU and RAM |
| `tb/test_alu.py`  | Directed ALU tests (cocotb) |
| `tb/test_ram16x8.py` | RAM read/write tests |
| `tb/test_core.py` | Instruction-level and FSM tests |
| `tb/Makefile`     | Parameterize the top level so each test builds its own DUT |

`counter.v` and its tests stay as they are. The yosys netlist script will be
pointed at `core` once it exists.

## 9. Test plan

ALU (`test_alu.py`):
- Every opcode with directed vectors.
- Edge values for `ADD`/`SUB`: `0x00`, `0x01`, `0x7F`, `0x80`, `0xFF`.
- Carry and borrow flags in both polarities.
- `SHL`/`SHR` of `0x80`, `0x01`, `0x00`, `0xFF`.
- Randomized comparison against a Python reference model (a few hundred
  vectors, fixed seed).

RAM (`test_ram16x8.py`):
- Write then read every address.
- No cross-talk: write one address, check all others unchanged.
- Overwrite.

Core (`test_core.py`):
- Reset state: `acc=0`, `z`/`c` per reset values, FSM in `IDLE`, `busy=0`.
- Timing: `busy`/`done` waveform from section 5, 3 cycles per instruction.
- `go` ignored while busy.
- Each instruction end to end, including `STM` then `LDM` round trip.
- Reserved opcodes act as `NOP`.
- Illegal FSM state recovery (force state `11`, expect `IDLE`).
- A short program: load two values, add, store, reload, compare.

The same Python reference model is reused in week 3 (scan capture test) and
week 5 (expected responses), so keep it in a standalone module.

## 10. Reset values

`acc = 0x00`, `c = 0`, `z = 1` (consistent with `acc == 0`), `state = IDLE`.

## 11. Acceptance criteria

- `cd tb && make` passes for all test modules.
- No latches, no X on any output after reset and one `LDI`.
- `yosys stat` result recorded in `docs/` with LUT/cell counts, and
  confirmed to fit the FPGA with the vendor tool's utilization report.
- This spec and the RTL agree (update the spec if a decision changes).

## 12. Scan (week 3)

Status: implemented in `rtl/core.v`, tested by `tb/test_scan.py`.

**Chain.** One mux-D chain, 12 flops, order from `si`:

| Index | 0-7 | 8 | 9 | 10 | 11 |
|-------|-----|---|---|----|----|
| Flop  | `acc[0]`..`acc[7]` | `z` | `c` | `state[0]` | `state[1]` |

`so` is `state[1]` (index 11), so it is the first bit out. To load a vector
`V` (index 0 nearest `si`), shift `V[11]` first and `V[0]` last. The unloaded
vector comes out in the same reversed order. This order defines the bit
positions in every vector file from week 4 on.

**Protocol** (matches guide chapter 10): shift L=12 clocks with `se=1`; apply
primary inputs with `se=0`; one capture clock with `se=0`; shift out while the
next pattern shifts in. `rst_n` stays high throughout. Primary outputs
`busy` and `done` are functions of `state` and can be compared before capture.

**Rules the implementation follows:**
- `se=1` has priority over everything: every chain flop always loads, so
  `go`, `op` and the FSM cannot block shifting.
- The RAM write is gated with `!se`. Without this, shifting `state` through
  `EXEC` while `op=STM` would corrupt the RAM. `test_shifting_never_writes_ram`
  covers it (the test fails if the gate is removed).
- A capture clock executes the functional step from the loaded state, including a
  RAM write if `state=EXEC` and `op=STM`.

**Known limits (they matter for weeks 4-6):**
- The RAM is not scanned and its read data feeds the ALU. For ATPG and fault
  simulation it is an uncontrolled source. Patterns that read memory
  (`LDM`, `ADD`..`XOR` in `EXEC`) need a known RAM, or the expected response
  must mask the affected bits as `X`. The week 3 tests preload every address.
- The illegal state `11` can be scanned in. It is deliberately included in the
  random capture test and recovers to `IDLE`.
- `acc` has no reset-to-scan conflict because `rst_n` is held high, but an
  async reset still resets scan flops if it is asserted mid-test.

## 13. Open questions

1. Instruction register vs hold-through-`EXEC` (section 5).
2. RAM mapping and whether 16x8 fits (section 6).
3. Whether `z` should reset to 1 or 0. Spec says 1, so it matches `acc`.
4. Whether to add a `HALT`/`CLR` instruction. Left out to keep the ALU minimal.
