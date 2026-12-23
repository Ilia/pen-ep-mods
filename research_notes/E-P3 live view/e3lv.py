"""E-P3 (E085 fw 1.6) live-view site evidence for #140 #141 #146 #147: every address the specs mark V is re-read here.

    python3 -I "research_notes/E-P3 live view/e3lv.py" check            every claim, PASS / FAIL, exit 1 on any FAIL
    python3 -I "research_notes/E-P3 live view/e3lv.py" twin 0xADDR [LEN] an E-PL3 (E086) code run in E085, operands masked
    python3 -I "research_notes/E-P3 live view/e3lv.py" data 0xADDR ...   an E-PL3 RAM / table address in E085 (operand votes)

Needs `tools/oe.py unpack` of OLY_E_085, OLY_E_086 and OLY_E_068 (build/<stem>/b0.bin) and build/toolchain (objdump).
The E-PL3 (E086, fovea's body) is the E-P3's sibling of the same release: its code is the E-P3's at other addresses, so a
run of E086 instructions with the 16/32-bit operands masked that occurs once in E085 is the same code (a "twin"). E-P1
(E068) twins are compared at given addresses only (the two builds are a generation apart).
"""
import re
import struct
import subprocess
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OBJDUMP = ROOT / "build/toolchain/bin/mn10300-elf-objdump"
BODY = {"e085": ("OLY_E_085_1600_0000_0000", 0x6E601420), "e086": ("OLY_E_086_1600_0000_0000", 0x6E601420),
        "e068": ("OLY_E_068_1402_0000_0000", 0x6F191420)}
EXT = (0xF0, 0xF1, 0xF2, 0xF3, 0xF4, 0xF5, 0xF6, 0xF8, 0xF9, 0xFA, 0xFB, 0xFC, 0xFD, 0xFE)


@lru_cache(maxsize=None)
def image(body: str) -> bytes:
    return (ROOT / "build" / BODY[body][0] / "b0.bin").read_bytes()


def at(body: str, addr: int, n: int) -> bytes:
    o = addr - BODY[body][1]
    return image(body)[o:o + n]


def parse_objdump(text: str) -> list[bytes]:
    """objdump -D lines -> one bytes object per instruction (continuation lines of long instructions joined)."""
    res: list[bytes] = []
    for line in text.splitlines():
        p = line.split("\t")
        if len(p) < 2 or not p[0].strip().endswith(":"):
            continue
        hb = bytes.fromhex(p[1].replace(" ", ""))
        if len(p) >= 3 and p[2].strip():
            res.append(hb)
        elif res:
            res[-1] += hb
    return res


def insns(body: str, addr: int, n: int) -> list[bytes]:
    stem, base = BODY[body]
    out = subprocess.run([str(OBJDUMP), "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={base}",
                          f"--start-address={addr}", f"--stop-address={addr + n}", str(ROOT / "build" / stem / "b0.bin")],
                         capture_output=True, text=True, check=True).stdout
    return parse_objdump(out)


def kept(ins: bytes) -> list[bool]:
    """Which bytes of an instruction a rebuild keeps: opcode, registers, 8-bit fields (om-emu src/fw/xmap.mjs `masked`)."""
    op, n = ins[0], len(ins)
    keep = [True] * n
    for k in range(1, n):
        if op in EXT:
            if k == 1 or op in (0xF8, 0xF9):
                continue
            keep[k] = k < 3 if op == 0xFE else n < 4
        elif op == 0xCD:
            keep[k] = k > 2
        elif op == 0xDD:
            keep[k] = k > 4
        elif op not in (0xDE, 0xDF):
            keep[k] = n < 3
    return keep


def pattern(run: list[bytes]) -> bytes:
    return b"".join(re.escape(bytes([b])) if k else b"." for ins in run for b, k in zip(ins, kept(ins)))


def find(run: list[bytes], body: str = "e085") -> list[int]:
    base = BODY[body][1]
    return [base + m.start() for m in re.finditer(pattern(run), image(body), re.S)]


def twin(addr: int, n: int = 0x30) -> list[int]:
    """E086 code run at addr -> its E085 places (one = the twin)."""
    return find(insns("e086", addr, n))


def same(a: tuple[str, int], b: tuple[str, int], n: int) -> bool:
    """The masked instruction streams of two bodies at two addresses agree for n bytes of the first."""
    ra = insns(*a, n)
    return bool(ra) and re.match(pattern(ra), at(b[0], b[1], sum(map(len, ra))), re.S) is not None


