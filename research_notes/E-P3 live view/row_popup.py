"""Native E085 overlay rows and popups for the virtual flash replay."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import E085, HERE, PREFIX, ROOT, check_ranges
from custom_rows import Row, checked, link_store, relocate, store_ops
from make import part

POPUP = 0x6EA71200
TEXT = 0x6EA71700
LABELS = 0x6EA75E00
NAMES = (
    "BATTERY %", "FOCUS METER", "FILM NAME", "PEAKING", "PEAKING LVL", "ZEBRA",
    "Red", "Yellow", "White",
    "Show battery percentage.", "Show relative contrast in MF.", "Show the active film name.",
    "Mark edges in MF.", "Set edge sensitivity.", "Mark bright highlights.",
)
LISTS = (
    ((0, 191), (1, 1347), (2, 1348), (3, 1349)),
    ((1, 284), (0, 616), (2, 267)),
    ((0, 191), (1, 284), (2, 616), (3, 267)),
)


def link_popup():
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        elf, raw = Path(tmp) / "popup.elf", Path(tmp) / "popup.bin"
        run([PREFIX + "gcc", "-ffreestanding", "-Os", "-Wall", "-Werror", "-fno-builtin", "-nostdlib",
             f"-Wl,--no-relax,-T,{HERE / 'row_popup.ld'}", HERE / "row_popup.S", HERE / "row_popup.c",
             "-o", elf], check=True)
        run([PREFIX + "objcopy", "-O", "binary", "-j", ".popup", elf, raw], check=True)
        return raw.read_bytes()


def link_text():
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        elf, raw = Path(tmp) / "text.elf", Path(tmp) / "text.bin"
        run([PREFIX + "gcc", "-nostdlib",
             f"-Wl,--no-relax,-Ttext={TEXT:#x},-e,row_text,--defsym,stock_string=0x6efe8cbd",
             HERE / "row_text.S", "-o", elf], check=True)
        run([PREFIX + "objcopy", "-O", "binary", "-j", ".text", elf, raw], check=True)
        return raw.read_bytes()


def label_data(names):
    data = bytearray()
    for name in names:
        text = (name + "\0").encode("utf-16le")
        if len(text) > 64:
            raise ValueError("popup text exceeds 64 bytes")
        data.extend(text.ljust(64, b"\0"))
    if len(data) != 15 * 64:
        raise ValueError("expected 15 private strings")
    return bytes(data)


def item(i):
    # The first three use the existing Off/On list. All six open node
    # 107 (MF Assist) without depending on MF Assist's availability.
    return Row(1341 + i, 7040 + i, 1350 + i, 107 if i < 3 else 177 + i, 107, 0xFFFFFFF1)


def menu_ops(main, popup, text, *, min_shutter=False):
    if sha256(popup).hexdigest() != "b0fc2a20d2aa2e71b6f448abde1ade5140fa7e10ef6bbcb7c766740f974d1b7d":
        raise ValueError("unexpected popup code")
    if sha256(text).hexdigest() != "bbb8a3dc7ba73ab503729317755a916c31c7be819954470eec369a2ecf44cbe9":
        raise ValueError("unexpected text code")
    ops = store_ops(main, link_store())
    ops += relocate(main, {7: [item(3), item(4), item(1)], 21: [item(2), item(0)], 24: [item(5)]},
                    min_shutter=min_shutter)

    def install(at, data, note):
        ops.append(checked(main, at, b"\xff" * len(data), data, note))

    install(POPUP, popup, "Native Custom Menu popup")
    install(TEXT, text, "Private menu string lookup")
    install(LABELS, label_data(NAMES), "English overlay labels and help")
    for at, dest, original, name in [
        (0x6F0CB6BB, POPUP, "5c085d0cdda85afdff0004", "show"),
        (0x6F0CB71C, POPUP + 0xD0, "cd2a00b010", "up"),
        (0x6F0CB723, POPUP + 0xE0, "cd7500b010", "down"),
        (0x6F0CB731, POPUP + 0xF0, "cdb9000004", "save"),
        (0x6EFE8CB7, TEXT, "fcdc90173560", "text"),
    ]:
        old = bytes.fromhex(original)
        jump = pack("<Bi", 0xDC, dest - at).ljust(len(old), b"\xcb")
        ops.append(checked(main, at, old, jump, f"Custom Menu {name}"))
    for i, choices in enumerate(LISTS):
        at = 0x6EA75C00 + 128 * i
        data = b"".join(pack("<6i", value, 2, label, 0, 0, 0) for value, label in choices)
        install(at, data + pack("<6i", -15, 0, 0, 0, 0, 0), "Custom Menu values")
        ops.append(checked(main, 0x6F1E8C28 + 4 * i, bytes(4), pack("<I", at), "Custom Menu value list"))
    check_ranges(ops)
    return ops


def probe(main):
    """Materialise copy parts for the in-memory emulator, including original bytes."""
    ops = menu_ops(main, link_popup(), link_text())
    check_ranges(json.loads((ROOT / "builds/e-p3-v27-meter.json").read_bytes())["ops"] + ops)
    result = []
    for edit in ops:
        offset = int(edit["offset"], 16)
        data = (bytes.fromhex(edit["new"]) if "new" in edit
                else b"".join(part(main, p) for p in edit["parts"]))
        result.append(dict(at=E085 + offset, old=main[offset:offset + len(data)].hex(), new=data.hex()))
    return result


if __name__ == "__main__":
    stock = (ROOT / "build/OLY_E_085_1600_0000_0000/b0.bin").read_bytes()
    Path(sys.argv[1]).write_text(json.dumps(probe(stock)) + "\n")
