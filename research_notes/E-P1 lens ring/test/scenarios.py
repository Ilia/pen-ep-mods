"""The simulator script for harness.c: what the lens cells and settings do pass by pass, and the screen after each step.

Expected screens are written from the spec (12 lines of 26 columns, the formats in README.md), not read from ring.c:
`screen()` below formats them with Python's own hex and sign handling; the counters in every step are worked out by hand.
Used by test_build_ring.py, test_build_ring2.py and mutate_ring.py. `build()` -> (ops, screens, labels); `header()` -> the text of script.h.
`build(v2=True)` is the script of ringprobe2: the same first part (with the screen lines that ringprobe2 changes and MF + PEAKING drawn),
then the ring-on / ring-off scenarios.
`build(v3=True)` is the script of ringprobe3 (ring3.c): the same first part with the screen of ringprobe3 (SV instead of JS, three more rows), then the
mf_flg-by-mode scenarios (ring3_part).
"""
import json, subprocess
from pathlib import Path

# name -> (address, bytes): the cells the probe reads, and the ones stage 0 needs to own the plane
CELLS = {
    "c6": (0x601E75C6, 2), "a8": (0x601E75A8, 1), "a4": (0x601E75A4, 4), "gt": (0x601E9B36, 2), "js": (0x601E9B38, 2),
    "dr": (0x601E9B3A, 1), "lc": (0x601E9B40, 2), "e70": (0x6023EC70, 2), "e72": (0x6023EC72, 1), "e74": (0x6023EC74, 2),
    "e76": (0x6023EC76, 1), "tf0": (0x601F79A4, 1), "tf1": (0x601F79A5, 1), "tf2": (0x601F79A6, 1), "tf3": (0x601F79A7, 1),
    "lv": (0x601F79AD, 1), "mov": (0x6025D328, 4), "face": (0x60266769, 1), "shown": (0x6025B909, 1),
    "tf5": (0x601F79A9, 1), "tf6": (0x601F79AA, 1),     # TakeFcs +5 started, +6 ring-on sent (ringprobe2)
    "id": (0x601E9B52, 2), "c4": (0x601E75C4, 1),       # lens ID, lens record byte +32 (ringprobe3)
    "w8": (0x601E75AC, 4), "w12": (0x601E75B0, 4), "w16": (0x601E75B4, 4),          # lens record words +8 .. +28 (ringprobe3)
    "w20": (0x601E75B8, 4), "w24": (0x601E75BC, 4), "w28": (0x601E75C0, 4),
    "li0": (0x601E77C8, 1), "li1": (0x601E77C9, 1), "lk": (0x601E9B30, 2), "lk1": (0x601E9B32, 2),      # lens info bytes, lens link flags [0] (the gate of ringprobe5b) and [1] (shown only)
}
PRM = {"md": 0, "fc": 1, "am": 2, "peak": 3, "dir": 4}  # slots of the fake getter (fake.S LOG+0x200 + 4 n); dir = prm 0x8481 (ringprobe2)
STATE = 0xAF33D7C0                                     # struct st; offsets below
FIELD = {"last": 0, "md": 2, "fc": 4, "am": 6, "chg": 8, "n53": 10, "n51": 12, "nbusy": 14, "maxi": 16, "maxb": 18,
         "pass": 20, "dlast": 22, "sum": 24, "a8": 26, "valid": 27}
FIELD2 = FIELD | {"dw": 28, "done": 29, "non": 30, "noff": 31, "er": 32}      # ringprobe2's struct is 34 B, at 0xAF33D880
STATE2 = 0xAF33D880
FIELD3 = FIELD2 | {"val": 33}                          # ringprobe3's struct is 34 B, at 0xAF33DA00
STATE3 = 0xAF33DA00
FIELD5 = {"msg": 0, "w1": 4, "w2": 8, "tw": 12, "md": 16, "fc": 18, "am": 20, "pass": 22, "dw": 24, "pc": 26, "sm": 28, "rc": 30, "pl": 32, "pe": 34,
          "er": 36, "ps": 38, "ln": 40, "ak": 42, "n": 43, "mode": 44, "busy": 45, "got": 46}      # ringprobe5's struct (ring5.c), 48 B at 0xAF33D900
STATE5 = 0xAF33D900
PLANE = 0xAEE20000
ROWS5 = 12                                             # rows of ringprobe5 (ring5.c ROWS)
SHADOW_END = 0xAF33D938                                # first byte after the 312-B shadow (ringprobe: 0xAF33D800 + 312)
SHADOW_END2 = 0xAF33D9F8                               # ringprobe2: 0xAF33D8C0 + 312
SHADOW_END3 = 0xAF33DBC6                               # ringprobe3: 0xAF33DA40 + 15 * 26
SHADOW_END5 = 0xAF33D980 + ROWS5 * 26                   # ringprobe5: the shadow starts at 0xAF33D980
LOG = 0x60300000                                       # fake.S: LENS_N = LOG+0x300 calls of the lens command, LOG+0x30C its return code, LOG+0x340 + 4 n the calls
LENS_N, LENS_RC, LENS_LOG = LOG + 0x300, LOG + 0x30C, LOG + 0x340
OPS = {"P8": 1, "P16": 2, "P32": 3, "PRM": 4, "RUN": 5, "SCR": 6, "E8": 7, "E16": 8, "E32": 9, "WIPE": 10, "LIVE": 11, "REPLY": 12, "CB": 13}


def sgn(v):
    return ("-" if v < 0 else "+") + f"{abs(v):04X}"


