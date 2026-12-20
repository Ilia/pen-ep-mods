"""Exercise both masked transfers, including uncertain delivery and lens loss."""
from scenarios9 import Timer, MSG, STATE, W, L, BUF, LOG, CAP, TIMER, DATA, STOCK

INFO, FOCAL, SERIAL, VERSION = 0x601E77C4, 0x601E77F4, 0x601E77F8, 0x601E7804
ARM, CLOSE, UNCERTAIN = 10, 11, 12


def frame(delta=None, focus=0x35D, flags=0):
    prefix = flags.to_bytes(4, "little") + bytes(range(4, 28)) + focus.to_bytes(2, "little")
    if delta is None:
        return prefix + bytes(4)
    return prefix + b"\1\0\0\0" + delta.to_bytes(2, "little", signed=True)


class Encoder(Timer):
    state_size, shadow_size = 184, 253
    enable_action = 1

    def boot(self):
        super().boot()
        for off in range(84, 112, 4):
            self.put(STATE + off, 0)
        self.set(a4=1)
        self.put(INFO, 0x34100)
        self.op("P16", INFO + 6, 0x1234)
        self.put(FOCAL, 0x00110011)
        self.op("P16", VERSION, 0x1200)
        for i in range(3):
            self.put(SERIAL + i * 4, 0x55551234 + i)

    def arm(self):
        self.boot()
        self.dispatch()
        self.receive(CAP, ARM)
        self.expect(STATE + 24, 0x20000001)
        self.expect(STATE + 68, 0x35D)

    def control(self, action):
        self.run()
        self.expect(STATE, 1)
        self.expect(STATE + 16, action)
        self.expect(LOG + 8, action + 1)
        self.expect(W, MSG)
        self.expect(W + 16, MSG + 12)
        self.expect(MSG + 12, 0x50)
        self.put(LOG + 24, 0)
        for off in range(0, 40, 4):
            self.put(L + off, 0xAAAAAAAA)
        self.put(BUF, 0xFFFFFFFF)
        self.put(BUF + 4, 0xFFFFFFFF)

    def send(self, action):
        self.control(action)
        self.op("REPLY", W)
        self.expect(STATE, 2)
        self.expect(LOG + 56, 1)
        self.expect(LOG + 48, L)
        self.expect(L, W)
        self.expect(L + 8, 0)
        self.expect(L + 12, 0x01600000)
        self.expect(L + 16, self.submitted_ack(action) << 16)
        self.op("E16", L + 20, 0)
        self.expect(L + 24, BUF)
        self.op("E16", L + 28, 5)
        self.expect(L + 32, BUF)
        self.expect(BUF, 0x111 if action == self.enable_action else 0x101)
        self.expect(BUF + 4, 0xFFFFFF00)

    def submitted_ack(self, action):
        return 0xFFFF

    def reply_byte(self, ack):
        self.op("P16", L + 18, ack)

    def finish(self, ack, result, error=0):
        self.reply_byte(ack)
        self.op("CB", L, error)
        self.expect(STATE, result)
        self.expect(LOG + 24, 12)
        for i, item in enumerate((W, BUF, L)):
            self.expect(LOG + 32 + 4*i, item)

    def start(self):
        self.arm()
        self.send(1)
        self.finish(0x73, 7)
        self.expect(STATE + 96, 0x73)

    def remove(self, result=9):
        self.send(2)
        self.finish(0x63, result)
        self.expect(STATE + 100, 0x63)
        self.expect(STATE + 108, 0)
        self.run(2)
        self.expect(LOG + 8, 3)
        self.expect(STATE, result)

    def timer(self):
        self.put(LOG + 24, 0)
        self.put(LOG + 72, 99)
        self.put(L + 12, 0xAAAAAAAA)
        self.put(L + 16, 0xAAAAAAAA)
        self.put(L + 20, 0xAAAAAAAA)
        self.op("REPLY", TIMER)
        self.expect(L + 12, 0x00C10000)
        self.expect(L + 16, 0xFFFF0600)
        self.op("E16", L + 20, 0)
        self.expect(DATA, 0x06010045)