def xdata(v: int, limit: int = 12) -> Counter:
    """E086 address v used as a 32-bit operand (fc/fd forms) -> votes for the operand of each one's E085 twin."""
    votes: Counter = Counter()
    a, base = image("e086"), BODY["e086"][1]
    for val in sorted({v, (v & 0x0FFFFFFF) | 0x60000000, (v & 0x0FFFFFFF) | 0xA0000000}):
        i = a.find(struct.pack("<I", val))
        while i >= 0 and sum(votes.values()) < limit:
            if a[i - 2] in (0xFC, 0xFD):
                run = insns("e086", base + i - 2, 0x18)
                hits = find(run) if run and len(run[0]) == 6 else []
                if len(hits) == 1:
                    votes[struct.unpack_from("<I", at("e085", hits[0] + 2, 4))[0]] += 1
            i = a.find(struct.pack("<I", val), i + 1)
    return votes


def targets(img: bytes, o: int) -> int | None:
    """PC-relative target offset of the call / jmp at o (cd, cc d16; dd, dc d32), else None."""
    if img[o] in (0xCC, 0xCD):
        return o + struct.unpack_from("<h", img, o + 1)[0]
    if img[o] in (0xDC, 0xDD):
        return o + struct.unpack_from("<i", img, o + 1)[0]
    return None


def callers(body: str, target: int) -> list[tuple[int, bytes]]:
    """(site, call bytes) of every call / jmp to target (all byte offsets: a hit inside another instruction is possible)."""
    img, base = image(body), BODY[body][1]
    t, res = target - base, []
    for o in range(len(img) - 7):
        if targets(img, o) == t:
            res.append((base + o, img[o:o + (5 if img[o] in (0xCC, 0xCD) else 7)]))
    return res


def imm_loads(body: str, v: int) -> list[int]:
    """`mov imm16,dn` (2c-2f) and `mov imm32,dn` (fc cc-cf) of v."""
    img, base = image(body), BODY[body][1]
    pats = [bytes([op]) + struct.pack("<H", v) for op in (0x2C, 0x2D, 0x2E, 0x2F)] if v < 0x10000 else []
    pats += [bytes([0xFC, op]) + struct.pack("<I", v) for op in (0xCC, 0xCD, 0xCE, 0xCF)]
    return sorted(base + m.start() for p in pats for m in re.finditer(re.escape(p), img))


def word_refs(body: str, lo: int, hi: int) -> list[int]:
    """Places of a 32-bit word (any alignment) in [lo, hi), either the 0x6.. or the 0xA.. alias."""
    img, base, res = image(body), BODY[body][1], []
    lo6, hi6 = lo & 0x0FFFFFFF, hi & 0x0FFFFFFF
    for i in range(len(img) - 3):
        v = struct.unpack_from("<I", img, i)[0]
        if v >> 28 in (0x6, 0xA) and lo6 <= v & 0x0FFFFFFF < hi6:
            res.append(base + i)
    return res


def ff_run(body: str, lo: int, hi: int) -> bool:
    return set(at(body, lo, hi - lo)) == {0xFF}