def screen5(c):
    """ringprobe5's expected lines (README section 14), from a dict of the numbers shown"""
    lines = [
        f"MD {c['md']:04X} FC {c['fc']:04X} AM {c['am']:04X}",
        f"TF {c['tf0']:02X} {c['tf1']:02X} {c['tf2']:02X} {c['tf3']:02X} LV {c['lv']:02X}",
        f"C6 {c['c6']:04X} A8 {c['a8']:02X} LC {c['lc']:04X}",
        f"A4 {c['a4']:08X} T6 {c['tf6']:02X}",
        f"E70 {c['e70']:04X} E72 {c['e72']:02X}",
        f"E74 {c['e74']:04X} E76 {c['e76']:02X}",
        f"ID {c['id']:04X} C4 {c['c4']:02X} PASS {c['pass']:04X}",
        f"LI {c['li0']:02X} {c['li1']:02X} LK {c['lk']:02X} {c['lk1']:02X}",
        f"AK {c['ak']:02X} ER {c['er']:04X} N {c['n']:02X} LN {c['ln']:04X}",
        f"W1 {c['w1']:08X} W2 {c['w2']:08X}",
        f"TW {c['tw']:08X} RC {c['rc']:04X} PL {c['pl']:02X}",
        f"SM {c['sm']:04X} PS {c['ps']:04X} PE {c['pe']:02X}",
    ]
    assert all(len(x) <= 26 for x in lines)
    return [x.ljust(26) for x in lines]


def screen(c, v2=False, v3=False, v5=False):
    """The 12 (ringprobe3: 15, ringprobe5: see screen5) expected lines, each padded to 26 columns, from a dict of the numbers shown."""
    if v5:
        return screen5(c)
    lines = [
        f"MD {c['md']:04X} FC {c['fc']:04X} AM {c['am']:04X}",
        f"TF {c['tf0']:02X} {c['tf1']:02X} {c['tf2']:02X} {c['tf3']:02X} LV {c['lv']:02X}",
        f"C6 {c['c6']:04X} A8 {c['a8']:02X} LC {c['lc']:04X}",
        f"A4 {c['a4']:08X}" + (f" T5 {c['tf5']:02X} T6 {c['tf6']:02X}" if v2 else ""),
        f"GT {c['gt']:04X} DR {c['dr']:02X} SV {c['sv']:02X} ER {c['er'] & 15:X}" if v3 else
        f"GT {c['gt']:04X} JS {c['js']:04X} DR {c['dr']:02X}" + (f" ER {c['er'] & 15:X}" if v2 else ""),
        f"E70 {c['e70']:04X} E72 {c['e72']:02X}",
        f"E74 {c['e74']:04X} E76 {c['e76']:02X}",
        f"D {sgn(c['d'])} S {sgn(c['s'])}",
        f"MAX I {c['maxi']:04X} B {c['maxb']:04X}",
        f"CHG {c['chg']:04X} N53 {c['n53']:04X}",
        f"N51 {c['n51']:04X} NBUSY {c['nbusy']:04X}",
        f"PASS {c['pass']:04X}" + (f" ON {c['non']:02X} OFF {c['noff']:02X}" if v2 else ""),
    ]
    if v3:
        lines += [f"ID {c['id']:04X} C4 {c['c4']:02X}", " ".join(f"{c[k]:08X}" for k in ("w8", "w12", "w16")), " ".join(f"{c[k]:08X}" for k in ("w20", "w24", "w28"))]
    assert all(len(x) <= 26 for x in lines)
    return [x.ljust(26) for x in lines]


B5 = ("ak", "er", "n", "ln", "pl", "w1", "w2", "tw", "rc", "sm", "ps", "pe")       # the ask / poll cells of ringprobe5 (the model: the scenario sets them as the spec says)


class Script:
    def __init__(self, v2=False, v3=False, v5=False):
        self.v3, self.v5 = v3, v5
        self.v2 = v2 = v2 or v3 or v5
        self.ops, self.screens, self.labels = [], [], []
        self.v = {k: 0 for k in CELLS} | {k: 0 for k in PRM} | {k: 0 for k in B5}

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
        base, fields = (STATE5, FIELD5) if self.v5 else (STATE3, FIELD3) if self.v3 else (STATE2, FIELD2) if self.v2 else (STATE, FIELD)
        self.op({1: "E8", 2: "E16", 4: "E32"}[size], base + fields[field], val, f"state {field} == {val:#x}")

    def mem(self, addr, val, label, size=1):
        self.op({1: "E8", 2: "E16", 4: "E32"}[size], addr, val, label)

    def see(self, label, **counters):
        """Expect the screen: cells as set so far, the counters given (default 0)."""
        c = {k: 0 for k in ("d", "s", "maxi", "maxb", "chg", "n53", "n51", "nbusy", "pass", "er", "non", "noff", "sv")} | self.v | counters
        self.screens.append(screen(c, self.v2, self.v3, self.v5))
        self.op("SCR", len(self.screens) - 1, 0, f"screen: {label}")


def build(v2=False, v3=False, v5=False):
    s = Script(v2, v3, v5)
    v2 = s.v2
    end = SHADOW_END5 if v5 else SHADOW_END3 if v3 else SHADOW_END2 if v2 else SHADOW_END
    s.op("LIVE", label="live view, plane free")

    s.op("P8", end, 0x55, "guard byte after the shadow")
    s.set(md=4, fc=0, am=0, c6=0x1234, a8=5, a4=0x89ABCDEF, gt=1, js=2, dr=1, lc=0x0F0F, e72=3, tf0=0x11, tf2=0x33, tf3=0x44, lv=1)
    if v3 or v5:      # distinct values in every new cell: a wrong address or digit order shows
        s.set(id=0x601E, c4=0x9C, w8=0x08090A0B, w12=0x0C0D0E0F, w16=0x10111213, w20=0x14151617, w24=0x18191A1B, w28=0x1C1D1E1F)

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

    # MF with a PEAKING colour. ringprobe: stage 0 yields, peaking runs, the probe counts but does not draw.
    # ringprobe2: stage 0 owns the plane in MF whatever PEAKING is set to: drawn, and peaking does not run
    if v2:
        s.set(tf1=1, peak=2, c6=0x9003); s.run()
        s.see("MF with PEAKING set: drawn", d=3, s=19, maxi=16, chg=2, n53=2, **{"pass": 28})
        s.mem(0x60300000 + 60, 1, "peaking did not run", 4)
        s.set(tf1=0); s.run()
        s.see("MF off, PEAKING still set: drawn", d=3, s=19, maxi=16, chg=2, n53=2, **{"pass": 29})
    else:
        s.set(tf1=1, peak=2, c6=0x9003); s.run()
        s.state("chg", 2); s.state("pass", 28)
        s.see("stale while peaking", d=16, s=16, maxi=16, chg=1, n53=1, c6=0x9000, tf1=0, **{"pass": 27})   # still the old screen
        s.mem(0x60300000 + 60, 2, "peaking ran again", 4)
        s.set(tf1=0); s.run()
        s.see("stage 0 owns it again: redrawn with the counted change", d=3, s=19, maxi=16, chg=2, n53=2, **{"pass": 29})

    # MF without a PEAKING colour: stage 0 draws; the MF byte of TakeFcs shows
    s.set(tf1=1, peak=0); s.run()
    s.see("MF, PEAKING off", d=3, s=19, maxi=16, chg=2, n53=2, **{"pass": 30})
    s.mem(end, 0x55, "nothing wrote past the shadow")
    if v2:
        ring_on_off(s)
        s.mem(end, 0x55, "nothing wrote past the shadow, at the end")
    return s


