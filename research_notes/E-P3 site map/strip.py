"""E085 nine-aspect Live Control and shooting display on the extended reset image."""
from hashlib import sha256
from pathlib import Path
from struct import pack
import subprocess
import tempfile

from aspect_ops import jmp32, u16, u32
from strip_icons import ADDRESS, icons

BASE = 0x6E601420
DIRECTORY = 0xAF965820
TABLE = 0x6EA7E800
ENTRY = 0x6EA7E900
DISPLAY = 0x6EA7EB20
HOOKS = (
    (0x6F0B7357, "f1e2001da1", 0, "Look up the five visible aspect cells"),
    (0x6F0B35CF, "5f142309f043", 0x70, "Step the primary aspect strip"),
    (0x6F0C0EBA, "5f102309f043", 0x90, "Step the secondary aspect strip"),
    (0x6EFFBBE9, "5804a001c815", 0x1B0, "Send the extended aspect to the shooting display"),
    (0x6F0468A0, "a002c822a004", 0x1E0, "Select the shooting icon"),
)


def assemble(*, grid=False):
    here = Path(__file__).resolve().parent
    build = here.parents[1] / "build"
    with tempfile.TemporaryDirectory(dir=build) as tmp:
        out = Path(tmp) / "strip.bin"
        subprocess.run([build / "toolchain/bin/mn10300-elf-gcc", "-nostdlib", "-Wl,-T,strip.ld,--oformat=binary",
                        *(["-DSCP"] if grid else []), "strip.S", "-o", out], cwd=here, check=True)
        return out.read_bytes()


def copy(address, size):
    return dict(copy=hex(address - BASE), length=size)


def patch(address, old, new, note):
    return dict(block=0, offset=hex(address - BASE), expect=old.hex(), new=new.hex(), note=note)


def insert(address, size, parts, note):
    return dict(block=0, offset=hex(address - BASE), expect_sha256=sha256(b"\xff" * size).hexdigest(),
                parts=parts, note=note)


def resources(*, grid=False):
    data, pointers = icons(grid=grid)
    yield insert(ADDRESS, len(data), [dict(hex=data.hex())],
                 "Normal, highlighted and grid aspect icons" if grid else "Normal and highlighted aspect icons")
    # Directory IDs start at 1. The first byte after ID 2193 is the
    # start of bitmap 709. Move the data with its alignment byte to
    # the gap after the last descriptor, before the text resources.
    yield dict(block=1, offset="0x531880", expect_sha256=sha256(bytes(140)).hexdigest(),
               parts=[dict(copy="0x251d4", length=140)], note="Relocate the data of stock bitmap 709")
    yield dict(block=1, offset="0x25270", expect=u32(DIRECTORY + 0x251D4).hex(),
               new=u32(DIRECTORY + 0x531880).hex(), note="Bitmap 709 data pointer")
    guard = ("b521558d968ce4b0ca2e87ccb8fb666158ca872ceea85784d05ae2b5451451c7" if grid else
             "a3d84df9ef526896238010513741a29ae5757bdc0c0d76f4390f88fba37641e6")
    yield dict(block=1, offset="0x251d4", expect_sha256=guard, new=pointers.hex(),
               note=f"Bitmap directory entries 2194 to {2205 if grid else 2201}")


def tables(*, grid=False):
    old = 0x6F1CF12E
    for at in (0x6F09E60B, 0x6F0AEC36, 0x6F0AF300, 0x6F0B38E5, 0x6F0B736E, 0x6F0B73B5, 0x6F0BCA9E, 0x6F0C11A9):
        yield patch(at, u32(old), u32(TABLE), "Live Control aspect window")
    yield insert(TABLE, 72, [dict(hex="00" * 72)], "Five working rows and window origin")
    # Preserve the stock IDs, labels and help text by copying the rows
    # in *display* order. The hook assigns the local item numbers.
    rows = [copy(old + 14 * i, 14) for i in (0, 4, 1, 3, 2)]
    for i, code in enumerate((5, 6, 8, 7)):
        icon = 2194 + 2 * i
        rows.append(dict(hex=u16(0, code, icon, icon + 1, 1052 + i, 563, 2202 + i if grid else 873).hex()))
    yield insert(TABLE + 80, 126, rows, "Nine source rows for Live Control")

    # The three shooting layouts share the same five 16-byte rows and
    # ten zero colour bytes. The extra indices here are in code order.
    extra = b"".join(pack("<4I", 65535, 7, 7, icon) for icon in (2194, 2196, 2200, 2198))
    yield insert(DISPLAY, 162, [copy(0x6F16E7C8, 80), dict(hex=(extra + bytes(18)).hex())],
                 "Shooting display aspect icons and colour entries")
    for at, src in [(0x6F171E00, 0x6F16E7C8), (0x6F176704, 0x6F175560), (0x6F17F004, 0x6F17D050)]:
        yield patch(at - 3, b"\x05\0\0" + u32(src, src + 80), b"\x09\0\0" + u32(DISPLAY, DISPLAY + 144),
                    "Nine shooting display aspects")


def extend(ops, code):
    if sha256(code).hexdigest() != "a1f1d94b899dfe9664c4f6127875ab0aebaedd49dfb7f64ebcdabe7263f685e8":
        raise ValueError("unexpected strip code")
    # Amend the original getter operation instead of writing the same
    # five bytes twice. Its second caller check and alias cases stay live.
    stub, = (op for op in ops if op["block"] == 0 and int(op["offset"], 16) == 0x6EA7E3D0 - BASE)
    data = bytearray.fromhex(stub["new"])
    if data[18:28] != bytes.fromhex("5c0cfcd8a7190f6fc81c"):
        raise ValueError("unexpected aspect getter")
    data[18:23] = jmp32(0x6EA7E3E2, ENTRY + 0x140)
    stub.update(new=data.hex(), note="Give the aspect menus and shooting icons the real code")
    ops.extend(resources())
    ops.extend(tables())
    ops.append(insert(ENTRY, len(code), [dict(hex=code.hex())], "Nine-aspect window and display handlers"))
    for at, expected, offset, note in HOOKS:
        old = bytes.fromhex(expected)
        ops.append(patch(at, old, jmp32(at, ENTRY + offset).ljust(len(old), b"\xcb"), note))
