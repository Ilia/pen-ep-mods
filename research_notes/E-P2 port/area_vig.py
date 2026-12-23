"""#131 section 8: a look's vignette in all six art slots on the E-P2 (E-P1 xpn21 ops 86-96, the #113 gates of E-P1 2.7 overlays15,
and two sites only the E-P2 needs). Called by area_film: the vignette is part of the film looks.

The code is src/vig_ep2.S, linked at the E-P2 addresses of src/vig_ep2.ld. This module checks the stock image first (every site's
bytes, the class table, the frame offsets the stub relies on), assembles, and refuses a section that lands anywhere else."""
from __future__ import annotations

import struct, subprocess
from pathlib import Path

from port_ep2 import CACHE, P2, ROOT, TB, Port, Refused, data, drop, ep2_only

V = "V"
SRC = Path(__file__).resolve().parent / "src"
TEXT, TEXT_MAX = 0x6F33C500, 0x200
CLASS_TABLE = 0x6F5E53D0                     # class predicate 0x6F59C70C, codes 69-88
CLASSES = {0x6F59C725: 1, 0x6F59C729: 2, 0x6F59C72D: 3, 0x6F59C731: 0}
STOCK_CLASS = dict(zip(range(69, 89), (3, 1, 1, 1, 2, 3, 0, 0, 0, 3, 1, 1, 1, 2, 3, 0, 1, 3, 1, 3)))
RECORDS = 0x6F1B3A00                         # 6 x 192 B {u16 enable, u16 table[64]}, pocket A as on the E-P1

# section -> (E-P2 address, stock bytes, what). The bytes are whole instructions; no branch lands inside one (scan, spec 8.3)
SITES = {
    ".ha": (0x6F59BF0D, "a549c81fa552c81b", "dispatcher: Pin Hole's tests -> slot test"),
    ".hp": (0x6F59CF50, "a0494720c806a052c91e", "Pin Hole map key: `was 73 / 82` -> same code"),
    ".hs": (0x6F59CBAE, "cdf7fdf03c", "Soft Focus preview call -> #113 gate"),
    ".hg": (0x6F59D1D2, "cdd3f7f03c", "Grainy preview call -> #113 gate"),
    ".hk": (0x6F59D0CD, "a04ac812a053c80e", "Grainy texture reuse test -> gate"),
    ".ht": (0x6F1EE55E, "fcdc7450306f", "vignette table getter -> VPTR"),
    ".hu1": (0x6F3FBE9D, "a045c81ea049c81aa04ac816a056c812a04ec80ea052c80aa053c806a058c975", "UI, setting 37 -> VH"),
    ".hu2": (0x6F4099F8, "a045c80ea049c80aa04ac806a056c926", "UI, setting 37 -> VH"),
    ".hu3": (0x6F3E784B, "a045c80ea049c80aa04ac806a056c926", "UI, setting 412 -> VH"),
    ".hc1": (CLASS_TABLE + 4, None, "class of codes 70-73 -> slot decides 1 / 2"),
    ".hc2": (CLASS_TABLE + 40, None, "class of codes 79-82 -> slot decides 1 / 2"),
}
# instructions of the Pin Hole post-pass the stub's own frame copies: address -> text
FRAME = {0x6F59CF3B: "mov (76,a0),d3", 0x6F59CF3F: "add 12,a0", 0x6F59CF41: "mov a0,(8,sp)", 0x6F59CF43: "mov d0,(12,sp)",
         0x6F59CF52: "mov a1,(32,sp)", 0x6F59CFD2: "add 8,a2", 0x6F59CFF8: "mov d0,(28,sp)",
         0x6F59D0C2: "ret [d2,d3,a2,a3],52"}


