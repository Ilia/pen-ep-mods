"""Live direction, latency, rate, stale delivery and teardown on E068."""
import scenarios12 as base
from scenarios10 import STATE, LOG, L, W, SERIAL, frame
from scenarios14 import AV, TICKET, CONTEXT, DIAL, QUEUE
from scenarios16 import Observed

CW, CC, POSTED = STATE + 140, STATE + 144, STATE + 168


class Live(Observed):
    label, state_size = "P18 GT", 244
    pass_limit = 1024
    step_limit = 12

    def boot(self, ready=True):
        super().boot(ready)
        self.reset_ui()
        self.put(AV + 104, 0)
        for off in range(140, 172, 4):
            self.put(STATE + off, 0)

    def after(self):
        self.start()
        self.put(STATE + 40, 1024)
        self.remove(base.AFTER)

    def burst(self, values):
        for delta in values:
            self.timer()
            self.reply(frame(delta))
        self.run()

    def active(self):
        # Resume after acknowledged enable for scheduling boundary tests.
        self.boot()
        self.put(STATE + 68, 0x35D)
        for i in range(3):
            self.put(STATE + 80 + 4*i, 0x55551234 + i)
        self.put(STATE + 96, self.on)
        self.op("P8", STATE + 119, 1)
        self.put(STATE, 7)

    def counts(self, pos, neg):
        self.put(STATE + 44, pos)
        self.put(STATE + 48, neg)
        self.put(STATE + 40, pos + neg)
        self.run()


def turns(s):
    s.start()
    s.burst([1])
    s.run(4)
    s.burst([-100]*7)
    s.expect(AV + 24, 0)
    s.burst([-1])
    s.expect(TICKET, 1)
    s.expect(POSTED, 9)
    s.expect(STATE, 7)
    s.expect(LOG + 8, 3)
    s.ui()
    s.expect(AV + 100, 13)
    s.ui()
    s.expect(TICKET, 3)
    s.expect(AV + 32, 4)
    s.expect(AV + 36, 1)
    s.expect(CW, 1)
    s.expect(AV + 40, 1)
    for i in range(4):
        s.burst([-2]*3)
        s.expect(AV + 24, 2 if i == 3 else 1)
    s.ui()
    s.expect(CW, 2)
    s.run(10)
    s.expect(AV + 24, 2)
    s.burst([1]*4)
    s.burst([2]*4)
    s.ui()
    s.expect(TICKET, 4)
    s.expect(AV + 36, 2)
    s.expect(CC, 1)
    s.expect(POSTED, 29)
    s.run()
    lines = ["P18 GT00000007 00000000", "ON OFF00000012 00000000", "ER CL 00000000 00000000",
             "TX N  0000001D 0000001D", "+  -  00000009 00000014", "ZE NA 00000000 00000000",
             "UP DN 0000000D 000002D5", "PN PX 00000000 00000000", "C6 CH 0000035D 00000000",
             "AV RC 00000004 00000000", "UI CT 6F3BA231 000007D0", "CW CC 00000002 00000001",
             "AT C0 0000001D 0000035D"]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR")
    s.quiet(1024 - 30)
    s.run()
    s.expect(STATE, 7)
    s.quiet(1)
    s.ordinary()
    s.remove(base.AFTER)
    s.quiet(32)
    s.run(4)
    s.ui()
    s.expect(STATE, 8)
    s.expect(AV + 24, 3)
    s.expect(AV + 40, 3)
    s.expect(AV + 52, 3)
    s.expect(STATE + 72, 0)


def filtering(s):
    s.active()
    s.burst([0])
    s.expect(STATE + 52, 1)
    s.active()
    s.counts(0, 7)
    s.run()
    s.counts(0, 14)
    s.expect(AV + 24, 0)
    s.counts(0, 15)
    s.run()
    s.ui()
    s.expect(TICKET, 3)
    # Exactly seven new replies across the four cooldown passes.
    # A residual count from the first step would fire one reply early.
    for i in (1, 2, 3, 7):
        s.counts(0, 15+i)
    s.expect(AV + 24, 1)
    s.counts(0, 23)
    s.run()
    s.ui()
    s.expect(CW, 2)
    s.active()
    s.counts(1, 9)  # mixed
    s.counts(1, 16)
    s.run()  # quiet breaks a partial run
    s.counts(1, 17)
    s.counts(8, 17)  # reversal starts from zero
    s.expect(AV + 24, 0)
    s.counts(9, 17)
    s.expect(TICKET, 2)
    s.put(STATE + 48, 18)
    s.blocked(0)
    for pos, neg, off, value, code in [
        (0, 8, 44, 1, 0), (0, 8, 40, 13, 0), (0, 8, 40, 12, 3),
        (8, 0, 40, 12, 4), (0, 8, 40, 1024, 0), (0, 8, 0, base.AFTER, 1),
    ]:
        s.active()
        s.counts(pos, neg)
        s.put(STATE + off, value)
        s.ui()
        s.expect(TICKET, code)
        s.expect(AV + 40, int(code in (3, 4)))
    s.active()
    s.counts(0, 8)
    s.run()
    s.expect(TICKET, 1)
    s.run()
    s.blocked(7)
    s.expect(STATE + 16, base.CLEAR)
    s.active()
    s.counts(0, 8)
    s.put(TICKET, 13)  # UI preempted inside table lookup
    s.run(5)
    s.expect(STATE, 7)
    s.expect(AV + 24, 1)


