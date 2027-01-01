"""Reproduce the photographed cutoff and prove the next window can step."""
import scenarios18
import scenarios19
from scenarios10 import STATE, LOG
from scenarios14 import AV
from scenarios18 import CW, CC
from scenarios19 import WINDOWS, REASON


class Renew(scenarios19.Resume):
    label, pass_limit = "P20 GT", 1536


def timing(trial=Renew):
    s = trial()
    s.start()
    # Exercise real timer replies interleaved with LV updates. The
    # aggregate rate is inferred, not a trace of individual packets.
    for _ in range(15):
        s.quiet(60)
        s.run(64)
    s.quiet(58)
    s.run(61)
    s.expect(STATE + 104, 1023)
    s.expect(STATE + 40, 0x3BE)
    s.expect(STATE, 7)
    if trial is scenarios19.Resume:
        s.remove()
        s.expect(STATE, 9)
        s.expect(REASON, 0)
        s.expect(WINDOWS, 0)
        return s
    s.run()
    s.expect(STATE, 7)
    s.expect(LOG + 8, 3)
    s.burst([-1]*8)
    s.ui()
    s.expect(CW, 1)
    s.quiet(58)
    s.expect(STATE + 40, 1024)
    s.remove(scenarios19.base.AFTER)
    s.quiet(32)
    s.run()
    s.expect(WINDOWS, 1)
    s.next_window()
    s.burst([1]*8)
    s.ui()
    s.expect(STATE, 7)
    s.expect(CC, 1)
    s.expect(CW, 1)
    s.expect(AV + 40, 2)
    s.expect(STATE + 72, 0)
    s.set(e70=1)
    s.remove()
    s.expect(REASON, 2)
    return s


def build():
    s = scenarios19.build(Renew)
    s.start()
    s.put(STATE + 104, 1534)
    s.run()
    s.expect(STATE, 7)
    s.remove()
    s.expect(STATE, 9)
    s.expect(STATE + 104, 1536)
    return s


def faults():
    return scenarios18.faults(Renew)
