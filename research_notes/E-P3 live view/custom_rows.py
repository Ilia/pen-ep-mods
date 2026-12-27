"""Relocate E085 Custom Menu rows, their parallel child list and cursor state."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory

from build_overlay import E085, HERE, PREFIX, ROOT, op

ITEMS, CHILDREN, STATE = 0x6EA75100, 0x6EA75700, 0x6EA75A00
STOCK_ITEMS, STOCK_CHILDREN = 0x6F1DAAAC, 0x6F1DBB3C
SIZES = (11, 6, 2, 16, 9, 3, 10, 7, 3, 6)
STORE = 0x6EA71000
STORE_SHA = "1133449058382a9d65fdc1c450159b119fee88f00b2659437078356537b9df2a"


def link_store():
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        elf, raw = Path(tmp) / "rows.elf", Path(tmp) / "rows.bin"
        run([PREFIX + "gcc", "-nostdlib", f"-Wl,--no-relax,-T,{HERE / 'row_store.ld'}",
             HERE / "row_store.S", "-o", elf], check=True)
        run([PREFIX + "objcopy", "-O", "binary", "-j", ".store", elf, raw], check=True)
        return raw.read_bytes()


@dataclass(frozen=True)
class Row:
    label: int
    setting: int
    help_id: int
    value_list: int
    node: int
    availability: int


def checked(main, address, old, new, note):
    offset = address - E085
    if main[offset:offset + len(old)] != old:
        raise ValueError(f"unexpected Custom Menu bytes at {address:#x}")
    return op(main, address, new, note)


def require_table(main, address, size, digest):
    offset = address - E085
    if sha256(main[offset:offset + size]).hexdigest() != digest:
        raise ValueError(f"unexpected stock Custom Menu table at {address:#x}")


def store_ops(main, image):
    # The link hook assumes 402 stock records, with no IDs in our range.
    require_table(main, 0x6EA159D0, 402 * 20, "e4f43f5a8b063931f5fdd5c52a68f691594bcbcdb0cf10e3e81950eacfe1d766")
    require_table(main, 0x6E6753AC, 28, "5384987ea140eb724d05d0a00c80b5243e7e0e865c4de313084b648a868827c1")
    if sha256(image).hexdigest() != STORE_SHA:
        raise ValueError("unexpected row store image")
    ops = [checked(main, STORE, b"\xff" * len(image), image, "Six Custom Menu info settings"),
           checked(main, 0x6EA75B00, b"\xff" * 48, bytes(48), "Private value record nodes")]
    for site, offset, old, note in [(0x6E85E1D8, 0, "830042041f", "Read overlay settings"),
                                    (0x6E85E22A, 0x50, "f1e682004204", "Save overlay settings"),
                                    (0x6E8FA6B6, 0xA0, "fac99201c4cb", "Link private value records")]:
        jump = pack("<Bi", 0xDC, STORE + offset - site)
        original = bytes.fromhex(old)
        ops.append(checked(main, site, original, jump.ljust(len(original), b"\xcb"), note))
    return ops


def pointers(main, count):
    # Both initial loads and indexed accesses must follow the relocated table.
    for site in (0x2D3, 0x40D, 0x4B5, 0x627, 0x73E, 0x749, 0x992, 0xA85, 0xA94, 0xAF6):
        yield checked(main, 0x6F0DF000 + site, pack("<I", STOCK_ITEMS), pack("<I", ITEMS), "Custom Menu items")
    for tab in range(10):
        yield checked(main, 0x6F1DD200 + 40 * tab, pack("<I", STOCK_CHILDREN), pack("<I", CHILDREN),
                      "Custom Menu children")
    for site in (0x215, 0x2A0, 0x433, 0x4DB, 0x782, 0xBB4):
        yield checked(main, 0x6F0DF000 + site, pack("<I", 0x60716328), pack("<I", STATE), "Custom Menu row state")
    yield checked(main, 0x6F0DF21B, pack("<H", 146), pack("<H", count * 2), "Clear two bytes per row")
    # The two MOVs at 3EA and 440 wrap UP, including when skipping a hidden row.
    for site in (0x2BB, 0x3EA, 0x440, 0x49B, 0x4EF):
        yield checked(main, 0x6F0DF001 + site, b"\x48", bytes([count - 1]), "Last Custom Menu row")
    for site in (0x2C8, 0x456, 0x4FC):
        yield checked(main, 0x6F0DF001 + site, b"\x49", bytes([count]), "Custom Menu scan bound")


def tables(additions, *, min_shutter=False):
    """Key insertions by original row index so later tabs don't shift their anchors."""
    items, children, sizes = [], [], []
    index = 0
    for tab, size in enumerate(SIZES):
        order = 0
        for position in range(size):
            if min_shutter and index == 45:
                index += 1
                continue
            start = STOCK_ITEMS - E085 + 16 * index
            if order == position:
                items.append(dict(copy=hex(start), length=16))
            else:
                items.extend([dict(copy=hex(start), length=8), dict(hex=pack("<H", order).hex()),
                              dict(copy=hex(start + 10), length=6)])
            children.append(dict(copy=hex(STOCK_CHILDREN - E085 + 8 * index), length=8))
            order += 1
            if min_shutter and index == 41:
                # Move the complete SLOW LIMIT record and its native popup
                # from F to E. Only the tab and local ordinal change.
                slow = STOCK_ITEMS - E085 + 16 * 45
                items.extend([dict(hex=pack("<H", tab).hex()), dict(copy=hex(slow + 2), length=6),
                              dict(hex=pack("<H", order).hex()), dict(copy=hex(slow + 10), length=6)])
                children.append(dict(copy=hex(STOCK_CHILDREN - E085 + 8 * 45), length=8))
                order += 1
            for row in additions.get(index, ()):
                items.append(dict(hex=pack("<HHI4H", tab, row.label, row.setting, order,
                                           row.help_id, row.value_list, 0).hex()))
                children.append(dict(hex=pack("<II", row.node, row.availability).hex()))
                order += 1
            index += 1
        sizes.append(order)
    # The renderer stops on a tab number greater than the current one.
    # Stock happens to be followed by a different table beginning with 146.
    items.append(dict(hex="ff" * 16))
    children.append(dict(hex="00" * 8))
    return items, children, sizes


