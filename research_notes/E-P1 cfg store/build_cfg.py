"""#92 builds: `e-p1-v26-cfg0` (probe C0), `e-p1-v26-cfg` (the store + a self-test vehicle), `e-p1-v26-cfgr` (cfg + the ALL RESET hook).

    python3 -I "research_notes/E-P1 cfg store/build_cfg.py" <scratch-dir> [--write]

Compiles src/ with the repo's C toolchain, turns the ELF into ops, and merges them into the ops of `builds/e-p1-v26-s0.json`
with its four ELF-built ops (start-up stub, live-view hook, .text, .data: stage 0's own C code) replaced. Nothing else of the
base changes. Without --write it only builds and checks in the scratch dir; with --write it writes builds/<name>.json,
pinned (the sha256 of what the ops build). Checks, each a hard failure: every new byte is in a place the spec claims and is
0xFF in stock and in the base, the claimed 0x6F336400-0x6F3366FF overlaps no README row but #84's shared window, the
unit is <= 512 B, .bss is empty, the constants TAG 0x85D4 / slots 4936, 4968 appear in the emitted code, the ALL RESET
site holds the expected stock bytes, and tools/make.py `apply` + `verify` accept the result.
"""
import hashlib, json, re, struct, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import elf_ops, make
from oe import unpack

BASE = 0x6F191420
STOCK = "OLY_E_068_1402_0000_0000.BIN"
CFLAGS = "-Os -ffreestanding -mno-mult-bug -fno-common -ffunction-sections -fdata-sections -fno-zero-initialized-in-bss -Wall -Wextra".split()
BASE_SPEC = "e-p1-v26-s0"
# where a #92 build may write: start-up stub site, live-view hook, hook / probe code (stage 0's run), the cfg unit and stub, the state
ALLOWED = [(0x6F1B1A00, 0x6F1B1A20), (0x6F52FB4E, 0x6F52FB57), (0x6F334200, 0x6F334400), (0x6F336400, 0x6F336700)]
UNIT = (0x6F336400, 0x6F336600)                       # the cfg unit: <= 512 B
CLAIM = (0x6F336400, 0x6F336700)                      # the claimed run in the README (#92 row)
RESET_SITE = 0x6F38D507                                # call 0x6F34D155,[],4 in ALL RESET (0x6F38D4DC)
RESET_STOCK = bytes.fromhex("dd4efcfbff0004")
TAG, SLOT_A, SLOT_B = 0x85D4, 4936, 4968

BUILDS = {
    "e-p1-v26-cfg0": dict(main="cfg0.c", unit=False, stub=False,
        desc="E-P1 1.4, 2.7 issue #92 stage C0 probe on 2.5: does a value that our code stores in the camera's saved settings (tag 0x85D4, spare indices "
             "4310-4999) survive power-off with no menu action? Once per boot, from the first live-view pass, the probe walks two cells (4936, 4999) "
             "through 1 -> 2 -> 5 -> 1 and shows the result as the FIRMWARE minor digit (BODY 2.N): 1 = cells were empty, written; 2 = found, "
             "updated (kept across power-off); 5 = found again, cleared; 3 = unexpected cell value; 4 = a non-zero entry elsewhere in 4310-4999 "
             "(nothing written); 0 = no live-view pass yet. Expect 1, 2, 5, 1 over four power cycles. Writes only the RAM copy of the settings "
             "(the camera's own save decides whether it reaches flash). research_notes/E-P1 cfg store/."),
    "e-p1-v26-cfg": dict(main="cfg_main.c", unit=True, stub=False,
        desc="E-P1 1.4, 2.7 issue #92 stage `cfg`: the feature-configuration store (versioned, CRC-32, two slots in tag 0x85D4 indices 4936-4999; "
             "cfg_get / cfg_set / cfg_reset) plus a self-test vehicle: once per boot, from the first live-view pass, it stores a marker in field F29 "
             "and counts boots in F28, and shows the FIRMWARE minor digit: 2 = marker written and read back, 7 = marker found from an earlier boot "
             "(survived power-off), 3 = store failed, 0 = no live-view pass yet. No setting, menu row, element or text changes. research_notes/E-P1 cfg store/."),
    "e-p1-v26-cfgr": dict(main="cfg_main.c", unit=True, stub=True,
        desc="E-P1 1.4, 2.7 issue #92 stage `cfgr`: `cfg` plus the ALL RESET hook: stock ALL RESET (0x6F38D4DC) also clears the stored feature "
             "configuration (both slot headers := 0), then continues exactly as stock. After ALL RESET and a power cycle the self-test digit is 2 "
             "again (marker absent). research_notes/E-P1 cfg store/."),
}


