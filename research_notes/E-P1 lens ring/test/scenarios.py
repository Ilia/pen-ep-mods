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
}
PRM = {"md": 0, "fc": 1, "am": 2, "peak": 3, "dir": 4}  # slots of the fake getter (fake.S LOG+0x200 + 4 n); dir = prm 0x8481 (ringprobe2)
STATE = 0xAF33D7C0                                     # struct st; offsets below
FIELD = {"last": 0, "md": 2, "fc": 4, "am": 6, "chg": 8, "n53": 10, "n51": 12, "nbusy": 14, "maxi": 16, "maxb": 18,
         "pass": 20, "dlast": 22, "sum": 24, "a8": 26, "valid": 27}
FIELD2 = FIELD | {"dw": 28, "done": 29, "non": 30, "noff": 31, "er": 32}      # ringprobe2's struct is 34 B, at 0xAF33D880
STATE2 = 0xAF33D880
FIELD3 = FIELD2 | {"val": 33}                          # ringprobe3's struct is 34 B, at 0xAF33DA00
STATE3 = 0xAF33DA00
PLANE = 0xAEE20000
SHADOW_END = 0xAF33D938                                # first byte after the 312-B shadow (ringprobe: 0xAF33D800 + 312)
SHADOW_END2 = 0xAF33D9F8                               # ringprobe2: 0xAF33D8C0 + 312
SHADOW_END3 = 0xAF33DBC6                               # ringprobe3: 0xAF33DA40 + 15 * 26
LOG = 0x60300000                                       # fake.S: LENS_N = LOG+0x300 calls of the lens command, LOG+0x30C its return code, LOG+0x340 + 4 n the calls
LENS_N, LENS_RC, LENS_LOG = LOG + 0x300, LOG + 0x30C, LOG + 0x340
OPS = {"P8": 1, "P16": 2, "P32": 3, "PRM": 4, "RUN": 5, "SCR": 6, "E8": 7, "E16": 8, "E32": 9, "WIPE": 10, "LIVE": 11}


def sgn(v):
    return ("-" if v < 0 else "+") + f"{abs(v):04X}"


def screen(c, v2=False, v3=False):
    """The 12 (ringprobe3: 15) expected lines, each padded to 26 columns, from a dict of the numbers shown."""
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


class Script:
    def __init__(self, v2=False, v3=False):
        self.v3 = v3
        self.v2 = v2 = v2 or v3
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
        base, fields = (STATE3, FIELD3) if self.v3 else (STATE2, FIELD2) if self.v2 else (STATE, FIELD)
        self.op({1: "E8", 2: "E16", 4: "E32"}[size], base + fields[field], val, f"state {field} == {val:#x}")

    def mem(self, addr, val, label, size=1):
        self.op({1: "E8", 2: "E16", 4: "E32"}[size], addr, val, label)

    def see(self, label, **counters):
        """Expect the screen: cells as set so far, the counters given (default 0)."""
        c = {k: 0 for k in ("d", "s", "maxi", "maxb", "chg", "n53", "n51", "nbusy", "pass", "er", "non", "noff", "sv")} | self.v | counters
        self.screens.append(screen(c, self.v2, self.v3))
        self.op("SCR", len(self.screens) - 1, 0, f"screen: {label}")


def build(v2=False, v3=False):
    s = Script(v2, v3)
    v2 = s.v2
    end = SHADOW_END3 if v3 else SHADOW_END2 if v2 else SHADOW_END
    s.op("LIVE", label="live view, plane free")
    s.op("P8", end, 0x55, "guard byte after the shadow")
    s.set(md=4, fc=0, am=0, c6=0x1234, a8=5, a4=0x89ABCDEF, gt=1, js=2, dr=1, lc=0x0F0F, e72=3, tf0=0x11, tf2=0x33, tf3=0x44, lv=1)
    if v3:      # distinct values in every new cell: a wrong address or digit order shows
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
    (ring3_part if s.v3 else ring2_part)(s, go, calls, tf6, entry, pn, acked)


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


def header(s):
    lines = ["static const struct op script[] = {"]
    lines += [f"\t{{{t}, {a:#x}u, {b:#x}u}},  /* {lab} */" for (t, a, b), lab in zip(s.ops, s.labels)]
    rows = 15 if s.v3 else 12
    lines += ["};", f"static const unsigned nscript = {len(s.ops)};", f"#define SROWS {rows}", f"static const char scr[][{rows}][27] = {{"]
    for sc in s.screens:
        lines.append("\t{" + ", ".join(json.dumps(x) for x in sc) + "},")
    lines.append("};")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    import sys
    sc = build()
    open(sys.argv[1], "w").write(header(sc))


def run(scratch, v2=False, v3=False):
    """Build and run the script in the simulator: None when it passes, else (index of the first failing op, its label), or ('hang' / the
    raw exit code, None). The exit code carries 7 bits of the index per run (harness.c REPORT), so a failure is run twice."""
    script = build(v2, v3)
    scratch = Path(scratch)
    scratch.mkdir(parents=True, exist_ok=True)
    (scratch / "script.h").write_text(header(script))
    sh = str(Path(__file__).resolve().parent / "run.sh")

    def once(report):
        env = {"PATH": "/usr/bin:/bin", "REPORT": str(report)} | ({"VARIANT": "3" if v3 else "2"} if v2 or v3 else {})
        return subprocess.run([sh, str(scratch / f"r{report}"), "", str(scratch / "script.h")], capture_output=True, text=True, env=env).returncode

    lo = once(0)
    if lo == 0:
        return None
    if not 100 <= lo < 228:
        return lo, None
    i = (once(1) - 100 << 7) | (lo - 100)
    return i, script.labels[i] if i < len(script.labels) else None