DWELL = 12      # passes a settled S-AF state must hold before ringprobe2 sends (ring2.c DWELL)


def ring_on_off(s):
    """ringprobe2: when the stock ring-on / ring-off lens command is sent, with which packet, and when it must stay quiet.
    The fake lens command (fake.S) logs each call as cmd | direction byte << 16 | TakeFcs +6 at the call << 24.
    The TakeFcs cells are set by hand the way stock's mode_update / mode_end / MF start would leave them."""
    log, pn, acked = [], [30], {256: 0, 257: 0}          # the calls expected so far; the pass counter shown (30 after the first part, 38 after the gates); acked by cmd

    def go(k, live=True):
        s.run(k)
        pn[0] += k if live else 0

    def calls(why, *new):
        """the fake saw exactly the calls in log + new, and `new` read as given: (cmd, dir byte, +6 at the call)"""
        log.extend(new)
        for c in new:
            acked[c[0]] += 0 if s.v.get("rc") else 1
        s.mem(LENS_N, len(log), f"{why}: {len(log)} lens commands", 4)
        for k, (cmd, d, f) in enumerate(new, len(log) - len(new)):
            s.mem(LENS_LOG + 4 * k, cmd | d << 16 | f << 24, f"{why}: command {k} = {cmd} dir {d} flag {f}", 4)

    def tf6(v):                                          # what the code wrote to TakeFcs +6 (the model only; no poke)
        s.v["tf6"] = v
        s.mem(0x601F79AA, v, f"TakeFcs +6 == {v}")

    def entry(why, md=4):
        """a settled S-AF state in mode md after k passes: nothing before the dwell, the command in the pass after it"""
        go(DWELL - s.v3)                                 # ringprobe3 sends on the DWELLth pass, ringprobe2 on the pass after it
        calls(why + ", before the dwell is over")
        go(1)

    # --- stage 0's own gates (s0mf.c s0_tick): each one alone hands the plane to peaking (its stub runs) and makes stage 0 redraw it afterwards
    peak, clears = 1, 2
    s.mem(LOG + 4, 0x1F01, "the plane cleared is buffer 0x1F01", 4)
    s.mem(LOG + 8, 1, "... with colour 1", 4)
    s.mem(LOG + 24, 2, "the plane shown with kind 2", 4)
    s.mem(LOG + 28, 0x1F01, "... buffer 0x1F01", 4)
    for what, addr, good, bad, op in (("focus side not in live view", 0x601F79AD, 1, 0, "P8"), ("the face task owns the plane", 0x60266769, 1, 0, "P8"),
                                      ("not the LCD", LOG + 36, 0, 1, "P32"), ("the plane gate is shut", LOG + 32, 0, 1, "P32")):
        s.op(op, addr, bad, what); s.run(1); peak += 1
        s.mem(LOG + 60, peak, f"{what}: peaking ran", 4)
        s.op(op, addr, good, f"{what}: back"); s.run(1); clears += 1
        s.mem(LOG, clears, f"{what}: stage 0 redrew the plane", 4)
    pn[0] += 8
    (ring5_part if s.v5 else ring3_part if s.v3 else ring2_part)(s, go, calls, tf6, entry, pn, acked)


