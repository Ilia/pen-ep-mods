"""One cold-start trial with both identity pages and a post-clear window."""
from scenarios10 import (Encoder, frame, SERIAL, VERSION, CAP, STATE,
                         W, MSG, L, LOG, BUF, TIMER, DATA, ARM, CLOSE, UNCERTAIN)
from scenarios11 import DATA as PARAMS, gates

CHECK, AFTER, WAIT_A = 13, 14, 15
SET, CLEAR = 2, 3


class Rotation(Encoder):
    state_size, shadow_size = 192, 299
    enable_action = SET
    label, on, off = "P12 GT", 0x73, 0x63
    wrong_on, wrong_off = 0x72, 0x62
    row9 = "W1 P1 20000001 01040B0B"
    rx = False
    pass_limit = 512

    def boot(self, ready=True):
        super().boot()
        self.put(STATE + 112, 0)
        self.put(STATE + 116, 0)
        self.op("P16", VERSION, 0x1100)
        self.set(li1=0)
        if ready:
            self.set(md=3)
            self.run()
            self.expect(STATE, WAIT_A)
            self.set(md=4)

    def first(self):
        self.boot()
        self.dispatch()
        self.receive(CAP, CHECK)
        self.expect(STATE + 24, 0x20000001)
        self.expect(STATE + 68, 0x35D)

    def second(self):
        self.first()
        self.control(1)
        self.op("REPLY", W)
        self.tx = 2
        self.expect(STATE, 2)
        self.expect(L + 12, 0x02C10000)
        self.expect(L + 16, 0xFFFF0001)
        self.expect(L + 28, 0xAAAAAAAA)
        self.expect(L + 32, 0xAAAAAAAA)

    def arm(self):
        self.second()
        self.receive(PARAMS, ARM, ack=0xC4)
        self.expect(STATE + 112, 0x01040B0B)

    def start(self):
        self.arm()
        self.send(SET)
        self.op("E8", STATE + 119, 1)
        self.finish(self.on, 7)
        self.expect(STATE + 96, self.on)

    def remove(self, result=9):
        self.send(CLEAR)
        self.finish(self.off, result)
        self.expect(STATE + 100, self.off)
        self.expect(STATE + 108, 0)
        self.run(2)
        self.expect(LOG + 8, 4)
        self.expect(STATE, result)

    def after(self):
        self.start()
        self.put(STATE + 40, 128)
        self.remove(AFTER)

    def quiet(self, n):
        # Exercise the entire window through the real builder and dispatcher.
        # The fake allocator reuses BUF; these identical replies survive
        # stock parsing. Reseed each window because control TX uses BUF too.
        data = frame()
        data += bytes([sum(data) % 256])
        for i in range(0, len(data), 4):
            self.put(BUF + i, int.from_bytes(data[i:i+4], "little"))
        for _ in range(n):
            self.put(LOG + 24, 0)
            self.op("REPLY", TIMER)
            self.expect(L + 16, 0xFFFF0600)
            self.put(L + 16, 0x00C70600)
            self.op("P16", L + 20, 35)
            self.op("CB", L, 0)
            self.expect(LOG + 24, 8)