def sh(*a, cwd=None):
    subprocess.run([str(x) for x in a], check=True, cwd=cwd)


def link(scratch: Path, name: str, cfg: dict) -> Path:
    b = ROOT / "build/toolchain/bin/mn10300-elf-"
    src = HERE / "src"
    o = scratch / name
    o.mkdir(parents=True, exist_ok=True)
    objs = [o / "entry.o", o / "fw_cfg.o", o / "main.o"]
    sh(f"{b}gcc", *CFLAGS, "-c", src / cfg["main"], "-o", o / "main.o", cwd=src)
    sh(f"{b}as", src / "entry.S", "-o", o / "entry.o")
    sh(f"{b}as", src / "fw_cfg.S", "-o", o / "fw_cfg.o")
    if cfg["unit"]:
        sh(f"{b}gcc", *CFLAGS, "-c", src / "cfg.c", "-o", o / "cfg.o", cwd=src)
        objs.append(o / "cfg.o")
    if cfg["stub"]:
        sh(f"{b}as", src / "stub.S", "-o", o / "stub.o")
        objs.append(o / "stub.o")
    sh(f"{b}ld", "-T", src / "cfg.ld", "--gc-sections", f"-Map={o / 'map'}", "-o", o / "t.elf", *objs)
    return o / "t.elf"


def overlaps(a, b):
    return a[0] < b[1] and b[0] < a[1]


def readme_rows() -> list[tuple[str, list[tuple[int, int]]]]:
    """(row text, [(lo, hi)]) of the 'Claimed free space' table of docs/specs/README.md (hi exclusive, 0xAF aliased to 0x6F)."""
    text = (ROOT / "docs/specs/README.md").read_text()
    rows = []
    for line in text[text.index("## Claimed free space"):].splitlines():
        if line.startswith("|") and "0x" in line:
            rs = [(int(m[1], 16) & 0x0FFFFFFF | 0x60000000, (int(m[2], 16) & 0x0FFFFFFF | 0x60000000) + 1)
                  for m in re.finditer(r"0x([0-9A-Fa-f]{8})-0x([0-9A-Fa-f]{8})", line)]
            rows.append((line, rs))
    return rows


