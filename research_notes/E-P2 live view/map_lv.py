"""E-P2 (E070 fw 1.3) table of every symbol the E-P1 2.7 live-view stack uses (#136, #129, #130, #135), with its evidence.

    python3 -I "research_notes/E-P2 live view/map_lv.py" [OUTDIR]

Every row holds the E-P1 value, the E-P2 value, a label (V verified / I inferred) and checks that run against both stock
images (block 0, and block 1 for the fonts and texts). Any failing check is printed and the exit status is 1. With OUTDIR it
writes e070_lv.json (the rows), e070_lv.md (the table for the spec) and fw_api_e070.toml (the draft E-P2 stock-function
table for sdk/, with register list, frame, caller count and signature bytes read from the E-P2 callers).
Read-only on the stock files. Methods: lvmap.py (twin, find2, located).
"""
from __future__ import annotations

import json, struct, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lvmap                                   # noqa: E402
from lvmap import Refused                      # noqa: E402

REGS = {"d2": 0x80, "d3": 0x40, "a2": 0x20, "a3": 0x10}
B1_BASE = 0xAFC84320          # common bank: runtime = this + block-1 offset, both bodies (pointer self-consistency)
TEXT_HDR = {1: 0x1EF7E0, 2: 0x29B7E0}   # block-1 offset of the English language entry (directory row 3)


def mask(regs: list[str]) -> int:
    return sum(REGS[r] for r in regs)


def regs_of(m: int) -> list[str]:
    return [r for r, b in REGS.items() if m & b]


class Ctx:
    """The two stock bodies and the checks a row can ask for. Each check returns None or raises Refused."""

    def __init__(self, p1: lvmap.Body, p2: lvmap.Body, b1: dict[int, bytes] | None = None):
        self.p = {1: p1, 2: p2}
        self.b1 = b1 or {}
        self._sites: dict[int, dict[int, list[tuple[int, int, int]]]] = {}

    # --- primitives -------------------------------------------------------------------------------------------
    def sites(self, k: int) -> dict[int, list[tuple[int, int, int]]]:
        """target -> [(site, regs byte, frame)] of every rel16 / rel32 call in body k (computed once)."""
        if k not in self._sites:
            b, out = self.p[k], {}
            c = b.b0
            for o in range(len(c)):
                op = c[o]
                if op == 0xCD and o + 5 <= len(c):
                    t, m, f = b.base + o + struct.unpack_from("<h", c, o + 1)[0], c[o + 3], c[o + 4]
                elif op == 0xDD and o + 7 <= len(c):
                    t, m, f = b.base + o + struct.unpack_from("<i", c, o + 1)[0], c[o + 5], c[o + 6]
                else:
                    continue
                out.setdefault(t & 0xFFFFFFFF, []).append((b.base + o, m, f))
            self._sites[k] = out
        return self._sites[k]

    def call_stats(self, k: int, addr: int) -> tuple[int, set[tuple[int, int]]]:
        s = self.sites(k).get(addr, [])
        return len(s), {(m, f) for _, m, f in s}

    # --- checks -----------------------------------------------------------------------------------------------
    def bytes_at(self, k: int, addr: int, hexs: str) -> None:
        got = self.p[k].at(addr, len(bytes.fromhex(hexs)))
        if got != bytes.fromhex(hexs):
            raise Refused(f"E-P{k} {addr:#x}: {got.hex()} is not {hexs}")

    def u32_at(self, k: int, addr: int, value: int) -> None:
        if self.p[k].u32(addr) != value:
            raise Refused(f"E-P{k} word {addr:#x} = {self.p[k].u32(addr):#x}, not {value:#x}")

    def callers(self, k: int, addr: int, n: int, regs: list[str], frame: int) -> None:
        cnt, forms = self.call_stats(k, addr)
        if cnt != n or forms != {(mask(regs), frame)}:
            raise Refused(f"E-P{k} {addr:#x}: {cnt} callers {sorted(forms)}, expected {n} x ({mask(regs)}, {frame})")

    def located(self, a1: int, n: int, a2: int, allow: frozenset[int] = frozenset()) -> list[tuple[int, int]]:
        return lvmap.located(self.p[1], self.p[2], a1, n, a2, allow)

    def twin(self, a1: int, a2: int, n: int, allow: frozenset[int] = frozenset()) -> list[tuple[int, int]]:
        return lvmap.twin(self.p[1], self.p[2], a1, a2, n, allow)[1]

    def pair(self, pairs: list[tuple[int, int]], x1: int, x2: int) -> None:
        """The twin pairs map x1 to x2 (any 0x?F alias), and nothing else."""
        want = {b for a, b in pairs if a & 0x0FFFFFFF == x1 & 0x0FFFFFFF and (a >> 28) in (x1 >> 28, 0xA, 0x6)}
        if {w & 0x0FFFFFFF for w in want} != {x2 & 0x0FFFFFFF}:
            raise Refused(f"twin maps {x1:#x} to {sorted(hex(w) for w in want)}, not {x2:#x}")

    def tag(self, id1: int, id2: int) -> None:
        """Setting id1 (E-P1) and id2 (E-P2) carry the same prm tag, unique on the E-P2 (#127 3.2)."""
        t1, t2 = (self.p[1].u32(0x6F3E4850 + 4 * id1), self.p[2].u32(0x6F40E774 + 4 * id2))
        hits = [i for i in range(3500) if self.p[2].u32(0x6F40E774 + 4 * i) == t1]
        if t1 != t2 or hits != [id2]:
            raise Refused(f"setting {id1} tag {t1:#x}: E-P2 ids {hits}, {id2} has {t2:#x}")

    def ff(self, k: int, lo: int, hi: int) -> None:
        if set(self.p[k].at(lo, hi - lo)) != {0xFF}:
            raise Refused(f"E-P{k} {lo:#x}-{hi:#x} is not all 0xFF")

    def no_refs(self, k: int, lo: int, hi: int, stray: frozenset[int] = frozenset()) -> None:
        """No 32-bit word (any 0x?F alias, any byte offset) and no rel16 / rel32 call or jmp lands in [lo, hi), but for the
        listed stray hits, each of which must not be an instruction operand (self.not_operand)."""
        b = self.p[k]
        bad = [h for h in lvmap.refs_into(b, lo, hi) if h not in stray]
        for h in sorted(stray):
            self.not_operand(k, h)
        if bad:
            raise Refused(f"E-P{k} {lo:#x}-{hi:#x} is referenced from {[hex(x) for x in bad[:6]]}")

    def not_operand(self, k: int, site: int) -> None:
        """The word at `site` is part of no instruction that starts before it, in any decode that starts 1..16 bytes earlier:
        it is data (text) or the tail of other instructions, not an address operand."""
        b = self.p[k]
        w = b.u32(site) & 0x0FFFFFFF
        for st in range(site - 16, site):
            for x, bb, t in b.dis(st, 0x20):
                if x < site < x + len(bb) and any(v & 0x0FFFFFFF == w for v in lvmap.nums(t)):
                    raise Refused(f"E-P{k} {site:#x}: operand of {t!r} at {x:#x}")

    def no_entry(self, k: int, lo: int, hi: int, start: int) -> None:
        """No branch, call or jmp (rel8 / rel16 / rel32) lands strictly inside (lo, hi): a hook may replace [lo, hi).
        `start` is a known instruction start at or before lo - 0x80 (the near code is decoded from there)."""
        bad = lvmap.branches_into(self.p[k], lo + 1, hi, start)
        if bad:
            raise Refused(f"E-P{k}: {[hex(x) for x in bad]} branch into {lo:#x}+1..{hi:#x}")

    def string(self, k: int, addr: int, text: str) -> None:
        s = self.p[k].at(addr, 48).split(b"\0")[0].decode("latin1")
        if text not in s:
            raise Refused(f"E-P{k} string {addr:#x} {s!r} lacks {text!r}")

    def fonts(self, t1: int, t2: int, n: int = 11) -> None:
        """The n LCD fonts of the two live-view font tables (runtime t1 / t2 in the common bank) are byte for byte equal."""
        for f in range(n):
            if font(self.b1[1], t1, f) != font(self.b1[2], t2, f):
                raise Refused(f"font {f} differs")

    def b1_u32(self, k: int, off: int, value: int) -> None:
        got = struct.unpack_from("<I", self.b1[k], off)[0]
        if got != value:
            raise Refused(f"E-P{k} block 1 {off:#x} = {got:#x}, not {value:#x}")


