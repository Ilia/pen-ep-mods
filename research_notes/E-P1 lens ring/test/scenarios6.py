"""Drive real dispatcher detours between LV passes and decode the LCD."""
from scenarios import Script


def build():
    s = Script()
    buf, request, state = 0x60310000, 0x60322000, 0xAF33D900

    def reply(length, mode=0x45):
        s.op("P16", request + 20, length)
        s.op("REPLY", buf, mode)

    def check(offset, expected):
        s.op("E32", state + offset, expected)

    s.op("LIVE")
    check(0, 0)
    guard = 0xAF33DA00 + 12 * 23
    s.op("P8", guard, 0xAB)
    s.op("P8", request + 16, 1)
    s.set(id=0x110A, md=4, c6=0x35D, dr=1, gt=1, e72=3)
    s.op("P32", 0x601E77C4, 0x12345678)
    s.op("P16", 0x601E77C8, 0xABCD)
    s.op("P32", buf, 0x81402365)
    reply(4, 0x40)
    check(4, 0)
    reply(5, 0x40)
    s.op("E32", buf, 0x81402365)
    s.run()
    reply(30)
    check(16, 0)
    s.op("P32", buf, 0xE040)
    s.op("P8", buf + 4, 255)
    reply(31)
    check(24, 0)
    s.op("P32", buf, 0x8001E041)
    s.op("P8", buf + 4, 0)
    s.op("P8", buf + 29, 1)
    s.op("P8", buf + 30, 9)
    reply(31)
    check(24, 0x2000000D)
    check(28, 0x10)
    check(36, 0)
    s.set(e74=1)
    s.op("P32", buf, 0xE041)
    reply(31)
    s.set(e74=0, e70=0x200)
    reply(31)
    s.set(e70=0, e76=1)
    reply(31)
    s.set(e70=0x100, e74=0x400)
    s.run()
    screen = [
        "ID MD 0000110A 00040000", "CAP N 81402365 00000001",
        "RAM L 12345678 0000ABCD", "WIN N 00040000 00000005",
        "AF SH 00000003 00000001", "A4 C6 0000E041 0000035D",
        "RI FA 80010001 80010000", "UP DN 2000000D 0000001C",
        "ID AF 00000001 00000001", "GT DR 00000001 00000001",
        "70 74 00000100 00000400", "76 72 00000001 00000003",
    ]
    s.screens.append([line.ljust(26) for line in screen])
    s.op("SCR")
    s.op("E8", guard, 0xAB)
    s.op("E8", 0xAF33DA00, ord("I"))
    s.op("E8", 0xAF33DA0E, ord(" "))
    # An unchanged cell is not repainted until the marker is lost.
    pixel = 0xAEE20000 + 8 * 320 + 4
    s.op("P8", pixel, 7)
    s.run()
    s.op("E8", pixel, 7)
    s.op("WIPE")
    s.run()
    s.op("SCR")
    s.set(md=5, fc=2, am=1, e70=0, e74=0, e76=0)
    s.run()
    s.op("P32", buf, 0xFFFF0000)
    reply(31)
    check(12, 0x50201)
    check(16, 1)
    for offset in range(24, 52, 4):
        check(offset, 0)
    reply(31)
    reply(5, 0x40)
    reply(31)
    check(16, 1)
    check(4, 2)
    reply(31)
    check(24, 0)
    check(28, 0)
    s.op("P32", buf, 0xFFFF0001)
    reply(31)
    check(40, 0)
    s.op("P32", buf, 0xFFFF0000)
    reply(31)
    check(28, 1)
    check(40, 0)
    s.op("E8", state + 86, 1)
    return s