def ring2_part(s, go, calls, tf6, entry, pn, acked):
    """ringprobe2's scenarios: the direction byte goes out as it is, A and S want the ring on, M and P do not"""
    # --- A, S-AF, TakeFcs started, nothing sent yet: ring-on once, after the dwell
    s.set(mov=60, lv=1, tf5=1, tf6=0, tf1=0, tf2=0, e70=0, e72=0, e74=0, e76=0, md=4, fc=0, am=0, dir=1, c6=0xA000, peak=0)
    entry("A S-AF entered")
    calls("A S-AF entered", (256, 1, 1))                 # the flag is already 1 when the packet goes (stock order)
    tf6(1)
    s.state("non", 1, 1); s.state("done", 1, 1)
    s.see("ON sent once", non=acked[256], **{"pass": pn[0]})
    go(40)
    calls("repeated passes")
    s.set(md=5); go(10)
    calls("A -> S keeps the ring on")
    s.state("noff", 0, 1)
    # --- the counters tell a ring change (idle) from an AF change (E70 / E74 / E76 busy)
    s.set(c6=0xA005); go(1)
    s.see("a ring change while idle", d=5, s=5, maxi=5, chg=1, n53=1, non=acked[256], **{"pass": pn[0]})
    s.set(e74=1, c6=0xA00B); go(1)
    s.see("a change while AF is busy", d=6, s=11, maxi=5, maxb=6, chg=2, n53=2, nbusy=1, non=acked[256], **{"pass": pn[0]})
    s.set(e74=0); go(5)
    calls("busy / idle changes send nothing")
    # --- MF and S-AF+MF: stock's; never a command, and the ring-on stays (+6 stays 1)
    s.set(fc=1); go(30)
    s.set(tf1=1); go(30)
    calls("S-AF to MF (also before TakeFcs has caught up)")
    tf6(1)
    s.state("noff", 0, 1)
    # MF back to S-AF: nothing until TakeFcs's copy agrees; stock's mode_update then clears +6 and sends 257 itself
    s.set(fc=0); go(30)
    calls("MF to S-AF, TakeFcs copy not updated yet")
    s.set(tf1=0, tf6=0); entry("MF -> S-AF")
    calls("MF -> S-AF", (256, 1, 1))
    # --- leaving live view: stock's mode_end sent the off (+6 == 0): a new entry sends again; the menu (+6 still 1) does not
    s.set(mov=0xFFFFFFFF); go(3, False); s.set(mov=60); go(40)
    calls("back from the menu with the ring still on")
    s.set(mov=0xFFFFFFFF); s.set(tf6=0); go(2, False); s.set(mov=60, dir=0)
    entry("back from live view over, ring off")
    calls("back from live view over", (256, 0, 1))
    # stock clears +6 inside the state (mode_update to a non-MF, non-A mode...): the entry is done, nothing is repeated
    s.set(tf6=0); go(30)
    calls("+6 cleared by stock inside the state")
    # --- P with S-AF and +6 == 1: ring-off once; with +6 == 0: nothing
    s.set(tf6=1, md=3); go(1)                            # the state was settled already: the off needs no new dwell
    calls("A -> P", (257, 0, 0))
    tf6(0); s.state("noff", 1, 1)
    s.see("OFF sent once", non=acked[256], noff=acked[257], **{"pass": pn[0]})
    go(40)
    calls("P, repeated passes")
    s.set(md=4); entry("P -> A")
    calls("P -> A", (256, 0, 1))
    s.set(md=6); go(1)
    calls("A -> M", (257, 0, 0))
    # --- C-AF is stock's (its mode_update sends the 257 and clears +6); S-AF+MF is stock's
    tf6(0); go(2)
    s.set(md=4); entry("M -> A")
    calls("M -> A", (256, 0, 1))
    s.set(fc=2, tf1=2); go(30)
    calls("C-AF")
    tf6(1)
    s.set(tf6=0, fc=0); go(30)
    calls("C-AF -> S-AF, TakeFcs copy not updated yet")
    s.set(tf1=0); entry("C-AF -> S-AF")
    calls("C-AF -> S-AF", (256, 0, 1))
    s.set(am=1, tf2=1); go(30)
    calls("S-AF+MF")
    s.set(am=0, tf6=0); go(30)                           # TakeFcs's S-AF+MF copy (+2) not updated yet
    calls("S-AF+MF -> S-AF, TakeFcs copy not updated yet")
    s.set(tf2=0); entry("S-AF+MF -> S-AF")
    calls("S-AF+MF -> S-AF", (256, 0, 1))
    # --- a transient out of the state starts the dwell again and forgets the entry
    s.set(fc=1); go(1)
    s.set(fc=0, tf6=0); go(DWELL - 1)
    s.set(fc=1); go(1)
    s.set(fc=0); go(DWELL)
    calls("the dwell restarts after a transient")
    go(1)
    calls("the dwell restarts after a transient", (256, 0, 1))
    # --- AF or a release busy at the entry: wait for E70, E74 and E76 (E72 alone is not busy)
    s.set(fc=1); go(1)
    s.set(fc=0, tf6=0, e74=0x0100); go(30)
    s.set(e74=0, e70=0x0100); go(5)
    s.set(e70=0, e76=1); go(5)
    calls("AF / release busy")
    s.set(e76=0, e72=9); go(1)
    calls("idle again (E72 is not busy)", (256, 0, 1))
    s.set(e72=0)
    # --- TakeFcs not started, or not in live view: nothing; each starts a new dwell
    s.set(fc=1); go(1)
    s.set(fc=0, tf6=0, tf5=0); go(30)
    s.set(tf5=1); entry("TakeFcs started again")
    calls("TakeFcs started again", (256, 0, 1))
    s.set(fc=1); go(1)
    s.set(fc=0, tf6=0, lv=0); go(30)
    s.set(lv=1); entry("focus side in live view again")
    calls("focus side in live view again", (256, 0, 1))
    # --- the lens answers with an error: counted in ER, not in ON; the flag stays set; no second try
    s.set(fc=1); go(1)
    s.mem(0x601F79AA, 1, "+6 is 1 in MF (stock's)")
    s.set(fc=0, tf6=0); s.op("P32", LENS_RC, 0x2721, "the lens command fails"); s.v["rc"] = 0x2721
    entry("an error answer")
    calls("an error answer", (256, 0, 1))
    tf6(1)
    s.see("ER 1, ON as before", non=acked[256], noff=acked[257], er=1, **{"pass": pn[0]})
    go(30)
    calls("no second try after an error")
    s.op("P32", LENS_RC, 0, "the lens command works again"); s.v["rc"] = 0
    s.state("er", 1, 1)


