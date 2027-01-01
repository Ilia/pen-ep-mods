"""Stock queue + builder + terminal cleanup, simulated capability and dial replies."""
from scenarios import Script
from scenarios7 import stock

MSG, W, L, BUF, LOG = 0xAF33D9C0, 0x60321000, 0x60322000, 0x60310000, 0x60300300
STATE = MSG + 72
CAP = bytes.fromhex("01 01 00 00 20")


class Trial(Script):
    state_size, shadow_size = 156, 230

    def put(self, a, x):
        self.op("P32", a, x)

    def expect(self, a, x):
        self.op("E32", a, x)

    def boot(self):
        for off in range(0, min(84, self.state_size - 72), 4):
            self.put(STATE + off, 0)
        for off in (8, 12, 16, 24, 48, 52):
            self.put(LOG + off, 0)
        self.put(LOG + 20, BUF)
        self.op("LIVE")
        self.set(md=4, fc=0, am=0, id=0x110A, lk=1, c6=0x35D, gt=0, e74=0, li0=0)
        self.op("P16", MSG + 14, 0)
        self.tx = 0

    def queue(self):
        self.put(LOG + 24, 0)
        self.run(3 if self.tx else 11)
        self.expect(LOG + 8, self.tx)
        self.run()
        self.expect(STATE, 1)
        self.expect(LOG + 8, self.tx + 1)
        self.expect(LOG + 4, W)
        self.expect(W, MSG)
        self.expect(MSG, 0)
        self.expect(MSG + 12, 0x50)
        self.op("E16", W + 10, 5)
        self.op("E8", W + 12, 1)

    def dispatch(self):
        self.queue()
        for off in range(0, 28, 4):
            self.put(L + off, 0xFAFAFAFA)
        self.op("REPLY", W)
        self.expect(STATE, 2)
        self.expect(LOG + 16, 8224)
        self.expect(LOG + 48, L)
        self.expect(LOG + 56, 1)
        self.expect(LOG + 60, self.state_size)
        self.expect(LOG + 64, self.shadow_size)
        self.expect(L, W)
        self.expect(L + 8, 0)
        self.expect(L + 12, 0x00C10000 if self.tx else 0x02C10000)
        self.expect(L + 16, 0xFFFF0600 if self.tx else 0xFFFF0000)
        self.op("E16", L + 20, 0)
        self.expect(L + 24, BUF)
        self.tx += 1
        self.expect(LOG + 52, self.tx)

    def terminal(self, state, error=0):
        self.expect(STATE, state)
        self.expect(STATE + 8, error)
        self.expect(STATE + 20, self.tx)
        self.expect(LOG + 52, self.tx)
        self.expect(LOG + 24, 12)
        self.expect(LOG + 32, W)
        self.expect(LOG + 36, 0 if error in (0x7001, 0x7002) else BUF)
        self.expect(LOG + 40, L)
        self.expect(LOG, 0)

    def receive(self, data, result=7, error=0, ack=None, length=None, bad=False):
        frame = data + bytes([(sum(data) + bad) % 256])
        for i in range(0, len(frame), 4):
            self.put(BUF + i, int.from_bytes(frame[i:i+4], "little"))
        self.op("P16", L + 18, (0xC3 if self.tx == 1 else 0xC7) if ack is None else ack)
        self.op("P16", L + 20, len(frame) if length is None else length)
        self.op("CB", L, error)
        self.terminal(result, error)

    def arm(self):
        self.boot()
        self.dispatch()
        self.receive(CAP)

    def stopped(self, cancelled=0):
        self.run(16)
        self.expect(LOG + 52, self.tx)
        self.expect(LOG + 8, self.tx + cancelled)


def poll(delta=None):
    prefix = bytes(range(30))
    if delta is None:
        return prefix + bytes.fromhex("02 00 00 20")
    return prefix + bytes.fromhex("01 23 45 87") + delta.to_bytes(2, "little", signed=True)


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
    lines = ["P8 LV 0000110A 0000002A", "ST ER 00000007 00000000", "TX N  00000007 00000006",
             "W1 SW 20000001 87452301", "AK LN 000000C7 00000025", "+  -  00000002 00000002",
             "ZE NA 00000001 00000001", "UP DN 00008001 00008003", "NZ GT FFFFFFFD 00000000",
             "C6 CH 0000035D 00000009"]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR")
    s.op("WIPE")
    s.set(gt=0x1234)
    s.run()
    s.expect(STATE, 9)
    lines[0] = "P8 LV 0000110A 0000002B"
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


def failures(s):
    for data, result, kwargs in [
        (b"\0", 6, {}), (b"\1", 5, {}), (CAP[:-1] + b"\0", 6, {}),
        (b"\2" + CAP[1:], 5, {}), (CAP, 5, {"ack": 0xC7}), (CAP, 5, {"bad": True}),
        (CAP, 3, {"error": 0x6C04}), (b"", 5, {}), (b"\0", 5, {"length": 8225}),
    ]:
        s.boot()
        s.dispatch()
        s.receive(data, result, **kwargs)
        s.stopped()
    for data, result, kwargs in [
        (poll()[:-1], 5, {}), (poll(1)[:-1], 5, {}), (poll(-1), 5, {"bad": True}),
        (poll(1), 5, {"ack": 0xC3}), (poll(1), 3, {"error": 0x6C18}),
    ]:
        s.arm()
        s.dispatch()
        s.receive(data, result, **kwargs)
        s.expect(STATE + 40, 0)
        s.stopped()
    # Valid all-zero payload and checksum on both sides of the buffer
    # boundary; rejecting a stale checksum alone must not pass this test.
    for length in (8224, 8225):
        s.arm()
        s.dispatch()
        for off in range(0, 40, 4):
            s.put(BUF + off, 0)
        s.receive(b"", 7 if length == 8224 else 5, length=length)
    for poll_phase in (False, True):
        for off in (8, 14, 15, 16):
            s.arm() if poll_phase else s.boot()
            s.dispatch()
            s.op("P8", L + off, 1)
            s.receive(poll(1) if poll_phase else CAP, 5)
    s.arm()
    s.dispatch()
    s.set(lk=0)
    s.receive(poll(1), 9)
    s.expect(STATE + 40, 0)
    s.arm()
    s.dispatch()
    s.set(e74=1)
    s.run()
    s.set(e74=0)
    s.receive(poll(-1), 9)
    s.stopped()
    s.arm()
    s.queue()
    s.set(lk=0)
    s.run()
    s.set(lk=1)
    s.op("REPLY", W)
    s.terminal(3, 0x7001)
    s.stopped(cancelled=1)


def gates(s):
    s.boot()
    for key, off, on in [
        ("md", 3, 4), ("fc", 1, 0), ("am", 1, 0), ("lk", 0, 1), ("id", 0x110B, 0x110A),
        ("li0", 1, 0), ("li1", 1, 0), ("gt", 1, 0), ("tf1", 1, 0), ("tf2", 1, 0), ("tf6", 1, 0),
        ("e70", 1, 0), ("e74", 1, 0), ("e76", 1, 0), ("mov", 0, 60), ("lv", 0, 1),
    ]:
        s.run()
        s.expect(STATE + 12, 1)
        s.set(**{key: off})
        s.run()
        s.expect(STATE + 12, 0)
        s.set(**{key: on})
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
    s.op("E16", L + 14, 0xE0C2)


def build():
    s = Trial()
    gates(s)
    motion(s)
    failures(s)
    return s
