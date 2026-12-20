"""Run eight real subscription cycles in one P -> A session."""
import scenarios12 as base
import scenarios14
from scenarios10 import STATE, LOG, L, W, SERIAL, frame
from scenarios14 import AV, TICKET
from scenarios16 import Observed

WINDOWS, CW, CC = STATE + 140, STATE + 144, STATE + 148


class Session(Observed):
    label, state_size = "P17 GT", 224

    def boot(self, ready=True):
        super().boot(ready)
        self.reset_ui()
        for addr in (WINDOWS, CW, CC):
            self.put(addr, 0)

    def ready(self, pos, neg):
        # Short boundary cases resume at the final post-clear read.
        self.boot()
        self.put(STATE + 68, 0x35D)
        for i in range(3):
            self.put(STATE + 80 + 4*i, 0x55551234 + i)
        super().ready(pos, neg)

    def reopen(self):
        # Reset only test-double counters, not camera state or UI history.
        for off in (8, 24, 52):
            self.put(LOG + off, 0)
        self.run(3)
        self.expect(STATE, 8)
        self.expect(LOG + 8, 0)
        self.run()
        self.expect(STATE, 1)
        self.expect(LOG + 8, 1)
        for off in (16, 20, 24, 40, 44, 48, 52, 56, 60, 64, 96, 100, 104, 112,
                    116, 120, 128, 132, 136):
            self.expect(STATE + off, 0)
        self.op("REPLY", W)
        self.expect(L + 12, 0x02C10000)
        self.expect(L + 16, 0xFFFF0000)
        self.tx = 1

    def next_window(self):
        self.reopen()
        self.receive(base.CAP, base.CHECK)
        self.control(1)
        self.op("REPLY", W)
        self.expect(L + 16, 0xFFFF0001)
        self.tx = 2
        self.receive(base.PARAMS, base.ARM, ack=0xC4)
        self.send(base.SET)
        self.finish(self.on, 7)

    def window(self, deltas):
        for delta in deltas:
            self.timer()
            self.reply(frame(delta))
        self.quiet(128 - len(deltas))
        self.remove(base.AFTER)
        self.quiet(31)
        self.run()
        self.expect(STATE, base.AFTER)
        self.expect(TICKET, 0)
        self.quiet(1)
        self.run()
        self.expect(STATE, 8)


def sequence(s):
    s.start()
    for n, (deltas, ticket, cw, cc) in enumerate([
        ([1], 0, 0, 0), ([-2]*8, 1, 1, 0), ([], 0, 1, 0),
        ([3]*8, 2, 1, 1), ([0, 1, -1], 0, 1, 1), ([-1]*8, 1, 2, 1),
        ([-1]*8, 1, 3, 1), ([1]*8, 2, 3, 2),
    ], 1):
        if n > 1:
            s.next_window()
        s.window(deltas)
        s.expect(WINDOWS, n)
        s.expect(TICKET, ticket)
        if ticket:
            s.run(5)  # pending is not permission to rearm
            s.expect(STATE, 8)
            s.ui()
            s.expect(TICKET, ticket + 2)
            s.expect(AV + 36, ticket)
        s.ui()  # duplicate or unsolicited event
        for addr, value in [(AV + 24, cw+cc), (AV + 40, cw+cc), (AV + 52, cw+cc),
                            (CW, cw), (CC, cc), (STATE + 72, 0)]:
            s.expect(addr, value)
    s.run(20)
    s.ordinary()
    s.expect(STATE, 8)
    s.expect(LOG + 8, 4)
    lines = ["P17 GT00000008 00000000", "ON OFF00000012 00000002", "ER CL 00000000 00000000",
             "TX N  00000080 00000080", "+  -  00000008 00000000", "ZE NA 00000000 00000078",
             "UP DN 00000008 00000000", "PN PX 00000020 00000000", "C6 CH 0000035D 00000000",
             "AV RC 00000004 00000000", "UI CT 6F3BA231 000007D0", "CW CC 00000003 00000002",
             "WN C0 00000008 0000035D"]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR")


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
    s.ready(1, 62)
    s.run()
    s.set(c6=1)
    s.run()
    s.set(c6=0x35D)
    s.blocked(10)
    for key in ("md", "fc", "e70", "c6", "serial"):
        s.ready(1, 0)
        s.run(4)
        if key == "serial":
            s.put(SERIAL, 0)
        else:
            s.set(**{key: 1})
        s.run()
        s.set(md=4, fc=0, e70=0, c6=0x35D)
        s.run(5)
        s.expect(STATE, 9)
        s.expect(LOG + 8, 0)
    for action, code in [("timeout", 7), ("other", 9), ("table", 12), ("unavailable", 3)]:
        s.ready(1, 62)
        s.run()
        if action == "timeout":
            s.run(16)
        else:
            s.put(AV + {"other": 64, "table": 92, "unavailable": 44}[action], 128)
        s.ui()
        s.run(8)
        s.expect(TICKET, code)
        if action == "table":
            s.expect(TICKET + 4, 0x6F4B2BF8)
        s.expect(STATE, 8)
        s.expect(CW, 0)
        s.expect(LOG + 8, 0)
    s.ready(0, 0)
    s.run()
    s.reopen()
    s.receive(base.CAP, 5, bad=True)
    s.stopped()


def build():
    s = Session()
    sequence(s)
    stops(s)
    scenarios14.boundaries(s)
    return s


def faults():
    """Separate script to fit below the stock stepper addresses."""
    s = Session()
    s.boot(False)
    s.run()
    s.set(gt=1)
    s.run()
    s.expect(STATE, 0)
    s.put(STATE, 16)
    s.run()
    s.expect(STATE, 16)
    s.start()
    s.timer()
    s.reply(frame(-1, focus=0x35E))
    s.expect(STATE + 72, 1)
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
    s.ready(1, 62)
    s.run()
    s.put(AV + 64, 1)
    s.put(AV + 84, 0x6F4B3BE8)
    s.set(md=3)
    s.run()
    s.expect(TICKET, 9)
    s.expect(TICKET + 12, 0x6F3C1934)
    s.expect(AV + 40, 0)
    base.gates(s)
    base.checks(s)
    base.interrupts(s)
    base.errors(s)
    return s
