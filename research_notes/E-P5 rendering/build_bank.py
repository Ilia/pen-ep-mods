"""Build BODY 1.X from the camera-tested 1.V control and stock E108 blocks."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack_from, iter_unpack
from subprocess import check_output, run
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE, CODE, TABLE, DRIVE = 0x7E101020, 0x7E120100, 0x7E121000, 0x7E123000
NAME = "e-p5-v27-bank-pasm"
MODES = (*range(100, 110), 119, 120)
NAMES = ("Leica M", "Pro-Mist", "Orange & Teal", "Everything", "TRI-X 400", "Cine 800",
         "Portra 400", "Gold 200", "PRO 400H", "Kodachrome 64", "Velvia 50", "Metropolis")
SITES = {
    "exposure": (0x7E2713F4, 6), "live_tag": (0x7E3A242E, 6),
    "live_mode": (0x7E3A8909, 6), "display_mode": (0x7E3A247C, 6),
    "balance": (0x7E23F6E8, 5), "weight": (0x7E402924, 7),
    "y_curve": (0x7E232C17, 5), "wheel": (0x7E2310EC, 5),
    "gains": (0x7E231AB5, 6), "matrix": (0x7E2304CF, 5),
    "cache": (0x7E22E3CB, 6), "y_key": (0x7E232B00, 7),
    "wheel_key": (0x7E231069, 7), "gain_key": (0x7E231C56, 7),
}
LINK = dict(recipes=TABLE, neutral_preview=0x7E12FE00, neutral_display=0x7E12FE40,
            stock_weight=0x7E214718, wb_live=0x7E3A1E4C, wb_record=0x7E3EF813,
            wb_raw=0x7E3F8B4E, wb_still=0x7E3FB668, scale_wb=0x7E23F767,
            stock_y=0x7E23267B, store_wheel=0x7E23171C, scale_gains=0x7E231BBD,
            gain_caller=0x7E231D1F, multiply=0x7E2305A8, y_miss=0x7E232BA4,
            wheel_miss=0x7E2310D1, gain_miss=0x7E231CAB)


def checked(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(path)
    return data


def assemble():
    prefix = str(ROOT / "build/toolchain/bin/mn10300-elf-")
    symbols = {f"{k}_return": pc + n for k, (pc, n) in SITES.items()}
    args = [f"--defsym={k}={v:#x}" for k, v in (LINK | symbols).items()]
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        run([prefix+"as", "-o", "bank.o", HERE/"bank.S"], cwd=tmp, check=True)
        run([prefix+"ld", "--no-relax", f"-Ttext={CODE:#x}", *args, "-e", "exposure",
             "-o", "bank.elf", "bank.o"], cwd=tmp, check=True)
        run([prefix+"objcopy", "-O", "binary", "-j", ".text", "bank.elf", "bank.bin"],
            cwd=tmp, check=True)
        lines = check_output([prefix+"nm", "bank.elf"], cwd=tmp, text=True).splitlines()
        return (Path(tmp)/"bank.bin").read_bytes(), {k: int(v, 16) for v, _, k in map(str.split, lines)}


def recipes(ep1, defaults):
    identity = pack("<9h", 256, 0, 0, 0, 256, 0, 0, 0, 256)
    unity = pack("<HH", 256, 256)
    wb = {2: ep1[0x171568], 4: ep1[0x17156C]}
    for i in (1, 0, 2, 3, 5, 4):
        row = 0x1718E8 + 24*i
        mono = i in (1, 5)
        wheel = pack("<12h", *([-128]*6 + [0]*6)) if i == 5 else ep1[row] + ep1[row+12]
        matrix = ep1[0x171696] if i == 1 else identity
        yield (ep1[0x16CF54 + 512*i] + wheel + (bytes(4) if mono else unity)
               + wb.get(i, unity) + matrix + bytes(14))
    for item in defaults:
        wheel = item["wheel"]
        yield pack("<256H12h4H9h14x", *item["curve"], *wheel["sat"], *wheel["hue"],
                   256, 256, *item["gains"], *item["matrix"])


def edit(block, data, off, new, note):
    old = data[off:off+len(new)]
    return dict(block=block, offset=hex(off), expect_sha256=sha256(old).hexdigest(), new=new.hex(), note=note)


def labels(text):
    plain = (67, 68, 66, 65, 64, 69, 61, 60, 63, 62, 1452, 1717)
    icons = (597, 598, 599, 600, 601, 602, 603, 582, 650, 583, 1453, 1718)
    directory = 0x368F64
    ptr = unpack_from("<2317I", text, directory)
    delta = 0xBFF2A208 - 0x34E9E8
    strings = {}
    for i, name in enumerate(NAMES):
        off = ptr[icons[i]] - delta
        strings[plain[i]] = (name + "\0").encode("utf-16le")
        strings[icons[i]] = text[off:off+12] + strings[plain[i]]
    # Reuse the two short Key Line cells for PRO-MIST. Repack only the
    # adjacent ART strings. Keep every other resource address fixed.
    groups = [(60, 69, [60, 61, 62, 63, 64, 65, 66, 67, 1452, 69]),
              (597, 603, [597, 1453, 599, 600, 601, 602, 603]),
              (1452, 1453, [68, 598]), (1717, 1718, [1717, 1718]),
              (582, 583, [582, 583]), (650, 650, [650])]
    for first, last, ids in groups:
        start = ptr[first]
        end = min(p for p in ptr if p > ptr[last])
        group = bytearray()
        for idx in ids:
            dest = start + len(group)
            if ptr[idx] != dest:
                yield edit(1, text, directory + 4*idx, pack("<I", dest), f"English pointer {idx}")
            group.extend(strings[idx])
        if len(group) > end - start:
            raise ValueError("English ART group exceeds original space")
        yield edit(1, text, start - delta, group.ljust(end-start, b"\0"), f"English {first}–{last}")


def drive(main):
    # Extend the 1.K first-match rules to every variant. Keep the forced
    # HDR rows, and remap the native result rather than the requested code.
    bank = bytearray()
    rows, maps = [], {}
    single = {1: 0, 11: 0, 13: 12, 23: 12}

    def append(data):
        address = DRIVE + len(bank)
        bank.extend(data)
        return address

    def restrict(cond, pairs):
        data = b"".join(pack("<HH", a, single.get(b, b)) for a, b in pairs)
        if data not in maps:
            maps[data] = append(data)
        for mode in MODES:
            addr = append(pack("<HHI", 111, mode, 0) + cond)
            rows.append(pack("<4I", addr, 1 + len(cond)//8, maps[data], 12))

    for i in range(55):
        off = 0x7E512240 - BASE + i*16
        if i in (42, 43, 44, 49, 50, 51, 52, 53):
            p, n, q, m = unpack_from("<4I", main, off)
            restrict(main[p-BASE:p-BASE+n*8], iter_unpack("<HH", main[q-BASE:q-BASE+m*4]))
        rows.append(main[off:off+16])
    codes = unpack_from("<12I", main, 0x7E53BD98-BASE)
    restrict(b"", zip(codes, codes))
    rules = pack("<II", append(b"".join(rows)), len(rows))
    pm = append(main[0x7E52225A-BASE:0x7E522276-BASE] + pack("<HH", 2075, 0))
    deps = bytearray(main[0x7E52237C-BASE:0x7E52237C-BASE+99*12])
    deps[96:108] = pack("<III", 111, pm, 15)
    index = pack("<I", append(deps))
    yield 0x7E521B18, rules, "Drive rules"
    yield 0x7E3DE966, index, "Enumerate dependencies"
    yield 0x7E3DE9FD, index, "Search dependencies"
    yield DRIVE, bank, "Single Drive for films"


def spec():
    stock = ROOT / "build/OLY_E_108_1800_0000_0000"
    main = checked(stock/"b0.bin", "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df")
    text = checked(stock/"b1.bin", "3841b463195455554ebf0ec80ee7e15c53394e43a54fdc646457b2b7d5b718d8")
    parent = json.loads(checked(ROOT/"builds/e-p5-v27-neutral-effects.json",
                                "0c9524ce8f8a3dc36f29acfc273686f2110bd83e0770ae6674cc5de78ea765ee"))
    source = json.loads(checked(ROOT/"builds/e-p1-no-ibis-peaking-films-v21.json",
                                "f5009c968b2f2afdfbebdf061bc248a0de27813d9b7ebb725ed6d2d4a4d3a30b"))
    defaults = json.loads(checked(HERE/"penluts.json",
                                  "70f2b0c58417c4c056ca2c5f1c1ac32c6334793cb155600c3340612e23483e7f"))
    ep1 = {int(o["offset"], 16): bytes.fromhex(o["new"]) for o in source["ops"] if not o["block"] and "new" in o}
    table = b"".join(recipes(ep1, defaults))
    code, symbols = assemble()
    ops = [o for o in parent["ops"] if o["note"] not in ("preview", "display", "capture")]
    ops[0].update(note="BODY 1.X", new="1.X\0".encode("utf-16le").hex())
    for key, (pc, size) in SITES.items():
        branch = pack("<Bi", 0xDC, symbols[key]-pc).ljust(size, b"\xcb")
        ops.append(edit(0, main, pc-BASE, branch, key))
    for pc, data, note in [(CODE, code, "Film routing"), (TABLE, table, "Twelve recipes"), *drive(main)]:
        ops.append(edit(0, main, pc-BASE, data, note))
    ops.extend(labels(text))
    parent.update(name=NAME, description="#320: E-P5 BODY 1.X, twelve built-in ART recipes in P/A/S/M.", ops=ops,
                  sha256="798e318249f90d8ca4b9451668fc7bc1eff17fa119a8de2a0537efc2afb6a5a2")
    return parent


if __name__ == "__main__":
    (ROOT/"builds"/f"{NAME}.json").write_text(json.dumps(spec(), indent=2) + "\n")
