"""#176: generate the E-P2 (E070 1.3) boot-lab body from om-emu's E-PM2 one, without changing om-emu (as emulator/gen_e085.py
does for the E-P3).

    python3 -I emulator/ep2/gen_e070.py      -> emulator/ep2/e070.mjs, e070osd.mjs

The E070 kernel and drivers are the E-PM2's family, so e101.mjs's stand-ins sit at the same driver seams: every E101 address is
replaced by its E070 one (xlate-e101-e070.json, then MANUAL, each with its evidence). The device blocks are the E-P1's SoC: they come
from the hand-written e070dev.mjs through EDITS, exact text edits that refuse drift. An address without a translation becomes
NOHOOK, a pc no code runs; the generator lists them.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SRC = ROOT / "third_party/om-emu/emu/src/boot/e101.mjs"
OUT = ROOT / "emulator/ep2/e070.mjs"
OM = "../../third_party/om-emu/emu/src"
NOHOOK = 0xFFFFFFF0

MANUAL = {
    0x7E421020: 0x6F181420,  # block 0 base / reset pc (#127, check_pen.mjs)
    0x6041637E: 0x6044336A,  # rx status = tx status 0x6041637C + 2 (0x60443368, votes 16/16)
    0x7E440000: 0x6F680000,  # CPU 1's vector page: its reset 0x6F18B608 writes 0x6F682E20.. to 0x8000.. (E101 0x7E4267C9 writes 0x7E448020..)
    0x7EBA752B: 0x6F372D9D,  # the GUI task's event return (E068 0x6F34BD23, paired; #174 4.2)
    0x9A1000F4: 0x9CE000F8,  # deferred-call trigger 0 (post 0x6F2A5407 sets bit 0, handler 0x6F2A54A4 clears it), IRQ 21
    0x988000F0: 0x990000F0,  # CPU 1's release: reset main 0x6F181642
    0x98D00140: 0x99A00140,  # CPU 1's entry: reset main 0x6F18162D
    0x7E67E502: 0x6F372A7C,  # api_exec_start's queue write: call 0x6F190232,[d2,d3,a2],16
}
# hooks that must not be guessed: E101-only seams
OFF = (0x7E4213F7, 0x7E426B5D)

IRQ_POST = 21                # E101 IRQ 23 (attach 0x6F2A53EB: IRQ 21, handler 0x6F2A54A4)

EDITS = [
    # (exact E101 text after the address pass, E070 text)
    ("import { systemController, adc, sdHost, displayController, gio, osdEngine } from './e101dev.mjs';",
     "import { addDevices, PINS } from './e070dev.mjs';"),
    ("""  e.ports = 0x0C;            // the system controller's ports: 2 high (no card), 3 high (the quick start's check)
  e.takeOver(0x98E00000, 'system controller', systemController(e, { rtc }));
  e.block(0x98C00000, 'ADC', adc(e));
""", "  addDevices(e, { rtc });\n"),
    ("""  for (const [base, name] of BLOCKS) e.block(base, name);