def ring3_part(s, go, calls, tf6, entry, pn, acked):
    """ringprobe3's scenarios: mf_flg by mode (A: direction + 2, S: 0x80, M: 0xFF, P: ring off), a value change is off then on one pass later,
    the 12th pass sends, +6 is still 0 at the 256 (it is set after the send returns) and 0 at the 257, a mode change forgets the entry.
    The fake logs each command as cmd | byte 22 << 16 | TakeFcs +6 at the call << 24."""
    sv = [0]

    def val_is(v, why):
        sv[0] = v
        s.state("val", v, 1)

    def see(why, **kw):
        s.see(why, non=acked[256], noff=acked[257], sv=sv[0], **{"pass": pn[0]}, **kw)

    def off_then_on(why, byte, d):
        """the quiet passes of a new entry, then the 257 (the direction byte d, +6 cleared before it) and, one pass later, the 256 with `byte`"""
        go(DWELL - 1)
        calls(why + ", before the 12th pass")
        go(1)
        calls(why + ": off first", (257, d, 0))
        tf6(0); val_is(0, why)
        go(1)
        calls(why + ": then on", (256, byte, 0))
        tf6(1); val_is(byte, why)

    # --- A, S-AF, TakeFcs started, nothing sent yet: ring-on once, on the 12th pass, with direction + 2, and +6 still 0 at the call
    s.set(mov=60, lv=1, tf5=1, tf6=0, tf1=0, tf2=0, e70=0, e72=0, e74=0, e76=0, md=4, fc=0, am=0, dir=1, c6=0xA000, peak=0)
    entry("A S-AF entered")
    calls("A S-AF entered", (256, 3, 0))
    tf6(1)
    s.state("non", 1, 1); s.state("done", 1, 1); val_is(3, "A")
    see("ON sent once, SV 03")
    go(40)
    calls("repeated passes")
    s.state("dw", DWELL, 1)                              # the dwell counter stops at DWELL
    # --- A -> S with the ring on: another byte, so off first and on one pass later; the counters tell a ring change (idle) from an AF change (busy)
    s.set(md=5)
    off_then_on("A -> S", 0x80, 1)
    s.state("noff", 1, 1)
    see("S: SV 80")
    s.set(c6=0xA005); go(1)
    see("a ring change while idle", d=5, s=5, maxi=5, chg=1, n53=1)
    s.set(e74=1, c6=0xA00B); go(1)
    see("a change while AF is busy", d=6, s=11, maxi=5, maxb=6, chg=2, n53=2, nbusy=1)
    s.set(e74=0); go(5)
    calls("busy / idle changes send nothing")
    # --- S -> M: 0xFF; M -> P: off once, then quiet
    s.set(md=6)
    off_then_on("S -> M", 0xFF, 1)
    s.set(md=3); go(DWELL - 1)
    calls("M -> P, before the 12th pass")
    go(1)
    calls("M -> P", (257, 1, 0))
    tf6(0); val_is(0, "P"); s.state("noff", 3, 1)
    see("P: SV 00", chg=0)
    go(40)
    calls("P, repeated passes")
    # --- P -> A (direction 0: 2); stock cleared +6 on the A -> S change (the owner's bug): the on follows alone, with 0x80
    s.set(md=4, dir=0); entry("P -> A")
    calls("P -> A", (256, 2, 0))
    tf6(1); val_is(2, "A")
    s.set(md=5, tf6=0); entry("A -> S with +6 cleared by stock")
    calls("A -> S with +6 cleared by stock", (256, 0x80, 0))
    tf6(1); val_is(0x80, "S")
    # --- direction byte 0xFF: 1 (a byte), the 257 carries the byte itself; the menu and back with the same byte on sends nothing
    s.set(md=4, dir=0xFF)
    off_then_on("S -> A, direction 0xFF", 1, 0xFF)
    s.set(mov=0xFFFFFFFF); go(3, False); s.set(mov=60); go(40)
    calls("back from the menu with the ring still on")
    # --- live view over: stock's mode_end cleared +6: a new entry sends again; +6 cleared by stock inside the state: not repeated
    s.set(mov=0xFFFFFFFF); s.set(tf6=0); go(2, False); s.set(mov=60, dir=0)
    entry("back from live view over, ring off")
    calls("back from live view over", (256, 2, 0))
    tf6(1)
    s.set(tf6=0); go(30)
    calls("+6 cleared by stock inside the state")
    # --- MF, S-AF+MF and C-AF are stock's: never a command
    s.set(tf6=1, fc=1); go(30)
    s.set(tf1=1); go(30)
    calls("S-AF to MF (also before TakeFcs has caught up)")
    s.set(fc=0); go(30)
    calls("MF to S-AF, TakeFcs copy not updated yet")
    s.set(tf1=0, tf6=0); entry("MF -> S-AF")
    calls("MF -> S-AF", (256, 2, 0))
    tf6(1)
    s.set(fc=2, tf1=2); go(30)
    calls("C-AF")
    s.set(tf6=0, fc=0); go(30)
    calls("C-AF -> S-AF, TakeFcs copy not updated yet")
    s.set(tf1=0); entry("C-AF -> S-AF")
    calls("C-AF -> S-AF", (256, 2, 0))
    tf6(1)
    s.set(am=1, tf2=1); go(30)
    calls("S-AF+MF")
    s.set(am=0, tf6=0); go(30)
    calls("S-AF+MF -> S-AF, TakeFcs copy not updated yet")
    s.set(tf2=0); entry("S-AF+MF -> S-AF")
    calls("S-AF+MF -> S-AF", (256, 2, 0))
    tf6(1)
    # --- a transient out of the state starts the dwell again and forgets the entry
    s.set(fc=1); go(1)
    s.set(fc=0, tf6=0); go(DWELL - 1)
    s.set(fc=1); go(1)
    s.set(fc=0); go(DWELL - 1)
    calls("the dwell restarts after a transient")
    go(1)
    calls("the dwell restarts after a transient", (256, 2, 0))
    # --- AF or a release busy at the entry: wait for E70, E74 and E76 (E72 alone is not busy)
    s.set(fc=1); go(1)
    s.set(fc=0, tf6=0, e74=0x0100); go(30)
    s.set(e74=0, e70=0x0100); go(5)
    s.set(e70=0, e76=1); go(5)
    calls("AF / release busy")
    s.set(e76=0, e72=9); go(1)
    calls("idle again (E72 is not busy)", (256, 2, 0))
    s.set(e72=0)
    # --- TakeFcs not started, or not in live view: nothing; each starts a new dwell
    s.set(tf6=0, tf5=0); go(30)                          # (no change of mode / focus mode: only the gate itself forgets the entry)
    s.set(tf5=1); entry("TakeFcs started again")
    calls("TakeFcs started again", (256, 2, 0))
    s.set(tf6=0, lv=0); go(30)
    s.set(lv=1); entry("focus side in live view again")
    calls("focus side in live view again", (256, 2, 0))
    tf6(1)
    # --- the lens answers with an error: both commands of A -> S are counted in ER, not in ON / OFF; the flag and SV are set, no second try
    s.op("P32", LENS_RC, 0x2721, "the lens command fails"); s.v["rc"] = 0x2721
    s.set(md=5)
    off_then_on("an error answer, A -> S", 0x80, 0)
    s.state("er", 2, 1)
    see("ER 2, ON and OFF as before", er=2)
    go(30)
    calls("no second try after an error")
    s.op("P32", LENS_RC, 0, "the lens command works again"); s.v["rc"] = 0


DWELL5, POLL_GAP = 12, 24                                 # ring5.c DWELL / POLL_GAP


def scenarios_state():
    return STATE5