# ---- the claims (spec tables). kind: bytes = E085 bytes at addr; twin = E086 addr -> E085 addr; same68 = E068 addr and
# E085 addr are the same code for n bytes; data = E086 address -> E085 address (top vote, at least `votes`); callers = n
# calls to addr, each with the given trailing (regs, frame) bytes; imm = loads of a value at exactly these places; ff = 0xFF.
CLAIMS = [
    # live-view hook: the mov task's wait wrapper and its one caller (#147 lvhook)
    ("lvhook bytes", "bytes", 0x6E89AF67, "0042 08fca4705e6060"),
    ("lvhook caller", "callers", 0x6E89AF67, (1, b"\x00\x0c")),
    ("lvhook back insn", "bytes", 0x6E89AF70, "3c4204"),
    ("mov loop entry", "bytes", 0x6E89AD71, "cfe0f8fefc"),
    ("MOV_TIMEOUT through start = 1000", "bytes", 0x6E89B14A, "2ce803fc81705e6060"),
    ("MOV_TIMEOUT through end = -1", "bytes", 0x6E89B161, "80fffc81705e6060"),
    ("MOV_TIMEOUT read by the wrapper only", "readers", 0x60605E70, [0x6E89AF6A]),
    # img3: the face / AF frame plane of TSK_DISP_FRAME
    ("img3 source width 360 on the TFT", "bytes", 0x6E88FA1B, "2d6801"),
    ("img3 source width 320 otherwise", "bytes", 0x6E88FA23, "2d4001"),
    ("frame plane clear 448 x 240", "bytes", 0x6EFBDB6E, "fac80069"),
    ("frame palette init call", "callers", 0x6EFBE03C, (1, b"\x00\x04")),
    ("frame palette 1 white 254", "bytes", 0x6EFBE04C, "2cfe00fc820cca6760"),
    ("frame palette 2 green / 3 orange", "bytes", 0x6EFBE068, "2cff00fc8211ca6760"),
    ("frame draw callers", "callers", 0x6EFBDAD7, (2, b"\xf0\x20")),
    ("TSK_DISP_FRAME allocates 0x1F00 ids", "bytes", 0x6E88CB03, "2c001f"),
    ("frame plane draw rejects index >= 8", "bytes", 0x6EFBDC10, "a008c014"),
    # display, live-view buffers (E-PL3 twins, fovea firmware.toml names)
    ("disp_img_update_screen", "twin", 0x6E892CA0, 0x6E88EED3),
    ("disp_layer_custom", "twin", 0x6E892EB9, 0x6E88F0EC),
    ("img3 layer setup", "twin", 0x6E8937A2, 0x6E88F9D5),
    ("disp_hw_commit", "twin", 0x6E894246, 0x6E890479),
    ("commit: img1 / img2 / img3 address registers", "bytes", 0x6E890488, "fc813800909a"),
    ("commit: img2 address 0x9A90003C", "bytes", 0x6E8904A5, "fc813c00909a"),
    ("commit: img3 address 0x9A900040, enable 0x08", "bytes", 0x6E8904C3, "fc814000909a"),
    ("api_disp_Disp_LayerCustom", "twin", 0x6E85C22F, (0x6E857A2E, 0x18)),
    ("cw_updateDisplay", "twin", 0x6EFDB6E3, 0x6EFD271C),
    ("gpi_get_glyph", "twin", 0x6EFDC0B2, 0x6EFD30EB),
    ("img_exec", "twin", 0x6E740EE3, 0x6E7403A8),
    ("mov_yc_resize_pass", "twin", 0x6E8A41B0, 0x6E8A03EF),
    ("bchk_ad_read", "twin", 0x6E734D9F, 0x6E73422C),
    ("fd_hw_shutdown", "twin", 0x6E8CB9F3, 0x6E8C7A41),
    ("face_fd_postprocess", "twin", 0x6E8CDF6F, 0x6E8C9FBC),
    ("mov_img1_shadow", "data", 0x6034C880, (0x6034CB10, 5)),
    ("disp_img3_shadow", "data", 0x6034C888, (0x6034CB18, 3)),
    ("disp_img2_shadow", "data", 0x6034C884, (0x6034CB14, 3)),
    ("mov_disp_flip_tbl", "data", 0x606067E8, (0x606065B0, 2)),
    ("frame_palette", "data", 0x6066A508, (0x6067CA08, 3)),
    ("disp_dev", "data", 0x6060498C, (0x60604754, 5)),
    ("camtop_state", "data", 0x605AED51, (0x605AED0D, 3)),
    ("take_focus_ptr", "data", 0x60575E50, (0x60575E04, 10)),
    ("power_src (BATT_CLASS)", "data", 0x6055F4B8, (0x6055F46C, 3)),
    ("gui_sm (super, state)", "data", 0x60702278, (0x607147A8, 1)),
    ("gpi_layer_vram", "data", 0x6066ED88, (0x60681288, 10)),
    ("lens_attached", "data", 0x60552252, (0x60552206, 5)),
    ("LV display buffers", "bytes", 0x6E9E6444, "0063a7ad0063b6ad006398ad"),
    ("take_focus +5 = MF", "bytes", 0x6E7828B1, "f84005a001"),
    # battery (#42): check entry (E-P1 0x6F1E0FA5 twin), level, class, GUI icon
    ("battery check = E-P1 0x6F1E0FA5", "same68", 0x6F1E0FA5, (0x6E73440E, 0x36)),
    ("battcap bytes", "bytes", 0x6E73440E, "8215a501c90a"),
    ("battery check callers", "callers", 0x6E73440E, (2, b"\x80\x08")),
    ("battery class getter", "bytes", 0x6E735001, "fcac6cf45560de0000"),
    ("battery level getter", "bytes", 0x6E734FDD, "fcac6af45560de0000"),
    ("GUI icon index entry", "bytes", 0x6EBC88C3, "08dd5c2fcaff0004"),
    ("GUI icon index caller", "callers", 0x6EBC88C3, (1, b"\x80\x08")),
    ("GUI icon -> GUI data 0x10A02", "bytes", 0x6EB8BD5E, "fccc020a0100"),
    # face detection in MF (#146): the predicate, E-P1 0x6F2116D3 twin, and the readers of FACE DETECT (prm 0x9121)
    ("face predicate = E-P1 0x6F2116D3", "same68", 0x6F2116D3, (0x6E78862F, 0x24)),
    ("face predicate getter call", "bytes", 0x6E788639, "dd3287eaffc00c"),
    ("prm 0x9121 loads", "imm", 0x9121, [0x6E77AD5C, 0x6E782BA6, 0x6E788630, 0x6E788654, 0x6E795E2E, 0x6E8CA324,
                                         0x6E8DC2C9, 0x6E8E45CB, 0x6F332948, 0x6F332E12]),
    ("setting 358 list [2,16,17,20,24,25,79]", "bytes", 0x6EE88817, "0210111418194f"),
    ("check slot 57 = 0x6EC0B874", "bytes", 0x6EE88388, "74b8c06e"),
    ("check 79 entry", "bytes", 0x6EC0BE06, "cf80f8fefc08"),
    ("rule reader calls the check from a list byte", "bytes", 0x6EC0ADA7, "f428fcdca482e86e"),
    ("FACE DETECT setting 358 -> prm 0x9121", "bytes", 0x6E9B2B60 + 4 * 358, "2191"),
    ("AF mode setting 35 -> prm 0xC021", "bytes", 0x6E9B2B60 + 4 * 35, "21c0"),
    ("predicate 2 FACE DETECT getter call", "bytes", 0x6E78865D, "dd0e87eaffc00c"),
    ("route A: printer dispatcher call (op R0)", "bytes", 0x6E87A518, "cdc5000004"),
    ("route A: #146 stub site printer bytes", "bytes", 0x6E87A900, "dc02499c6e18dd3601e9ffa018f86202fcdc14499c6e18dd2501e9ff"
     "a018f86204fcdc26499c6e18dd1401e9ffa018f86206fcdc38499c6e18dd0301e9ffa018f86208fcdc4a499c6e"),
    ("route A: dispatcher's only caller", "callers", 0x6E87A5DD, (1, b"\x00\x04")),
    ("settings getter", "bytes", 0x6E630D6B, "8782b000c912"),
    # code space (#147): the boot loader's main-code segment and the gap after it
    ("main segment end immediate", "bytes", 0x6E60190A, "fccd74c9a66efcc1002096 91"),
    ("main segment load call", "bytes", 0x6E601916, "cd6604f024"),
    ("init table ends the main segment", "bytes", 0x6E62416A, "fcde28c9a66e"),
    ("gap after main code is 0xFF", "ff", 0x6EA6C977, 0x6EAEEE00),
    ("USTART segment B end", "bytes", 0x6E709DE5, "fccc88921e6f"),
]


