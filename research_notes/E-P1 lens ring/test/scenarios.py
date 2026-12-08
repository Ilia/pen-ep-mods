"""The simulator script for harness.c: what the lens cells and settings do pass by pass, and the screen after each step.

Expected screens are written from the spec (12 lines of 26 columns, the formats in README.md), not read from ring.c:
`screen()` below formats them with Python's own hex and sign handling; the counters in every step are worked out by hand.
Used by test_ring.py and mutate_ring.py. `build()` -> (ops, screens, labels); `header()` -> the text of script.h.
"""
import json

# name -> (address, bytes): the cells the probe reads, and the ones stage 0 needs to own the plane
CELLS = {
    "c6": (0x601E75C6, 2), "a8": (0x601E75A8, 1), "a4": (0x601E75A4, 4), "gt": (0x601E9B36, 2), "js": (0x601E9B38, 2),
    "dr": (0x601E9B3A, 1), "lc": (0x601E9B40, 2), "e70": (0x6023EC70, 2), "e72": (0x6023EC72, 1), "e74": (0x6023EC74, 2),
    "e76": (0x6023EC76, 1), "tf0": (0x601F79A4, 1), "tf1": (0x601F79A5, 1), "tf2": (0x601F79A6, 1), "tf3": (0x601F79A7, 1),
    "lv": (0x601F79AD, 1), "mov": (0x6025D328, 4), "face": (0x60266769, 1), "shown": (0x6025B909, 1),
}
PRM = {"md": 0, "fc": 1, "am": 2, "peak": 3}          # slots of the fake getter (fake.S LOG+0x200 + 4 n)
STATE = 0xAF33D7C0                                     # struct st; offsets below
FIELD = {"last": 0, "md": 2, "fc": 4, "am": 6, "chg": 8, "n53": 10, "n51": 12, "nbusy": 14, "maxi": 16, "maxb": 18,
         "pass": 20, "dlast": 22, "sum": 24, "a8": 26, "valid": 27}
PLANE = 0xAEE20000
SHADOW_END = 0xAF33D938                                # first byte after the 312-B shadow
OPS = {"P8": 1, "P16": 2, "P32": 3, "PRM": 4, "RUN": 5, "SCR": 6, "E8": 7, "E16": 8, "E32": 9, "WIPE": 10, "LIVE": 11}


def sgn(v):
    return ("-" if v < 0 else "+") + f"{abs(v):04X}"


def screen(c):
    """The 12 expected lines, each padded to 26 columns, from a dict of the numbers shown."""
    lines = [
        f"MD {c['md']:04X} FC {c['fc']:04X} AM {c['am']:04X}",
        f"TF {c['tf0']:02X} {c['tf1']:02X} {c['tf2']:02X} {c['tf3']:02X} LV {c['lv']:02X}",
        f"C6 {c['c6']:04X} A8 {c['a8']:02X} LC {c['lc']:04X}",
        f"A4 {c['a4']:08X}",
        f"GT {c['gt']:04X} JS {c['js']:04X} DR {c['dr']:02X}",
        f"E70 {c['e70']:04X} E72 {c['e72']:02X}",
        f"E74 {c['e74']:04X} E76 {c['e76']:02X}",
        f"D {sgn(c['d'])} S {sgn(c['s'])}",
        f"MAX I {c['maxi']:04X} B {c['maxb']:04X}",
        f"CHG {c['chg']:04X} N53 {c['n53']:04X}",
        f"N51 {c['n51']:04X} NBUSY {c['nbusy']:04X}",
        f"PASS {c['pass']:04X}",
    ]
    assert all(len(x) <= 26 for x in lines)
    return [x.ljust(26) for x in lines]