def ring5_part(s, go, calls, tf6, entry, pn, acked):
    """ringprobe5 (README section 14): only a lens that advertises private functions is asked (ID, info bytes, link 1); the ask goes out once on the 12th settled pass,
    the 0x51 poll only when the reply was received and its word 1 has bit 0, until one poll fails; the hook copies only the words the lens really sent; nothing else is
    ever sent. The fakes (fake5.S) log every pool allocation and every queued message, and run the REAL hook bytes at their real address with the dispatcher's
    neighbours faked. Expected values are written from the spec."""
    DWELL = DWELL5
    BUF, BUF2, MSG, L = 0x60320000, 0x60321000, 0x60310000, 0x60322000
    q = {"enq": 0, "alloc": 0}
    SIZE = {"msg": 4, "w1": 4, "w2": 4, "tw": 4, "ak": 1, "n": 1, "mode": 1, "busy": 1, "got": 1}      # the other state fields are 16 bit

    def see(why, **kw):
        s.see(why, **{"pass": pn[0]}, **kw)

    def cells(**kw):
        s.v.update(kw)

    def st(**kw):
        for f, val in kw.items():
            s.state(f, val, SIZE.get(f, 2))

    def put(addr, data, what):
        for i, b in enumerate(data):
            s.op("P8", addr + i, b, f"{what}: byte {i}")

    def counts(why):
        s.mem(LOG + 0x390, q["enq"], f"{why}: {q['enq']} messages queued", 4)
        s.mem(LOG + 0x380, q["alloc"], f"{why}: {q['alloc']} blocks from the pool", 4)

    def queued(why, mode, param, alloc=0):
        """exactly one more message in the queue, built the way stock builds it: {+8: 05 00, +10: 01, +12: mode, +14: param}, ctx 0, our callback"""
        k = q["enq"]
        q["enq"] += 1
        q["alloc"] += alloc
        counts(why)
        base = LOG + 0x3A0 + 32 * k
        s.mem(base, MSG, f"{why}: the message block", 4)
        s.mem(base + 4, 1, f"{why}: the callback is ask_cb", 4)
        s.mem(base + 8, 0x00010005, f"{why}: type 5, byte +10 = 1", 4)
        s.mem(base + 12, mode | param << 16, f"{why}: mode {mode:#x} param {param:#x}", 4)
        s.mem(base + 16, 0, f"{why}: ctx 0", 4)
        if alloc:
            s.mem(LOG + 0x384, 72, f"{why}: a 72-byte block", 4)
        st(got=0, busy=1, mode=mode)

    def reply(why, buf, mode, ln, status=0):
        """the dispatcher meets a reply of `ln` received bytes (L+20; the last one is the checksum)"""
        s.op("P16", L + 20, ln, f"{why}: {ln} bytes received")
        s.op("REPLY", buf, mode, f"{why}: the dispatcher meets mode {mode:#x}")
        s.mem(LOG + 0x3F4, status, f"{why}: the dispatcher's status is {status:#x}", 4)

    def done(why, status):
        s.op("CB", MSG, status, f"{why}: the completion callback with status {status:#x}")

    def power_on(why):
        """a power cycle: the state is the image's zeros again, the fakes' logs are cleared"""
        for off in range(0, 48, 4):
            s.op("P32", scenarios_state() + off, 0, f"{why}: state word {off}")
        for a in (0x380, 0x384, 0x388, 0x390):
            s.op("P32", LOG + a, 0, f"{why}: fake log {a:#x}")
        q.update(enq=0, alloc=0)
        pn[0] = 0                                        # the pass counter starts again
        cells(ak=0, er=0, n=0, ln=0, pl=0, w1=0, w2=0, tw=0, rc=0, sm=0, ps=0, pe=0)

    def ask(why, md):
        """a new power-on in mode md: the ask goes out on the 12th settled pass"""
        power_on(why)
        s.set(md=md); go(DWELL)
        queued(why + ": the ask", 0x50, 0, alloc=1)
        cells(ak=1)

    base = dict(mov=60, lv=1, tf5=1, tf6=0, tf1=0, tf2=0, e70=0, e72=0, e74=0, e76=0, md=4, fc=0, am=0, c6=0xA000, a8=5, peak=0, a4=0x0000E040,
                id=0x110A, li0=0, li1=0, lk=1, lk1=0)
    s.set(**base)
    s.mem(LENS_N, 0, "no lens command so far", 4)
    s.mem(LOG + 0x380, 0, "no pool block so far", 4)
    go(DWELL - 1)
    counts("11 settled passes: nothing")

    # --- each guard restarts the dwell: after it clears, 11 quiet passes, the 12th sends. (E72 alone is not a guard.)
    for what, bad, good in (("E70 busy", dict(e70=0x0100), dict(e70=0)), ("E74 busy", dict(e74=0x0100), dict(e74=0)), ("E76 busy", dict(e76=1), dict(e76=0)),
                            ("ring on (TakeFcs +6)", dict(tf6=1), dict(tf6=0)), ("TakeFcs not in live view", dict(lv=0), dict(lv=1))):
        s.set(**bad); go(1)
        counts(what + ": blocked")
        s.set(**good); go(DWELL - 1)
        counts(what + ": cleared, the dwell starts again")
    s.set(mov=0xFFFFFFFF); go(1, False)
    s.set(mov=60); go(DWELL - 1)
    counts("outside live view: the dwell starts again")
    for what, change, back in (("mode", dict(md=5), dict(md=4)), ("focus mode", dict(fc=1), dict(fc=0)), ("S-AF+MF", dict(am=1), dict(am=0))):
        s.set(**change); go(1)
        s.set(**back); go(DWELL - 1)
        counts(what + " changed and changed back: the dwell starts again")

    # --- the gate: the dwell is over, but a lens that does not advertise private functions is never asked. One condition false at a time.
    good = {}
    for what, bad, back in (("lens ID 0x1109, below 0x110A", dict(id=0x1109), dict(id=0x110A)), ("info byte 0 is not 0", dict(li0=1), dict(li0=0)),
                            ("info byte 1 is not 0", dict(li1=1), dict(li1=0)), ("link flag 0 down", dict(lk=0), dict(lk=1)), ("link flag 0 is 2, not 1", dict(lk=2), dict(lk=1)),
                            ("link flag 0 down, flag 1 up", dict(lk=0, lk1=1), dict(lk=1, lk1=0))):
        s.set(**good); s.set(**bad); go(2)               # (no pass between the two: never all conditions true)
        counts(what + ": no ask")
        see(what + ": the gate cells on the screen")
        good = back
    st(ak=0, busy=0, msg=0)

    # --- the lens advertises them (ID exactly 0x110A): the ask, once, through a fresh 72-byte pool block; E72 busy-looking does not matter
    for o in range(0, 16, 4):
        s.op("P32", MSG + o, 0xDEADBEEF, f"the pool block is not zeroed: word {o}")
    s.set(e72=9, **good); go(1)
    queued("the ask", 0x50, 0, alloc=1)
    cells(ak=1)
    st(ak=1, msg=MSG)
    see("ask sent: AK 01")
    go(60)
    counts("still in flight: no second message")
    st(dw=DWELL)                                         # the dwell counter stops at 12
    # a reply for another mode goes the stock way (the dispatcher's default); the hook copies nothing
    put(BUF, [2, 1, 0, 0, 0, 0xD4, 0xC3, 0xB2, 0xA1], "ask reply")
    for m in (0x4D, 0x4F, 0x52, 0x45, 0x00):
        reply(f"mode {m:#x}", BUF, m, 10, 0x0DEF)
    st(n=0, w1=0, w2=0, got=0, ln=0)
    # the reply of the ask, cut short: only what was received is read (count 2, word 1 = 1, word 2 = 0xA1B2C3D4 are in the buffer; the last received byte is the checksum)
    for ln, n, w1, w2 in ((0, 0, 0, 0), (1, 0, 0, 0), (2, 2, 0, 0), (5, 2, 0, 0), (6, 2, 1, 0), (9, 2, 1, 0), (10, 2, 1, 0xA1B2C3D4)):
        reply(f"the ask, {ln} bytes", BUF, 0x50, ln)
        st(n=n, w1=w1, w2=w2, ln=ln, got=1, ak=1, busy=1)
    # a count of 1 has no word 2, a count of 0 no word 1, whatever the buffer holds
    put(BUF, [1], "count 1")
    reply("the ask, count 1", BUF, 0x50, 10)
    st(n=1, w1=1, w2=0)
    put(BUF, [0], "count 0")
    reply("the ask, count 0", BUF, 0x50, 10)
    st(n=0, w1=0, w2=0)
    # the whole reply: count 2, word 1 = 1 (ring-count capable), word 2 unaligned in the buffer (bytes 5-8), then the callback
    put(BUF, [2], "count 2")
    reply("the ask", BUF, 0x50, 10)
    cells(n=2, w1=1, w2=0xA1B2C3D4, ln=10)
    st(n=2, w1=1, w2=0xA1B2C3D4, ak=1, busy=1)
    done("the ask", 0)
    cells(ak=2, er=0)
    st(ak=2, er=0, busy=0)
    go(1)
    see("ask answered: AK 02, N 02, LN 000A, W1 / W2")

    # --- the poll: every 24th settled pass since the answer, same message block, {51 00, 00 06}
    go(21)                                               # 1 + 21 passes since the answer: 22 of 24
    counts("the poll is not due")
    go(1)
    counts("23 of 24")
    go(1)
    queued("poll 1", 0x51, 0x0600)
    # its reply, cut short: tail word 1 (bytes 30-33) needs 35 received bytes, the count behind 2 words (bytes 38-39) needs 41
    put(BUF2 + 30, [3, 0, 0, 0, 0xFF, 0xFF, 0xFF, 0xFF, 7, 0], "poll 1 tail")
    for ln, tw in ((0, 0), (34, 0), (35, 3), (40, 3)):
        reply(f"poll 1, {ln} bytes", BUF2, 0x51, ln)
        st(tw=tw, rc=0, sm=0, ln=ln, got=1)
    reply("poll 1", BUF2, 0x51, 41)
    cells(tw=3, rc=7, sm=7, ln=41)
    st(tw=3, rc=7, sm=7, pl=0)
    done("poll 1", 0)
    cells(pl=1, ps=0)
    st(pl=1, ps=0, busy=0)
    go(1)
    see("poll 1 answered: RC 0007, SM 0007, PL 01")
    # poll 2: the gate holds for polls too (link flag 0 down on the pass it is due, flag 1 up: it waits, and the wait does not count; then both up); the count 0xFFFF, the 16-bit sum wraps
    go(22)
    counts("poll 2 not due")
    s.set(lk=0, lk1=1); go(3)
    counts("link flag 0 down: poll 2 waits")
    see("the link flags on the screen: LK 00 01")
    s.set(lk=1); go(1)
    queued("poll 2", 0x51, 0x0600)
    put(BUF2 + 38, [0xFF, 0xFF], "poll 2 count")
    reply("poll 2", BUF2, 0x51, 41)
    cells(rc=0xFFFF, sm=6)
    done("poll 2", 0)
    cells(pl=2)
    go(1)
    see("poll 2: RC FFFF, SM wraps to 0006, PL 02")
    st(rc=0xFFFF, sm=6, pl=2)
    # poll 3: an AF-busy pass restarts the dwell and the poll waits for it: due at pass 24, blocked at 22, then 11 quiet passes, then pass 23 and 24.
    # Its tail word 1 has no bit 0: the count is not taken
    go(21)
    counts("poll 3 not due")
    s.set(e74=0x0100); go(1)
    counts("poll 3 blocked by E74")
    s.set(e74=0); go(DWELL - 1)
    counts("poll 3 waits for the dwell")
    go(1)
    counts("the dwell is over: pass 23 of 24")
    go(1)
    queued("poll 3", 0x51, 0x0600)
    put(BUF2 + 30, [2, 0, 0, 0], "poll 3 tail word 1")
    put(BUF2 + 38, [9, 0], "poll 3 count")
    reply("poll 3", BUF2, 0x51, 41)
    cells(tw=2)
    st(tw=2, rc=0xFFFF, sm=6)
    done("poll 3", 0)
    cells(pl=3)
    go(1)
    see("poll 3: TW 2, no count, PL 03")
    st(pl=3, ps=0, busy=0, pc=1)
    # poll 4 is answered, but the callback reports a failure (0x6C05): PE 01, PS 6C05, PL unchanged, and it was the last poll
    go(22); go(1)
    queued("poll 4", 0x51, 0x0600)
    reply("poll 4", BUF2, 0x51, 41)
    done("poll 4", 0x00016C05)                           # the code is the low 16 bits
    cells(pe=1, ps=0x6C05)
    go(1)
    see("poll 4 failed: PE 01, PS 6C05")
    st(pe=1, ps=0x6C05, pl=3, busy=0)
    go(150)
    counts("no poll after a failed one")

    # --- power cycle 2: count 1, word 1 = 1 in 6 bytes; the poll completes with status 0 but no reply ever reached the hook: a failure, and the last poll
    ask("power cycle 2", 5)
    put(BUF, [1, 1, 0, 0, 0], "ask reply 2")
    reply("the ask, count 1", BUF, 0x50, 6)
    done("the ask, count 1", 0)
    cells(ak=2, n=1, w1=1, w2=0, ln=6)
    go(24)
    queued("the poll", 0x51, 0x0600)
    done("the poll, no reply", 0)
    cells(pe=1, ps=0)
    go(1)
    see("a poll completed without a reply: PE 01, PL 00")
    st(pe=1, pl=0, ps=0, busy=0)
    go(150)
    counts("no poll after it")

    # --- power cycle 3: word 1 without bit 0 (2): the ask is answered, no poll ever
    ask("power cycle 3", 6)
    put(BUF, [1, 2, 0, 0, 0], "ask reply 3")
    reply("the ask, word 1 = 2", BUF, 0x50, 6)
    done("the ask, word 1 = 2", 0)
    cells(ak=2, n=1, w1=2, w2=0, ln=6)
    go(1)
    see("no ring counter in this lens: AK 02, W1 00000002")
    go(150)
    counts("no 0x51 poll without bit 0")

    # --- power cycle 4: word 1 bit 0 is in the buffer but was not received (5 bytes): not read, no poll
    ask("power cycle 4", 4)
    put(BUF, [1, 1, 0, 0, 0], "ask reply 4")
    reply("the ask, 5 bytes", BUF, 0x50, 5)
    done("the ask, 5 bytes", 0)
    cells(ak=2, n=1, w1=0, w2=0, ln=5)
    go(1)
    see("a short reply: AK 02, N 01, LN 0005, W1 0")
    go(150)
    counts("no poll on bytes the lens did not send")

    # --- power cycle 5: the message completes with status 0 and no reply (stock does so with no lens link): AK 04, not "answered", no poll
    ask("power cycle 5", 5)
    done("the ask, no reply", 0x00010000)                # status 0 in its low 16 bits
    cells(ak=4)
    go(1)
    see("completed without a reply: AK 04")
    st(ak=4, er=0, busy=0, got=0)
    go(150)
    counts("no poll, no second ask")

    # --- power cycle 6: the callback reports an error: AK 03, the whole status shown, no retry, no poll
    ask("power cycle 6", 6)
    done("the ask fails", 0x6402)
    cells(ak=3, er=0x6402)
    go(1)
    see("ask failed: AK 03, ER 6402")
    go(150)
    counts("no retry after an error")

    # --- power cycle 7: the pool has no block: AK 03, ER 00FF, nothing queued, no retry
    power_on("power cycle 7")
    s.op("P32", LOG + 0x388, 1, "the pool is empty")
    s.set(md=4); go(DWELL)
    q["alloc"] = 1
    s.mem(LOG + 0x380, 1, "one pool request", 4)
    s.mem(LOG + 0x390, 0, "nothing queued", 4)
    cells(ak=3, er=0xFF)
    go(1)
    see("no block: AK 03, ER 00FF")
    st(msg=0, ak=3, er=0xFF)
    go(150)
    s.mem(LOG + 0x380, 1, "no second request after the failure", 4)
    s.mem(LOG + 0x390, 0, "still nothing queued", 4)
    s.op("P32", LOG + 0x388, 0, "the pool works again")
    # --- the ring-on / ring-off command was never sent and TakeFcs +6 was never written
    s.mem(LENS_N, 0, "no lens command, ever", 4)
    s.mem(0x601F79AA, 0, "TakeFcs +6 untouched")


