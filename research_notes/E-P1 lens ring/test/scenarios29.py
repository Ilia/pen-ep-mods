"""A-only control: released, near half, release, comparison, far half."""
from scenarios import Script, LENS_N, LOG, PLANE
from scenarios27 import STATE, BUF, REQUEST, MASK, beta_text

HALF, FULL = 0x601E5D5C, 0x601E5D48
GATES = [("md", 3, 4), ("fc", 1, 0), ("am", 1, 0), ("lk", 0, 1), ("gt", 1, 0)]


def build(scratch, full=False):
    beta_text(scratch)
    s = Script()

    def check(off, value):
        s.op("E32", STATE + off, value)

    def reply(length=31, mode=0x45):
        s.op("P16", REQUEST + 20, length)
        s.op("REPLY", BUF, mode)

    def prompt(label):
        for i, ch in enumerate(label.ljust(6)):
            s.op("E8", 0xAF33DA00 + 69 + i, ord(ch))

    def finish(phase, label):
        if not full:
            s.op("P32", STATE + 4, 58)
        s.run(59 if full else 1)
        check(0, phase)
        check(4, 59)
        prompt(label)
        s.run()
        check(0, phase + 1)
        check(4, 0)

    def contact(half, shutter, expected):
        s.op("P8", HALF, half)
        s.op("P8", FULL, shutter)
        reply()
        check(64, expected)

    check(0, 0)
    s.op("LIVE")
    s.op("P8", REQUEST + 16, 1)
    s.set(md=4, lk=1, c6=0x721)
    s.op("P32", 0x601E77F4, 0x00190019)
    s.op("P16", 0x601E7804, 0x1000)
    s.op("P8", 0xAF33DA00 + 12 * 23, 0xAB)
    s.op("P8", MASK, 2)
    s.run()
    s.op("E32", LOG + 60, 1)
    s.op("P8", MASK, 12)
    s.run()
    s.op("E8", PLANE, 0)
    s.op("P8", MASK, 4)
    s.run()
    check(72, 6)
    prompt("CHECK")
    for length in (30, 32):
        reply(length)
        s.run()
        check(0, 0)
        check(72, 6)
    reply()
    for why, (key, bad, good) in enumerate(GATES, 1):
        s.set(**{key: bad})
        s.run()
        check(72, why)
        check(0, 0)
        s.set(**{key: good})
    s.run()
    prompt("NEAR")
    contact(0, 1, 0)  # already held on arrival
    contact(2, 1, 1)
    contact(0, 1, 2)
    contact(1, 0, 0)  # full press cancels
    contact(2, 1, 1)
    contact(0, 1, 2)
    s.set(gt=1)
    s.run()
    check(0, 0)
    check(72, 5)
    s.set(gt=0)
    s.run()
    check(0, 0)  # do not reuse a stale NEAR acknowledgement
    reply()
    check(64, 0)
    s.run()
    check(0, 1)
    contact(0xFE, 0xFF, 1)
    contact(0xFC, 0xFF, 2)
    contact(0, 1, 2)
    s.run()
    check(0, 1)
    s.set(face=0)
    s.run()
    contact(2, 1, 3)
    contact(2, 1, 3)
    s.set(face=1, shown=4)
    s.run(2)
    check(0, 2)
    check(4, 0)
    reply()
    finish(2, "WAIT")
    s.op("P8", BUF, 0x40)
    s.op("P16", BUF + 28, 0x721)
    reply()
    s.op("P8", BUF + 6, 1)
    reply()
    s.op("P8", BUF + 30, 0xBE)
    finish(3, "REST")
    reply()
    finish(4, "STOP")
    s.op("P8", BUF, 0x42)
    reply()
    s.op("P8", BUF, 0x40)
    s.op("P8", BUF + 6, 3)
    s.op("P8", BUF + 7, 4)
    s.op("P8", BUF + 27, 0x80)
    reply()
    s.op("P8", BUF + 27, 0)
    reply()
    finish(5, "CW")
    reply()
    finish(6, "STOP")
    s.op("P8", BUF + 6, 1)
    s.op("P8", BUF + 11, 1)
    s.op("P8", BUF + 12, 4)
    reply()
    finish(7, "CCW")
    reply()
    finish(8, "STOP")
    for i in (6, 7, 11):
        s.op("P8", BUF + i, 0)
    reply()
    s.run(75)
    check(4, 0)
    prompt("FAR AF")
    s.set(face=0, e70=1)
    s.run()
    s.op("P8", HALF, 0)
    s.op("P16", BUF + 28, 0x800)
    reply()
    check(68, 1)
    s.op("P8", HALF, 2)
    s.set(face=1, shown=4, e70=0, c6=0x835)
    s.op("P16", BUF + 28, 0x835)
    reply()
    finish(9, "FAR AF")
    reply()
    reply(5, 0x40)
    s.set(md=3, gt=1)
    s.op("WIPE")
    s.run()
    lines = [
        "MM FW 00190019 00001000", "P29 LN0000000A 0000001F",
        "WHY AT00000000 00000000", "DONE  0000000A 00000000",
        "REST N00000002 00000040", "CW N  00000003 080000C1",
        "CCW N 00000001 000018C0", "AF N  00000003 30001000",
        "AF MOV00000008 00000008", "ERR FC00000000 00000835",
        "KEY C600000001 00000835", "CW CC 08000041 00000800",
    ]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR")
    s.op("E8", 0xAF33DA00 + 12 * 23, 0xAB)
    s.op("E16", BUF + 28, 0x835)
    s.op("E8", BUF + 30, 0xBE)
    s.set(md=4, gt=0)
    # Independent fault injections after the end-to-end run.
    for why, (key, bad, good) in enumerate(GATES, 1):
        s.op("P32", STATE, 2)
        s.set(**{key: bad})
        s.run()
        s.set(**{key: good})
        s.run()
        check(0, 11)
        check(72, why)
        check(76, 2)
        prompt("HALT")
    for phase in (3, 8):
        s.op("P32", STATE, phase)
        s.set(face=0)
        s.run()
        check(0, 11)
        check(72, 7)
        check(76, phase)
    s.op("P32", STATE, 2)
    s.run()
    check(0, 2)
    reply(5, 0x40)
    check(16, 1)
    s.op("P32", STATE, 3)
    reply(30)
    reply(32)
    s.op("P16", BUF + 28, 0x8000)
    reply()
    check(16, 4)
    check(32, 2)
    s.op("P16", BUF + 28, 0x720)
    s.set(e74=1)
    reply()
    check(20, 9)
    check(24, 9)
    s.op("P32", STATE + 24, 8)  # no rest bit to conceal a wrong pause mask
    s.op("P32", STATE, 4)
    s.op("P8", HALF, 0)
    reply()
    check(24, 24)
    check(68, 3)
    s.op("P32", STATE, 5)
    s.set(e74=0, e76=1)
    s.op("P16", BUF + 28, 0x821)
    reply()
    check(20, 11)
    check(24, 26)
    s.op("P32", STATE + 32, 0)
    reply()
    check(16, 5)
    s.op("P32", STATE, 9)
    s.op("P32", STATE + 68, 0)
    s.op("P8", HALF, 1)
    s.op("P8", FULL, 0)
    reply(5, 0x40)
    reply()
    check(16, 7)
    check(68, 2)
    s.set(face=1, shown=4)
    s.run()
    check(4, 0)
    s.op("E32", LENS_N, 0)
    if full:
        no_turn_control(s)
    return s