def glyph_len(b1: bytes, g: int) -> int:
    """Bytes of the 2-bit-run glyph at block-1 offset g: 4 header bytes, then nibbles until w x h pixels are covered."""
    w, h = 1 + (b1[g + 1] >> 4) + 16 * b1[g + 2], 1 + b1[g] + 256 * (b1[g + 1] & 15)
    pos = k = 0
    while pos < w * h:
        pos += (b1[g + 4 + (k >> 1)] >> (4 * (k & 1)) & 3) + 1
        k += 1
    return 4 + (k + 1) // 2


def font(b1: bytes, table: int, f: int) -> tuple:
    """(width, height, glyph bytes of 0x20..0x7F) of LCD font f of the table at runtime address `table`."""
    d = struct.unpack_from("<I", b1, table - B1_BASE + 8 * f)[0] - B1_BASE
    w, h = struct.unpack_from("<HH", b1, d)
    gl = []
    for c in range(96):
        g = struct.unpack_from("<I", b1, d + 4 + 4 * c)[0] - B1_BASE
        gl.append(b1[g:g + glyph_len(b1, g)])
    return w, h, tuple(gl)


# ---------------------------------------------------------------------------------------------------------------
# The rows. kind: func (stock function, a thunk or a hook callee), sym (an address hand-written code jumps to), data (a RAM
# cell), const (a number the C / asm code uses), hook (a site a build replaces), region (free space), setting (an id).
# used: what needs it in E-P2 2.7 (sdk = the C layer, sa = the marks body, batt = #42 hooks, fd = #135, - = not needed).

