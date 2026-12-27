"""Build E085 BODY 1.L from the reviewed E-P3 and E-P1 film specs."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack_from
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "research_notes/E-P3 button functions")]
from build_fn import check_ranges
from fetch import BODIES
from make import apply, verify
from oe import unpack
from port_film_xp import E085, op

# Picture Mode order. Pop Art and Soft Focus are reversed in the ISP,
# as are Grainy Film and Pin Hole. Keep both indices explicit.
SLOTS = (
    ("Pop Art", 67, 597, "03F", 70, 0x16D154),
    ("Soft Focus", 68, 598, "041", 69, 0x16CF54),
    ("Pale&Light Color", 66, 599, "042", 71, 0x16D354),
    ("Light Tone", 65, 600, "043", 72, 0x16D554),
    ("Grainy Film", 64, 601, "044", 74, 0x16D954),
    ("Pin Hole", 69, 602, "045", 73, 0x16D754),
    ("Cross Process", 60, 582, "047", 85, None),
)
TRIX = 0x6EA7F200


def source(name, digest):
    raw = (ROOT / "builds" / f"{name}.json").read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"unexpected source: {name}")
    return json.loads(raw)["ops"]


def labels(text, old, plain, icon, code, name):
    if not name or len(name) > len(old):
        raise ValueError(f"name does not fit {old}")
    for index, prefix in [(plain, ""), (icon, f"@A{code}@")]:
        ptr = unpack_from("<I", text, 0x59CD54 + index * 4)[0]
        start = ptr - 0xAFF7D000 + 0x58F3E0
        original = (prefix + old + "\0").encode("utf-16le")
        if text[start:start + len(original)] != original:
            raise ValueError(f"unexpected English text {index}")
        yield op(text, start + len(prefix) * 2, name.ljust(len(old), "\0").encode("utf-16le"),
                 f"English {index}: {old} to {name}", 1, 0)


def natural(main, record):
    # The E-P1 look copies Natural into both ISO variants of these slots.
    # Copy the corresponding E085 column, never the E-P1 gamma table.
    base = unpack_from("<8I", main, 0x6E967794 - E085)
    for i, dest in enumerate(unpack_from("<8I", main, record - E085)):
        if main.count(pack("<I", dest)) != 1:
            raise ValueError("shared tone table")
        offset = dest - E085
        yield dict(block=0, offset=hex(offset), expect_sha256=sha256(main[offset:offset+512]).hexdigest(),
                   parts=[dict(copy=hex(base[i] - E085), length=512)], note=f"Natural tone column {i} for {record:#x}")


def curve(main, mode, data):
    if len(data) != 512:
        raise ValueError("invalid luminance length")
    values = unpack_from("<256H", data)
    if values[-1] > 1023 or list(values) != sorted(values):
        raise ValueError("invalid luminance curve")
    if mode == 74:
        # Only 74 and 83 use this branch. Two variants use shared data;
        # redirect all three loads, leaving the original tables intact.
        for at in (0x6E765724, 0x6E765732, 0x6E76573D):
            yield op(main, at, pack("<I", TRIX), "Grainy Film: use the private TRI-X curve")
        dest = TRIX
    else:
        dest = unpack_from("<I", main, 0x6E7656EF - E085 + 9 * (mode - 69))[0]
        if main.count(pack("<I", dest)) != 1:
            raise ValueError("shared luminance curve")
    yield op(main, dest, data, f"ISP {mode}/{mode + 9}: E-P1 luminance")


def colours(main, ep1):
    for mode in range(69, 74):
        i = mode - 69
        # Keep the native record layout: six signed saturation values,
        # then six signed hue shifts. The camera must confirm the axis order.
        sat = 0x1718E8 + 24 * i
        yield op(main, 0x6E950BC2 + 24 * i, ep1[sat] + ep1[sat + 12], f"ISP {mode}: six-axis colour")
        gain = 0 if mode == 70 else 256
        yield op(main, 0x6E950D30 + 4 * i, pack("<HH", gain, gain), f"ISP {mode}: Cb/Cr gain")
    for record in (0x6E9677D4, 0x6E9677F4):
        yield from natural(main, record)


def combine(main, text):
    ops = source("e-p3-v27-ar2", "9669e63b17cced2b0fd6554239141437b07cac2c3ae9a1c3fd72c2987097c511")
    ops[8].update(new="%X.L\0".encode("utf-16le").hex(), note="BODY 1.L in the extended reset copy")
    exif = source("e-p3-v27-exif", "208c79b018c245a863d84691db383688c442329b3dd1575010b9329018966411")
    ops.extend(exif[-3:])
    table = bytes.fromhex(exif[-1]["new"])
    portra = source("e-p3-no-ibis-portra-v18", "d7abb2c4a28d6b5a5ac51685bfb940e8b0edc383e183314ca7081196f86ce47f")
    ops.extend(portra[4:30])  # Only the 24 gamma tables, luminance and saturation.
    films = source("e-p1-no-ibis-peaking-films-v21", "f5009c968b2f2afdfbebdf061bc248a0de27813d9b7ebb725ed6d2d4a4d3a30b")
    ep1 = {int(o["offset"], 16): bytes.fromhex(o["new"]) for o in films if not o["block"] and "new" in o}
    for slot, (old, plain, icon, code, mode, offset) in zip([0, 1, 2, 3, 4, 5, 7], SLOTS, strict=True):
        name = table[16*slot:16*slot+16].rstrip(b"\0").decode("ascii")
        ops.extend(labels(text, old, plain, icon, code, name))
        if offset is not None:
            ops.extend(curve(main, mode, ep1[offset]))
    ops.extend(colours(main, ep1))
    check_ranges(ops)
    return ops


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    blocks, _ = unpack(stock)
    ops = combine(blocks[0].code, blocks[1].code)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    return dict(name="e-p3-v27-films", stock=name, stock_sha256=digest,
                description="#142 BODY 1.L: E-P3 ART colour and English names with #143 EXIF on BODY 1.W. "
                            "Emulator only. Stock effects and drive rules. No SD look loader.", ops=ops)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