def header(s):
    lines = ["static const struct op script[] = {"]
    lines += [f"\t{{{t}, {a:#x}u, {b:#x}u}},  /* {lab} */" for (t, a, b), lab in zip(s.ops, s.labels)]
    rows = len(s.screens[0]) if s.screens else 12
    lines += ["};", f"static const unsigned nscript = {len(s.ops)};", f"#define SROWS {rows}", f"static const char scr[][{rows}][27] = {{"]
    for sc in s.screens:
        lines.append("\t{" + ", ".join(json.dumps(x) for x in sc) + "},")
    lines.append("};")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    import sys
    sc = build()
    open(sys.argv[1], "w").write(header(sc))


def run(scratch, v2=False, v3=False, v5=False):
    """Build and run the script in the simulator: None when it passes, else (index of the first failing op, its label), or ('hang' / the
    raw exit code, None). The exit code carries 7 bits of the index per run (harness.c REPORT), so a failure is run twice."""
    script = build(v2, v3, v5)
    scratch = Path(scratch)
    scratch.mkdir(parents=True, exist_ok=True)
    (scratch / "script.h").write_text(header(script))
    sh = str(Path(__file__).resolve().parent / "run.sh")

    def once(report):
        env = {"PATH": "/usr/bin:/bin", "REPORT": str(report)} | ({"VARIANT": "5" if v5 else "3" if v3 else "2"} if v2 or v3 or v5 else {})
        return subprocess.run([sh, str(scratch / f"r{report}"), "", str(scratch / "script.h")], capture_output=True, text=True, env=env).returncode

    lo = once(0)
    if lo == 0:
        return None
    if not 100 <= lo < 228:
        return lo, None
    i = (once(1) - 100 << 7) | (lo - 100)
    return i, script.labels[i] if i < len(script.labels) else None