def rows(c: Ctx) -> list[dict]:
    R = []

    def row(name, kind, e1, e2, conf, used, how, *checks):
        R.append(dict(name=name, kind=kind, e1=e1, e2=e2, conf=conf, used=used, how=how, checks=checks))

    # --- the live-view hook ---------------------------------------------------------------------------------------
    row("lvhook", "hook", 0x6F52FB4E, 0x6F559FF4, "V", "sdk",
        "mov-task wait wrapper, entered once per pass of the task loop (E-P1 0x6F52F9A3 / E-P2 0x6F559EAD, twins but for the call's "
        "register list: E-P1 `[a2],12`, E-P2 `[],12`); its sole caller. The E-P2 wrapper waits on a queue (id u16 0x6F1AC790) with the "
        "time-out cell 0x60470930; 0x6F55A037 (#85's other candidate) is the dispatcher's receive tail = E-P1 0x6F52FBA6. Replay 9 B "
        "`clr d0; mov d0,(8,sp); mov (0x60470930),d0`, back at 0x6F559FFD; no branch lands inside the 9 bytes",
        lambda: c.bytes_at(2, 0x6F559FF4, "004208fca430094760"),
        lambda: c.callers(2, 0x6F559FF4, 1, [], 12),
        lambda: c.callers(1, 0x6F52FB4E, 1, ["a2"], 12),
        lambda: c.twin(0x6F52F9A3, 0x6F559EAD, 0x1E, frozenset({0x6F52F9AE})),
        lambda: c.twin(0x6F52FB91, 0x6F55A020, 0x0E, frozenset({0x6F52FB91})),
        lambda: c.twin(0x6F52FBA6, 0x6F55A037, 0x19, frozenset({0x6F52FBAA})),
        lambda: c.no_entry(2, 0x6F559FF4, 0x6F559FFD, 0x6F559EAD))
    row("LV_BACK", "sym", 0x6F52FB57, 0x6F559FFD, "V", "sdk", "the hook site + 9: `mov sp,a0` (E-P2), the rest of the wrapper",
        lambda: c.bytes_at(2, 0x6F559FFD, "3c4204"))
    row("MOV_TIMEOUT", "data", 0x6025D328, 0x60470930, "V", "sdk sa",
        "the wait time-out cell: the through-run start handler writes it (E-P1 60 at 0x6F52FD31, E-P2 30000 at 0x6F55A126), the stop "
        "handler -1 (0x6F52FD47 / 0x6F55A13D); the instructions after each store twin",
        lambda: c.bytes_at(2, 0x6F55A126, "2c3075fc8130094760"), lambda: c.bytes_at(1, 0x6F52FD31, "803cfc8128d32560"),
        lambda: c.bytes_at(2, 0x6F55A13D, "80fffc8130094760"), lambda: c.bytes_at(1, 0x6F52FD47, "80fffc8128d32560"),
        lambda: c.twin(0x6F52FD39, 0x6F55A12F, 0x0B), lambda: c.twin(0x6F52FD4F, 0x6F55A145, 0x0B))
    row("LV_THROUGH", "const", 60, 30000, "V", "sdk sa",
        "value of MOV_TIMEOUT while the live-view through-run is active (ov.c `RW(MOV_TIMEOUT) == 60`, sa.S `cmp 60`): 30000 on the E-P2 "
        "(the OS time-out unit differs; the pass cadence is a camera check)",
        lambda: c.bytes_at(2, 0x6F55A126, "2c3075"))

    # --- start-up --------------------------------------------------------------------------------------------------
    row("startup site", "hook", 0x6F1BB0EA, 0x6F1BB2FB, "V", "sdk",
        "after the two segment copies of the start-up task (E-P2 seg B1 0x6F371000+0x17E77C, B2 0x6F533000+0xD13C0): "
        "`call 0x6F54DB08,[],4`, 7 B; the base build turns it into `call 0x6F1B1A00,[],4` (#127 / #128 area_base)",
        lambda: c.bytes_at(2, 0x6F1BB2FB, "dd0d2839000004"), lambda: c.callers(2, 0x6F54DB08, 1, [], 4),
        lambda: c.bytes_at(1, 0x6F1BB0EA, "dd445636000004"))
    row("UPDATE_CHECK_NEXT", "sym", 0x6F52072E, 0x6F54DB08, "V", "sdk",
        "the call the start-up stub re-issues (bytes of the site; the callee's first two instructions twin: display state <- 255)",
        lambda: c.twin(0x6F52072E, 0x6F54DB08, 8))
    row("startup stub", "region", 0x6F1B1A00, 0x6F1B1A00, "V", "sdk", "0x20 B, all 0xFF on the E-P2 (pocket A, seg A)",
        lambda: c.ff(2, 0x6F1B1A00, 0x6F1B1A20))
    row("VERSION_DIGIT", "const", 0xAF36DA73, 0xAF395BD9, "V", "sdk",
        "immediate of the version marker `mov 0x3?,d0` that the base build puts at 0x6F395BD8 (stock `movbu (37,sp),d0`, the "
        "FIRMWARE minor digit; seg B1, copied before the stub runs); twin of app_dataosd_program_version_indicator",
        lambda: c.located(0x6F36DA66, 0x11, 0x6F395BCC), lambda: c.bytes_at(2, 0x6F395BD8, "f8b825"))

    # --- the live-view plane ------------------------------------------------------------------------------------------
    p_kind = c.twin(0x6F5220EE, 0x6F54F82A, 0x15)
    row("SHOWN_KIND", "data", 0x6025B909, 0x6046F5C6, "V", "sdk sa", "twin of the kind recorder 0x6F5220EE / 0x6F54F82A",
        lambda: c.pair(p_kind, 0x6025B909, 0x6046F5C6))
    row("fw_plane_show", "func", 0x6F520F17, 0x6F54E2EF, "V", "sdk sa",
        "same kind switch 1..4 (2: buf_addr(id) + show 0x6F54F8EC, 3, 4: hide 0x6F54F97E), 3 callers `[d2,d3,a2],16` both. "
        "**New on the E-P2**: the kind is recorded only while bytes 0x6046F5C4 and 0x6046F5C5 are 0, and show returns 0 at once while "
        "either is 1 (meaning U: an output state, VF-2 / HDMI; camera step)",
        lambda: c.callers(2, 0x6F54E2EF, 3, ["d2", "d3", "a2"], 16), lambda: c.callers(1, 0x6F520F17, 3, ["d2", "d3", "a2"], 16),
        lambda: c.bytes_at(2, 0x6F54E2F4, "cd0f158008"), lambda: c.bytes_at(2, 0x6F54E2FD, "ba01c831ba02c80cba03c819ba04c81c"),
        lambda: c.bytes_at(2, 0x6F54E311, "ddc062cbffc014"),
        lambda: c.bytes_at(2, 0x6F54E330, "fca9c4f54660a500c913fca9c5f54660a500c909"))
    row("fw_plane_gate", "func", 0x6F5220CB, 0x6F54F803, "V", "sdk sa",
        "0 = may show: display state (getter 0x6F54E3E1) is 6, 7 or 9 (E-P1 5 or 6) and byte 0x6046F5BC (E-P1 0x6025B900) is 0; "
        "1 caller `[d2],8` both",
        lambda: c.callers(2, 0x6F54F803, 1, ["d2"], 8), lambda: c.callers(1, 0x6F5220CB, 1, ["d2"], 8),
        lambda: c.bytes_at(2, 0x6F54F803, "08cdddeb000014a006c80ea007c80aa009c8068a02ca0dfca9bcf54660"))
    row("fw_plane_clear", "func", 0x6F52F2C5, 0x6F5594CB, "V", "sdk",
        "the face-plane draw with 0 boxes: buf_addr(id), the 19,200-word clear, then `cmp 0,d2; bne; ret` (d1 = box count). Frame "
        "**28** on the E-P2 (68 on the E-P1); the E-P2 draw takes a 5th argument on the stack, read only when the count is not 0. "
        "1 caller each (E-P1 0x6F56B9FB, E-P2 0x6F54C4F6)",
        lambda: c.callers(2, 0x6F5594CB, 1, ["d2", "d3", "a2", "a3"], 28),
        lambda: c.callers(1, 0x6F52F2C5, 1, ["d2", "d3", "a2", "a3"], 68),
        lambda: c.bytes_at(2, 0x6F5594D1, "dd00b1caffc014"), lambda: c.bytes_at(2, 0x6F5594DF, "00db0465405 1fac8004bd4".replace(" ", "")),
        lambda: c.bytes_at(2, 0x6F5594EA, "16aa00c905dff01c"))
    row("fw_display_lcd", "func", 0x6F5342AD, 0x6F55E9CA, "V", "sdk sa",
        "0 = LCD: output byte 0x60470A4D (E-P1 0x6025D441) 1 -> 0, 2 -> 1 / 2 by 0x60470A4E, 4 -> 3 / 4 / 5 by the panel size "
        "(800 x 600 = 3: the VF-2 EVF, I). **Not a leaf on the E-P2**: `call ...,[d2],16` (E-P1 `[],0` + retf); 6 callers both",
        lambda: c.callers(2, 0x6F55E9CA, 6, ["d2"], 16), lambda: c.callers(1, 0x6F5342AD, 6, [], 0),
        lambda: c.bytes_at(2, 0x6F55E9CA, "fca94d0a476008a501c86ba502c808a504c819"),
        lambda: c.bytes_at(2, 0x6F55EA17, "fac92003"), lambda: c.bytes_at(2, 0x6F55EA3E, "8814df8010"))
    p_buf = c.twin(0x6F1FFF2A, 0x6F2044A9, 0x1F)
    row("PLANE", "const", 0xAEE20000, 0xAEDF0400, "V", "sdk sa",
        "address of buffer 0x1F01 (the face plane, 320 x 240 x 1 B): the buffer-layout start-up loop stores 0xAEDF0400 + 76,800 i for "
        "ids 0x1F01.. (twin of E-P1 0x6F1FFF2A)",
        lambda: c.pair(p_buf, 0xAEE20000, 0xAEDF0400), lambda: c.bytes_at(2, 0x6F2044C8, "2d011f"))
    p_pal = c.located(0x6F52F4CC, 0x18, 0x6F5599BD)
    row("PALETTE", "data", 0x6025D1CC, 0x604707AC, "V", "sdk sa",
        "palette entry 0 (8 x 4 B, R G B), read by the palette loader's RGB fetch (unique masked run + twin); entry 2 = 0x604707B4, "
        "3 = 0x604707B8. Start-up clears 32 B there and sets entry 1 white (0x6F557DFD). #127 had it U",
        lambda: c.pair(p_pal, 0x6025D1CC, 0x604707AC), lambda: c.bytes_at(2, 0x6F557DFD, "fcdcac0747600085 20".replace(" ", "")))
    p_face = c.twin(0x6F56B6CF, 0x6F54C0BD, FACE_N)
    row("FACE_OWNER", "data", 0x60266769, 0x6046D1C5, "V", "sdk sa",
        "0 = the face task holds the plane: twin of the face-task init (E-P1 0x6F56B6CF / E-P2 0x6F54C0BD, #127 5.6)",
        lambda: c.pair(p_face, 0x60266769, 0x6046D1C5))
    p_frm = c.twin(FRAMES_RUN[0], FRAMES_RUN[1], FRAMES_RUN[2])
    row("FRAMES", "const", 0x6F595BE0, 0x6F5CC004, "V", "sdk sa",
        "table of the three live-view buffers (E-P2 0xAE607400 / 0xAE9FBC00 / 0xAE212C00 = E-P1's - 0x2FC00 each); the displayed one "
        "is [(LV_BUF_IDX + 2) % 3]. Twin of the buffer-index code that reads it",
        lambda: c.pair(p_frm, 0x6F595BE0, 0x6F5CC004), lambda: c.u32_at(2, 0x6F5CC004, 0xAE607400),
        lambda: c.u32_at(2, 0x6F5CC008, 0xAE9FBC00), lambda: c.u32_at(2, 0x6F5CC00C, 0xAE212C00))
    row("LV_BUF_IDX", "data", 0x6025D664, 0x60470E64, "V", "sdk sa", "live-view buffer index (same twin; #127: 7 of 7 references paired)",
        lambda: c.pair(p_frm, 0x6025D664, 0x60470E64))
    p_lvy = c.twin(0x6F532B96, 0x6F55D252, 0x17)
    row("LV_Y", "data", 0x6025D25A, LV_Y2, "V", "sa",
        "u16 LCD picture top of the crop window, written by the normal live-view set-up (twin of E-P1 0x6F532B96, unique masked run) "
        "and the ART set-up; the marks body's crop guard (#163) reads it",
        lambda: c.pair(p_lvy, 0x6025D25A, LV_Y2), lambda: c.located(0x6F532B96, 0x17, 0x6F55D252))

    # --- TakeFcs (focus state) -----------------------------------------------------------------------------------------
    row("TAKEFCS_MF", "data", 0x601F79A5, 0x603F85E1, "V", "sdk sa",
        "field 1 'mode_focus' of the TakeFcs struct (base 0x603F85E0, pointer cell 0x603F85DC): the firmware's own debug dump prints "
        "each field with its name (E-P1 0x6F20FA44.., E-P2 0x6F214D2E..)",
        lambda: c.bytes_at(2, 0x6F214D34, "f84001"), lambda: c.string(2, 0x6F3134B6, "mode_focus"),
        lambda: c.bytes_at(1, 0x6F20FA4A, "f84001"), lambda: c.string(1, 0x6F30628C, "mode_focus"),
        lambda: c.bytes_at(2, 0x6F210762, "fcdee0853f60fc88dc853f60"))
    row("TAKEFCS_LV", "data", 0x601F79AD, 0x603F85EA, "V", "sdk sa",
        "field 'focus_lv': +9 on the E-P1, **+10** on the E-P2, which adds 'mode_af_tracking' at +4 (same debug dump)",
        lambda: c.bytes_at(2, 0x6F214E08, "f8410a"), lambda: c.string(2, 0x6F313549, "focus_lv"),
        lambda: c.bytes_at(1, 0x6F20FB08, "f84109"), lambda: c.string(1, 0x6F30630E, "focus_lv"),
        lambda: c.string(2, 0x6F3134E9, "mode_af_tracking"))

    # --- fonts, texts, layout cells -----------------------------------------------------------------------------------
    p_font = c.located(0x6F52BCE8, 0x1A, 0x6F555DB1)
    row("OSD_FONTS", "const", 0xAFC9AD5C, 0xAFCB72A4, "V", "sdk",
        "live-view font table (11 x {LCD, large} descriptors): twin of the font getter (unique masked run); in block 1's common bank at "
        "offset 0x32F84 (E-P1 0x16A3C), runtime = 0xAFC84320 + offset on both; all 11 LCD fonts are byte for byte the E-P1's "
        "(sizes and the 96 glyphs each), so rt/osd.c and its 2-bit run format port unchanged",
        lambda: c.pair(p_font, 0xAFC9AD5C, 0xAFCB72A4), lambda: c.fonts(0xAFC9AD5C, 0xAFCB72A4))
    row("FILM_TEXTS", "const", 0xAFE8F234, 0xAFEBF29C, "V", "sdk",
        "English text table (16 B per text, word 0 = record): field +0x10 of the English entry of the language directory "
        "(block 1, row 3: flash 0x409FB800 -> offset 0x29B7E0)",
        lambda: c.b1_u32(2, TEXT_HDR[2] + 0x10, 0xAFEBF29C), lambda: c.b1_u32(1, TEXT_HDR[1] + 0x10, 0xAFE8F234),
        lambda: c.b1_u32(2, TEXT_HDR[2] + 4, 0x554E45))
    p_lay = c.located(0x6F37C7A9, 0x14, 0x6F3A4B47)
    row("LV_LAYOUT", "data", 0x60240464, 0x60453D24, "V", "sdk",
        "u16 info-layout type, set by 0x6F3A4B47(d0) (twin of 0x6F37C7A9, unique masked run); callers pass 1, 8 or 9 on both bodies "
        "(8 = Live Control / the Fn picker on the E-P1, camera-read; E-P2 meaning a camera step)",
        lambda: c.pair(p_lay, 0x60240464, 0x60453D24))
    row("LV_CONTROL", "const", 8, 8, "I", "sdk", "LV_LAYOUT value of Live Control: the setter's callers pass 8 at the twinned sites "
        "(E-P1 0x6F3B85FD / 0x6F3B86A5 / 0x6F3E2612, E-P2 0x6F3E1865 / 0x6F3E190D / 0x6F40C51D); camera step on the E-P2",
        lambda: c.bytes_at(2, 0x6F3E1865 - 2, "8008"), lambda: c.bytes_at(1, 0x6F3B85FD - 2, "8008"))
    row("OV_INFO_STYLE", "setting", 40, 40, "V", "sdk", "info 40 'g_mode_simple_disp' (tag 0x8321): 0 = the picture-only INFO style "
        "(E-P1 camera probe); same id and tag on the E-P2", lambda: c.tag(40, 40))

    # --- settings of the marks body (#129 #130) ------------------------------------------------------------------------
    row("PEAKING", "setting", 264, 266, "V", "sa", "prm tag 0x9A21 (same tag, unique)", lambda: c.tag(264, 266))
    row("ZEBRA", "setting", 30, 30, "V", "sa", "prm tag 0x81F1", lambda: c.tag(30, 30))
    row("PEAKING LVL", "setting", 399, 401, "V", "sa", "prm tag 0x30C1", lambda: c.tag(399, 401))

    # --- stock settings getters -------------------------------------------------------------------------------------
    row("fw_get", "func", 0x6F1C0401, 0x6F1C1124, "V", "sdk sa fd", "settings getter (prm tag in d0): unique masked run + twin",
        lambda: c.located(0x6F1C0401, 0x24, 0x6F1C1124), lambda: c.callers(2, 0x6F1C1124, 1384, ["d2", "d3"], 12))
    row("fw_info", "func", 0x6F34CA1E, 0x6F373A3A, "V", "sdk batt fd", "info getter (id in d0): unique masked run + twin",
        lambda: c.located(0x6F34CA1E, 40, 0x6F373A3A), lambda: c.callers(2, 0x6F373A3A, 2810, ["d2", "d3"], 12))
    row("fw_buf_addr", "func", 0x6F200057, 0x6F2045D1, "V", "-", "buffer id -> address (result in d0)",
        lambda: c.located(0x6F200057, 0x26, 0x6F2045D1), lambda: c.callers(2, 0x6F2045D1, 113, ["d2", "d3"], 20))
    for name, a1, a2 in OTHER_FUNCS:
        row(name, "func", a1, a2, "V", "-", "unique masked run of the whole instructions in the first 40 B + twin (not used by the 2.7 live-view stack)",
            lambda a1=a1, a2=a2: c.located(a1, lvmap.whole(c.p[1], a1, 40), a2))

    # --- #42 battery --------------------------------------------------------------------------------------------------
    p_bat = c.located(0x6F1E0FA5, 0x38, 0x6F1E2120)
    row("battcap", "hook", 0x6F1E0FA5, 0x6F1E2120, "V", "batt",
        "entry of the battery check (d0 raw A/D, d1 mode), unique masked run + twin; the same 6 replay bytes `mov d0,d2; extbu d1; "
        "cmp 1,d1; bne`; 2 callers `[d2],8` after an A/D read of channel 4 (0x6F1E1E50), modes 0 and 1",
        lambda: c.bytes_at(2, 0x6F1E2120, "8215a501c90a"), lambda: c.callers(2, 0x6F1E2120, 2, ["d2"], 8),
        lambda: c.bytes_at(2, 0x6F1E1A2C, "8004cd2204a00c"), lambda: c.bytes_at(2, 0x6F1E2087, "8004cdc7fda00c"),
        lambda: c.no_entry(2, 0x6F1E2120, 0x6F1E2126, 0x6F1E2081))
    row("BATT_CHK_EQ1", "sym", 0x6F1E0FAB, 0x6F1E2126, "V", "batt", "after the 6 bytes, mode 1: `call 0x6F1E1B34,[d2],8` (starts `mov 11,d0`)",
        lambda: c.pair(p_bat, 0x6F1E0FAB, 0x6F1E2126), lambda: c.bytes_at(2, 0x6F1E1B34, "800b"))
    row("BATT_CHK_NE1", "sym", 0x6F1E0FB3, 0x6F1E212E, "V", "batt", "the bne's target: `call 0x6F1E2D4B,[],0` (starts `movhu (0x603F3C6C),d0`)",
        lambda: c.pair(p_bat, 0x6F1E0FB3, 0x6F1E212E), lambda: c.bytes_at(2, 0x6F1E2D4B, "fcac6c3c3f60"))
    row("BATT_THRESH", "const", 0x6F2F3F6C, 0x6F301308, "V", "batt",
        "flash threshold table (7 rows x 11 x 4 B, raw >> 2): twin of its reader 0x6F1E0A83 / 0x6F1E1BFE. **Its low entries differ**: "
        "E-P1 138 everywhere, E-P2 141 (rows 0-1) and 146 (rows 2-5); the high entries 152..171 are equal",
        lambda: c.pair(c.located(0x6F1E0A83, 0x20, 0x6F1E1BFE), 0x6F2F3F6C, 0x6F301308),
        lambda: c.bytes_at(2, 0x6F301308 + 5 * 44, "a092a092a092a092a092a092"))
    p_mark = c.located(0x6F37CFD2, 0x44, 0x6F3A5374)
    row("battmark", "hook", 0x6F37CFD2, 0x6F3A5374, "V", "batt",
        "GUI battery mark (returns 100 / 75 / 50 / 1, 255 = no icon), unique masked run + twin; first instruction `call 0x6F378DFE,[],4` "
        "(7 B); 4 callers `[],4` both",
        lambda: c.bytes_at(2, 0x6F3A5374, "dd8a3afdff0004"), lambda: c.callers(2, 0x6F3A5374, 4, [], 4),
        lambda: c.callers(1, 0x6F37CFD2, 4, [], 4), lambda: c.no_entry(2, 0x6F3A5374, 0x6F3A537B, 0x6F3A4B47))
    row("BATT_MARK_CLASS", "sym", 0x6F351CD4, 0x6F378DFE, "V", "batt", "class wrapper `call 0x6F1E2D0C,[],0; exthu d0; ret [],4`",
        lambda: c.pair(p_mark, 0x6F351CD4, 0x6F378DFE), lambda: c.bytes_at(2, 0x6F378DFE, "dd0e9fe6ff0000"))
    row("BATT_MARK_BACK", "sym", 0x6F37CFD9, 0x6F3A537B, "V", "batt", "after the first instruction: `mov 255,d1; exthu d0; btst 512,d0`",
        lambda: c.pair(p_mark, 0x6F37CFD9, 0x6F3A537B), lambda: c.bytes_at(2, 0x6F3A537B, "2dff001cfaec0002"))
    row("BATT_CLASS", "data", 0x601F34A0, 0x603F3C64, "V", "batt", "u16 256 / 512 (512 = on battery): getter 0x6F1E2D0C, called by the class wrapper",
        lambda: c.bytes_at(2, 0x6F1E2D0C, "fcac643c3f60de00"), lambda: c.bytes_at(1, 0x6F1E1C71, "fcaca0341f60de00"))
    row("BATT_LEVEL", "data", 0x601F349E, 0x603F3C62, "V", "batt sdk", "stock 4-step level 100 / 75 / 50 / 1 (low byte): getter 0x6F1E2CE8, "
        "called by the level wrapper 0x6F378E0E (twin of 0x6F351CE4, the mark's second call)",
        lambda: c.pair(p_mark, 0x6F351CE4, 0x6F378E0E), lambda: c.bytes_at(2, 0x6F378E0E, "ddda9ee6ff0000"),
        lambda: c.bytes_at(2, 0x6F1E2CE8, "fcac623c3f60de00"), lambda: c.bytes_at(1, 0x6F1E1C4D, "fcac9e341f60de00"))

    # --- #135 face detection off in MF (fdmf2) -----------------------------------------------------------------------------
    for a1, a2 in FD_SITES:
        row(f"fdmf2 site {a1:#x}", "hook", a1, a2, "V", "fd", "`call fw_get,[d2,d3],12` read for prm 0x9111 (FACE DETECT); #127 table V",
            lambda a2=a2: c.bytes_at(2, a2, "dd" + struct.pack("<i", 0x6F1C1124 - a2).hex() + "c00c"))
    row("fdmf2 grey slot 16", "hook", 0x6F3E77C0, 0x6F411790, "V", "fd",
        "grey-rule function table slot 16 = 0x6F3855D7 (the twin of E-P1 0x6F35DB34); #127 5.6",
        lambda: c.u32_at(2, 0x6F411790, 0x6F3855D7), lambda: c.u32_at(1, 0x6F3E77C0, 0x6F35DB34))
    row("fdmf2 cond16", "func", 0x6F35DB34, 0x6F3855D7, "V", "fd", "stock grey condition 16 (setting 35 == 67): twin",
        lambda: c.twin(0x6F35DB34, 0x6F3855D7, COND16_N))
    row("MF info", "setting", 36, 36, "V", "fd", "info 36 (focus mode, 1 = MF) read by fdget2 (#127: 39 of 39 paired getter calls)",
        lambda: c.tag(36, 36))

    # --- free space (E-P2 seg A, copied at reset) ------------------------------------------------------------------------
    for name, lo, hi, what, stray in REGIONS:
        row(name, "region", lo, lo, "V", what, f"{lo:#x}-{hi:#x} ({hi - lo} B): all 0xFF, no reference into it on the E-P2"
            + (f" ({len(stray)} byte-level hits, none an instruction operand)" if stray else ""),
            lambda lo=lo, hi=hi: c.ff(2, lo, hi), lambda lo=lo, hi=hi, stray=stray: c.no_refs(2, lo, hi, stray))
    return R