def motion(s):
    s.boot(False)
    s.run(14)
    s.set(md=3, gt=1)
    s.run()
    s.expect(STATE, 0)
    s.expect(LOG + 8, 0)
    s.put(STATE, 16)
    s.set(gt=0)
    s.run()
    s.expect(STATE, 16)
    s.expect(LOG + 8, 0)
    s.start()
    s.run(2)
    for delta in (None, 0, 260, 1, -260, -3):
        s.timer()
        s.reply(frame(delta, flags=1)[:31] + b"\x23" + frame(delta)[32:])
    s.op("WIPE")
    s.run()
    lines = [s.label + "00000007 00000000", f"ON OFF{s.on:08X} 00000000", "ER CL 00000000 00000000",
             "TX N  00000006 00000006", "+  -  00000002 00000002", "ZE NA 00000001 00000001",
             "UP DN 00000105 00000107", "PN PX 00000000 00000000", "C6 CH 0000035D 00000000",
             s.row9, "UI CT 00000000 00000000" if s.rx else "AK LN 000000C7 00000025", "FW FL 00001100 00110011",
             "AG C0 00000000 0000035D" if s.rx else "SW C0 00002301 0000035D"]
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR")
    s.op("E8", MSG + s.state_size + 14, 32)
    s.quiet(122)
    s.expect(STATE + 40, 128)
    s.expect(STATE + 76, 0)
    s.ordinary()
    s.remove(AFTER)
    s.quiet(31)
    s.run()
    s.expect(STATE, AFTER)
    s.timer()
    s.reply(frame(), AFTER)
    s.ordinary()
    s.run()
    lines[0:2] = [s.label + "00000008 00000000", f"ON OFF{s.on:08X} {s.off:08X}"]
    lines[3] = "TX N  00000080 00000080"
    lines[5] = "ZE NA 00000001 0000007B"
    lines[7] = "PN PX 00000020 00000000"
    if not s.rx:
        lines[10] = "AK LN 000000C7 00000023"
        lines[12] = "SW C0 00000000 0000035D"
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR", 1)
    s.set(md=3)
    s.run()
    s.set(md=4, gt=1)
    s.run()
    lines[0] = s.label + "00000008 00000001"
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR", 2)
    s.set(gt=0)
    s.run(14)
    s.ordinary()
    s.expect(STATE, 8)
    s.expect(LOG + 8, 4)
    s.start()
    s.timer()
    s.reply(frame(-1, focus=0x35E))
    s.expect(STATE + 72, 1)
    s.expect(STATE + 40, 0)
    s.expect(STATE + 76, 1)
    s.remove()
    s.after()
    s.op("P16", STATE + 116, 31)
    s.timer()
    s.reply(frame(0), AFTER)
    s.op("E16", STATE + 116, 31)
    s.expect(STATE + 76, 1)
    s.op("E8", STATE + 118, 1)
    s.run()
    s.expect(STATE, 3)
    s.after()
    s.set(md=3)
    s.run()
    s.expect(STATE, 9)
    s.expect(LOG + 8, 4)
    s.after()
    s.timer()
    s.op("CB", L, 0x6C04)
    s.expect(STATE + 8, 0x6C04)
    s.expect(LOG + 52, 6)  # four controls, private read, ordinary retry
    s.op("CB", L, 0)
    s.run()
    s.expect(STATE, 3)
    s.expect(LOG + 8, 4)


def checks(s):
    for data, result, opts in [
        (b"\0", 5, {}), (CAP[:-1] + b"\0", 6, {}), (b"\2" + CAP[1:], 5, {}),
        (CAP, 5, {"ack": 0xC4}), (CAP, 5, {"bad": True}), (CAP, 3, {"error": 0x6C04}),
    ]:
        s.boot()
        s.dispatch()
        s.receive(data, result, **opts)
        s.stopped()
    for off in (8, 14, 15, 16, None):
        s.second()
        if off:
            s.op("P8", L + off, 0 if off == 16 else 1)
        s.receive(PARAMS, 5, ack=0xC4 if off else 0xC3)
        s.stopped()
    for data, result, opts in [(PARAMS + b"\0", 5, {}), (bytes(4), 6, {}), (PARAMS, 5, {"bad": True})]:
        s.second()
        s.receive(data, result, ack=0xC4, **opts)
        s.stopped()
    s.first()
    s.set(fc=2)
    s.run()
    s.expect(STATE, 9)
    s.stopped()
    s.second()
    s.set(lk=0)
    s.receive(PARAMS, 9, ack=0xC4)
    s.expect(STATE + 92, 1)
    s.set(lk=1)
    s.stopped()
    s.arm()
    s.set(c6=1)
    s.run()
    s.expect(STATE, 9)
    s.stopped()
    # An invalid transition must not clear a bit we never set.
    s.arm()
    s.put(STATE, CLOSE)
    s.run()
    s.expect(STATE + 16, CLEAR)
    s.put(LOG + 24, 0)
    s.op("REPLY", W)
    s.expect(STATE, UNCERTAIN)
    s.expect(STATE + 108, 0x7001)
    s.expect(LOG + 52, 2)
    for addr, value in [(MSG + 4, 0), (W + 16, BUF), (MSG + 14, 1), (STATE, 7),
                        (LOG + 20, 0), (STATE + 24, 1), (SERIAL + 8, 0), (STATE + 16, 4),
                        (STATE + 112, 1), (0x601E75C6, 1), (0x6023EC74, 1), (None, 0)]:
        s.arm()
        s.control(SET)
        s.put(BUF, 0x50)
        if addr is None:
            s.set(e74=1)
            s.run()
            s.set(e74=0)
            s.expect(STATE + 76, 1)
        else:
            s.op("P16" if addr in (MSG + 14, 0x601E75C6, 0x6023EC74) else "P32", addr, value)
        s.op("REPLY", W)
        s.terminal(3, 0x7002 if addr == LOG + 20 else 0x7001)
        s.stopped(cancelled=1)