def run(claim) -> tuple[bool, str]:
    name, kind, addr, want = claim
    if kind == "bytes":
        exp = bytes.fromhex(want.replace(" ", ""))
        got = at("e085", addr, len(exp))
        return got == exp, got.hex()
    if kind == "twin":
        to, n = want if isinstance(want, tuple) else (want, 0x30)
        got = twin(addr, n)
        return got == [to], " ".join(f"{g:#x}" for g in got)
    if kind == "same68":
        return same(("e068", addr), ("e085", want[0]), want[1]), f"{want[0]:#x}"
    if kind == "data":
        v = xdata(addr).most_common(1)
        return bool(v) and v[0][0] == want[0] and v[0][1] >= want[1], f"{v[0][0]:#x} x{v[0][1]}" if v else "none"
    if kind == "callers":
        got = callers("e085", addr)
        return len(got) == want[0] and all(c[-2:] == want[1] for _, c in got), " ".join(f"{s:#x}" for s, _ in got)
    if kind == "imm":
        got = imm_loads("e085", addr)
        return got == want, " ".join(f"{g:#x}" for g in got)
    if kind == "readers":
        got = [p - 2 for p in word_refs("e085", addr, addr + 1) if at("e085", p - 2, 1) == b"\xfc"
               and at("e085", p - 1, 1)[0] in range(0xA0, 0xA8)]
        return got == want, " ".join(f"{g:#x}" for g in got)
    if kind == "ff":
        return ff_run("e085", addr, want), f"{want - addr} B"
    raise ValueError(kind)


def check(claims=CLAIMS) -> int:
    bad = 0
    for c in claims:
        ok, got = run(c)
        bad += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {c[0]:42} {c[2]:#x}  {got}")
    print(f"{len(claims) - bad}/{len(claims)} claims hold")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["check"]:
        return check()
    if argv[:1] == ["twin"] and len(argv) >= 2:
        print(" ".join(f"{h:#x}" for h in twin(int(argv[1], 16), int(argv[2], 16) if len(argv) > 2 else 0x30)) or "none")
        return 0
    if argv[:1] == ["data"] and len(argv) >= 2:
        for a in argv[1:]:
            print(f"{int(a, 16):#x} ->", ", ".join(f"{k:#x} x{n}" for k, n in xdata(int(a, 16)).most_common(3)) or "none")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
