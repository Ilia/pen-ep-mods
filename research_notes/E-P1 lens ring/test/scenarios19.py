"""Resume after real pauses and renew only completed, clean subscriptions."""
import scenarios12 as base
import scenarios17
import scenarios18
from scenarios10 import STATE, LOG, SERIAL
from scenarios14 import AV, TICKET
from scenarios18 import CW, CC, POSTED

WINDOWS, LAST, REASON = STATE + 172, STATE + 176, STATE + 180
DROP, BURST = STATE + 184, STATE + 188


class Resume(scenarios18.Live):
    label, state_size, step_limit = "P19 GT", 264, 48
    reopen = scenarios17.Session.reopen
    next_window = scenarios17.Session.next_window

    def boot(self, ready=True):
        super().boot(ready)
        for addr in (WINDOWS, LAST, REASON, DROP, BURST):
            self.put(addr, 0)

    def complete(self, n):
        # Fast-forward the quiet middle, then use the real last read,
        # masked clear and post-clear callbacks for every window.
        self.put(STATE + 40, 1023)
        self.quiet(1)
        self.remove(base.AFTER)
        self.quiet(31)
        self.run()
        self.expect(STATE, base.AFTER)
        self.quiet(1)
        self.run()
        self.expect(STATE, 8)
        self.expect(WINDOWS, n)


def sequence(s):
    s.start()
    s.burst([1])
    s.run(6)
    s.burst([-1]*8)
    s.ui()
    s.expect(CW, 1)
    s.quiet(64)
    s.run(16)
    s.expect(AV + 24, 1)
    # Restart slowly in the same direction. Two empty LV passes
    # between packets must not prevent a second step.
    for _ in range(4):
        s.run(2)
        s.burst([-1, -1])
    s.ui()
    s.expect(CW, 2)
    s.expect(POSTED, 81)
    s.run(12)
    s.burst([1]*8)
    s.ui()
    s.expect(CC, 1)
    s.burst([1]*7)
    s.complete(1)
    s.next_window()
    for off in (148, 152, 156, 164, 168, 176, 188):
        s.expect(STATE + off, 0)
    s.ui()  # delayed duplicate from the previous window
    s.burst([1])
    s.expect(AV + 24, 3)
    s.burst([1]*7)
    s.ui()
    s.expect(CC, 2)
    s.complete(2)
    s.next_window()
    s.complete(3)  # hands off for a whole window
    s.next_window()
    s.burst([-1]*8)
    s.ui()
    s.complete(4)
    s.run(12)
    s.expect(STATE, 8)
    s.expect(LOG + 8, 4)
    s.expect(AV + 40, 5)
    s.expect(CW, 3)
    s.expect(CC, 2)
    s.expect(STATE + 72, 0)
    lines = [s.label + "00000008 00000000", "ON OFF00000012 00000002", "ER CL 00000000 00000000",
             "TX N  00000009 00000400", "+  -  00000000 00000008", "DR BR 00000000 00000001",
             "WN RS 00000004 00000000", "PN PX 00000020 00000000", "C6 CH 0000035D 00000000",
             "AV RC 00000003 00000000", "UI CT 6F3BA231 000007D0", "CW CC 00000003 00000002",
             "AT C0 00000008 0000035D"]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR")


def pauses(s):
    s.active()
    s.burst([0])
    s.expect(STATE + 52, 1)
    s.active()
    s.counts(0, 8)
    s.ui()
    for delta in (1, 2, 3, 7):
        s.counts(0, 8 + delta)
    s.expect(AV + 24, 1)
    s.counts(0, 16)
    s.expect(AV + 24, 2)
    s.active()
    s.counts(0, 7)
    s.run(3)
    s.counts(0, 8)
    s.expect(AV + 24, 0)
    s.counts(0, 15)
    s.ui()
    s.expect(CW, 1)
    s.counts(0, 23)
    s.run(10)  # no deferred catch-up when cooldown expires
    s.expect(AV + 24, 1)
    s.counts(0, 24)
    s.expect(AV + 24, 1)
    s.counts(1, 25)  # mixed
    s.counts(1, 32)
    s.counts(8, 32)  # reversal
    s.expect(AV + 24, 1)
    s.counts(9, 32)
    s.put(STATE + 48, 33)
    s.ui()
    s.expect(TICKET, 0)
    s.expect(AV + 40, 1)


