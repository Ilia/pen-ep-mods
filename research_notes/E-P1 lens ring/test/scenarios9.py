"""Timer substitution, including the E068 status parser and ordinary retry."""
from scenarios8 import Trial, MSG, STATE, W, L, BUF, LOG, CAP, poll

TIMER, DATA, STOCK = 0x601F3024, 0x601F3054, 0x6F1D89CE


class Timer(Trial):
    state_size, shadow_size = 152, 207

    def boot(self, mf=0):
        super().boot()
        self.put(MSG + 4, 0)
        self.set(fc=mf, tf1=mf, tf6=mf, gt=mf, e70=0, e72=0)
        self.put(TIMER + 4, 0x6F1DC30C)
        self.put(TIMER + 16, DATA)
        self.put(DATA, 0x06010045)
        self.put(0x601E9D58, 0)
        self.op("P16", 0x601E9B4A, 0)

    def terminal(self, state, error=0):
        self.expect(STATE, state)
        self.expect(STATE + 8, error)
        self.expect(STATE + 20, 0)
        self.expect(LOG + 52, self.tx)
        self.expect(LOG + 24, 12)
        self.expect(LOG + 32, W)
        self.expect(LOG + 36, 0 if error in (0x7001, 0x7002) else BUF)
        self.expect(LOG + 40, L)

    def start(self, mf=0):
        self.boot(mf)
        self.dispatch()
        self.receive(CAP)
        self.expect(STATE + 16, mf)

    def timer(self):
        self.put(LOG + 24, 0)
        self.put(LOG + 72, 99)
        self.put(L + 12, 0xAAAAAAAA)
        self.put(L + 16, 0xAAAAAAAA)
        self.put(L + 20, 0xAAAAAAAA)
        self.op("REPLY", TIMER)
        self.expect(STATE, 10)
        self.expect(L, TIMER)
        self.expect(L + 8, 0)
        self.expect(L + 12, 0x00C10000)
        self.expect(L + 16, 0xFFFF0600)
        self.op("E16", L + 20, 0)
        self.expect(L + 24, BUF)
        self.expect(DATA, 0x06010045)

    def ordinary(self, work=TIMER, param=0x0601):
        self.op("REPLY", work)
        self.expect(L + 4, STOCK)
        self.op("E16", L + 14, 0x80C1)
        self.op("E16", L + 16, param)

    def reply(self, data, result=7, error=0, ack=0xC7, bad=False, length=None, retry_tx=None):
        frame = data + bytes([(sum(data) + bad) % 256])
        for i in range(0, len(frame), 4):
            self.put(BUF + i, int.from_bytes(frame[i:i+4], "little"))
        self.op("P16", L + 18, ack)
        self.op("P16", L + 20, len(frame) if length is None else length)
        self.op("CB", L, error)
        self.expect(STATE, result)
        self.expect(L + 4, STOCK)
        self.op("E8", L + 15, 0x80)
        self.op("E16", L + 16, 0x0601)
        if result == 3 or retry_tx:
            self.expect(STATE + 8, error or 0x6C18)
            self.expect(STATE + 40, 0)
            self.expect(LOG + 52, retry_tx or 3)  # inquiry, optional enable, private, stock retry
            self.expect(LOG + 24, 0)
            self.expect(LOG + 72, 99)
            self.expect(LOG + 48, L)
        else:
            self.expect(LOG + 72, 0)
            self.expect(LOG + 76, TIMER)
            self.expect(LOG + 24, 8)
            self.expect(LOG + 32, BUF)
            self.expect(LOG + 36, L)


def motion(s):
    s.start(1)
    s.set(e72=1)
    for delta in (None, 0, 32767, 2, -32768, -3):
        s.timer()
        s.run()
        s.reply(poll(delta))
    s.expect(0x601E75A4, 0x03020100)
    s.expect(0x601E75AC, 0x0706 * 5)
    s.expect(0x601E75C0, 0x1B1A1918)
    s.op("E8", 0x601E75C4, 1)
    s.op("E16", 0x601E75C6, 0x1D1C)
    s.op("WIPE")
    s.run()
    lines = ["P9 MF 00000007 00000001", "TX N  00000006 00000006", "ER GT 00000000 00000001",
             "W1 SW 20000001 87452301", "AK LN 000000C7 00000025", "+  -  00000002 00000002",
             "ZE NA 00000001 00000001", "UP DN 00008001 00008003", "C6 CH 00001D1C 00000006"]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR")
    s.op("E8", 0xAF33DA80 + 14, 32)
    s.start()
    for i in range(128):
        s.timer()
        s.reply(b"\1" + bytes(27) + b"\x5d\x03" + poll(1)[30:], 8 if i == 127 else 7)
    s.expect(LOG + 68, 0x02000700)
    s.expect(STATE + 20, 128)
    s.expect(STATE + 40, 128)
    s.expect(STATE + 44, 128)
    s.expect(STATE + 60, 128)
    s.expect(STATE + 72, 0)
    s.run(14)
    s.ordinary()
    s.expect(LOG + 8, 1)
    s.expect(LOG + 52, 130)
    s.expect(STATE, 8)


