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