""", ""),
    ("e.store.set(0x9CE000F8, 1); intc.setLine(23, true);", f"e.store.set(0x9CE000F8, 1); intc.setLine({IRQ_POST}, true);"),
    # CPU 0's idle loop is the start-up task's `bra self` at 0x6F19056C (priority 16, called from 0x6F19055A); 0x6F1907A4 is CPU 1's
    ("export const IDLE = [0x6F1A8147, 0x6F1A815F, 0x6F1907A4];", "export const IDLE = [0x6F1A8147, 0x6F1A815F, 0x6F1907A4, 0x6F19056C];"),
    # the battery check runs natively: the ADC model holds a full battery (900), so no stand-in is needed (S-BATT off)
    ("  e.hook(0x6F1E2120, 'S-BATT', () => { e.ret(0x100); });\n", ""),
    # the card's presence is not port 2 here: E070's port 2 is key 0x400, the cable (table 0x6F2E94D0)
    ("    e.ports &= ~4;\n", ""),
    ("polls: [[0xFFFFFFF0, 0xFFFFFFF0, 0x24]]", "polls: []"),
    ("const sp = R[SP] >>> 0, m = e.r32(sp + 24), q = R[D0] & 0xffff,", "const sp = R[SP] >>> 0, m = e.r32(sp + 20), q = R[D0] & 0xffff,"),
    # S-IMG on E070 (0x6F1EE1B0): the flag word at (8,sp), the result u16 at +68, the job type at +155 (E101: (12,sp), +104, +194)
    ("type ${e.r8(req + 194)}", "type ${e.r8(req + 155)}"),
    ("e.w32(sp + 12, 2); e.w16(req + 104, 0);", "e.w32(sp + 8, 2); e.w16(req + 68, 0);"),
    ("e.w32(sp + 24, a); e.w32(sp + 28, 12); R[D0] = 6;", "e.w32(sp + 20, a); e.w32(sp + 24, 12); R[D0] = e.r16(0x6F1AC836);"),
]
DROP_LINES = ("sdHost(e)", "displayController(e)", "gio(e)", "osdEngine(e)")   # e070dev.mjs addDevices declares them


def table() -> dict:
    t = {}
    for r in json.loads((ROOT / "emulator/ep2/xlate-e101-e070.json").read_text())["addresses"]:
        t[int(r["e101"], 16)] = int(r["e070"], 16) if "e070" in r else None
    t.update(MANUAL)
    t.update({v: None for v in OFF})
    for same in (0x47000000, 0x47001000, 0x47001FFC, 0x60000000, 0x98E00000, 0x98C00000):
        t.pop(same, None)
    return t


def port(text: str, t: dict, missing: set) -> str:
    """The address pass: code only (comments keep E101's addresses, which name the evidence there)."""
    def sub(m):
        v = int(m.group(1), 16)
        if v not in t:
            return m.group(0)
        if t[v] is None:
            missing.add(v)
            return f"0x{NOHOOK:08X}"
        return f"0x{t[v]:08X}"
    out = []
    for line in text.split("\n"):
        cut = line.find("//")
        code, rest = (line, "") if cut < 0 else (line[:cut], line[cut:])
        out.append(re.sub(r"0x([0-9a-fA-F]{8})\b", sub, code) + rest)
    text = "\n".join(out)
    for name in ("bootlab", "flash", "e101card"):
        text = text.replace(f"from './{name}.mjs'", f"from '{OM}/boot/{name}.mjs'")
    text = re.sub(r"from '\.\./(core|util)/", lambda m: f"from '{OM}/{m.group(1)}/", text)
    return text


def rewrite(text: str, edits: list) -> str:
    for old, new in edits:
        if text.count(old) != 1:
            raise SystemExit(f"gen_e070: the pinned text occurs {text.count(old)} times: {old[:70]}")
        text = text.replace(old, new)
    return text


def edit(text: str, edits=EDITS, drop=DROP_LINES) -> str:
    text = rewrite(text, edits)
    kept = [l for l in text.split("\n") if not (l.startswith("  e.block(") and any(d in l for d in drop))]
    if len(text.split("\n")) - len(kept) != len(drop):
        raise SystemExit("gen_e070: device lines drifted")
    text = "\n".join(kept)
    text, n = re.subn(r"e\.pins = new Map\(\[.*?\]\);", "e.pins = new Map(PINS);", text)
    if n != 1:
        raise SystemExit("gen_e070: pins drifted")
    text, n = re.subn(r"export const BLOCKS = \[\n.*?\n\];\n", "", text, flags=re.S)
    if n != 1:
        raise SystemExit("gen_e070: BLOCKS drifted")
    # the camera sequencer always runs natively on E070 (e070dev.mjs frontEnd), so the mechanism stand-in S-CAM is dropped
    text, n = re.subn(r"  if \(!cam\) e\.hook\(0x6F275E3D, 'S-CAM', \(\) => \{\n.*?\n  \}\);\n", "", text, flags=re.S)
    if n != 1:
        raise SystemExit("gen_e070: S-CAM drifted")
    return text.replace("createE101", "createE070").replace("e.model = 'E101'", "e.model = 'E070'")


# E070's command words differ from the E-PM2's (builders 0x6F555170 fill, 0x6F55554E copy): a fill has 3 words with the colour in bits
# 16..23 of the first; sizes are lines - 1 in 12 bits, width - 1 in bits 12..21; every stride counts 32 bytes
OSD_EDITS = [
    ("case 0x10: return 4;", "case 0x10: return 3;"),
    ("({ h: (w & 0x7ff) + 1, wd: ((w >>> 11) & 0x7ff) + 1, stride: (w >>> 22) * 64 })",
     "({ h: (w & 0xfff) + 1, wd: ((w >>> 12) & 0x3ff) + 1, stride: (w >>> 22) * 32 })"),
    ("  const fill = (w) => {\n", "  const fill = (v) => {\n    const w = [v[0], (v[0] >>> 16) & 255, v[1], v[2]];                    // E070's 3 words as the E-PM2's 4\n"),
    ("dstride = (w[4] >>> 22) * 64", "dstride = (w[4] >>> 22) * 32"),
    ("const stride = (w[3] & 0x7ff) << 6", "const stride = (w[3] & 0x7ff) << 5"),
]


def osd() -> str:
    """om-emu's E-PM2 OSD draw engine (osdEngine, e101dev.mjs) at the E-P2's block 0x9CC00000 and IRQ 98: E070's driver
    0x6F554DBD.. uses the same registers (+0x04 status, +0x18 list, +0x20 / +0x24 / +0x28 / +0x2c, +0x38 / +0x3c)."""
    text = SRC.with_name("e101dev.mjs").read_text()
    at = text.index("export function osdEngine(lab) {")
    body = text[at:]
    n = len(re.findall("0x9AA0", body)), len(re.findall(r"\b111\b", body))
    if n != (3, 2):
        raise SystemExit(f"gen_e070: osdEngine drifted {n}")
    return (f"// GENERATED by emulator/ep2/gen_e070.py from third_party/om-emu/emu/src/boot/e101dev.mjs (osdEngine): 0x9AA00000 -> "
            f"0x9CC00000, IRQ 111 -> 98. Do not edit.\nimport {{ h8 }} from '{OM}/boot/bootlab.mjs';\n"
            + rewrite(re.sub(r"\b111\b", "98", body.replace("0x9AA0", "0x9CC0")), OSD_EDITS))


def generate() -> tuple[str, set]:
    missing = set()
    head = "// GENERATED by emulator/ep2/gen_e070.py from third_party/om-emu/emu/src/boot/e101.mjs: E101 addresses -> E070. Do not edit.\n"
    return head + edit(port(SRC.read_text(), table(), missing)), missing


if __name__ == "__main__":
    text, missing = generate()
    OUT.write_text(text)
    OUT.with_name("e070osd.mjs").write_text(osd())
    print("written:", OUT.relative_to(ROOT), "and e070osd.mjs")
    print("seams off (no E070 address):", " ".join(f"0x{v:08X}" for v in sorted(missing)) or "none")
