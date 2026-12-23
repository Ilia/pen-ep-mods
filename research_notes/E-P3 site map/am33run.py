"""A small AM33 interpreter for host tests of new stubs (#145, #142): the few instructions the stubs use, run from an objdump
listing. Memory is a dict {address: value}, one cell per address whatever the width; reads that miss it use the image."""
from __future__ import annotations

import re

M32 = 0xFFFFFFFF


def signed(v: int) -> int:
    v &= M32
    return v - (1 << 32) if v & 0x80000000 else v


CONDS = {"beq": lambda x, y: x == y, "bne": lambda x, y: x != y, "blt": lambda x, y: signed(x) < signed(y),
         "bgt": lambda x, y: signed(x) > signed(y), "ble": lambda x, y: signed(x) <= signed(y),
         "bge": lambda x, y: signed(x) >= signed(y), "bcs": lambda x, y: x < y, "bcc": lambda x, y: x >= y,
         "bhi": lambda x, y: x > y, "bls": lambda x, y: x <= y}


def split(arg: str) -> tuple[str, str]:
    """(source, destination) operands; a parenthesised operand may hold a comma."""
    if arg.endswith(")"):
        k = arg.rindex("(")
        return arg[:k].rstrip(","), arg[k:]
    s, _, d = arg.rpartition(",")
    return s, d


class Cpu:
    def __init__(self, dis, image, regs: dict[str, int], mem: dict[int, int], calls=None):
        """dis(address) -> (length, text); image: a Body; calls: {target: fn(cpu)} for calls handled by the test."""
        self.dis, self.image, self.r, self.mem, self.calls = dis, image, regs, mem, calls or {}
        self.flags = (0, 0)

    def val(self, s: str) -> int:
        return self.r[s] if s in self.r else int(s, 0) & M32

    def ea(self, s: str) -> int:
        return sum(self.val(q) for q in re.split(r"[(),]", s) if q) & M32

    def load(self, op: str, a: int) -> int:
        if a in self.mem:
            return self.mem[a]
        return {"mov": self.image.u32, "movhu": self.image.u16, "movbu": lambda x: self.image.at(x, 1)[0]}[op](a)

    def move(self, op: str, arg: str) -> None:
        s, d = split(arg)
        if d.startswith("("):
            self.mem[self.ea(d)] = self.val(s) & {"mov": M32, "movhu": 0xFFFF, "movbu": 0xFF}[op]
        else:
            self.r[d] = self.load(op, self.ea(s)) if s.startswith("(") else self.val(s)

    def alu(self, op: str, arg: str) -> None:
        s, d = split(arg) if "," in arg else ("", arg)
        x = self.r[d]
        if op == "cmp":
            self.flags = (x & M32, self.val(s))
            return
        self.r[d] = {"add": lambda: x + self.val(s), "clr": lambda: 0, "inc": lambda: x + 1, "inc4": lambda: x + 4,
                     "exthu": lambda: x & 0xFFFF, "extbu": lambda: x & 0xFF, "asl2": lambda: x << 2}[op]() & M32

    def run(self, pc: int, stop: set[int], limit: int = 2000) -> int:
        """Runs from pc until an address in stop, or a return; the address, or -1 for a return."""
        for _ in range(limit):
            if pc in stop:
                return pc
            n, t = self.dis(pc)
            op, _, arg = t.partition("\t")
            arg = re.sub(r"\s*<.*", "", arg)
            pc += n
            if op in ("mov", "movhu", "movbu"):
                self.move(op, arg)
            elif op in ("ret", "retf"):
                return -1
            elif op == "calls":
                self.calls[self.val(arg.strip("()"))](self)
            elif op == "call":
                to = int(arg.split(",")[0], 0)
                if to in self.calls:
                    self.calls[to](self)
                else:
                    assert self.run(to, set()) == -1
            elif op in ("jmp", "bra"):
                pc = int(arg, 0)
            elif op in CONDS:
                pc = int(arg, 0) if CONDS[op](*self.flags) else pc
            elif op != "nop":
                self.alu(op, arg)
        raise AssertionError("does not end")
