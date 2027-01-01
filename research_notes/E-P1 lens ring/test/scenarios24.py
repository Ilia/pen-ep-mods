"""Unlimited clean renewals and the photographed long-sleep interruption."""
import scenarios12 as base
import scenarios18
import scenarios19
import scenarios21
import scenarios22
import scenarios23
from scenarios10 import STATE, LOG, SERIAL, frame
from scenarios14 import AV, TICKET
from scenarios18 import CW, CC
from scenarios19 import WINDOWS, REASON, DROP
from scenarios22 import GATE
from scenarios23 import WAIT, FOCUS

NEED_HALF = 1 << 16


class Continuous(scenarios23.Release):
    label = "P24 GT"
    passive_wait = NEED_HALF | 220

    def sleep(self):
        self.set(lv=0)
        self.remove()
        self.expect(REASON, 2)
        self.expect(WAIT, NEED_HALF | 240)
        self.expect(STATE + 100, 2)

    def turn(self, delta, focus, count=8):
        for _ in range(count):
            self.timer()
            self.reply(frame(delta, focus=focus))
        self.run()
        self.ui()


def long_sleep(s):
    s.start()
    # Probe 23 after extended sleep: matched counts at the stop, a
    # different live focus after waking, no pending wake or rejected read.
    s.set(c6=0x745)
    for addr, value in ((STATE + 68, 0x745), (STATE + 20, 0x184),
                        (STATE + 40, 0x184), (STATE + 44, 1),
                        (DROP, 4), (WINDOWS, 3), (CW, 10), (CC, 6)):
        s.put(addr, value)
    s.sleep()
    s.expect(GATE, 0x07450002)
    s.keys(1)
    s.run(480)  # a contact while LV is down cannot qualify
    s.expect(WAIT, NEED_HALF | 240)
    s.expect(LOG + 8, 4)
    s.keys(3)
    s.set(lv=1, c6=0x710)
    # While waiting for the wake key only the automatic path may
    # query mode and both focus settings, not the manual P detector.
    s.put(0x603001F0, 0)
    s.run()
    s.expect(0x603001F0, 3)
    s.run(15)
    s.expect(STATE, 9)
    s.expect(WAIT, NEED_HALF | 224)
    lines = [s.label + "00000009 00000000", "ON OFF00000012 00000002", "ER CL 00000000 00000000",
             "TX N  00000184 00000184", "+  -  00000001 00000000", "DR BR 00000004 00000000",
             "WN RS 00000003 00000002", "FG FS 00000002 00000745", "C6 CH 00000710 00000000",
             "AV RC 00000000 00000000", "KY WT 00000003 000000E0", "CW CC 0000000A 00000006",
             "AT C0 00000000 00000745"]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR")
    for keys in (0, 2, 3):
        s.keys(keys)
        s.run(20)
        s.expect(FOCUS, 0)
    s.expect(WAIT, NEED_HALF | 164)
    s.keys(1)
    s.set(e76=1)
    s.run(4)
    s.expect(WAIT, 160)
    s.set(e76=0)
    s.run(20)
    s.expect(STATE, 9)
    s.expect(FOCUS, 0)
    s.keys(3)
    s.run(15)
    lines[10] = "KY ST 00000003 0000000F"
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR", 1)
    s.settled(0x711)
    s.recheck()
    s.expect(WINDOWS, 3)
    s.expect(DROP, 4)
    s.ui()
    s.turn(-1, 0x711, 7)
    s.expect(AV + 40, 0)
    s.turn(-1, 0x711, 1)
    s.expect(CW, 11)
    s.run(8)
    s.turn(1, 0x711)
    s.expect(CC, 7)
    s.expect(AV + 40, 2)
    s.shot()
    s.settled(0x35D)
    s.recheck()
    s.complete(4)
    s.next_window()
    s.expect(STATE, 7)
    s.expect(WINDOWS, 4)
    s.expect(DROP, 4)


def renewals(s):
    s.start()
    for n in range(1, 10):
        s.complete(n)
        s.next_window()
        s.expect(WINDOWS, n)
        s.expect(STATE, 7)
        if n in (4, 9):
            s.turn(-1 if n == 4 else 1, 0x35D)
    s.expect(CW, 1)
    s.expect(CC, 1)
    s.expect(AV + 40, 2)
    # WN is diagnostic only, including at unsigned wraparound.
    s.put(WINDOWS, 0xFFFFFFFF)
    s.complete(0)
    s.next_window()
    s.expect(STATE, 7)


def fallback(s):
    s.start()
    s.sleep()
    s.set(lv=1)
    s.run(240)
    s.expect(WAIT, NEED_HALF)
    s.keys(1)
    s.run()
    s.keys(3)
    s.run(20)
    s.expect(STATE, 9)
    s.expect(LOG + 8, 4)
    s.gesture()
    s.reactivate(0x35D)
    s.expect(WAIT, 0)
    s.expect(STATE, 7)
    s.sleep()
    s.keys(1)
    s.set(lv=1)
    s.run()
    s.settled(0x35D)
    s.receive(base.CAP, 5, bad=True)
    s.stopped()
    # An unrelated interruption must keep the receiver diagnostics.
    s.start()
    s.set(e70=1)
    s.remove()
    lines = [s.label + "00000009 00000000", "ON OFF00000012 00000002", "ER CL 00000000 00000000",
             "TX N  00000000 00000000", "+  -  00000000 00000000", "DR BR 00000000 00000000",
             "WN RS 00000000 00000002", "FG FS 00000007 0000035D", "C6 CH 0000035D 00000000",
             "AV RC 00000000 00000000", "UI CT 00000000 00000000", "CW CC 00000000 00000000",
             "AT C0 00000000 0000035D"]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR", len(s.screens) - 1)


def refuse(s):
    for addr, bad in ((SERIAL, 0), (STATE + 72, 1), (STATE + 108, 1),
                      (STATE + 100, 0), (TICKET, 13), (TICKET, 1),
                      (STATE + 196, 0x10000), (STATE + 200, 0x10000)):
        s.start()
        s.sleep()
        s.put(addr, bad)
        s.run()
        if addr == SERIAL:
            s.put(addr, 0x55551234)
            s.expect(STATE + 92, 1)
        s.keys(1)
        s.set(lv=1)
        s.run()
        s.keys(3)
        s.run(32)
        s.expect(STATE, 9)
        s.expect(LOG + 8, 4)
        s.expect(AV + 40, 0)
    s.start()
    s.set(c6=0x35E, lv=0)
    s.remove()
    s.expect(WAIT, 0)
    s.after()
    s.set(lv=0)
    s.run()
    s.expect(STATE, 9)
    s.expect(WAIT, 0)
    s.start()
    s.sleep()
    s.set(lv=1, md=5)
    s.keys(1)
    s.run()
    s.set(md=4)
    s.keys(3)
    s.run(24)
    s.expect(STATE, 9)
    s.expect(LOG + 8, 4)


def build():
    s = Continuous()
    long_sleep(s)
    fallback(s)
    refuse(s)
    renewals(s)
    return s


def restart():
    s = Continuous()
    scenarios22.gates(s)
    scenarios22.refuse(s)
    return s


def live():
    s = Continuous()
    for scenario in (scenarios19.pauses, scenarios19.late_ui, scenarios19.sustained,
                     scenarios19.stops, scenarios18.cutoff, scenarios18.guards, scenarios21.beyond):
        scenario(s)
    return s
