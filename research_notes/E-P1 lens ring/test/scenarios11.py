"""E068: fresh page zero then a single ring metadata inquiry, never a write."""
from scenarios8 import Trial, MSG, STATE, W, L, BUF, LOG, CAP
from scenarios10 import INFO, FOCAL, SERIAL, VERSION

DATA = bytes.fromhex("0b 0b 04 01")


class Metadata(Trial):
    state_size, shadow_size = 128, 230

    def boot(self):
        super().boot()
        self.set(a4=1, e70=0, li1=0)
        self.put(INFO, 0x34100)
        self.put(FOCAL, 0x00110011)
        self.op("P16", VERSION, 0x1100)
        for i in range(3):
            self.put(SERIAL + 4*i, 0x55551234 + i)
        self.put(STATE + 56, 0xAA55AA55)

    def queue(self):
        if not self.tx:
            return super().queue()
        self.put(LOG + 24, 0)
        self.run()
        self.expect(STATE, 1)
        self.expect(LOG + 8, 2)
        self.expect(W, MSG)
        self.expect(W + 16, MSG + 12)
        self.expect(MSG + 12, 0x50)

    def second(self):
        self.arm()
        self.queue()
        for off in range(0, 40, 4):
            self.put(L + off, 0xAAAAAAAA)
        self.op("REPLY", W)
        self.tx = 2
        self.expect(STATE, 2)
        self.expect(LOG + 52, 2)
        self.expect(LOG + 56, 1)
        self.expect(L + 8, 0)
        self.expect(L + 12, 0x02C10000)
        self.expect(L + 16, 0xFFFF0001)
        self.op("E16", L + 20, 0)
        self.expect(L + 24, BUF)
        self.expect(L + 28, 0xAAAAAAAA)
        self.expect(L + 32, 0xAAAAAAAA)


def success(s):
    s.second()
    # A normal live-view pass can occur while the lens is answering.
    # It must neither cancel the read nor enqueue a third request.
    s.run(2)
    s.expect(STATE, 2)
    s.expect(STATE + 16, 0)
    s.expect(LOG + 8, 2)
    s.receive(DATA, 8, ack=0xC4)
    s.expect(STATE + 56, 0xAA55AA55)
    s.run()
    lines = ["P11 GT00000008 00000000", "FW FL 00001100 00110011", "ID IN 0000110A 00034100",
             "TX ER 00000002 00000000", "AK LN 000000C4 00000005", "W1 P1 20000001 01040B0B",
             "LO HI 00000B0B 00000104", "C6 C0 0000035D 0000035D",
             "LK LI 00000001 00000000", "A4 DW 00000001 0000000C"]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR")
    s.op("WIPE")
    s.run()
    s.op("SCR")
    s.op("E8", 0xAF33DA80 + 14, 32)
    s.set(md=3)
    s.run()
    s.set(md=4)
    s.stopped()
    s.second()
    s.receive(bytes.fromhex("fe ef cd ab"), 6, ack=0xC4)
    s.set(gt=2, c6=0x1234, li0=0x23, li1=0x56)
    s.run()
    lines[0] = "P11 GT00000006 00000002"
    lines[5:9] = ["W1 P1 20000001 ABCDEFFE", "LO HI 0000EFFE 0000ABCD", "C6 C0 00001234 0000035D",
                  "LK LI 00000001 00005623"]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR", 1)
    s.stopped()


def gates(s):
    s.boot()
    for key, off, on in [
        ("md", 3, 4), ("fc", 2, 0), ("am", 1, 0), ("lk", 0, 1), ("id", 0x110B, 0x110A),
        ("li0", 1, 0), ("li1", 1, 0), ("gt", 1, 0), ("tf1", 1, 0), ("tf2", 1, 0), ("tf6", 1, 0),
        ("e70", 1, 0), ("e74", 1, 0), ("e76", 1, 0), ("mov", 0, 60), ("lv", 0, 1),
        ("a4", 0x10000, 1), ("a4", 0x10000000, 1),
    ]:
        s.run()
        s.expect(STATE + 12, 1)
        s.set(**{key: off})
        s.run()
        s.expect(STATE + 12, 0)
        s.set(**{key: on})
    for addr, val in ((INFO, 0x34101), (FOCAL, 0x002D002D), (VERSION, 0x1200), (VERSION, 0x1000)):
        s.boot()
        s.put(addr, val)
        s.stopped()
    s.boot()
    s.queue()
    s.put(W, 0)
    s.op("REPLY", W)
    s.expect(L + 4, 0x6F1D89CE)
    s.expect(L + 8, 1)
    s.op("E16", L + 14, 0xE0C2)
    s.boot()
    s.queue()
    s.op("CB", W, 0)
    s.expect(STATE, 4)
    s.stopped(cancelled=1)


def interrupts(s):
    for addr, value in [(MSG + 4, 0), (W + 16, BUF), (MSG + 14, 1), (STATE, 7),
                        (LOG + 20, 0), (STATE + 24, 1), (SERIAL + 8, 0), (None, 0)]:
        s.arm()
        s.queue()
        s.put(BUF, 0x50)
        if addr is None:
            s.set(e74=1)
            s.run()
            s.set(e74=0)
            s.expect(STATE + 16, 1)
        else:
            s.op("P16" if addr == MSG + 14 else "P32", addr, value)
        s.op("REPLY", W)
        s.terminal(3, 0x7002 if addr == LOG + 20 else 0x7001)
        s.stopped(cancelled=1)
    s.arm()
    s.put(STATE + 20, 2)
    s.queue()
    s.op("REPLY", W)
    s.expect(STATE + 8, 0x7001)
    s.stopped(cancelled=1)
    s.arm()
    s.op("P8", SERIAL, 0)
    s.run()
    s.expect(STATE, 9)
    s.stopped()
    s.arm()
    s.set(c6=0x35E)
    s.run()
    s.expect(STATE, 9)
    s.stopped()
    s.second()
    s.set(lk=0)
    s.run()
    s.set(lk=1)
    s.expect(STATE + 16, 1)
    s.receive(DATA, 9, ack=0xC4)
    s.expect(STATE + 28, 0)
    s.stopped()


def failures(s):
    for data, result, opts in [
        (b"\0", 5, {}), (CAP[:-1] + b"\0", 6, {}), (b"\2" + CAP[1:], 5, {}),
        (CAP, 5, {"ack": 0xC4}), (CAP, 5, {"bad": True}), (CAP, 3, {"error": 0x6C04}),
        (CAP + b"\0", 5, {}), (CAP, 5, {"length": 8225}),
    ]:
        s.boot()
        s.dispatch()
        s.receive(data, result, **opts)
        s.stopped()
    for off in (8, 14, 15, 16, None):
        s.second()
        if off:
            s.op("P8", L + off, 0 if off == 16 else 1)
        s.receive(DATA, 5, ack=0xC4 if off else 0xC3)
        s.stopped()
    for data, result, opts in [
        (DATA[:-1], 5, {}), (DATA + b"\0", 5, {}), (DATA, 5, {"bad": True}),
        (DATA, 3, {"error": 0x6C17}), (DATA, 5, {"length": 0}),
    ]:
        s.second()
        s.receive(data, result, ack=0xC4, **opts)
        s.expect(STATE + 28, 0)
        s.stopped()


def build():
    s = Metadata()
    success(s)
    gates(s)
    interrupts(s)
    failures(s)
    return s
