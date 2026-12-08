"""E-P1 2.7 issue #89 camera probe: is data above the seg A copy end (0x6F4BE850) present at run time? (e-p1-v27-memprobe), 2026-12-08.

    python3 -I build_memprobe.py [out-spec]        (default: builds/e-p1-v27-memprobe.json)

The spec is e-p1-v25's op list, with its 0x205E0 start-up op replaced by the 2.6 one (digit 6, taken from e-p1-v26-fl08), plus
  M0   the seg A copy-end immediate 0x6F4BE850 -> 0x6F4D0000 (mov imm32,d0 at 0x6F1BB0C1 in task uS2_2; the DMA length is imm + 0x90CB6000)
  3    UTF-16 text records {n, 1, chars, 0} in the seg A tail (0xFF in stock): T at 0x6F4BF000, H at 0x6F4C9000, E ending at 0x6F4CFFFF
  3    block-1 English text table pointers (texts 322 EV STEP, 336 AELMetering, 383 ISO STEP: used only by their Custom Menu E row and pop-up)
       -> the three records (uncached alias 0xAF...)
If a record is loaded, its row in Custom Menu E shows the record's text; if not, the row label is blank or garbage. See README.md.
"""
import json, struct, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = 0x6F191420                        # block 0 load address: offset = address - BASE
OLD_END, NEW_END = 0x6F4BE850, 0x6F4D0000
END_IMM = 0x6F1BB0C3                     # imm32 of `mov OLD_END,d0` (0x6F1BB0C1: fc cc imm32); the next op adds 0x90CB6000
TEXT_TABLE = 0x21F914                    # block 1: English text table, 16 B entries, word 0 = record pointer
UNCACHED = 0xAF000000 - 0x6F000000
# (row, text index = GUI - 56, stock text, record address, string): rows of Custom Menu E, 1st / 3rd / 5th
MARKERS = [
    ("EV STEP", 322, "T 4BF000", 0x6F4BF000),
    ("AELMetering", 336, "H 4C9000", 0x6F4C9000),
    ("ISO STEP", 383, "E 4CFFFF", None),                 # None: the record ends at NEW_END - 1
]


def record(text: str) -> bytes:
    """{u16 n, u16 1, n x UTF-16, u16 0}: a block-1 text record."""
    return struct.pack("<2H", len(text), 1) + text.encode("utf-16-le") + b"\0\0"


def where(addr, text):
    return NEW_END - len(record(text)) if addr is None else addr


def ops(v25, fl08, stock_ptrs):
    """stock_ptrs: {text index: the 4 stock pointer bytes in the block-1 table}."""
    digit = next(o for o in fl08 if o["offset"] == "0x205E0")
    out = [digit if o["offset"] == "0x205E0" else o for o in v25]
    assert out.count(digit) == 1 and len(out) == len(v25)
    out.append({"block": 0, "offset": f"0x{END_IMM - BASE:X}", "expect": struct.pack("<I", OLD_END).hex(), "new": struct.pack("<I", NEW_END).hex(),
                "note": "M0: seg A copy end, imm32 at 0x6F1BB0C3 (task uS2_2: mov 0x6F4BE850,d0 / add 0x90CB6000,d0 = DMA length 0x174850 from flash 0x80218C00 to 0xAF34A000) "
                        "-> 0x6F4D0000 (length 0x186000). The flash source is the block-0 image itself (0xFF there in stock)"})
    for row, tid, text, addr in MARKERS:
        at, rec = where(addr, text), record(text)
        out.append({"block": 0, "offset": f"0x{at - BASE:X}", "expect": "ff" * len(rec), "new": rec.hex(),
                    "note": f"probe record {text!r} at 0x{at:08X} (seg A tail, 0xFF in stock; loaded only if the copy end is raised): {{n={len(text)}, 1, UTF-16, 0}}"})
        out.append({"block": 1, "offset": f"0x{TEXT_TABLE + 16 * tid:X}", "expect": stock_ptrs[tid].hex(),
                    "new": struct.pack("<I", at + UNCACHED).hex(),
                    "note": f"English text table entry {tid} ({row}; its row and pop-up only): pointer -> 0x{at + UNCACHED:08X} (uncached alias of the probe record {text!r})"})
    return out


def spec(v25, fl08, stock_ptrs):
    return {"name": "e-p1-v27-memprobe",
            "description": "E-P1 1.4, 2.7 issue #89 memory probe on 2.5 (+ the 2.6 digit): raises the seg A copy end 0x6F4BE850 -> 0x6F4D0000 (M0) and shows three UTF-16 probe texts "
                           "stored above the old end (0x6F4BF000, 0x6F4C9000, ending 0x6F4CFFFF) as the labels of Custom Menu E rows EV STEP, AEL METERING, ISO STEP. "
                           "Label shows its text = data above the old end is loaded and read; blank or garbage = not. Feature-free otherwise. "
                           "research_notes/E-P1 menu memory probe/. FIRMWARE shows BODY 2.6. Not camera-tested, not pinned.",
            "stock": v25["stock"], "stock_sha256": v25["stock_sha256"], "ops": ops(v25["ops"], fl08["ops"], stock_ptrs)}


def stock_pointers(v25):
    sys.path.insert(0, str(ROOT / "tools"))
    from oe import unpack
    blocks, _ = unpack((ROOT / "firmware" / v25["stock"]).read_bytes())
    return {tid: bytes(blocks[1].code[TEXT_TABLE + 16 * tid:TEXT_TABLE + 16 * tid + 4]) for _, tid, _, _ in MARKERS}


def main(out=None):
    v25 = json.loads((ROOT / "builds/e-p1-v25.json").read_text())
    fl08 = json.loads((ROOT / "builds/e-p1-v26-fl08.json").read_text())
    s = spec(v25, fl08, stock_pointers(v25))
    p = Path(out) if out else ROOT / "builds/e-p1-v27-memprobe.json"
    p.write_text(json.dumps(s, indent=1) + "\n")
    print(f"{p}: {len(s['ops'])} ops")


if __name__ == "__main__":
    main(*sys.argv[1:2])