class Script:
    def __init__(self):
        self.ops, self.screens, self.labels = [], [], []
        self.v = {k: 0 for k in CELLS} | {k: 0 for k in PRM}

    def op(self, t, a=0, b=0, label=""):
        self.ops.append((OPS[t], a, b))
        self.labels.append(label or f"{t} {a:#x} {b:#x}")

    def set(self, **kw):
        """Poke cells (CELLS names) and settings (PRM names)."""
        for k, val in kw.items():
            self.v[k] = val
            if k in PRM:
                self.op("PRM", PRM[k], val)
            else:
                a, n = CELLS[k]
                self.op({1: "P8", 2: "P16", 4: "P32"}[n], a, val, f"set {k}={val:#x}")

    def run(self, n=1):
        self.op("RUN", n, 0, f"run {n}")

    def state(self, field, val, size=2):
        self.op({1: "E8", 2: "E16", 4: "E32"}[size], STATE + FIELD[field], val, f"state {field} == {val:#x}")

    def mem(self, addr, val, label, size=1):
        self.op({1: "E8", 2: "E16", 4: "E32"}[size], addr, val, label)

    def see(self, label, **counters):
        """Expect the screen: cells as set so far, the counters given (default 0)."""
        c = {k: 0 for k in ("d", "s", "maxi", "maxb", "chg", "n53", "n51", "nbusy", "pass")} | self.v | counters
        self.screens.append(screen(c))
        self.op("SCR", len(self.screens) - 1, 0, f"screen: {label}")