def gates(s):
    s.boot()
    s.put(STATE, 0xFFFFFFFF)  # unknown state cannot arm a timer window
    s.run()
    s.ordinary()
    s.expect(STATE, 0xFFFFFFFF)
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
                        (0x6023EC74, 1), (LOG + 20, 0), (STATE + 76, 1)]:
        s.boot()
        s.queue()
        s.put(BUF, 0x50)
        s.put(L + 24, BUF)  # reused pool slot must not release stale storage
        s.op("P16" if addr in (MSG + 14, 0x6023EC74) else "P32", addr, value)
        s.op("REPLY", W)
        s.terminal(3, 0x7002 if addr == LOG + 20 else 0x7001)
    s.boot()
    s.queue()
    s.op("CB", W, 0)
    s.expect(STATE, 4)
    s.boot()
    s.queue()
    s.put(W, 0)
    s.op("REPLY", W)
    s.expect(L + 4, STOCK)
    s.expect(L + 8, 1)
    s.op("E16", L + 14, 0xE0C2)
    s.start()
    s.put(W + 16, DATA)
    s.ordinary(W)
    s.put(TIMER + 16, BUF)
    s.put(BUF, 0x06010045)
    s.ordinary()
    s.put(TIMER + 16, DATA)
    s.put(DATA, 0x0601004B)
    s.ordinary()
    s.put(DATA, 0x06020045)
    s.ordinary(param=0x602)
    s.put(DATA, 0x06010045)
    s.expect(STATE, 7)
    s.set(e70=1)
    s.ordinary()
    s.expect(STATE, 9)
    s.start()
    s.set(e74=1)
    s.run()
    s.expect(STATE, 9)
    s.set(e74=0)
    s.ordinary()
    for phase in (1, 2, 10):
        s.boot()
        if phase == 1:
            s.queue()
        else:
            s.dispatch()
            if phase == 10:
                s.receive(CAP)
                s.timer()
        s.set(e74=1)
        s.run()
        s.set(e74=0)
        s.expect(STATE, phase)
        s.expect(STATE + 76, 1)
        if phase == 10:
            s.reply(poll(1), 9)
            s.expect(STATE + 40, 0)


def failures(s):
    for data, result, kwargs in [
        (b"\0", 6, {}), (b"\1", 5, {}), (b"\0\1", 5, {}), (CAP[:-1] + b"\0", 6, {}),
        (b"\2" + CAP[1:], 5, {}), (CAP, 5, {"ack": 0xC7}), (CAP, 5, {"bad": True}),
        (CAP, 3, {"error": 0x6C04}), (b"", 5, {}), (b"\0", 5, {"length": 8225}),
    ]:
        s.boot()
        s.dispatch()
        s.receive(data, result, **kwargs)
        s.ordinary()
    for data, kwargs in [
        (poll()[:-1], {}), (poll(1)[:-1], {}), (poll(-1), {"bad": True}),
        (poll(1), {"ack": 0xC3}), (poll(1), {"error": 0x6C04}),
    ]:
        s.start()
        s.timer()
        s.reply(data, 3, **kwargs)
        s.op("E16", 0x601E75C6, 0x35D)
        s.op("CB", L, 0)  # restored callback parses an ordinary retry
        s.op("E16", 0x601E75C6, 0x1D1C)
        s.expect(LOG + 72, 0)
        s.ordinary()
    for length in (8224, 8225):
        s.start()
        s.timer()
        for off in range(0, 40, 4):
            s.put(BUF + off, 0)
        s.reply(b"", 7 if length == 8224 else 3, length=length)
    for off in (8, 14, 15, 16):
        s.boot()
        s.dispatch()
        s.op("P8", L + off, 1)
        s.receive(CAP, 5)
    for off in (15, 16):
        s.start()
        s.timer()
        s.op("P8", L + off, 1)
        s.reply(poll(1), 3)


def build():
    s = Timer()
    gates(s)
    motion(s)
    failures(s)
    return s