def check_stock() -> None:
    for sec, (a, want, _) in SITES.items():
        if want and P2.at(a, len(want) // 2).hex() != want:
            raise Refused(f"vignette {sec}: E-P2 {a:#x} holds {P2.at(a, len(want) // 2).hex()}")
    got = {69 + k: CLASSES.get(P2.u32(CLASS_TABLE + 4 * k)) for k in range(20)}
    if got != STOCK_CLASS:
        raise Refused(f"class table {CLASS_TABLE:#x}: {got}")
    for a, text in FRAME.items():
        ins = P2.dis(a, 12)
        if not ins or ins[0][0] != a or ins[0][2] != text:
            raise Refused(f"Pin Hole post-pass {a:#x}: {ins and ins[0][2]!r}, not {text!r}")


def link(rec2: int, rec5: int) -> dict[str, tuple[int, bytes]]:
    """Section -> (address, bytes) of the linked module."""
    CACHE.mkdir(parents=True, exist_ok=True)
    o, elf = CACHE / "vig.o", CACHE / "vig.elf"
    for f in (o, elf):
        f.unlink(missing_ok=True)
    subprocess.run([TB / "mn10300-elf-as", "-o", o, SRC / "vig_ep2.S"], check=True)
    subprocess.run([TB / "mn10300-elf-ld", "-T", SRC / "vig_ep2.ld", "--defsym", f"REC2={rec2:#x}", "--defsym", f"REC5={rec5:#x}",
                    "-o", elf, o], check=True)
    out = {}
    for line in subprocess.run([TB / "mn10300-elf-objdump", "-h", elf], check=True, capture_output=True, text=True).stdout.splitlines():
        f = line.split()
        if len(f) == 7 and f[1].startswith("."):
            b = CACHE / "vig.bin"
            subprocess.run([TB / "mn10300-elf-objcopy", "-O", "binary", "-j", f[1], elf, b], check=True)
            out[f[1]] = (int(f[3], 16), b.read_bytes())
    return out


def records(rectab: bytes) -> tuple[int, int]:
    """The ART 2 and ART 5 records, from RECTAB (codes 69 / 78 and 74 / 83 must agree)."""
    w = struct.unpack("<15I", rectab)
    r = tuple(w[c - 69] for c in (69, 74))
    if r != tuple(w[c - 69] for c in (78, 83)) or sorted(set(w)) != [0] + [RECORDS + 192 * k for k in range(6)]:
        raise Refused(f"RECTAB: {[hex(x) for x in w]}")
    return r


def ports() -> list[Port]:
    check_stock()
    vptr = data(86, V, "VPTR, the table the map builder reads; first value = the stock Pin Hole table 0x6F305074")
    rectab = data(87, V, "RECTAB, art code 69-83 -> slot record")
    sec = link(*records(rectab.new))
    if set(sec) != set(SITES) | {".text"}:
        raise Refused(f"vignette sections {sorted(sec)}")
    for name, (a, b) in sec.items():
        want = SITES[name][0] if name in SITES else TEXT
        size = 16 if name in (".hc1", ".hc2") else len(SITES[name][1]) // 2 if name in SITES else None
        if a != want or (size is not None and len(b) != size) or len(b) > TEXT_MAX:
            raise Refused(f"vignette {name}: {len(b)} B at {a:#x}")

    def at(i, name: str) -> Port:
        a, b = sec[name]
        return Port(i, 0, a, b, V, f"vignette (src/vig_ep2.S {name}): {SITES[name][2]}")
    text = sec[".text"][1]
    return [vptr, rectab, Port(88, 0, TEXT, text, V, f"vignette module for the E-P2 ({len(text)} B, src/vig_ep2.S): VH, SEL, class, "
                               "dispatcher, map key, VIG on Pin Hole's 52-byte frame, #113 gates, Grainy texture gate"),
            at(89, ".ha"), at(90, ".hc1"), at(91, ".hc2"),
            drop(92, "E-P1 site D (rec view): the E-P2 takes this decision, like sites B and C, from the class predicate (ops 90, 91)"),
            at(93, ".hu1"), at(94, ".hu2"), at(95, ".hp"), at(96, ".ht"),
            at(ep2_only("vig-s", 0x6F56F89A, "E-P1 2.7 overlays15 #113 site S"), ".hs"),
            at(ep2_only("vig-g", 0x6F56FB15, "E-P1 2.7 overlays15 #113 site G"), ".hg"),
            at(ep2_only("vig-gk", 0x6F56FA10, "E-P2 only: Grainy keeps its texture between stills"), ".hk"),
            at(ep2_only("vig-u3", 0x6F3BE30E, "E-P2 only: third busy-screen test"), ".hu3")]
