"""E-P1 #113: the ops that let a look's vignette work in ART 2 (Soft Focus) and ART 5 (Grainy). Used by the 2.7 build line
(research_notes/E-P1 overlay toggles/build_rows.py), which appends them to e-p1-v27-overlaysN from overlays15 on.

    ops(out, stock0, image0) -> [pocket, site S, site G]

`stock0` is stock block 0, `image0` block 0 of the base the ops go on. Everything the gate needs is read from `image0` and checked
there: the v25 tail stubs TS / TG (call VIG, jmp back to the post-pass), VIG's call of SEL, SEL's RECTAB, and the ART 2 / ART 5
slot records RECTAB gives for codes 69 / 78 and 74 / 83. src/artvig.S is assembled and linked with those addresses
(docs/specs/issue-113-art-2-5-vignette.md, section 3.1 and "As built").
"""
import struct, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "tools/make.py").exists())
sys.path.insert(0, str(ROOT / "tools"))
import elf_ops

B = 0x6F191420                      # block 0 offset 0
TS, TG = 0x6F1B3F7E, 0x6F1B3F88      # v25 vignette tail stubs for Soft Focus / Grainy (vignette.md Q3)
SF_RET, GR_RET = 0x6F56F89F, 0x6F56FB1A
SITE_S, SITE_G = 0x6F56F89A, 0x6F56FB15
PREVIEW = 0x6F56F682
POCKET = (0x6F1B3F92, 0x6F1B3FD0)    # free in stock and in every base (spec 2, "Free pocket"); 62 B budget
SOFT, GRAINY = (69, 78), (74, 83)    # art codes of ART 2 and ART 5 (the dispatcher 0x6F56EB62 sends these to the two post-passes)


def u32(img: bytes, a: int) -> int:
    return struct.unpack_from("<I", img, a - B)[0]


def rel(img: bytes, at: int, op: bytes, width: int) -> int:
    """Target of the pc-relative branch at `at` whose opcode bytes are `op` (rel16 or rel32 right after them)."""
    assert img[at - B:at - B + len(op)] == op, f"{at:#x}: not {op.hex()}"
    fmt = "<h" if width == 2 else "<i"
    return at + struct.unpack_from(fmt, img, at - B + len(op))[0]


def records(img: bytes) -> tuple[int, int]:
    """(ART 2 record, ART 5 record), followed from TS / TG through VIG, SEL and RECTAB of the base image."""
    vig = rel(img, TS, b"\xcd", 2)
    assert rel(img, TG, b"\xcd", 2) == vig, "TS and TG call different code"
    assert img[TS + 3 - B:TS + 5 - B] == img[TG + 3 - B:TG + 5 - B] == b"\xf0\x30", "TS / TG frame is not [d2,d3,a2,a3],48"
    assert rel(img, TS + 5, b"\xdc", 4) == SF_RET and rel(img, TG + 5, b"\xdc", 4) == GR_RET, "TS / TG do not go back to the post-passes"
    sel = rel(img, vig + 0x1D, b"\xcd", 2)                         # VIG: movhu (28216,a0),d0 ; call SEL,[a2],4
    assert img[vig + 0x19 - B:vig + 0x1D - B] == bytes.fromhex("fa60386e"), "VIG does not read the art code before SEL"
    assert img[sel - B:sel + 5 - B] == bytes.fromhex("28bba00fc6") and img[sel + 6 - B:sel + 9 - B] == bytes.fromhex("54fcde"), \
        "SEL is not add -69 ; cmp 15 ; bcc ; asl2 ; mov RECTAB,a2"
    rectab = u32(img, sel + 9)
    rec = [u32(img, rectab + 4 * (c - 69)) for c in SOFT + GRAINY]
    assert rec[0] == rec[1] and rec[2] == rec[3] and rec[0] != rec[2] and 0 not in rec, f"RECTAB {[hex(r) for r in rec]}"
    return rec[0], rec[2]


def assemble(out: Path, data: dict[str, int], code: dict[str, int]) -> bytes:
    """src/artvig.S assembled with the absolute `data` addresses and linked with src/artvig.ld and the `code` addresses; the ELF.
    Branch targets go to the linker only: given to the assembler they are absolute and a pc-relative jmp would hold the address
    itself. A failing tool raises."""
    tb = ROOT / "build/toolchain/bin/mn10300-elf-"
    sym = [x for k, v in data.items() for x in ("--defsym", f"{k}={v:#x}")]
    subprocess.run([f"{tb}as", *sym, HERE / "src/artvig.S", "-o", out / "artvig.o"], check=True)
    subprocess.run([f"{tb}ld", "-T", HERE / "src/artvig.ld", *[f"--defsym={k}={v:#x}" for k, v in code.items()],
                    "-o", out / "artvig.elf", out / "artvig.o"], check=True)
    return (out / "artvig.elf").read_bytes()


def ops(out: Path, stock0: bytes, image0: bytes) -> list[dict]:
    """The three #113 ops for the base whose block 0 is `image0`."""
    for site in (SITE_S, SITE_G):
        assert image0[site - 1 - B] == 0x98 and rel(image0, site, b"\xcd", 2) == PREVIEW and \
            image0[site + 3 - B:site + 5 - B] == b"\xf0\x3c", f"{site:#x} is not mov a2,a0 ; call PREVIEW,[d2,d3,a2,a3],60"
    lo, hi = POCKET
    assert stock0[lo - B:hi - B] == image0[lo - B:hi - B] == b"\xff" * (hi - lo), "the pocket is not free"
    rec2, rec5 = records(image0)
    out.mkdir(parents=True, exist_ok=True)
    made = elf_ops.to_ops(assemble(out, {"REC2": rec2, "REC5": rec5}, {"TS": TS, "TG": TG}), stock0)
    by = {int(o["offset"], 16) + B: o for o in made}
    assert sorted(by) == [lo, SITE_S, SITE_G] and len(by[lo]["new"]) // 2 <= hi - lo, sorted(map(hex, by))
    notes = {lo: f"#113: gate stubs SS / GS (src/artvig.S): enable word {rec2:#x} (ART 2) / {rec5:#x} (ART 5) = 0 -> the stock preview call, "
                 f"else TS {TS:#x} / TG {TG:#x}",
             SITE_S: "#113: site S, Soft Focus preview call -> jmp SS", SITE_G: "#113: site G, Grainy preview call -> jmp GS"}
    return [dict(by[a], note=notes[a]) for a in (lo, SITE_S, SITE_G)]