def interrupts(s):
    s.start()
    s.put(STATE + 40, 128)
    s.set(md=3)
    s.remove()
    s.start()
    s.op("P8", SERIAL, 0)
    s.run()
    s.expect(STATE, UNCERTAIN)
    s.expect(STATE + 92, 1)
    s.expect(LOG + 8, 3)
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
    s.set(e70=1)
    s.ordinary()
    s.expect(STATE + 76, 1)
    s.set(e70=0)
    s.remove()
    s.start()
    s.put(STATE + 104, s.pass_limit - 2)
    s.run()
    s.expect(STATE, 7)
    s.remove()
    s.start()
    s.timer()
    s.set(e74=1)
    s.run()
    s.set(e74=0)
    s.reply(frame(1), 1)
    s.expect(STATE + 40, 0)
    s.put(LOG + 24, 0)
    s.op("REPLY", W)
    s.expect(BUF, 0x101)
    s.finish(s.off, 9)
    s.arm()
    s.send(SET)
    s.set(gt=1)
    s.run()
    s.set(gt=0)
    s.finish(s.on, 7)
    s.ordinary()
    s.remove()
    for phase in ("timer", "reply", "queued", "clear"):
        s.start()
        if phase == "reply":
            s.timer()
        if phase in ("queued", "clear"):
            s.set(md=3)
            if phase == "queued":
                s.control(CLEAR)
            else:
                s.send(CLEAR)
        s.put(SERIAL + 8, 0)
        if phase == "reply":
            s.reply(frame(-1))
        elif phase == "timer":
            s.ordinary()
        elif phase == "queued":
            s.op("REPLY", W)
            s.expect(STATE + 108, 0x7001)
        else:
            s.finish(s.off, UNCERTAIN)
        s.put(SERIAL + 8, 0x55551236)
        s.run()
        s.expect(STATE, UNCERTAIN)
        s.expect(STATE + 92, 1)
        s.expect(STATE + 40, 0)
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
    for off in (8, 14, 15, 16, None):
        s.arm()
        s.send(SET)
        if off:
            s.op("P8", L + off, 2)
        s.finish(s.on if off else s.wrong_on, CLOSE)
        s.remove(3)
    s.arm()
    s.send(SET)
    s.finish(s.on, CLOSE, 0x6C04)
    s.expect(STATE + 96, 0)
    s.expect(STATE + 8, 0x6C04)
    s.remove(3)
    for error in (0, 0x6C17):
        s.start()
        s.set(e74=1)
        s.send(CLEAR)
        s.finish(s.wrong_off, UNCERTAIN, error)
        s.expect(STATE + 108, error)
        s.run(3)
        s.expect(LOG + 8, 4)
    for data, kwargs in [
        (frame()[:-1], {}), (frame(1)[:-1], {}), (frame(-1), {"bad": True}),
        (frame(1), {"ack": 0xC3}), (frame(), {"error": 0x6C04}),
        (frame(), {"off": 15}), (frame(), {"off": 16}), (frame() + bytes(2), {}),
    ]:
        s.start()
        s.timer()
        if "off" in kwargs:
            s.op("P8", L + kwargs.pop("off"), 1)
        s.reply(data, retry_tx=5, **kwargs)
        s.expect(STATE + 76, 1)
        if len(data) + 1 < 35:
            # A short prefix never enters valid(): keep the previous
            # metadata reply on the LCD, even when the checksum is good.
            s.expect(STATE + 32, 0xC4)
            s.expect(STATE + 36, 5)
        s.op("CB", L, 0)
        s.remove(3)


def build(trial=Rotation):
    s = trial()
    motion(s)
    gates(s)
    checks(s)
    interrupts(s)
    errors(s)
    assert len(s.ops) <= 16384, "two 7-bit simulator reports must identify any failure"
    return s
