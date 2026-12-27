"""E108 BODY 1.F: six English ART labels and their ISP tables."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack_from
import sys

ROOT = Path(__file__).resolve().parents[2]
BASE = 0x7E101020
STOCK = "OLY_E_108_1800_0000_0000"
SLOTS = (
    ("Pop Art", "LEICA M", 67, "03F"),
    ("Soft Focus", "PRO-MIST", 68, "041"),
    ("Pale&Light Color", "ORANGE & TEAL", 66, "042"),
    ("Light Tone", "EVERYTHING", 65, "043"),
    ("Grainy Film", "TRI-X 400", 64, "044"),
    ("Pin Hole", "CINE 800", 69, "045"),
)


def source(name, digest):
    data = (ROOT / "builds" / f"{name}.json").read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"unexpected source: {name}")
    return json.loads(data)


def labels(text):
    # Each language has its own directory of pointers into the same
    # virtual window. Use the English directory, not a string search.
    for i, (old, name, plain, icon) in enumerate(SLOTS):
        for index, prefix in [(plain, ""), (597 + i, f"@A{icon}@")]:
            ptr = unpack_from("<I", text, 0x368F64 + index * 4)[0]
            offset = ptr - 0xBFF2A208 + 0x34E9E8
            expected = (prefix + old + "\0").encode("utf-16le")
            if text[offset:offset+len(expected)] != expected or len(name) > len(old):
                raise ValueError(f"unexpected English label {index}")
            yield dict(block=1, offset=hex(offset + 2 * len(prefix)), expect=old.encode("utf-16le").hex(),
                       new=name.ljust(len(old), "\0").encode("utf-16le").hex(), note=f"English {index}: {name}")


def select(address, curve):
    # mov curve,a0; jmp to the common ret [d2,d3],12.
    return pack("<BBIBh", 0xFC, 0xDC, curve, 0xCC, 0x7E232977 - (address + 6))


def processing(ep1):
    # Only 74/83 enter this 42-byte block. They now use one curve.
    # Use the spare instructions for 72/81 instead of changing the
    # Light Tone table that modes 147 and 150 also read.
    yield 0x7E232780, select(0x7E232780, 0x7E12DC00), "TRI-X 400: all luminance paths"
    yield 0x7E232789, select(0x7E232789, 0x7E12DA00), "EVERYTHING: private luminance path"
    for mode in (72, 81):
        yield 0x7E47A8D0 + 4 * (mode - 8), pack("<I", 0x7E232789), f"ISP {mode}: isolate Light Tone"
    for i in range(6):
        mode = 69 + i
        curve = {72: 0x7E12DA00, 74: 0x7E12DC00}.get(mode, 0x7E44B6C0 + i * 512)
        yield curve, ep1[0x16CF54 + i * 512], f"ISP {mode}/{mode+9}: E-P1 luminance"
        if mode != 74:
            row = 0x1718E8 + 24 * i
            yield 0x7E457402 + i * 24, ep1[row] + ep1[row+12], f"ISP {mode}: saturation and hue"
            gain = 0 if mode == 70 else 256
            yield 0x7E457630 + i * 4, pack("<HH", gain, gain), f"ISP {mode}: Cb/Cr gain"
    yield 0x7E456D4C, ep1[0x171568], "ORANGE & TEAL white balance"
    yield 0x7E456D50, ep1[0x17156C], "CINE 800 white balance"
    yield 0x7E456EDA, ep1[0x171696], "LEICA M monochrome matrix"


def spec(main, text):
    if sha256(main).hexdigest() != "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df":
        raise ValueError("expected E108 1.8 MAIN")
    if sha256(text).hexdigest() != "3841b463195455554ebf0ec80ee7e15c53394e43a54fdc646457b2b7d5b718d8":
        raise ValueError("expected E108 1.8 resources")
    result = source("e-p5-v27-residency", "84b679e5130f1698d37327e34ca141f365cc1b556828b0a42318f739d8a11781")
    result.update(name="e-p5-v27-films", description="#153: E-P5 BODY 1.F, six ART names and processing tables. Emulator only.")
    ops = result["ops"]
    ops[0].update(new="1.F\0".encode("utf-16le").hex(), note="BODY 1.F")
    films = source("e-p1-no-ibis-peaking-films-v21", "f5009c968b2f2afdfbebdf061bc248a0de27813d9b7ebb725ed6d2d4a4d3a30b")
    ep1 = {int(o["offset"], 16): bytes.fromhex(o["new"]) for o in films["ops"] if not o["block"] and "new" in o}
    for address, data, note in processing(ep1):
        offset = address - BASE
        old = main[offset:offset+len(data)]
        if old != data:
            guard = dict(expect=old.hex()) if len(data) <= 24 else dict(expect_sha256=sha256(old).hexdigest())
            ops.append(dict(block=0, offset=hex(offset), **guard, new=data.hex(), note=note))
    ops.extend(labels(text))
    return result


if __name__ == "__main__":
    folder = ROOT / "build" / STOCK
    result = spec((folder / "b0.bin").read_bytes(), (folder / "b1.bin").read_bytes())
    Path(sys.argv[1]).write_text(json.dumps(result, indent=2) + "\n")
