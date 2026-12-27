"""E108 BODY 1.K: constrain ordinary sequential drive for the six films."""
from hashlib import sha256
import json
from pathlib import Path
from struct import iter_unpack, pack, unpack
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_films import BASE, ROOT, STOCK, source

START = 0x7E12E000
RULES = 0x7E512240
DEPS = 0x7E52237C
SINGLE = {1: 0, 11: 0, 13: 12, 23: 12}


def read(main, address, size):
    offset = address - BASE
    return main[offset:offset + size]


def append(bank, data):
    ptr = START + len(bank)
    bank.extend(data)
    return ptr


def restricted(bank, maps, predicate, pairs):
    # Map the native *result*, not the requested value. For example,
    # anti-shock sequential can already map to ordinary sequential.
    data = b"".join(pack("<HH", a, SINGLE.get(b, b)) for a, b in pairs)
    if data not in maps:
        maps[data] = append(bank, data)
    for mode in range(100, 106):
        cond = pack("<HHI", 111, mode, 0)
        if mode in (100, 102, 104, 105):
            cond += pack("<HHI", 363, 1, 0)
        cond += predicate
        yield pack("<IIII", append(bank, cond), len(cond) // 8, maps[data], 12)


def drive_rules(main, bank):
    entries, maps = [], {}
    for i in range(55):
        row = read(main, RULES + 16 * i, 16)
        # First match wins. Insert film cases just ahead of each rule
        # offering a burst. Keep single-only and forced HDR rows intact.
        if i in (42, 43, 44, 49, 50, 51, 52, 53):
            p, n, q, m = unpack("<IIII", row)
            pairs = iter_unpack("<HH", read(main, q, m * 4))
            entries.extend(restricted(bank, maps, read(main, p, n * 8), pairs))
        entries.append(row)
    # With anti-shock on, stock can fall through all 55 rules.
    codes = unpack("<12I", read(main, 0x7E53BD98, 48))
    entries.extend(restricted(bank, maps, b"", zip(codes, codes)))
    return pack("<II", append(bank, b"".join(entries)), len(entries))


def dependencies(main, bank):
    # Choosing a film after selecting a burst must re-evaluate Drive.
    # Both consumers use the same directory, with a separate count.
    deps = bytearray(read(main, DEPS, 99 * 12))
    pm = append(bank, read(main, 0x7E52225A, 28) + pack("<H", 2075))
    deps[96:108] = pack("<III", 111, pm, 15)
    deps.extend(pack("<III", 363, pm + 28, 1))
    bank.extend(b"\0\0")
    return pack("<I", append(bank, deps))


def spec(main):
    if sha256(main).hexdigest() != "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df":
        raise ValueError("expected E108 1.8 MAIN")
    result = source("e-p5-v27-preview", "eaa70bfaf79ba249e4aafa42586e1d207367b78912301cd8a031305aa0642086")
    result.update(name="e-p5-v27-drive", description="#153: E-P5 BODY 1.K, 1.J plus film Drive restrictions. Emulator only.")
    result["ops"][0].update(new="1.K\0".encode("utf-16le").hex(), note="BODY 1.K")
    bank = bytearray()
    rules = drive_rules(main, bank)
    index = dependencies(main, bank)
    if len(bank) > 8192 or read(main, START, len(bank)) != b"\xff" * len(bank):
        raise ValueError("Drive bank exceeds reserved reset space")
    for address, data, note in [
        (0x7E521B18, rules, "Drive rule pointer and count"),
        (0x7E3DE966, index, "Enumerate the extended dependency list"),
        (0x7E3DE9FD, index, "Search the extended dependency list"),
        (0x7E3DE96E, b"\x64", "Enumerate 100 settings"),
        (0x7E3DEA0D, b"\x64", "Search 100 settings"),
        (START, bank, "Drive maps, conditions, rules and setting dependencies"),
    ]:
        result["ops"].append(dict(block=0, offset=hex(address - BASE), expect=read(main, address, len(data)).hex(),
                                  new=data.hex(), note=note))
    return result


if __name__ == "__main__":
    result = spec((ROOT / "build" / STOCK / "b0.bin").read_bytes())
    Path(sys.argv[1]).write_text(json.dumps(result, indent=2) + "\n")
