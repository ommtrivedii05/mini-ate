"""Python reference model of the core (docs/SPEC.md). Reused by later weeks."""

NOP, LDI, LDM, STM, ADD, SUB, AND, OR, XOR, SHL, SHR, NOT = range(12)
ALU_OPS = range(ADD, NOT + 1)


def alu(op, a, b):
    """Return (y, c) for an ALU opcode 0x4..0xB."""
    if op == ADD:
        s = a + b
        return s & 0xFF, s >> 8
    if op == SUB:
        return (a - b) & 0xFF, int(a < b)
    if op == AND:
        return a & b, 0
    if op == OR:
        return a | b, 0
    if op == XOR:
        return a ^ b, 0
    if op == SHL:
        return (a << 1) & 0xFF, a >> 7
    if op == SHR:
        return a >> 1, a & 1
    if op == NOT:
        return ~a & 0xFF, 0
    raise ValueError(f"not an ALU op: {op}")


class Core:
    def __init__(self):
        self.acc, self.z, self.c = 0, 1, 0
        self.ram = {}

    def step(self, op, addr=0, din=0):
        mem = self.ram.get(addr)
        if op == LDI:
            self.acc, self.z = din, int(din == 0)
        elif op == LDM:
            self.acc, self.z = mem, int(mem == 0)
        elif op == STM:
            self.ram[addr] = self.acc
        elif op in ALU_OPS:
            y, self.c = alu(op, self.acc, mem if mem is not None else 0)
            self.acc, self.z = y, int(y == 0)
        # NOP and reserved opcodes: no change


# ---- scan view (week 3) ----------------------------------------------------
# Chain order from scan_in: acc[0..7], z, c, state[0], state[1]. The vector
# below lists flop values in that order (index 0 = nearest scan_in). The flop
# at index 11 (state[1]) is the first bit to leave scan_out.
CHAIN_LEN = 12
IDLE, EXEC, DONE = 0, 1, 2


def to_vec(state, acc, z, c):
    bits = [(acc >> i) & 1 for i in range(8)] + [z, c, state & 1, state >> 1]
    return bits


def from_vec(v):
    acc = sum(b << i for i, b in enumerate(v[:8]))
    return v[10] | (v[11] << 1), acc, v[8], v[9]     # state, acc, z, c


def capture(vec, go, op, addr, din, ram):
    """One functional clock (se=0) from an arbitrary scan state.
    Returns the new vector. Mutates `ram` on STM."""
    state, acc, z, c = from_vec(vec)
    if state == IDLE:
        nstate = EXEC if go else IDLE
    elif state == EXEC:
        core = Core()
        core.acc, core.z, core.c, core.ram = acc, z, c, ram
        core.step(op, addr, din)
        acc, z, c = core.acc, core.z, core.c
        nstate = DONE
    else:                      # DONE and the illegal state 3
        nstate = IDLE
    return to_vec(nstate, acc, z, c)


def outputs(vec):
    """(busy, done) as seen on the primary outputs for a given state."""
    state = from_vec(vec)[0]
    return int(state != IDLE), int(state == DONE)
