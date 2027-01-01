"""Resume in A only after the observed release interruption and fresh checks."""
import scenarios12 as base
import scenarios18
import scenarios19
import scenarios21
import scenarios22
from scenarios10 import STATE, L, W, LOG, SERIAL, frame
from scenarios14 import AV, CONTEXT, DIAL, QUEUE, TICKET
from scenarios18 import CW, CC
from scenarios19 import WINDOWS, REASON
from scenarios22 import GATE

WAIT, FOCUS = STATE + 60, STATE + 64


class Release(scenarios22.Manual):
    label = "P23 GT"
    passive_wait = 0

    def keys(self, released):
        # Other scanner bits are unrelated to the two shutter switches.
        self.op("P8", 0x601E5D5C, 0xFD | (released & 2))
        self.op("P8", 0x601E5D48, 0xFE | (released & 1))

    def boot(self, ready=True):
        super().boot(ready)
        self.put(WAIT, 0)
        self.put(FOCUS, 0)
        self.keys(3)

    def shot(self):
        self.keys(0)
        self.set(e76=1)
        self.remove()
        self.expect(REASON, 2)
        self.expect(WAIT, 238)
        self.set(e76=0)

    def settled(self, focus):
        self.keys(3)
        self.set(c6=focus)
        self.run(15)
        self.expect(STATE, 9)
        self.expect(LOG + 8, 4)
        self.expect(FOCUS, (15 << 16) | focus)
        for offset in (8, 24, 52):
            self.put(LOG + offset, 0)
        self.run()
        self.expect(STATE, 1)
        self.expect(LOG + 8, 1)
        self.expect(STATE + 68, focus)
        for addr in (WAIT, FOCUS, REASON, GATE, TICKET, STATE + 24, STATE + 40,
                     STATE + 76, STATE + 112, STATE + 148, STATE + 152,
                     STATE + 156, STATE + 168, STATE + 176, STATE + 188):
            self.expect(addr, 0)
        self.op("REPLY", W)
        self.expect(L + 16, 0xFFFF0000)
        self.tx = 1

    def recheck(self):
        self.receive(base.CAP, base.CHECK)
        self.control(1)
        self.op("REPLY", W)
        self.expect(L + 16, 0xFFFF0001)
        self.tx = 2
        self.receive(base.PARAMS, base.ARM, ack=0xC4)
        self.send(base.SET)
        self.finish(self.on, 7)
        self.run(6)


def capture(s):
    s.start()
    s.set(c6=0x287)
    s.put(STATE + 68, 0x287)
    s.put(STATE + 40, 0x119)
    s.put(STATE + 20, 0x119)
    s.put(STATE + 44, 0x12)
    s.put(STATE + 148, 0x12)
    s.put(STATE + 168, 0xB5)
    s.put(STATE + 188, 2)
    s.put(CC, 2)
    s.put(TICKET, 4)
    s.put(STATE + 156, 7)  # partial motion cannot cross a shot
    s.shot()
    s.expect(GATE, 0x02870009)
    s.set(c6=0x4DE)
    for keys in (0, 1, 2):
        s.keys(keys)
        s.run(18)
        s.expect(STATE, 9)
        s.expect(FOCUS, 0)
    s.keys(3)
    s.run(15)
    s.expect(FOCUS, 0x000F04DE)
    lines = [s.label + "00000009 00000000", "ON OFF00000012 00000002", "ER CL 00000000 00000000",
             "TX N  00000119 00000119", "+  -  00000012 00000000", "DR BR 00000000 00000002",
             "WN RS 00000000 00000002", "FG FS 00000009 00000287", "C6 CH 000004DE 00000000",
             "AV RC 00000004 00000000", "KY ST 00000003 0000000F", "CW CC 00000000 00000002",
             "AT C0 000000B5 00000287"]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR")
    s.set(c6=0x4DF)
    s.run(15)
    s.expect(FOCUS, 0x000F04DF)
    s.keys(1)
    s.run()
    s.expect(FOCUS, 0x4DF)
    s.settled(0x4DF)
    s.recheck()
    s.expect(CC, 2)
    s.ui()  # old wake
    for _ in range(7):
        s.timer()
        s.reply(frame(-1, focus=0x4DF))
    s.run()
    s.expect(AV + 24, 0)
    s.timer()
    s.reply(frame(-1, focus=0x4DF))
    s.run()
    s.ui()
    s.expect(CW, 1)
    s.expect(AV + 40, 1)
    s.shot()
    s.settled(0x35D)
    s.recheck()
    s.burst([1] * 8)
    s.ui()
    s.expect(CC, 3)
    s.expect(AV + 40, 2)
    s.complete(1)
    s.next_window()
    s.shot()
    s.settled(0x35D)
    s.recheck()
    s.expect(WINDOWS, 1)
    s.expect(STATE, 7)


