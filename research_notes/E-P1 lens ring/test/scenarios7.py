"""Exercise the one-shot probe, including the stock queue and terminal path."""
import hashlib
import json
from pathlib import Path
import sys

from scenarios import Script


def stock(scratch):
    root = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(root / "tools"))
    from oe import unpack
    spec = json.loads((root / "builds/e-p1-v26-s0.json").read_text())
    raw = (root / "firmware" / spec["stock"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == spec["stock_sha256"]
    (scratch / "b0.bin").write_bytes(unpack(raw)[0][0].code)


def build():
    s = Script()
    msg, w, l, buf, log = 0xAF33D9C0, 0x60321000, 0x60322000, 0x60310000, 0x60300300
    state = msg + 72
    guard = 0xAF33DA80 + 16 * 23

    def put(a, value):
        s.op("P32", a, value)

    def expect(a, value):
        s.op("E32", a, value)

    def queue():
        for off in range(0, 108, 4):
            put(state + off, 0)
        for off in (8, 12, 16, 24, 48, 52):
            put(log + off, 0)
        put(log + 20, buf)
        for off in range(0, 28, 4):
            put(l + off, 0xFAFAFAFA)
        s.run(11)
        expect(log + 8, 0)
        s.run(1)
        expect(state, 1)
        expect(log + 4, w)
        expect(log + 8, 1)
        expect(w, msg)
        expect(msg, 0)
        s.op("E16", w + 10, 5)
        s.op("E8", w + 12, 1)
        expect(w + 16, msg + 12)
        expect(msg + 12, 0x50)

    def dispatch():
        s.op("REPLY", w)
        expect(state, 2)
        expect(log + 16, 8224)
        expect(log + 48, l)
        expect(log + 52, 1)
        expect(log + 56, 1)
        expect(log + 60, 180)
        expect(log + 64, 368)
        expect(l, w)
        expect(l + 8, 0)
        expect(l + 12, 0x02C10000)
        expect(l + 16, 0xFFFF0000)
        s.op("E16", l + 20, 0)
        expect(l + 24, buf)

    def finished(result, error=0, sent=1):
        expect(log + 12, 1)
        expect(log + 24, 12)
        for i, block in enumerate((w, buf if sent else 0, l)):
            expect(log + 32 + 4 * i, block)
        expect(state, result)
        expect(state + 4, error)
        expect(state + 16, sent)
        expect(log + 52, sent)
        expect(log, 0)

    def receive(payload, result, ack=0xC3, length=None, error=0, bad_sum=False):
        for i, x in enumerate(payload):
            s.op("P8", buf + i, x)
        s.op("P8", buf + len(payload), (sum(payload) + bad_sum) % 256)
        s.op("P16", l + 18, ack)
        s.op("P16", l + 20, length if length is not None else len(payload) + 1)
        s.op("CB", l, error)
        finished(result, error)

    s.op("LIVE")
    s.op("P8", guard, 0x5A)
    s.set(md=4, id=0x110A, lk=1, c6=0x035D)
    for key, value, normal in [
        ("mov", 59, 60), ("lv", 0, 1), ("tf1", 1, 0), ("tf2", 1, 0),
        ("tf6", 1, 0), ("gt", 1, 0), ("e70", 1, 0), ("e74", 1, 0),
        ("e76", 1, 0), ("lk", 0, 1), ("id", 0x110B, 0x110A), ("li0", 1, 0),
        ("li1", 1, 0), ("md", 5, 4), ("fc", 2, 0), ("am", 1, 0),
    ]:
        s.run()
        expect(state + 8, 1)
        s.set(**{key: value})
        s.run()
        expect(state + 8, 0)
        s.set(**{key: normal})

    put(state + 108, 0xBADC0FFE)
    queue()
    dispatch()
    s.op("P16", 0x601F31E0, 4)
    words = [0xA1B2C3D5 + j for j in range(15)]
    payload = bytes([15]) + b"".join(x.to_bytes(4, "little") for x in words)
    receive(payload, 7)
    expect(state + 108, 0xBADC0FFE)
    s.set(li0=0x12, li1=0x34, gt=0x5678)
    s.run()
    lines = ["P7 ID 0000110A 0000000D", "LK LI 00000001 00003412", "GT C6 00005678 0000035D",
             "DW TX 0000000C 00000001", "ST ER 00000007 00000000", "HD LK C1020000 00000000",
             "AK IX 000000C3 00000004", "LN N  0000003E 0000000F"]
    lines += [f"W{i:X} W{i+1:X} {words[i-1]:08X} {words[i]:08X}" for i in range(1, 15, 2)]
    lines.append("WF EX A1B2C3E3 00000000")
    s.screens.append([x.ljust(26) for x in lines])
    s.op("SCR")
    s.op("WIPE")
    s.run()
    s.screens.append([x.replace("0000000D", "0000000E").ljust(26) for x in lines])
    s.op("SCR", 1)
    s.op("E8", 0xAF33DA80 + 14, 32)
    s.op("E8", guard, 0x5A)
    s.set(md=3, li0=0, li1=0, gt=0)
    s.run()
    s.set(md=4)
    s.run(15)
    expect(log + 8, 1)

    for data, result, opts in [
        ([0], 6, {}), ([1, 2, 0, 0, 0], 6, {}), ([1, 1, 0, 0, 0], 7, {}),
        ([1, 1, 0, 0], 5, {}), ([16] + [0] * 64, 5, {}),
        ([1, 1, 0, 0, 0], 5, {"bad_sum": True}), ([0], 5, {"ack": 0xC2}),
        ([], 5, {}), ([0], 5, {"length": 8225}), ([0], 8, {"length": 8224}),
        ([1, 1, 0, 0, 0, 3], 8, {}), ([1, 1, 0, 0, 0], 3, {"error": 0x6C04}),
    ]:
        queue()
        dispatch()
        if opts.get("length", 0) >= 8224:
            for i in range(0, 68, 4):
                put(buf + i, 0)
        receive(data, result, **opts)
        if result == 8:
            expect(state + 40, 8222 if len(data) == 1 else 1)
        if result in (3, 5):
            expect(state + 48, 0)
        s.run(13)
        expect(log + 8, 1)

    for offset in (8, 14, 15, 16):
        queue()
        dispatch()
        s.op("P8", l + offset, 1)
        receive([1, 1, 0, 0, 0], 5)
    for addr, value in [(0x6023EC74, 1), (msg + 4, 0), (msg + 14, 1),
                        (w + 16, buf), (state, 7), (log + 20, 0)]:
        queue()
        if addr == w + 16:
            put(buf, 0x50)
        if addr == 0x6023EC74 or addr == msg + 14:
            s.op("P16", addr, value)
        else:
            put(addr, value)
        s.op("REPLY", w)
        finished(3, 0x7002 if addr == log + 20 else 0x7001, 0)
        expect(state + 20, 0)
        s.set(e74=0)
        s.op("P16", msg + 14, 0)
    for status in (0, 0x6407):
        queue()
        s.op("CB", w, status)
        expect(state, 3 if status else 4)
        expect(state + 4, status)
        expect(log + 52, 0)
    # A different caller using stock mode 50 must still get link 1 C2 E0.
    queue()
    put(w, 0)
    s.op("REPLY", w)
    expect(l + 4, 0x6F1D89CE)
    expect(l + 8, 1)
    s.op("E16", l + 14, 0xE0C2)
    expect(log + 52, 1)
    expect(state, 1)
    return s