def motion(s):
    s.start()
    for delta in (None, 0, 260, 1, -260, -3):
        s.timer()
        s.reply(frame(delta, flags=1)[:31] + b"\x23" + frame(delta)[32:])
    s.op("WIPE")
    s.run()
    lines = ["P10 GT00000007 00000000", "ON OFF00000073 00000000", "ER CL 00000000 00000000",
             "TX N  00000006 00000006", "W1 SW 20000001 00002301", "AK LN 000000C7 00000025",
             "+  -  00000002 00000002", "ZE NA 00000001 00000001", "UP DN 00000105 00000107",
             "C6 CH 0000035D 00000000", "FW FL 00001200 00110011"]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR")
    s.op("E8", 0xAF33DA80 + 14, 32)
    for _ in range(122):
        s.timer()
        s.reply(frame())
    s.expect(STATE + 20, 128)
    s.expect(STATE + 40, 128)
    s.expect(STATE + 76, 1)
    s.ordinary()
    s.remove(8)
    s.ordinary()
    s.expect(LOG + 52, 133)
    s.run(15)
    s.expect(LOG + 8, 3)
    s.start()
    s.timer()
    s.reply(frame(-1, focus=0x35E))
    s.expect(STATE + 72, 1)
    s.expect(STATE + 76, 1)
    s.op("E16", 0x601E75C6, 0x35E)
    s.remove()
    s.set(gt=1)
    s.run()
    s.screens.append([x.ljust(26) for x in [
        "P10 GT00000009 00000001", "ON OFF00000073 00000063", "ER CL 00000000 00000000",
        "TX N  00000001 00000001", "W1 SW 20000001 00000001", "AK LN 000000C7 00000025",
        "+  -  00000000 00000001", "ZE NA 00000000 00000000", "UP DN 00000000 00000001",
        "C6 CH 0000035E 00000001", "FW FL 00001200 00110011"]])
    s.op("SCR", 1)


def gates(s):
    s.boot()
    for key, off, on in [
        ("md", 3, 4), ("fc", 1, 0), ("am", 1, 0), ("lk", 0, 1), ("id", 0x110B, 0x110A),
        ("li0", 1, 0), ("li1", 1, 0), ("gt", 1, 0), ("tf1", 1, 0), ("tf2", 1, 0), ("tf6", 1, 0),
        ("e70", 1, 0), ("e74", 1, 0), ("e76", 1, 0), ("mov", 0, 60), ("lv", 0, 1),
        ("a4", 0x10000, 0), ("a4", 0x10000000, 0),
    ]:
        s.run()
        s.expect(STATE + 12, 1)
        s.set(**{key: off})
        s.run()
        s.expect(STATE + 12, 0)
        s.set(**{key: on})
    for addr, val in ((INFO, 0x34101), (FOCAL, 0x002D002D), (VERSION, 0x1100)):
        s.boot()
        s.put(addr, val)
        s.run(14)
        s.expect(LOG + 8, 0)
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
    s.arm()
    s.set(fc=2)
    s.run()
    s.expect(STATE, 9)
    s.expect(LOG + 8, 1)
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
    s.expect(STATE + 20, 0)
    s.set(e70=1)
    s.ordinary()
    s.expect(STATE + 76, 1)
    s.set(e70=0)
    s.remove()
    s.start()
    s.set(c6=0x371)
    s.ordinary()
    s.remove()
    s.start()
    s.put(STATE + 104, 510)
    s.run()
    s.expect(STATE, 7)
    s.remove()


def interrupts(s):
    s.start()
    s.set(md=3)
    s.remove()
    s.expect(STATE + 76, 1)
    s.start()
    s.set(c6=1)
    s.remove()
    s.start()
    s.timer()
    s.set(e74=1)
    s.run()  # LV queues teardown while the old timer is returning
    s.set(e74=0)
    s.reply(frame(1), 1)
    s.expect(STATE + 40, 0)
    s.put(LOG + 24, 0)
    s.op("REPLY", W)
    s.expect(BUF, 0x101)
    s.finish(0x63, 9)
    s.arm()
    s.send(1)
    s.set(gt=1)
    s.run()
    s.set(gt=0)
    s.finish(0x73, 7)
    s.ordinary()
    s.remove()
    for phase in ("ready", "timer", "reply", "queued"):
        s.start()
        if phase == "reply":
            s.timer()
        if phase == "queued":
            s.set(e74=1)
            s.control(2)
        s.put(SERIAL + 8, 0)
        if phase == "reply":
            s.reply(frame(-1))
        elif phase == "timer":
            s.ordinary()
        elif phase == "queued":
            s.op("REPLY", W)
            s.expect(STATE + 108, 0x7001)
        s.run()
        s.expect(STATE, UNCERTAIN)
        s.expect(STATE + 92, 1)
        s.expect(STATE + 40, 0)
        s.expect(LOG + 52, 3 if phase in ("timer", "reply") else 2)
    s.start()
    s.set(lk=0)
    s.ordinary()
    s.expect(STATE + 92, 1)
    s.set(lk=1)
    s.run()
    s.expect(STATE, UNCERTAIN)
    s.expect(LOG + 8, 2)
    s.arm()
    s.control(1)
    s.set(e74=1)
    s.run()
    s.set(e74=0)
    s.op("REPLY", W)
    s.terminal(3, 0x7001)
    s.start()
    s.op("P8", SERIAL, 0)
    s.run()
    s.expect(STATE, UNCERTAIN)
    for flags in (0x10000, 0x10000000, None):
        s.start()
        s.timer()
        if flags is None:
            s.set(e70=1)
        s.reply(frame(2, flags=flags or 0))
        s.expect(STATE + 40, 0)
        s.expect(STATE + 76, 1)
        s.remove()