FACE_N = 0x11
COND16_N = 0x1A
FRAMES_RUN = (0x6F535792, 0x6F560739, 0x12)        # `mov (idx),d0; mov FRAMES,a0; asl2 d0; mov (d0,a0),d0; retf`
LV_Y2 = 0x60470836
OTHER_FUNCS = [("fw_dist", 0x6F1DB901, 0x6F1DCA65), ("fw_keepalive", 0x6F3B9C79, 0x6F3E2EEE), ("fw_take_ready", 0x6F3CBA53, 0x6F3F5100),
               ("fw_lens_rec", 0x6F1CF5C9, 0x6F1D07BA), ("fw_focal_mm", 0x6F1E0022, 0x6F1E11AA), ("fw_stepper", 0x6F394534, 0x6F3BCEBC),
               ("fw_set", 0x6F1C044E, 0x6F1C1171), ("fw_timer", 0x6F29E528, 0x6F2AAAD6), ("fw_timer_cancel", 0x6F29E549, 0x6F2AAAF7),
               ("fw_defer", 0x6F29D48C, 0x6F2A86CF), ("fw_fn_code", 0x6F361C5E, 0x6F389B3C)]
FD_SITES = [(0x6F2116DD, 0x6F2168A2), (0x6F219B3F, 0x6F220728), (0x6F235A55, 0x6F23D74B), (0x6F2530CB, 0x6F25AF9C), (0x6F34CEEE, 0x6F373F0A)]
SDK_STRAY = frozenset({0x6F25FDD3, 0x6F2BBAD8, 0x6F2BBBB8, 0x6F2BBBFE, 0x6F2BBC44, 0x6F2BC060, 0x6F2BC314, 0x6F2FD125, 0x6F49432F,
                       0x6F49436A, 0x6F4943A6, 0x6F6290C3})
