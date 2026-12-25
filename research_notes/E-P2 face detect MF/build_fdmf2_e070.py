"""E-P2 2.7 issue #135: FACE DETECT is OFF and greyed while the AF mode is MF (E-P2 1.3 port of E-P1 #122 `fdmf2`), 2026-12-25.

    python3 -I build_fdmf2_e070.py <absolute scratch dir> [--write [out-spec]]     (default out: builds/e-p2-v27-fdmf.json)

The E-P1 source `research_notes/E-P1 face detect MF/fdmf2.S` is used unchanged, linked at the E-P2 addresses of
docs/specs/issue-135-e-p2-face-detect-mf.md section 2 (code 0x6F363B00, getter 0x6F1C1124, info getter 0x6F373A3A, stock grey
condition 0x6F3855D7). The spec is a part over E-P2 stock (no start-up stub, no version marker), for tools/merge_specs.py:
  1 block of code (69 B at 0x6F363B00, 0xFF in stock): `fdget2` and `cnd16`
  5 call sites of the settings getter -> `fdget2` (4-byte displacement of `dd <disp> c0 0c`)
  1 function-table word: grey-rule condition 19 of table 0x6F411744 (only item 364, FACE DETECT, lists it) -> `cnd16`
Checks before writing: the linked bytes equal `code()` (this file's own byte copy); each site is `call 0x6F1C1124,[d2,d3],12` after
`mov 0x9111,d0; mov 0,a0; clr d1` (the info getter's site after `exthu d0; exthu d1`); the table word is the stock condition; the code range
is 0xFF and no stock word points into it; only item 364 lists condition 19; `make.apply` + `make.verify`.
"""
from __future__ import annotations

import json, re, struct, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import make                                   # noqa: E402
from oe import unpack                         # noqa: E402

SRC = ROOT / "research_notes" / "E-P1 face detect MF" / "fdmf2.S"
TOOLS = ROOT / "build" / "toolchain" / "bin"
STOCK = "OLY_E_070_1302_0000_0000.BIN"
STOCK_SHA = "c2b0adb18a84a8e45d1c8b646d1b59b0a59479bd6202477a89ab7effc6c51df7"
OUT = ROOT / "builds" / "e-p2-v27-fdmf.json"
BASE = 0x6F181420                        # E-P2 block 0 load address: offset = address - BASE
GETTER = 0x6F1C1124                      # settings getter (d0 = prm, a0 = 0, d1 = index), 1384 callers [d2,d3],12
INFO = 0x6F373A3A                        # info getter (d0 = setting id), 2810 callers [d2,d3],12
COND = 0x6F3855D7                        # stock grey condition 19: setting 35 == 67 (E-P1 condition 16, 0x6F35DB34)
TABLE = 0x6F411744                       # grey-condition function table (loaded by 0x6F38521D, 0x6F3852E4)
COND_NO = 19
SLOT = TABLE + 4 * COND_NO               # 0x6F411790
RULES = ((0x6F411DD8, 270), (0x6F412AC4, 24))     # rule records 12 B {u16 item, pad, u32 list, u32 count}
FD_ITEM = 364                            # FACE DETECT (E-P1 362)
CODE = 0x6F363B00                        # fdget2 (the #135 slot of docs/specs/README.md, 0x6F363B00-0x6F363BFF)
FD_LEN = 42
CND = CODE + FD_LEN                      # cnd16 0x6F363B2A
CODE_LEN = 69
FD_PRM = 0x9111                          # FACE DETECT (setting 364 on the E-P2; prm tags are body-independent)
AF_ID = 36                               # AF mode setting (prm 0xC021): 0 S-AF, 1 MF, 2 C-AF
CALL_TAIL = bytes.fromhex("c00c")        # regs [d2,d3], frame 12
SITES = {                                # call getter,[d2,d3],12 (E-P1 site in brackets)
    0x6F2168A2: "face start / draw predicate (E-P1 0x6F2116DD)",
    0x6F220728: "exposure packet fill, field +83 = face detect for AE (E-P1 0x6F219B3F)",
    0x6F23D74B: "exposure packet fill, field +83 (E-P1 0x6F235A55)",
    0x6F25AF9C: "packet fill, byte 14 (E-P1 0x6F2530CB)",
    0x6F373F0A: "the info getter's own getter call: menu row, Live Control, info icon, face frame code (E-P1 0x6F34CEEE)",
}
INFO_SITE = 0x6F373F0A
ENGINE_PRE = bytes.fromhex("fccc11910000" "900004")       # mov 0x9111,d0 ; mov 0,a0 ; clr d1
INFO_PRE = bytes.fromhex("1c1d")                          # exthu d0 ; exthu d1