def late_ui(s):
    # Reproduce the camera's AT 227 -> N 228 timeout. No UI event
    # while LV advances twice, then a late delivery and a fresh turn.
    s.active()
    s.put(STATE + 40, 0x227)
    s.put(STATE + 48, 8)
    s.run()
    s.expect(POSTED, 0x227)
    s.put(STATE + 40, 0x228)
    s.put(STATE + 44, 1)
    s.run()
    s.expect(TICKET, 1)
    s.run()
    s.expect(TICKET, 0)
    s.expect(DROP, 1)
    s.expect(STATE + 148, 1)
    s.ui()
    s.run(10)
    s.expect(STATE, 7)
    s.expect(AV + 40, 0)
    s.expect(LOG + 8, 0)
    s.burst([1]*7)
    s.expect(AV + 24, 1)
    s.burst([1])
    s.ui()
    s.ui()
    s.expect(CC, 1)
    s.expect(AV + 40, 1)
    s.expect(AV + 36, 2)
    s.run(10)
    s.burst([-1]*8)
    s.ui()
    s.expect(CW, 1)
    s.expect(DROP, 1)
    s.active()
    s.counts(0, 8)
    s.put(STATE + 48, 16)
    s.put(TICKET + 8, 2)  # UI observes the deadline before LV retires it
    s.blocked(7)
    s.run()
    s.expect(STATE, 7)
    s.expect(STATE + 152, 16)
    s.run(5)
    s.expect(AV + 24, 1)
    s.expect(DROP, 1)
    s.counts(0, 23)
    s.expect(AV + 24, 1)
    s.counts(0, 24)
    s.ui()
    s.expect(CW, 1)
    s.start()
    s.burst([-1]*8)
    s.complete(1)
    s.ui()
    s.expect(TICKET, 1)
    s.run()  # one pending pass before the ticket expires
    s.next_window()
    s.expect(DROP, 1)
    s.ui()
    s.expect(AV + 40, 0)


def sustained(s):
    s.active()
    s.put(AV + 60, 1)
    for n in range(1, 13):
        s.counts(0, 8*n)
        s.run(3)
    s.expect(CW, 12)
    s.expect(BURST, 12)
    s.counts(0, 104)
    s.run(7)
    s.counts(0, 112)
    s.expect(CW, 12)
    s.expect(STATE, 7)
    s.run(8)
    s.counts(8, 112)
    s.expect(CC, 1)
    s.expect(BURST, 1)
    s.expect(AV + 40, 13)


def stops(s):
    s.boot()
    s.run(10)
    s.set(e70=1)
    s.run()
    s.set(e70=0)
    s.run(11)
    s.expect(LOG + 8, 0)
    s.run()
    s.expect(LOG + 8, 1)
    s.active()
    s.put(TICKET, 13)
    s.counts(0, 8)
    s.run(5)
    s.expect(STATE, 7)
    s.expect(AV + 24, 0)
    for age, code in ((4, 3), (5, 0)):
        s.active()
        s.counts(0, 8)
        s.put(STATE + 40, 8 + age)
        s.ui()
        s.expect(TICKET, code)
        s.expect(AV + 40, int(code == 3))
    s.active()
    s.set(e70=1)
    s.ordinary()
    s.expect(STATE + 76, 1)
    s.expect(REASON, 2)
    for key, code in (("serial", 1), ("md", 2), ("fc", 2), ("e70", 2), ("c6", 3)):
        s.active()
        s.put(STATE, 8)
        s.run(3)
        if key == "serial":
            s.put(SERIAL, 0)
        else:
            s.set(**{key: 1})
        s.run()
        s.expect(REASON, code)
        s.expect(STATE, 9)
        s.run(6)
        s.expect(LOG + 8, 0)
    for ticket, result, cw, cc in ((13, 0, 0, 0), (8, 0, 0, 0), (3, 128, 0, 0),
                                   (4, 0, 24, 24), (5, 0, 0, 0)):
        if not s.step_limit and ticket == 4:
            continue  # probe 21 exercises successful renewal here instead
        s.active()
        s.put(STATE, 8)
        s.put(TICKET, ticket)
        s.put(TICKET + 4, result)
        s.put(CW, cw)
        s.put(CC, cc)
        s.run(8)
        s.expect(STATE, 8)
        s.expect(LOG + 8, 0)
    s.start()
    s.set(c6=1)
    s.remove()
    s.set(c6=0x35D)
    s.run(12)
    s.expect(STATE, 9)
    s.expect(REASON, 3)
    s.expect(LOG + 8, 4)
    s.start()
    s.complete(1)
    s.reopen()
    s.receive(base.CAP, 5, bad=True)
    s.stopped()


def build(trial=Resume):
    s = trial()
    sequence(s)
    pauses(s)
    late_ui(s)
    sustained(s)
    stops(s)
    scenarios18.cutoff(s)
    scenarios18.guards(s)
    return s


def faults():
    return scenarios18.faults(Resume)