def relocate(main, additions, *, min_shutter=False):
    if not additions or not set(additions) <= set(range(73)) or not all(additions.values()):
        raise ValueError("expected stock row anchors")
    # A copy part checks its destination only. Guard the source as well.
    require_table(main, STOCK_ITEMS, 73 * 16, "af66a7695e6d6ca91805c5271e06cad7f19fce45c552a2f9a4651508d33e2162")
    require_table(main, STOCK_CHILDREN, 73 * 8, "9988b040861e105f2d878973f153ead1ebadeb16d9455cadad5c18d5837308fe")
    if min_shutter and 45 in additions:
        raise ValueError("cannot insert after the moved SLOW LIMIT row")
    items, children, sizes = tables(additions, min_shutter=min_shutter)
    count = sum(sizes)
    # The GUI list model is 0x2D8 bytes: 8 header bytes and 20 rows of 36.
    # Reserve the final record in each relocated table for its sentinel.
    if max(sizes) > 20 or count > 95:
        raise ValueError("Custom Menu table capacity exceeded")
    ops = list(pointers(main, count))
    ops.append(checked(main, 0x6EAF9908, pack("<10H", *SIZES), pack("<10H", *sizes), "Custom Menu tab sizes"))
    for address, parts, size, note in [(ITEMS, items, 16, "Custom Menu rows"),
                                       (CHILDREN, children, 8, "Custom Menu nodes and availability")]:
        empty = b"\xff" * (size * (count + 1))
        at = address - E085
        if main[at:at + len(empty)] != empty:
            raise ValueError(f"occupied Custom Menu table at {address:#x}")
        ops.append(dict(block=0, offset=hex(at), expect_sha256=sha256(empty).hexdigest(), parts=parts, note=note))
    empty = b"\xff" * (count * 2)
    ops.append(checked(main, STATE, empty, bytes(len(empty)), "Custom Menu visibility and availability"))
    return ops
