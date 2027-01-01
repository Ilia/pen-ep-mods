"""Manual restart after sleep, release or clean completion, never on wake alone."""
import scenarios12 as base
import scenarios18
import scenarios19
import scenarios21
from scenarios10 import LOG, SERIAL, STATE, W, frame
from scenarios14 import AV, TICKET
from scenarios18 import CW, CC
from scenarios19 import REASON, WINDOWS

GATE, REPLY, FLAGS = STATE + 192, STATE + 196, STATE + 200


class Manual(scenarios21.Beyond):
    label, state_size = "P22 GT", 276

    def boot(self, ready=True):
        super().boot(ready)
        for addr in (GATE, REPLY, FLAGS):
            self.put(addr, 0)

    def gesture(self, stopped=9):
        self.set(md=3)
        self.run(11)
        self.expect(STATE, stopped)
        self.run()
        self.expect(STATE, base.WAIT_A)
        self.expect(LOG + 8, 4)
        self.set(md=4)
        # Reset only the fake transport log for the next inquiry.
        self.put(LOG + 8, 0)
        self.put(LOG + 52, 0)
        self.tx = 0

    def reactivate(self, focus):
        self.dispatch()
        for addr in (GATE, REPLY, FLAGS, REASON, WINDOWS, TICKET, CW, CC,
                     STATE + 24, STATE + 40, STATE + 76, STATE + 112):
            self.expect(addr, 0)
        self.expect(STATE + 68, focus)
        self.receive(base.CAP, base.CHECK)
        self.control(1)
        self.op("REPLY", W)
        self.tx = 2
        self.receive(base.PARAMS, base.ARM, ack=0xC4)
        self.send(base.SET)
        self.finish(self.on, 7)
        self.run(8)


def sleep(s):
    s.start()
    s.burst([-1] * 8)
    s.ui()
    s.expect(CW, 1)
    s.timer()
    s.set(lv=0)
    s.reply(frame(1, focus=0x4E3, flags=0x81))
    s.set(lv=1, e70=1)  # wake with shutter; preserve original gate
    s.remove()
    s.set(e70=0)
    s.run(32)
    s.expect(STATE, 9)
    s.expect(LOG + 8, 4)
    lines = [s.label + "00000009 00000000", "ON OFF00000012 00000002", "ER CL 00000000 00000000",
             "TX N  00000009 00000008", "RF FL 000004E3 00000081", "DR BR 00000000 00000001",
             "WN RS 00000000 00000002", "FG FS 00000002 0000035D", "C6 CH 000004E3 00000000",
             "AV RC 00000003 00000000", "UI CT 6F3BA231 000007D0", "CW CC 00000001 00000000",
             "AT C0 00000008 0000035D"]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR", len(s.screens) - 1)
    s.set(md=3)
    s.run(11)
    s.set(md=4)
    s.run(16)  # passing through P briefly must not suffice
    s.set(md=3)
    s.run(11)
    s.set(e74=1)
    s.run()
    s.set(e74=0, c6=0x4A1)
    s.gesture()
    s.run(11)
    s.set(am=1)
    s.run(16)
    s.expect(STATE, base.WAIT_A)
    s.set(am=0)
    s.reactivate(0x4A1)
    s.ui()
    s.expect(AV + 40, 1)
    for _ in range(8):
        s.timer()
        s.reply(frame(1, focus=0x4A1))
    s.run()
    s.ui()
    s.expect(CC, 1)
    s.expect(AV + 40, 2)
    s.set(e70=1)
    s.remove()
    s.set(e70=0)
    s.gesture()
    s.reactivate(0x4A1)
    s.expect(STATE, 7)
    s.expect(AV + 40, 2)


def gates(s):
    for key, value, normal, code in (
        ("mov", 0, 60, 1), ("lv", 0, 1, 2), ("tf1", 1, 0, 3),
        ("tf2", 1, 0, 4), ("tf6", 1, 0, 5), ("gt", 1, 0, 6),
        ("e70", 256, 0, 7), ("e74", 256, 0, 8), ("e76", 1, 0, 9),
        ("md", 5, 4, 11), ("fc", 1, 0, 12), ("am", 1, 0, 13),
        ("a4", 0x10000, 0, 14), ("a4", 0x10000000, 0, 15)
    ):
        s.start()
        s.set(**{key: value})
        s.ordinary()
        s.set(**{key: normal})
        s.remove()
        s.expect(REASON, 2)
        s.expect(GATE, 0x035D0000 | code)
        if code in (1, 2, 7, 8, 9, 11):
            s.gesture()
        else:
            s.set(md=3)
            s.run(16)
            s.expect(STATE, 9)
            s.expect(LOG + 8, 4)


def refuse(s):
    s.start()
    s.put(STATE + 104, 1535)
    s.remove()
    s.expect(REASON, 0)
    s.start()
    s.set(c6=0x360)
    s.remove()
    s.expect(REASON, 3)
    s.expect(GATE, 0x03600000)
    s.start()
    s.put(SERIAL, 0)
    s.run()
    s.expect(STATE, base.UNCERTAIN)
    s.expect(REASON, 1)
    s.expect(GATE, 0x035D0000)
    # Resume at a cleared live-view stop, varying one unsafe condition.
    for offset, value in ((8, 1), (72, 1), (92, 1), (96, 0), (100, 0),
                          (108, 1), (116, 0), (116, 0x01010000), (120, 1),
                          (120, 2), (120, 13), (120, 8), (124, 1), (180, 0),
                          (180, 3), (200, 0x10000), (200, 0x10000000)):
        s.active()
        s.put(STATE, 9)
        s.put(STATE + 100, 2)
        s.put(REASON, 2)
        s.put(GATE, 2)
        s.put(STATE + offset, value)
        s.set(md=3)
        s.run(16)
        s.set(md=4)
        s.run(16)
        s.expect(STATE, 9)
        s.expect(LOG + 8, 0)
    s.start()
    s.set(e74=1)
    s.remove()
    s.set(e74=0)
    s.gesture()
    s.run(11)
    s.put(SERIAL, 0)
    s.run()
    s.put(SERIAL, 0x55551234)
    s.set(md=3)
    s.run(16)
    s.expect(STATE, 9)
    s.expect(LOG + 8, 0)
    s.start()
    s.set(e76=1)
    s.remove()
    s.set(e76=0)
    s.gesture()
    s.dispatch()
    s.receive(base.CAP, 5, bad=True)
    s.stopped()


def restart(trial=Manual):
    s = trial()
    scenarios19.sequence(s)
    s.gesture(8)
    s.reactivate(0x35D)
    s.expect(STATE, 7)
    sleep(s)
    gates(s)
    refuse(s)
    return s


def build():
    s = scenarios19.build(Manual)
    scenarios21.beyond(s)
    return s


def faults():
    return scenarios18.faults(Manual)