# Free space for the E-P2 live-view stack: windows of the seg A run 0x6F338429-0x6F369000 (copied at reset) in which no byte-level
# reference of any kind lands (lvmap.refs_into finds none), away from #127's pocket B (0x6F338500-0x6F33DFFF + headroom to 0x6F3403FF)
# and #85's claim (0x6F340400-0x6F3427FF, RAM 0xAF342C00-0xAF342CFF).
REGIONS = [("marks body sa_body", 0x6F354600, 0x6F354E00, "sa", frozenset()),
           ("marks state bytes", 0x6F354E10, 0x6F354E20, "sa", frozenset()),
           ("fdmf2 code", 0x6F363B00, 0x6F363C00, "fd", frozenset()),
           # the core agent's E-P2 SDK layout (#127 0.2, #85's claim grown): core + cold, data. Its byte-level hits are text ("..o4 ..")
           # or instruction tails: each is checked not to be an operand in any decode
           ("sdk core + cold (#127 0.2)", 0x6F340400, 0x6F342800, "sdk", SDK_STRAY),
           ("sdk data (#127 0.2)", 0x6F342C00, 0x6F342E00, "sdk", frozenset({0x6F337FA6, 0x6F449E23, 0x6F5C0D37}))]


def run(c: Ctx, rs: list[dict]) -> list[str]:
    """Runs every check; returns the failures as text and stores ok per row."""
    bad = []
    for r in rs:
        r["ok"] = True
        for k in r["checks"]:
            try:
                k()
            except (Refused, IndexError, struct.error) as e:
                r["ok"] = False
                bad.append(f"{r['name']}: {e}")
    return bad