def errors(s):
    for data, result, kwargs in [
        (b"\0", 6, {}), (b"\1", 5, {}), (b"\0\1", 5, {}), (CAP[:-1] + b"\0", 6, {}),
        (b"\2" + CAP[1:], 5, {}), (CAP, 5, {"ack": 0xC7}), (CAP, 5, {"bad": True}),
        (CAP, 3, {"error": 0x6C04}), (b"", 5, {}), (b"\0", 5, {"length": 8225}),
    ]:
        s.boot()
        s.dispatch()
        s.receive(data, result, **kwargs)
        s.run()
        s.expect(LOG + 8, 1)
    for off in (8, 14, 15, 16):
        s.boot()
        s.dispatch()
        s.op("P8", L + off, 1)
        s.receive(CAP, 5)
    for addr, value in [(MSG + 4, 0), (W + 16, BUF), (MSG + 14, 1), (STATE, 7),
                        (0x6023EC74, 1), (LOG + 20, 0), (STATE + 76, 1), (SERIAL, 0),
                        (0x601E75C6, 1), (STATE + 24, 1), (STATE + 16, 3)]:
        s.arm()
        s.control(1)
        s.put(BUF, 0x50)
        s.op("P16" if addr in (MSG + 14, 0x6023EC74, 0x601E75C6) else "P32", addr, value)
        s.op("REPLY", W)
        s.terminal(3, 0x7002 if addr == LOG + 20 else 0x7001)
    for off in (8, 14, 15, 16, None):
        s.arm()
        s.send(1)
        if off:
            s.op("P8", L + off, 2)
        s.finish(0x73 if off else 0x72, CLOSE)
        s.remove(3)
    s.arm()
    s.send(1)
    s.finish(0x73, CLOSE, 0x6C04)
    s.expect(STATE + 96, 0)
    s.expect(STATE + 8, 0x6C04)
    s.remove(3)
    for error in (0, 0x6C17):
        s.start()
        s.set(e74=1)
        s.send(2)
        s.finish(0x62, UNCERTAIN, error)
        s.expect(STATE + 108, error)
        s.run(3)
        s.expect(LOG + 8, 3)
    for data, kwargs in [
        (frame()[:-1], {}), (frame(1)[:-1], {}), (frame(-1), {"bad": True}),
        (frame(1), {"ack": 0xC3}), (frame(), {"error": 0x6C04}),
        (frame(), {"page": 15}), (frame(), {"page": 16}),
    ]:
        s.start()
        s.timer()
        if "page" in kwargs:
            s.op("P8", L + kwargs.pop("page"), 1)
        s.reply(data, retry_tx=4, **kwargs)
        s.expect(STATE + 8, kwargs.get("error", 0x6C18))
        s.expect(STATE + 76, 1)
        s.expect(STATE + 40, 0)
        s.expect(LOG + 52, 4)
        s.op("CB", L, 0)  # ordinary retry
        s.remove(3)
    s.start()
    s.timer()
    for off in range(0, 40, 4):
        s.put(BUF + off, 0)
    s.reply(b"", length=8224)
    s.expect(STATE + 40, 1)
    s.start()
    s.timer()
    # Valid checksum, invalid size. Clear the inquiry tail too: a bad
    # checksum would conceal acceptance of the first out-of-pool byte.
    for off in range(0, 40, 4):
        s.put(BUF + off, 0)
    s.put(BUF + 8224, 0)
    s.reply(b"", length=8225, retry_tx=4)


def build():
    s = Encoder()
    motion(s)
    gates(s)
    interrupts(s)
    errors(s)
    return s
