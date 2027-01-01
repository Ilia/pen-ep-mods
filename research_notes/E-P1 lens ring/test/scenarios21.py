"""Cross the probe 20 camera endpoint with real UI dispatches."""
import scenarios18
import scenarios19
import scenarios20
from scenarios10 import STATE
from scenarios14 import AV
from scenarios18 import CW, CC
from scenarios19 import REASON


class Beyond(scenarios20.Renew):
    label, step_limit = "P21 GT", None


def beyond(s):
    s.start()
    s.put(AV + 60, 1)  # dispatch each wake inside the send
    for n in range(1, 13):
        s.counts(0, n * 8)
        s.run(3)
    s.run(8)
    for n in range(1, 13):
        s.counts(n * 8, 96)
        s.run(3)
    s.expect(CW, 12)
    s.expect(CC, 12)
    s.complete(1)
    s.next_window()
    for n in range(1, 11):
        s.counts(0, n * 8)
        s.run(3)
    s.run(8)
    for n in range(1, 15):
        if n == 13:
            s.run(8)
        s.counts(n * 8, 80)
        s.run(3)
    # The photographed 0x16 / 0x1A endpoint used to latch stop here.
    s.run(8)
    s.expect(STATE, 7)
    s.expect(CW, 22)
    s.expect(CC, 26)
    s.expect(AV + 40, 48)
    s.burst([-1]*8)
    s.expect(CW, 23)
    s.run(8)
    s.burst([1]*8)
    s.expect(CC, 27)
    s.complete(2)
    s.next_window()
    s.run(10)
    s.expect(AV + 40, 50)
    s.burst([-1]*8)
    s.expect(CW, 24)
    s.expect(AV + 40, 51)
    s.expect(STATE + 72, 0)
    s.set(e70=1)
    s.remove()
    s.expect(REASON, 2)
    s.set(e70=0)
    s.run(10)
    s.expect(STATE, 9)
    s.expect(AV + 40, 51)


def build():
    s = scenarios19.build(Beyond)
    beyond(s)
    return s


def faults():
    return scenarios18.faults(Beyond)