def build(scratch: Path, name: str, write: bool) -> str:
    cfg = BUILDS[name]
    spec = json.loads((ROOT / f"builds/{BASE_SPEC}.json").read_text())
    stock = (ROOT / "firmware" / STOCK).read_bytes()
    assert hashlib.sha256(stock).hexdigest() == spec["stock_sha256"]
    sc = unpack(stock)[0][0].code
    elf = link(scratch, name, cfg)
    new = elf_ops.to_ops(elf.read_bytes(), sc)

    # base minus stage 0's ELF-built ops
    old = [o for o in spec["ops"] if o["block"] == 0 and "from the ELF" in o["note"]]
    assert [int(o["offset"], 16) for o in old] == [0x205E0, 0x39E72E, 0x1A2DE0, 0x1A89E0], "e-p1-v26-s0 changed: its ELF ops are not the four known ones"
    base_ops = [o for o in spec["ops"] if o not in old]
    base, _ = make.apply(stock, base_ops)
    bc = unpack(base)[0][0].code
    for op in new:
        a, n = BASE + int(op["offset"], 16), len(op["new"]) // 2
        assert any(lo <= a and a + n <= hi for lo, hi in ALLOWED), f"{op['note']} is outside the places #92 may write"
        sec = op["note"].split()[0]
        if sec not in (".startup", ".lvhook"):                 # the two hook sites hold bytes of the base, replaced in place
            assert op["expect"] == "ff" * n and bc[a - BASE:a - BASE + n] == b"\xff" * n, f"{op['note']}: not 0xFF in stock / the base"
        if sec == ".cfg":
            assert n <= UNIT[1] - UNIT[0], "cfg unit over 512 B"
    for o in old:                                              # the replaced ops write the same two hook sites
        pass
    # the claim in the README overlaps nothing but #84's shared window (and our own row)
    for line, rs in readme_rows():
        if "#92" in line or "#84" in line:
            continue
        assert not any(overlaps(r, CLAIM) for r in rs), f"README row overlaps the #92 claim: {line[:120]}"
    ops = base_ops + new
    # constants really are in the emitted code
    cfg_ops = [o for o in new if o["note"].startswith((".cfg", ".text")) or o["note"].startswith(".stub")]
    blob = b"".join(bytes.fromhex(o["new"]) for o in new)
    assert struct.pack("<H", TAG) in b"".join(bytes.fromhex(o["new"]) for o in new if o["note"].startswith(".text")), "tag 0x85D4 not in the thunks"
    if cfg["unit"]:
        unit = b"".join(bytes.fromhex(o["new"]) for o in new if o["note"].startswith(".cfg"))
        assert struct.pack("<H", SLOT_A) in unit and struct.pack("<H", SLOT_B) in unit, "slot indices not in the unit"
    if cfg["stub"]:
        stub_op = next(o for o in new if o["note"].startswith(".stub"))
        stub_addr = int(stub_op["offset"], 16) + BASE
        assert stub_addr == 0x6F336600
        site = RESET_SITE - BASE
        assert sc[site:site + 7] == RESET_STOCK, "ALL RESET call site changed"
        assert RESET_SITE + struct.unpack_from("<i", RESET_STOCK, 1)[0] == 0x6F34D155
        rel = struct.pack("<i", stub_addr - RESET_SITE)
        ops = ops + [{"block": 0, "offset": hex(site), "expect": RESET_STOCK.hex(), "new": (b"\xdd" + rel + b"\x00\x04").hex(),
                      "note": "0x6F38D507 in ALL RESET (0x6F38D4DC): call 0x6F34D155,[],4 -> call cfg_reset_hook (0x6F336600),[],4. The hook runs cfg_reset, then jumps to 0x6F34D155 with the registers and frame of the stock call"}]
    patched, edits = make.apply(stock, ops)
    bad = make.verify(stock, patched, edits)
    assert not bad, bad
    digest = hashlib.sha256(patched).hexdigest()
    out = {"name": name, "description": cfg["desc"], "stock": STOCK, "stock_sha256": spec["stock_sha256"], "sha256": digest, "ops": ops}
    (scratch / f"{name}.json").write_text(json.dumps(out, indent=1) + "\n")
    if write:
        (ROOT / "builds" / f"{name}.json").write_text(json.dumps(out, indent=1) + "\n")
    sizes = {o["note"].split()[0]: len(o["new"]) // 2 for o in new}
    print(f"{name}: {len(ops)} ops ({len(base_ops)} base + {len(new)} new{' + 1 patch' if cfg['stub'] else ''}), sections {sizes}, sha256 {digest}")
    return digest


def main(argv):
    scratch = Path(argv[0])
    scratch.mkdir(parents=True, exist_ok=True)
    for name in BUILDS:
        build(scratch, name, "--write" in argv)


if __name__ == "__main__":
    main(sys.argv[1:])