def no_turn_control(s):
    """Fresh boot, unchanged 25mm replies until far AF. No dial change."""
    for off in range(0, 232, 4):
        s.op("P32", STATE + off, 0)
    for off in range(0, 32, 4):
        s.op("P32", BUF + off, 0)
    s.set(e76=0, c6=0x2AE)
    s.op("P16", BUF + 28, 0x2AE)
    s.op("P16", REQUEST + 20, 31)
    s.op("P8", FULL, 1)

    def poll(half, passes):
        s.op("P8", HALF, half)
        s.op("REPLY", BUF, 0x45)
        s.run(passes)

    poll(2, 1)
    poll(2, 1)
    poll(0, 2)
    poll(2, 1)
    for phase in range(2, 9):
        s.op("E32", STATE, phase)
        poll(2, 60)
    s.op("E32", STATE, 9)
    poll(2, 5)
    s.set(e70=1, c6=0x228)
    s.op("P16", BUF + 28, 0x228)
    poll(0, 1)
    s.set(e70=0)
    poll(2, 59)
    poll(2, 1)
    lines = [
        "MM FW 00190019 00001000", "P29 LN0000000A 0000001F",
        "WHY AT00000000 00000000", "DONE  0000000A 00000000",
        "REST N00000001 00000000", "CW N  00000001 00000000",
        "CCW N 00000001 00000000", "AF N  00000003 10000000",
        "AF MOV00000008 00000008", "ERR FC00000000 00000228",
        "KEY C600000001 00000228", "CW CC 00000000 00000000",
    ]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR", 1)
    s.op("E32", LENS_N, 0)
