"""Move E085 SLOW LIMIT without changing its native controls or exposure code."""
import json
from pathlib import Path
from struct import pack
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import ROOT, check_ranges, op, source
from make import part
from row_popup import link_popup, link_text, menu_ops


def english(resources):
    for index, at, original, label in [
        (136, 0x58FE28, "@A01C@ Slow Limit", "MIN SHUTTER"),
        (458, 0x592F2E, "Choose the slowest shutter\r\nspeed available\r\nwhen a flash is fired.",
         "P/A Auto ISO and flash.\r\nFocal length and X-Sync\r\nlimit Auto ISO."),
    ]:
        pointer = pack("<I", at - 0x58F3E0 + 0xAFF7D000)
        site = 0x59CD54 + 4 * index
        old = (original + "\0").encode("utf-16le")
        if resources[site:site+4] != pointer or resources[at:at+len(old)] != old:
            raise ValueError(f"unexpected English SLOW LIMIT resource {index}")
        data = (label + "\0").encode("utf-16le")
        if len(data) > len(old):
            raise ValueError("MIN SHUTTER text exceeds stock space")
        yield op(resources, at, data.ljust(len(old), b"\0"), f"English {index}: MIN SHUTTER", 1, 0)


def move(main, resources, base):
    popup, text = link_popup(), link_text()
    stock = menu_ops(main, popup, text)
    if base[-len(stock):] != stock:
        raise ValueError("expected the six-row Custom Menu")
    ops = base[:-len(stock)] + menu_ops(main, popup, text, min_shutter=True)
    ops.extend(english(resources))
    check_ranges(ops)
    return ops


def probe(main, resources):
    base = source("e-p3-v27-menu", "b92c9d94da37025eed13e06f079f8e1da20d81386121ad7d96a250b65fa72e47")
    edits = []
    for i, edit in enumerate(move(main, resources, base)):
        if i < len(base) and base[i] == edit:
            continue
        block = edit["block"]
        data = (main, resources)[block]
        at = int(edit["offset"], 16)

        def payload(o):
            return bytes.fromhex(o["new"]) if "new" in o else b"".join(part(data, p) for p in o["parts"])

        new = payload(edit)
        old = payload(base[i]) if i < len(base) else data[at:at+len(new)]
        edits.append(dict(block=block, offset=at, old=old.hex(), new=new.hex()))
    return edits


if __name__ == "__main__":
    folder = ROOT / "build/OLY_E_085_1600_0000_0000"
    edits = probe((folder / "b0.bin").read_bytes(), (folder / "b1.bin").read_bytes())
    Path(sys.argv[1]).write_text(json.dumps(edits) + "\n")
