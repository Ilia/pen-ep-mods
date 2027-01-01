"""Real trial callbacks plus the actual linked UI handler, with fake OS and item calls."""
import scenarios12 as base
from scenarios13 import PayloadSum
from scenarios10 import STATE, frame

AV, TICKET = 0x60300500, STATE + 120
QUEUE, DIAL, CONTEXT = 0x601E5988, 0x601E5994, 0x6023FDCC


class Aperture(PayloadSum):
    label, state_size = "P14 GT", 204
    row9 = "AV RC 00000000 00000000"
    deadline = 8

    def reset_ui(self):
        for off in (0, 4, 8):
            self.put(TICKET + off, 0)
        for off in range(0, 64, 4):
            self.put(AV + off, 0)
        self.put(QUEUE, 0x12345678)
        self.put(DIAL, 0x02030040)
        self.op("P16", CONTEXT, 2000)

    def ui(self):
        # CB calls through +4: use the real patched table slot.
        self.op("CB", 0x6F4B3BE0, 0)

    def ready(self, pos, neg):
        self.reset_ui()
        self.set(md=4, fc=0, e70=0, e74=0, am=0, c6=0x35D)
        for off, x in [(0, 14), (44, pos), (48, neg), (76, 0), (116, 32)]:
            self.put(STATE + off, x)

    def blocked(self, code):
        self.ui()
        self.expect(AV + 56, 1)
        self.expect(AV + 40, 0)
        self.expect(AV + 52, 0)
        self.expect(TICKET, code)


def complete(s, delta, direction):
    s.reset_ui()
    s.start()
    for d in [1] + [delta] * 8:
        s.timer()
        s.reply(frame(d))
    s.quiet(119)
    s.remove(base.AFTER)
    s.quiet(31)
    s.run()
    s.ui()
    s.expect(AV + 24, 0)
    s.expect(AV + 40, 0)
    s.quiet(1)
    s.run()
    s.expect(STATE, 8)
    s.expect(TICKET, direction)
    for i, value in enumerate([0x12345678, 12, 0, 0, 0x04020060, 0, 1]):
        s.expect(AV + 4*i, value)
    s.run(s.deadline - 1)
    s.put(AV + 44, 128 if direction == 2 else 9)
    s.ui()
    s.ui()
    s.run(12)
    s.expect(TICKET, direction + 2)
    s.expect(TICKET + 4, 128 if direction == 2 else 9)
    s.expect(TICKET + 8, s.deadline - 1)
    s.expect(AV + 24, 1)
    for i, value in enumerate([4, direction, 1, 128 if direction == 2 else 9, 4, 1, 3]):
        s.expect(AV + 32 + 4*i, value)
    if direction == 1:
        lines = list(s.screens[1])
        lines[4:7] = ["+  -  00000001 00000008", "ZE NA 00000000 00000077", "UP DN 00000001 00000010"]
        lines[9] = "AV RC 00000003 00000009"
        if s.rx:
            lines[10] = f"UI CT {s.caller:08X} 000007D0"
            lines[12] = "AG C0 0000000F 0000035D"
        s.screens.append([line.ljust(26) for line in lines])
        s.op("SCR", len(s.screens) - 1)


def boundaries(s):
    for pos, neg in [(1, 0), (0, 7), (7, 0), (2, 8), (8, 2), (64, 64)]:
        s.ready(pos, neg)
        s.run()
        s.blocked(0)
        s.expect(AV + 24, 0)
    for addr, value, code in [(QUEUE, 0, 5), (DIAL, 0x02030041, 5), (AV+28, 0xffffffff, 6)]:
        s.ready(8, 1)
        s.put(addr, value)
        s.run()
        s.blocked(code)
    for key in ("md", "fc", "am", "e70", "e74", "c6"):
        s.ready(8, 1)
        s.run()
        s.expect(TICKET, 2)
        s.set(**{key: 1})
        s.blocked((10 if key == "c6" else 11) if s.rx else 8)
    for addr, value, code in [(DIAL, 0, 8), (CONTEXT, 5, 8), (TICKET+8, s.deadline, 7 if s.rx else 8), (STATE, 7, 1)]:
        s.ready(1, 8)
        s.run()
        s.op("P16" if addr == CONTEXT else "P32", addr, value)
        s.blocked(code)
    s.ready(8, 0)
    s.run(s.deadline + 1)
    s.blocked(7)
    s.ready(8, 0)
    s.run()
    s.set(e70=1)
    s.run()
    s.set(e70=0)
    s.blocked(11 if s.rx else 7)
    s.ready(0, 8)
    s.op("P16", CONTEXT, 4)
    s.run()
    s.ui()
    s.expect(TICKET, 3)
    s.expect(AV + 40, 1)
    s.ready(8, 0)
    s.put(AV + 60, 1)
    s.put(AV + 28, 0xffffffff)
    s.run()
    s.ui()
    s.expect(TICKET, 4)
    s.expect(AV + 40, 1)
    s.expect(AV + 56, 2)


def build(trial=Aperture):
    s = base.build(trial)
    complete(s, -2, 1)
    complete(s, 3, 2)
    boundaries(s)
    return s