def hx(v: int) -> str:
    return f"0x{v:08X}" if v > 0xFFFF else str(v)


def markdown(rs: list[dict]) -> str:
    out = ["| Name | Kind | E-P1 | E-P2 | | Used by | Evidence |", "|---|---|---|---|---|---|---|"]
    for r in rs:
        out.append(f"| {r['name']} | {r['kind']} | {hx(r['e1'])} | {hx(r['e2'])} | {r['conf'] if r['ok'] else 'FAIL'} | {r['used']} | {r['how']} |")
    return "\n".join(out) + "\n"


def api_rows(c: Ctx, rs: list[dict]) -> str:
    """The draft E-P2 fw_api.toml: [[func]] rows with the E-P2 register list, frame, caller count and signature."""
    out = ["# DRAFT E-P2 (E070 1.3) stock-function rows for sdk/ (#136), generated by research_notes/E-P2 live view/map_lv.py.",
           "# regs / frame / callers / sig are read from E-P2 block 0; args / set / ret are the E-P1 rows' (sdk/fw_api.toml)."]
    for r in rs:
        if r["kind"] != "func" or not r["ok"]:
            continue
        n, forms = c.call_stats(2, r["e2"])
        if len(forms) != 1:
            continue
        m, f = next(iter(forms))
        out += ["", "[[func]]", f'name = "{r["name"]}"', f"addr = {r['e2']:#X}".replace("0X", "0x"),
                f"regs = {json.dumps(regs_of(m))}", f"frame = {f}", f"callers = {n}", f'sig = "{c.p[2].at(r["e2"], 10).hex()}"',
                f'src = "E-P1 {r["e1"]:#x}; {r["how"][:90].replace(chr(34), chr(39))}"']
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    from oe import unpack
    b1 = {}
    for k, (stem, _base) in lvmap.STOCK.items():
        f = lvmap.ROOT / "build" / stem / "b1.bin"
        b1[k] = f.read_bytes() if f.exists() else unpack((lvmap.ROOT / "firmware" / f"{stem}.BIN").read_bytes())[0][1].code
    c = Ctx(lvmap.load(1), lvmap.load(2), b1)
    rs = rows(c)
    bad = run(c, rs)
    for b in bad:
        print("FAIL", b)
    print(f"{len(rs)} rows, {sum(r['ok'] for r in rs)} pass, V {sum(r['ok'] and r['conf'] == 'V' for r in rs)}, "
          f"I {sum(r['ok'] and r['conf'] == 'I' for r in rs)}")
    if argv:
        out = Path(argv[0])
        out.mkdir(parents=True, exist_ok=True)
        keep = [{k: v for k, v in r.items() if k != "checks"} for r in rs]
        (out / "e070_lv.json").write_text(json.dumps(keep, indent=1) + "\n")
        (out / "e070_lv.md").write_text(markdown(rs))
        (out / "fw_api_e070.toml").write_text(api_rows(c, rs))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