def blockers(s):
    s.start()
    s.shot()
    s.keys(3)
    for key, value, normal in (("mov", 0, 60), ("lv", 0, 1), ("e70", 1, 0),
                               ("e74", 1, 0), ("e76", 1, 0)):
        s.run(15)
        s.set(**{key: value})
        s.run()
        s.set(**{key: normal})
        s.expect(STATE, 9)
        s.expect(FOCUS, 0x35D)
    for addr, normal in ((CONTEXT, 4), (DIAL, 0x02030040), (QUEUE, 1)):
        s.run(15)
        s.op("P16" if addr == CONTEXT else "P32", addr, 0)
        s.run()
        s.expect(FOCUS, 0x35D)
        s.op("P16" if addr == CONTEXT else "P32", addr, normal)
    s.settled(0x35D)
    s.receive(base.CAP, 5, bad=True)
    s.stopped()
    for key, value, normal in (("md", 5, 4), ("fc", 1, 0), ("am", 1, 0),
                               ("a4", 0x10000, 0), ("a4", 0x10000000, 0), ("gt", 1, 0)):
        s.start()
        s.shot()
        s.keys(3)
        s.run(15)
        s.set(e76=1, **{key: value})
        s.run()
        s.set(e76=0, **{key: normal})
        s.run(24)
        s.expect(STATE, 9)
        s.expect(WAIT, 0)
        s.expect(FOCUS, 0x35D)
        s.expect(LOG + 8, 4)
    s.start()
    s.shot()
    s.run(238)
    s.expect(WAIT, 0)
    s.keys(3)
    s.run(30)
    s.expect(STATE, 9)
    s.gesture()
    s.reactivate(0x35D)
    s.expect(STATE, 7)


def unsafe(s):
    for offset, value in ((8, 1), (100, 0), (108, 1), (120, 1), (120, 13),
                          (124, 1), (196, 0x10000), (200, 0x10000000)):
        s.start()
        s.shot()
        s.put(STATE + offset, value)
        s.keys(3)
        s.run(20)
        s.expect(STATE, 9)
        s.expect(WAIT, 0)
        s.expect(LOG + 8, 4)
    s.start()
    s.shot()
    s.put(SERIAL, 0)
    s.keys(3)
    s.run(20)
    s.expect(STATE, 9)
    s.expect(WAIT, 0)
    s.start()
    s.set(e76=1, c6=0x35E)
    s.remove()
    s.set(e76=0)
    s.run(20)
    s.expect(STATE, 9)
    s.expect(WAIT, 0)
    s.after()
    s.set(e76=1)
    s.run()
    s.set(e76=0)
    s.run(20)
    s.expect(STATE, 9)
    s.expect(WAIT, 0)
    for key in ("e70", "e74", "lv"):
        s.start()
        s.set(**{key: int(key != "lv")})
        s.remove()
        s.set(**{key: int(key == "lv")})
        s.run(20)
        s.expect(STATE, 9)
        s.expect(WAIT, s.passive_wait if key == "lv" else 0)


def second_press(s):
    # Shutter scanner changes first; AF and release cells are still idle.
    s.start()
    s.shot()
    s.settled(0x35D)
    s.receive(base.CAP, base.CHECK)
    s.control(1)
    s.keys(1)
    s.op("REPLY", W)
    s.terminal(3, 0x7001)
    s.expect(STATE + 96, 0)
    s.arm()
    s.control(base.SET)
    s.keys(2)
    s.op("REPLY", W)
    s.terminal(3, 0x7001)
    s.op("E8", STATE + 119, 0)
    for keys in (1, 2):
        s.start()
        s.burst([-1] * 8)
        s.expect(TICKET, 1)
        s.keys(keys)
        s.blocked(0)
        s.keys(3)
        s.ui()
        s.expect(AV + 40, 0)
    # An actual outstanding wake at release must prevent recycling.
    s.start()
    s.burst([1] * 8)
    s.set(e76=1)
    s.remove()
    s.set(e76=0)
    s.ui()
    s.run(20)
    s.expect(STATE, 9)
    s.expect(WAIT, 0)
    s.expect(AV + 40, 0)


def handoff(s):
    s.start()
    s.shot()
    # Exactly one mode read plus the two focus settings. Don't enter
    # manual P detection concurrently with the automatic A dwell.
    for keys in (1, 3):
        s.keys(keys)
        s.put(0x603001F0, 0)
        s.run()
        s.expect(0x603001F0, 3)
    s.gesture()
    s.reactivate(0x35D)
    s.burst([0, 1, -1])
    for off in (44, 48, 52):
        s.expect(STATE + off, 1)
    s.expect(AV + 40, 0)


def build(trial=Release):
    s = trial()
    capture(s)
    blockers(s)
    unsafe(s)
    second_press(s)
    handoff(s)
    return s


def live():
    s = scenarios19.build(Release)
    scenarios21.beyond(s)
    return s


def faults():
    return scenarios18.faults(Release)
