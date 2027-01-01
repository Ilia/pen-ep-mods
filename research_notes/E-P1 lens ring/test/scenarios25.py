"""Read-only private capability and status on any native lens (45/25mm)."""
import scenarios8
from scenarios8 import STATE, LOG, L, W, BUF, MSG, poll

CAP = bytes.fromhex("01 00 00 00 01")  # N=1, word 0x01000000 (25mm v1.1)


class Trial(scenarios8.Trial):
    label = "P25 ID"


def motion(s):
    guard = 0xAF33DA80 + 230
    s.op("P8", guard, 0x5A)
    s.arm()
    s.set(c6=0x35E)
    s.dispatch()
    s.run(5)  # still in flight: no second enqueue
    s.expect(LOG + 8, 2)
    s.receive(poll())
    s.set(c6=0x35D)
    for delta in (0, 32767, 2, -32768, -3):
        s.dispatch()
        s.receive(poll(delta))
    s.run()
    lines = ["P25 ID0000110A 0000002A", "ST ER 00000007 00000000", "TX N  00000007 00000006",
             "W1 SW 01000000 87452301", "AK LN 000000C7 00000025", "+  -  00000002 00000002",
             "ZE NA 00000001 00000001", "UP DN 00008001 00008003", "NZ GT FFFFFFFD 00000000",
             "C6 CH 0000035D 00000009"]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR")
    s.op("WIPE")
    s.set(gt=0x1234)
    s.run()
    s.expect(STATE, 9)
    lines[0] = "P25 ID0000110A 0000002B"
    lines[1] = "ST ER 00000009 00000000"
    lines[8] = "NZ GT FFFFFFFD 00001234"
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR", 1)
    s.op("E8", 0xAF33DA80 + 14, 32)
    s.op("E8", guard, 0x5A)
    s.set(gt=0)
    s.stopped()
    s.arm()
    for i in range(64):
        s.dispatch()
        s.receive(poll(1), 8 if i == 63 else 7)
    s.expect(STATE + 40, 64)
    s.expect(STATE + 44, 64)
    s.expect(STATE + 64, 64)
    s.stopped()


def capabilities(s):
    # A valid empty list or zero word ends without any private poll.
    for data, result in ((b"\0", 6), (b"\1", 5), (b"\2" + CAP[1:], 5),
                         (bytes.fromhex("01 00 00 00 00"), 6)):
        s.boot()
        s.dispatch()
        s.receive(data, result)
        s.stopped()
    # The original 17mm word also earns a window, without enabling it.
    s.boot()
    s.dispatch()
    s.receive(bytes.fromhex("01 01 00 00 20"))
    s.dispatch()
    s.receive(poll(1))


def identity(s):
    # No 17mm model, focal-length or version whitelist on this probe.
    s.boot()
    s.set(id=0x1234)
    s.put(0x601E77C4, 0xDEADBEEF)
    s.put(0x601E77F4, 0x0045002D)
    s.op("P16", 0x601E7804, 0x0101)
    s.dispatch()
    s.stopped()
    # The shooting gates still apply.
    s.boot()
    for key, off, on in [("md", 3, 4), ("fc", 1, 0), ("am", 1, 0), ("lk", 0, 1),
                         ("li0", 1, 0), ("li1", 1, 0), ("gt", 1, 0), ("tf1", 1, 0),
                         ("tf2", 1, 0), ("tf6", 1, 0), ("e70", 1, 0), ("e74", 1, 0),
                         ("e76", 1, 0), ("mov", 0, 60), ("lv", 0, 1)]:
        s.run()
        s.expect(STATE + 12, 1)
        s.set(**{key: off})
        s.run()
        s.expect(STATE + 12, 0)
        s.set(**{key: on})


def gates(s):
    for addr, value in [(MSG + 4, 0), (W + 16, BUF), (MSG + 14, 1), (STATE, 7),
                        (0x6023EC74, 1), (LOG + 20, 0), (STATE + 80, 1)]:
        s.arm()
        s.queue()
        s.put(BUF, 0x50)
        s.op("P16" if addr in (MSG + 14, 0x6023EC74) else "P32", addr, value)
        s.op("REPLY", W)
        s.terminal(3, 0x7002 if addr == LOG + 20 else 0x7001)
    s.arm()
    s.queue()
    s.op("CB", W, 0)
    s.expect(STATE, 4)
    s.boot()
    s.queue()
    s.put(W, 0)
    s.op("REPLY", W)
    s.expect(L + 4, 0x6F1D89CE)
    s.expect(L + 8, 1)


def build():
    s = Trial()
    # The inherited helpers read the capability reply from scenarios8's
    # module global. Substitute it only while this script runs, so the
    # original 17mm scenarios are unaffected.
    old_cap = scenarios8.CAP
    scenarios8.CAP = CAP
    try:
        motion(s)
        capabilities(s)
        identity(s)
        scenarios8.failures(s)
        gates(s)
    finally:
        scenarios8.CAP = old_cap
    return s