def cutoff(s):
    s.active()
    s.put(STATE + 104, s.pass_limit - 1)
    s.counts(0, 8)
    s.expect(STATE + 16, base.CLEAR)
    s.expect(AV + 24, 0)
    s.active()
    s.counts(0, 1024)
    s.expect(AV + 24, 0)
    s.expect(STATE + 16, base.CLEAR)
    s.active()
    s.counts(0, 1023)
    s.put(STATE + 40, 1024)
    s.blocked(0)
    s.active()
    s.counts(0, 8)
    s.put(AV + 104, base.CLOSE)
    s.blocked(0)
    s.active()
    s.put(STATE, base.AFTER)
    s.counts(0, 8)
    s.expect(AV + 24, 0)
    if not s.step_limit:
        return
    s.active()
    s.put(CW, s.step_limit // 2)
    s.put(CC, s.step_limit // 2)
    s.counts(0, 8)
    s.expect(AV + 24, 0)
    s.expect(STATE + 16, base.CLEAR)


def guards(s):
    for key in ("c6", "e70", "md", "fc", "gt"):
        s.active()
        s.counts(0, 8)
        s.set(**{key: 1})
        s.blocked(10 if key == "c6" else 11)
        s.run()
        s.expect(STATE + 16, base.CLEAR)
    for addr, code in [(AV+64, 9), (AV+92, 12), (DIAL, 8), (CONTEXT, 8)]:
        s.active()
        s.counts(0, 8)
        s.op("P16" if addr == CONTEXT else "P32", addr, 1)
        s.blocked(code)
        if code == 12:
            s.expect(TICKET + 4, 0x6F4B2BF8)
        s.run()
        s.expect(STATE + 16, base.CLEAR)
    for addr, value, code in [(QUEUE, 0, 5), (DIAL, 1, 5), (AV+28, 0xffffffff, 6)]:
        s.active()
        s.put(addr, value)
        s.counts(0, 8)
        s.blocked(code)
        s.run()
        s.expect(STATE + 16, base.CLEAR)
        s.expect(STATE + 76, 1)
    s.active()
    s.put(AV + 44, 128)
    s.counts(0, 8)
    s.ui()
    s.run()
    s.expect(TICKET + 4, 128)
    s.expect(CW, 0)
    s.expect(STATE + 16, base.CLEAR)
    s.active()
    s.put(AV + 60, 1)  # immediate UI dispatch inside queue send
    s.op("P16", CONTEXT, 4)
    if s.step_limit:
        s.put(CC, s.step_limit - 12)
    for i in range(1, 13):
        s.counts(0, i*8)
        s.expect(CW, i)
        if i < 12:
            s.run(3)
            s.expect(STATE, 7)
    s.run()
    if s.step_limit:
        s.expect(STATE + 16, base.CLEAR)
    else:
        s.expect(STATE, 7)
    s.expect(AV + 40, 12)


def build():
    s = Live()
    turns(s)
    filtering(s)
    cutoff(s)
    guards(s)
    return s


def faults(trial=Live):
    s = trial()
    s.boot(False)
    s.run()
    s.set(gt=1)
    s.run()
    s.put(STATE, 16)
    s.run()
    s.start()
    s.timer()
    s.reply(frame(1, focus=0x35E))
    s.remove()
    s.after()
    s.timer()
    s.reply(frame(0), base.AFTER)
    s.run()
    s.expect(STATE, 3)
    s.after()
    s.set(md=3)
    s.run()
    s.expect(STATE, 9)
    s.after()
    s.timer()
    s.op("CB", L, 0x6C04)
    s.op("CB", L, 0)
    s.run()
    s.expect(STATE, 3)
    base.gates(s)
    base.checks(s)
    base.interrupts(s)
    base.errors(s)
    return s