class Refused(Exception):
    """A check failed: the build would not be the E-P2 counterpart of fdmf2."""


def rel32(at: int, to: int) -> bytes:
    return struct.pack("<i", to - at)


def code() -> bytes:
    """fdmf2.S at the E-P2 addresses, byte for byte (assembled() must give the same)."""
    a, c = CODE, CND
    fd = (b"\xfc\xc8" + struct.pack("<I", FD_PRM) + b"\xc9\x1b" + b"\x87" + b"\xf1\xd2" + b"\x80" + bytes([AF_ID])
          + b"\xdd" + rel32(a + 13, INFO) + CALL_TAIL + b"\xa0\x01" + b"\xc8\x10"
          + b"\xfc\xcc" + struct.pack("<I", FD_PRM) + b"\x8d" + b"\xf1\xe8"
          + b"\xdc" + rel32(a + 33, GETTER) + b"\x00" + b"\xdf\xc0\x0c")
    cnd = (b"\xf8\xfe\xfc" + b"\x80" + bytes([AF_ID]) + b"\xdd" + rel32(c + 5, INFO) + CALL_TAIL + b"\xa0\x01" + b"\xc8\x0a"
           + b"\xfc\xdc" + struct.pack("<I", COND) + b"\xf0\xf0" + b"\xdf\x00\x04")
    assert len(fd) == FD_LEN and len(fd + cnd) == CODE_LEN
    return fd + cnd


def assembled(scratch: Path) -> bytes:
    """Assemble and link the unchanged E-P1 source at the E-P2 addresses."""
    scratch.mkdir(parents=True, exist_ok=True)
    o, ld, elf, bin_ = (scratch / n for n in ("fdmf2.o", "e070.ld", "fdmf2.elf", "fdmf2.bin"))
    subprocess.run([str(TOOLS / "mn10300-elf-as"), str(SRC), "-o", str(o)], check=True)
    ld.write_text(f"SECTIONS {{ .text {CODE:#x} : {{ *(.text) }} getter = {GETTER:#x}; info = {INFO:#x}; cond16 = {COND:#x}; }}\n")
    subprocess.run([str(TOOLS / "mn10300-elf-ld"), "-T", str(ld), "-o", str(elf), str(o)], check=True)
    subprocess.run([str(TOOLS / "mn10300-elf-objcopy"), "-O", "binary", str(elf), str(bin_)], check=True)
    return bin_.read_bytes()


def u16(b0: bytes, a: int) -> int:
    return struct.unpack_from("<H", b0, a - BASE)[0]


def u32(b0: bytes, a: int) -> int:
    return struct.unpack_from("<I", b0, a - BASE)[0]


def stock_call(site: int) -> bytes:
    return b"\xdd" + rel32(site, GETTER) + CALL_TAIL


def condition_users(b0: bytes, cond: int) -> list[int]:
    """Items whose grey-rule list holds condition `cond`, over both rule tables."""
    users = []
    for table, n in RULES:
        for i in range(n):
            r = table + 12 * i
            lst, cnt = u32(b0, r + 4), u32(b0, r + 8)
            if cond in b0[lst - BASE:lst - BASE + cnt]:
                users.append(u16(b0, r))
    return users


def check_stock(b0: bytes) -> list[str]:
    """Every fact of section 2 the ops rely on, read from E-P2 stock block 0. Returns the failures."""
    bad = []
    for site in SITES:
        pre = INFO_PRE if site == INFO_SITE else ENGINE_PRE
        if b0[site - BASE - len(pre):site - BASE] != pre:
            bad.append(f"site {site:#x}: the instructions before it are not the stated ones")
        if b0[site - BASE:site - BASE + 7] != stock_call(site):
            bad.append(f"site {site:#x}: not `call {GETTER:#x},[d2,d3],12`")
    if u32(b0, SLOT) != COND:
        bad.append(f"condition {COND_NO} word {SLOT:#x} is not {COND:#x}")
    if condition_users(b0, COND_NO) != [FD_ITEM]:
        bad.append(f"condition {COND_NO} is listed by items {condition_users(b0, COND_NO)}, not only {FD_ITEM}")
    if b0[CODE - BASE:CODE - BASE + CODE_LEN] != b"\xff" * CODE_LEN:
        bad.append(f"code range {CODE:#x}+{CODE_LEN} is not 0xFF")
    bad += [f"stock word at {BASE + i:#x} points into the code range" for i in words_into(b0, CODE, CODE_LEN)]
    return bad