def build():
    s = Script()
    s.op("LIVE", label="live view, plane free")
    s.op("P8", SHADOW_END, 0x55, "guard byte after the shadow")
    s.set(md=4, fc=0, am=0, c6=0x1234, a8=5, a4=0x89ABCDEF, gt=1, js=2, dr=1, lc=0x0F0F, e72=3, tf0=0x11, tf2=0x33, tf3=0x44, lv=1)

    # pass 1: stage 0 clears and draws, the probe paints everything; the first pass only takes the count
    s.run()
    s.see("first pass", **{"pass": 1})
    s.mem(0xAF339E00 + 0, 1, "stage 0 owns the plane")      # owned (s0.c, first .data byte)
    # pass 2: nothing changed but the pass counter: only its cells are repainted (a lit pixel in a blank cell survives)
    s.op("P8", PLANE + 51 * 320 + 245, 1, "pixel in an unchanged blank cell")
    s.run()
    s.mem(PLANE + 51 * 320 + 245, 1, "unchanged cell not repainted")
    s.op("P8", PLANE + 51 * 320 + 245, 0, "pixel off")
    s.see("second pass", **{"pass": 2})

    # ring turns while idle: +3, -1, -5; |d| > 1 counts as N53
    s.set(c6=0x1237); s.run()
    s.see("+3", d=3, s=3, maxi=3, chg=1, n53=1, **{"pass": 3})
    s.set(c6=0x1236); s.run()
    s.see("-1", d=-1, s=2, maxi=3, chg=2, n53=1, **{"pass": 4})
    s.set(c6=0x1231); s.run()
    s.see("-5", d=-5, s=-3, maxi=5, chg=3, n53=2, **{"pass": 5})
    # a flag change with the count still: N51 only
    s.set(a8=6); s.run()
    s.see("A8 changed", d=-5, s=-3, maxi=5, chg=3, n53=2, n51=1, **{"pass": 6})
    # both at once, +6: a new idle maximum
    s.set(a8=7, c6=0x1237); s.run()
    s.see("A8 and count", d=6, s=3, maxi=6, chg=4, n53=3, n51=2, **{"pass": 7})
    s.run()          # same values: nothing moves
    s.see("still", d=6, s=3, maxi=6, chg=4, n53=3, n51=2, **{"pass": 8})

    # busy: any of E70 (high byte too), E74 (high byte too), E76 counts as AF / release; E72 alone does not
    base = dict(maxi=6, n51=2)
    s.set(e74=0x0200, c6=0x1237 + 20); s.run()
    s.see("busy by E74, +20", d=20, s=23, maxb=20, chg=5, n53=4, nbusy=1, **base, **{"pass": 9})
    s.set(e74=0, e70=0x0100, c6=0x1237 + 18); s.run()
    s.see("busy by E70, -2", d=-2, s=21, maxb=20, chg=6, n53=5, nbusy=2, **base, **{"pass": 10})
    s.set(e70=0, e76=1, c6=0x1237 + 19); s.run()
    s.see("busy by E76, +1", d=1, s=22, maxb=20, chg=7, n53=5, nbusy=3, **base, **{"pass": 11})
    s.set(e76=0, e72=9, c6=0x1237 + 20); s.run()
    s.see("E72 is not busy, +1", d=1, s=23, maxb=20, chg=8, n53=5, nbusy=3, **base, **{"pass": 12})
    s.set(e72=0, e70=1, c6=0x1237 + 20 + 0x30); s.run()
    s.see("busy, +48: new AF maximum", d=0x30, s=0x47, maxb=0x30, chg=9, n53=6, nbusy=4, **base, **{"pass": 13})
    s.set(e70=0)

    # a new mode (setting 35) clears the counters (the pass count goes on) and takes the count again: no delta in that pass
    s.set(md=5, c6=0xFFFE); s.run()
    s.see("mode 5: reset", **{"pass": 14})
    s.set(c6=0x0002); s.run()
    s.see("wrap up +4", d=4, s=4, maxi=4, chg=1, n53=1, **{"pass": 15})
    s.set(c6=0xFFFE); s.run()
    s.see("wrap down -4", d=-4, s=0, maxi=4, chg=2, n53=2, **{"pass": 16})
    s.set(md=6, c6=0x0000); s.run()
    s.set(c6=0x8000); s.run()
    s.see("-32768", d=-0x8000, s=-0x8000, maxi=0x8000, chg=1, n53=1, **{"pass": 18})
    s.set(c6=0x0000); s.run()
    s.see("-32768 again: the sum wraps to 0", d=-0x8000, s=0, maxi=0x8000, chg=2, n53=2, **{"pass": 19})
    s.set(md=7, c6=0x0000); s.run()
    s.set(c6=0x7FFF); s.run()
    s.set(c6=0x8000); s.run()
    s.see("sum wraps through +32767 to -32768", d=1, s=-0x8000, maxi=0x7FFF, chg=2, n53=1, **{"pass": 22})

    # the focus mode alone, then S-AF+MF alone, clear the counters; the count that moves in that pass is not counted
    s.set(fc=1, c6=0x8100); s.run()
    s.see("focus mode 1: reset", **{"pass": 23})
    s.set(c6=0x8105); s.run()
    s.see("+5", d=5, s=5, maxi=5, chg=1, n53=1, **{"pass": 24})
    s.set(am=1, c6=0x8200); s.run()
    s.see("S-AF+MF 1: reset", **{"pass": 25})

    # not live view (time-out -1): no sample, no count, stage 0 yields to peaking; the gap is not a delta
    s.set(c6=0x8210); s.run()
    s.see("+16 first", d=16, s=16, maxi=16, chg=1, n53=1, **{"pass": 26})
    s.set(mov=0xFFFFFFFF, c6=0x9000); s.run()
    s.state("pass", 26)
    s.mem(0x60300000 + 60, 1, "peaking ran", 4)
    s.set(mov=60); s.run()
    s.see("back from the gap: no delta, plane redrawn", d=16, s=16, maxi=16, chg=1, n53=1, **{"pass": 27})
    s.mem(0x60300000, 2, "stage 0 cleared the plane again", 4)

    # MF with a PEAKING colour: stage 0 yields, peaking runs, the probe counts but does not draw
    s.set(tf1=1, peak=2, c6=0x9003); s.run()
    s.state("chg", 2); s.state("pass", 28)
    s.see("stale while peaking", d=16, s=16, maxi=16, chg=1, n53=1, c6=0x9000, tf1=0, **{"pass": 27})   # still the old screen
    s.mem(0x60300000 + 60, 2, "peaking ran again", 4)
    s.set(tf1=0); s.run()
    s.see("stage 0 owns it again: redrawn with the counted change", d=3, s=19, maxi=16, chg=2, n53=2, **{"pass": 29})

    # MF without a PEAKING colour: stage 0 draws; the MF byte of TakeFcs shows
    s.set(tf1=1, peak=0); s.run()
    s.see("MF, PEAKING off", d=3, s=19, maxi=16, chg=2, n53=2, **{"pass": 30})
    s.mem(SHADOW_END, 0x55, "nothing wrote past the shadow")
    return s


def header(s):
    lines = ["static const struct op script[] = {"]
    lines += [f"\t{{{t}, {a:#x}u, {b:#x}u}},  /* {lab} */" for (t, a, b), lab in zip(s.ops, s.labels)]
    lines += ["};", f"static const unsigned nscript = {len(s.ops)};", "static const char scr[][12][27] = {"]
    for sc in s.screens:
        lines.append("\t{" + ", ".join(json.dumps(x) for x in sc) + "},")
    lines.append("};")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    import sys
    sc = build()
    open(sys.argv[1], "w").write(header(sc))
