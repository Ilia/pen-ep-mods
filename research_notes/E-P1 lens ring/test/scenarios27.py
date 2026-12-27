"""Stock dispatcher, independently labelled turns and AF-only noise."""
import json
from pathlib import Path
from scenarios import Script, LENS_N, LOG, PLANE

STATE, BUF, REQUEST = 0xAF33D900, 0x60310000, 0x60322000
MASK = LOG + 0x320


def beta_text(scratch):
    beta = json.loads((Path(__file__).resolve().parents[3] / "builds/e-p1-v27-beta1.json").read_text())
    text, = (o["new"] for o in beta["ops"] if o["note"].startswith(".text "))
    (scratch / "beta.text").write_bytes(bytes.fromhex(text))


def build(scratch, full=False, contact=False):
    beta_text(scratch)
    s = Script()

    def check(offset, value):
        s.op("E32", STATE + offset, value, f"state +{offset}: {value:#x}")

    def reply(length=31, mode=0x45):
        s.op("P16", REQUEST + 20, length)
        s.op("REPLY", BUF, mode)

    def finish(phase):
        # The normal regression also runs every intervening display pass.
        ticks = 150 if phase & 1 and not contact else 60
        if not full:
            s.op("P32", STATE + 4, ticks - 2)
        s.run(ticks - 1 if full else 1)
        check(0, phase)
        check(4, ticks - 1)
        prompt = {2: "WAIT", 3: "REST", 5: "CW", 7: "CCW", 9: "AF NOW"}.get(phase, "STOP")
        for i, ch in enumerate(prompt.ljust(6)):
            s.op("E8", 0xAF33DA00 + 3 * 23 + i, ord(ch))
        s.run()
        check(0, phase + 1)
        check(4, 0)

    def arm():
        s.set(md=3)
        s.run()
        reply()
        check(0, 1)
        check(8, 1)
        s.run()
        s.op("E8", 0xAF33DA00 + 3 * 23 + 3, ord("A"))
        s.set(md=4)
        s.run()
        check(0, 2)

    s.op("LIVE")
    half, shutter = 0x601E5D5C, 0x601E5D48
    if contact:
        s.op("P8", half, 0xFE)
        s.op("P8", shutter, 0xFF)
    s.op("P8", REQUEST + 16, 1)
    s.set(id=0x120A, li0=2, lk=1, md=4, c6=0x835, dr=1)
    s.op("P32", 0x601E77C4, 0x20123456)
    s.op("P32", 0x601E77F4, 0x001E001E)
    s.op("P16", 0x601E7804, 0x1300)
    s.op("P8", 0xAF33DA00 + 14 * 23, 0xAB)
    s.op("P8", MASK, 2)  # zebra hands off to the marks body
    s.run()
    s.op("E32", LOG + 60, 1)
    s.op("P8", MASK, 12)  # battery + meter: never draw over either
    s.run()
    s.op("E8", PLANE, 0)
    s.op("P8", MASK, 4)
    s.run()
    s.op("E8", PLANE, 1)
    s.op("E32", LOG + 60, 1)
    reply(5, 0x40)
    check(0, 0)
    s.set(md=3)
    s.run()
    s.op("E8", 0xAF33DA00 + 3 * 23, ord("G"))
    s.op("E8", 0xAF33DA00 + 3 * 23 + 3, ord("P"))
    s.set(md=4)
    s.run()
    check(0, 1)  # no dispatcher acknowledgement
    reply()
    s.run(2)
    check(0, 2)
    check(4, 0)
    reply()
    s.set(face=0)
    s.run()
    check(0, 2)
    check(4, 0)
    s.set(face=1)
    s.set(shown=4)
    finish(2)
    s.set(face=0)
    s.run()
    check(0, 11)
    s.set(face=1, shown=4)
    arm()
    reply()
    finish(2)
    s.op("P32", BUF, 0x1000E040)
    s.op("P16", BUF + 28, 0x721)
    reply()
    s.op("P8", BUF + 1, 0xE1)  # noisy bit, even at rest
    reply()
    s.op("P8", BUF + 30, 0xAA)  # checksum is never a signal
    finish(3)
    reply()
    finish(4)
    s.op("P8", BUF + 1, 0xE3)  # CW-only bit in the same noisy byte
    s.op("P8", BUF, 0x42)
    s.op("P8", BUF + 7, 4)  # common to both turns
    s.op("P8", BUF + 10, 1)  # also reported during AF
    reply()
    reply()
    s.op("P8", BUF, 0x40)
    s.op("P8", BUF + 1, 0xE1)
    reply()
    s.op("P8", BUF + 1, 0xE0)
    s.op("P8", BUF + 7, 0)
    s.op("P8", BUF + 10, 0)
    reply()
    finish(5)
    reply()
    finish(6)
    s.op("P8", BUF + 7, 4)
    s.op("P8", BUF + 27, 0x80)
    s.op("P8", BUF + 1, 0xE1)
    reply()
    s.op("P8", BUF + 27, 0)
    s.op("P8", BUF + 7, 0)
    s.op("P8", BUF + 1, 0xE0)
    reply()
    finish(7)
    reply()
    finish(8)
    if contact:
        reply()
        s.run(162)  # former AF prompt would already have expired
        check(0, 9)
        check(4, 0)
        check(232, 0)
        s.op("P8", half, 0xFC)
        s.set(face=0)
    s.op("P8", BUF + 10, 1)
    s.op("P16", BUF + 28, 0x800)
    s.set(e70=1)
    reply()
    if contact:
        check(232, 1)
        s.op("P8", half, 2)
    s.op("P16", BUF + 28, 0x835)
    reply()
    reply()
    s.set(e70=0)
    s.set(face=0)
    s.run()
    check(0, 9)
    s.set(face=1, shown=4)
    finish(9)
    reply()
    reply(5, 0x40)
    s.op("WIPE")
    s.set(gt=0x34)
    s.run()
    check(0, 10)
    lines = [
        "MM FW 001E001E 00001300", "P27 LN0000000A 0000001F",
        "ID MK 0000120A 00000002", "DONE  0000000A 00000000",
        "REST N00000002 00000002",
        "CW N  00000004 00000483", "CCW N 00000002 08000082",
        "AF N  00000003 30000400", "AF MOV00000008 00000008",
        "ERR FC00000000 00000835", "CW CC 00000003 08000000",
        "CAP GT20123456 00000034", "C6 DR 00000835 00000001",
        "ON REV00000003 00000001",
    ]
    if contact:
        lines[1] = "P28 LN0000000A 0000001F"
        lines[7] = "AF N  00000004 30000400"
        lines[11] = "KEY GT00000001 00000034"
    s.screens.append([line.ljust(26) for line in lines])
    s.op("SCR")
    s.op("E8", 0xAF33DA00 + 14 * 23, 0xAB)
    s.op("E16", BUF + 28, 0x835)
    s.op("E8", BUF + 30, 0xAA)
    s.set(gt=0)
    s.op("P8", PLANE + 8 * 320 + 280, 0x12)
    arm()
    if contact:
        check(232, 0)
    s.op("E8", PLANE + 8 * 320 + 280, 0x12)
    for offset in range(16, 80, 4):
        check(offset, 0)
    for i in range(120):
        s.op("E8", STATE + 110 + i, 0)
    reply(5, 0x40)
    check(16, 1)
    reply()
    finish(2)
    reply(30)
    reply(32)
    s.op("P16", BUF + 28, 0x8000)
    reply()
    check(16, 4)
    check(32, 0)
    finish(3)
    s.op("P16", BUF + 28, 0x8001)
    reply()
    check(16, 5)
    finish(4)
    reply()
    check(16, 6)
    check(36, 0)
    arm()
    reply()
    finish(2)
    s.op("P16", BUF + 28, 0x100)
    reply()
    s.op("P8", BUF, 0x41)
    s.set(e74=1)
    reply()
    check(48, 1)
    check(20, 1)
    finish(3)
    s.op("P16", BUF + 28, 0x101)
    reply()
    check(24, 16)
    finish(4)
    s.set(e74=0, e76=1)
    s.op("P16", BUF + 28, 0x200)
    reply()
    check(24, 18)
    check(20, 3)
    check(52, 0x20000001)
    s.set(e76=0, gt=1)
    s.run()
    check(0, 11)
    s.set(gt=0)
    s.run()
    check(0, 11)
    arm()
    reply()
    s.run()
    check(4, 1)
    arm()
    check(4, 0)
    for phase in range(2, 9):
        if contact and phase == 4:
            s.op("P8", half, 0)
        reply()
        if contact and phase == 4:
            check(232, 2)
            s.op("P8", half, 2)
        finish(phase)
    if contact:
        s.op("P8", half, 0xFD)  # adjacent key high must not mask full press
        s.op("P8", shutter, 0)
        reply()
        s.run()
        check(232, 2)
        check(4, 0)
        s.op("P8", shutter, 1)
        reply()
        check(232, 3)
        s.op("P8", half, 2)
    reply(5, 0x40)
    check(16, 1)
    s.set(fc=1)
    s.run()
    check(0, 11)
    s.set(fc=0)
    for key, value in (("md", 5), ("fc", 2), ("am", 1), ("lk", 0), ("lv", 0)):
        arm()
        if key == "lv":
            reply()
            finish(2)
        s.set(**{key: value})
        s.run()
        check(0, 11)
        s.set(**{key: 1 if key in ("lv", "lk") else 0})
    s.op("E32", LENS_N, 0)
    return s