def words_into(b0: bytes, lo: int, n: int) -> list[int]:
    """Offsets of every unaligned u32 in b0 whose value is lo..lo+n-1 in the 0x6. or 0xA. alias (one regex, the range inside one
    256-byte page, as the code range is)."""
    assert lo >> 8 == (lo + n - 1) >> 8 and lo >> 24 & 0xF == 0xF
    pat = (b"[" + re.escape(bytes([lo & 0xFF])) + b"-" + re.escape(bytes([(lo + n - 1) & 0xFF])) + b"]"
           + re.escape(bytes([lo >> 8 & 0xFF, lo >> 16 & 0xFF])) + b"[\\x6f\\xaf]")
    return [m.start() for m in re.finditer(b"(?=" + pat + b")", b0, re.S)]


def ops() -> list[dict]:
    out = [{"block": 0, "offset": f"0x{CODE - BASE:X}", "expect": "ff" * CODE_LEN, "new": code().hex(),
            "note": "#135 fdmf2 code at 0x6F363B00: fdget2 (prm 0x9111 reads 0 while info(36) == 1, else the stock getter 0x6F1C1124) and cnd16 at "
                    "0x6F363B2A (grey condition: setting 36 == 1, else the stock condition 0x6F3855D7) (research_notes/E-P1 face detect MF/fdmf2.S, "
                    "linked by research_notes/E-P2 face detect MF/build_fdmf2_e070.py)"}]
    for site, why in SITES.items():
        out.append({"block": 0, "offset": f"0x{site - BASE:X}", "expect": stock_call(site).hex(),
                    "new": (b"\xdd" + rel32(site, CODE) + CALL_TAIL).hex(),
                    "note": f"#135 fdmf2: 0x{site:08X} call 0x6F1C1124 -> call fdget2 0x6F363B00, same frame [d2,d3],12: {why}"})
    out.append({"block": 0, "offset": f"0x{SLOT - BASE:X}", "expect": struct.pack("<I", COND).hex(), "new": struct.pack("<I", CND).hex(),
                "note": f"#135 fdmf2: grey-rule function table 0x6F411744 condition {COND_NO} (stock 0x6F3855D7, setting 35 == 67; listed by item 364 "
                        "FACE DETECT only) -> cnd16 0x6F363B2A"})
    return out


def spec() -> dict:
    return {"name": "e-p2-v27-fdmf",
            "description": "#135: E-P2 2.7 part over E-P2 1.3 stock (no start-up stub, no version marker: FIRMWARE shows stock): while the AF mode is MF, "
                           "FACE DETECT reads OFF everywhere (face engine, exposure packets, menu row, Live Control, info icon) and its row is greyed by "
                           "the stock rule engine; the stored value is never written; S-AF, C-AF and S-AF+MF stay stock. The E-P1 #122 fdmf2 code "
                           "unchanged at 0x6F363B00 (69 B), five call displacements, one table word. Part of the E-P2 2.7 candidate "
                           "(docs/specs/issue-135-e-p2-face-detect-mf.md, research_notes/E-P2 face detect MF/). Not camera-tested, not pinned.",
            "stock": STOCK, "stock_sha256": STOCK_SHA, "ops": ops()}


def build(scratch: Path, stock: bytes) -> dict:
    """The spec, after every check; Refused on the first failure set."""
    b0 = unpack(stock)[0][0].code
    bad = check_stock(b0)
    if assembled(scratch) != code():
        bad.append("the assembled fdmf2.S differs from code()")
    s = spec()
    patched, edits = make.apply(stock, s["ops"])
    bad += make.verify(stock, patched, edits)
    if bad:
        raise Refused("; ".join(bad))
    return s


def main(argv: list[str]) -> int:
    if not argv or not Path(argv[0]).is_absolute():
        print(__doc__.split("\n\n")[1].strip(), file=sys.stderr)
        return 2
    stock = (ROOT / "firmware" / STOCK).read_bytes()
    try:
        s = build(Path(argv[0]), stock)
    except Refused as exc:
        print("FAILED:", exc, file=sys.stderr)
        return 1
    print(f"{len(s['ops'])} ops, {CODE_LEN} B code at {CODE:#x}, condition {COND_NO} word {SLOT:#x}: all checks pass")
    if "--write" in argv:
        k = argv.index("--write")
        out = Path(argv[k + 1]) if len(argv) > k + 1 else OUT
        out.write_text(json.dumps(s, indent=1) + "\n")
        print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
