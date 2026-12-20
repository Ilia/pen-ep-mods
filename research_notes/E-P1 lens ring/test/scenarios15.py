"""Exercise the patched E068 receiver through two real UI call sites."""
import scenarios14
from scenarios14 import AV, CONTEXT, TICKET

WAKE = 0x04020060


class Receive(scenarios14.Aperture):
    label, state_size, deadline, rx = "P15 GT", 212, 16, True
    caller = 0x6F3C1153

    def reset_ui(self):
        super().reset_ui()
        self.put(TICKET + 12, 0)
        self.put(TICKET + 16, 0)
        self.put(AV + 64, 0)
        self.put(AV + 72, WAKE)
        self.put(AV + 76, 0x1234ABCD)

    def ui(self, expected=WAKE):
        # In this fixture the callback enters the stock shooting CALL.
        super().ui()
        self.expect(AV + 68, expected)
        self.expect(0x6023CD80, 0x1234ABCD)


def build(trial=Receive):
    s = scenarios14.build(trial)
    s.ready(1, 79)
    s.run()
    s.put(AV + 64, 1)
    s.blocked(9)
    s.expect(TICKET + 12, 0x6F3C1934)
    s.expect(TICKET + 16, 2000)
    s.put(AV + 64, 0)
    s.ui()
    s.expect(AV + 40, 0)
    s.expect(TICKET + 12, 0x6F3C1934)

    # LV saw a pending ticket. A different UI loop claims it inside
    # the mode read. LV must not overwrite that result with INELIGIBLE.
    s.ready(1, 79)
    s.run()
    s.put(AV + 64, 1)
    s.put(AV + 84, 0x6F4B3BE8)
    s.set(md=3)
    s.run()
    s.expect(AV + 56, 1)
    s.expect(TICKET, 9)
    s.expect(TICKET + 12, 0x6F3C1934)
    s.expect(AV + 40, 0)

    s.ready(1, 79)
    s.run()
    s.set(c6=0x362)
    s.run()
    s.set(c6=0x35D)
    s.blocked(10)
    s.expect(TICKET + 8, 1)
    s.expect(TICKET + 12, 0)

    # No wake in probe 14's eight-pass window. Ignore another event,
    # consume a qualifying wake before a filter remaps it, once only.
    s.ready(1, 79)
    s.run(10)
    s.put(AV + 72, 0x02030040)
    s.ui(0x02030040)
    s.expect(AV + 88, 0x40)
    s.expect(TICKET, 1)
    # The displaced normalizer strips the low half of F0 events.
    s.put(AV + 72, 0xF0800123)
    s.ui(0xF0800000)
    s.op("E16", 0x6023CD7C, 0x123)
    s.put(AV + 72, WAKE + 1)
    s.ui(WAKE + 1)
    s.expect(TICKET, 1)
    s.expect(AV + 40, 0)
    s.put(AV + 72, WAKE)
    s.op("P16", CONTEXT, 4)
    s.put(0x6023CD88, 0x6F34BE40)
    s.op("P16", 0x6023CD8C, 1)
    s.ui(WAKE + 1)
    s.expect(AV + 80, WAKE)
    s.expect(TICKET, 3)
    s.expect(TICKET + 8, 9)
    s.expect(TICKET + 16, 4)
    s.ui(WAKE + 1)
    s.expect(AV + 40, 1)
    s.op("P16", 0x6023CD8C, 0)
    return s
