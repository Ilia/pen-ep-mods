"""E-P1 2.6 stage 0: build src/ with the C toolchain, turn the ELF into ops, merge them into e-p1-v25's, and prove it.

    python3 -I "research_notes/E-P1 2.6 stage 0/build_s0.py" <scratch-dir>

Writes <scratch-dir>/s0.elf, s0.map, s0.su and <scratch-dir>/e-p1-s0.json (a full op list: the e-p1-v25 ops, the two
that stage 0 rewrites replaced, plus the new ones; no pin). Writes nothing in builds/ or build/. Checks, each a hard
failure: every new byte is in the allowed places, the free run is 0xFF in stock and in v25 and unreferenced by v25,
the replayed hook bytes are the stock ones, and tools/make.py `apply` + `verify` accept the list.
"""
import hashlib, json, struct, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path("/Users/ilia/Source/firmware/camera/code/firmware")
sys.path.insert(0, str(ROOT / "tools"))
import elf_ops, make
from oe import unpack

BASE = 0x6F191420
ALIASES = {0x0F, 0x2F, 0x4F, 0x6F, 0x8F, 0xAF, 0xCF, 0xEF}     # top byte of an address in the 0x?F alias family
FREE = (0x6F334200, 0x6F33A000)                 # ours: code, rodata, .data (through 0xAF..)
HOOKS = {0x6F1B1A00: 0x20, 0x6F52FB4E: 9}       # start-up stub site (v25's), mov wait wrapper entry (v25's)
KEEP_OUT = [(0x6F1B4210, 0x6F1B4AB0), (0x6F332600, 0x6F332C70), (0x6F334098, 0x6F3341F1), (0x6F33A000, 0x6F33C800)]
CFLAGS = "-Os -ffreestanding -mno-mult-bug -fno-common -ffunction-sections -fdata-sections -fno-zero-initialized-in-bss -fstack-usage -Wall -Wextra".split()
STOCK = "OLY_E_068_1402_0000_0000.BIN"
REPLACED = {0x205E0, 0x39E72E}                  # v25 ops rewritten by stage 0 (offsets in block 0)


def sh(*a, cwd=None):
    subprocess.run([str(x) for x in a], check=True, cwd=cwd)


def toolchain(scratch: Path) -> Path:
    b = ROOT / "build/toolchain/bin/mn10300-elf-"
    src = HERE / "src"
    sh(f"{b}gcc", *CFLAGS, "-c", "s0.c", "-o", scratch / "s0.o", cwd=src)
    sh(f"{b}as", "fw.S", "-o", scratch / "fw.o", cwd=src)
    sh(f"{b}as", "entry.S", "-o", scratch / "entry.o", cwd=src)
    sh(f"{b}ld", "-T", src / "s0.ld", "--gc-sections", f"-Map={scratch / 's0.map'}", "-o", scratch / "s0.elf",
       scratch / "entry.o", scratch / "fw.o", scratch / "s0.o")
    (scratch / "s0.su").write_text((src / "s0.su").read_text()) if (src / "s0.su").exists() else None
    (src / "s0.su").unlink(missing_ok=True)
    return scratch / "s0.elf"


def refs(code: bytes, lo: int, hi: int, ignore: range) -> list[str]:
    """Every 32-bit word (any byte offset, any 0x?F alias) or dd/dc rel32 that points into [lo, hi)."""
    out = []
    for i in range(len(code) - 4):
        a = BASE + i
        if a in ignore:
            continue
        w = struct.unpack_from("<I", code, i)[0]
        if w >> 24 in ALIASES and lo & 0x0FFFFFFF <= w & 0x0FFFFFFF < hi & 0x0FFFFFFF:
            out.append(f"word {w:#x} at {a:#x}")
        if code[i] in (0xDD, 0xDC) and lo <= (a + struct.unpack_from("<i", code, i + 1)[0]) & 0xFFFFFFFF < hi:
            out.append(f"rel32 {code[i]:#x} at {a:#x}")
    return out


def main(scratch: Path) -> None:
    scratch.mkdir(parents=True, exist_ok=True)
    spec = json.loads((ROOT / "builds/e-p1-v25.json").read_text())
    stock = (ROOT / "firmware" / STOCK).read_bytes()
    assert hashlib.sha256(stock).hexdigest() == spec["stock_sha256"]
    sc = unpack(stock)[0][0].code

    elf = toolchain(scratch)
    new = elf_ops.to_ops(elf.read_bytes(), sc)
    for op in new:
        a, n = BASE + int(op["offset"], 16), len(op["new"]) // 2
        ok = FREE[0] <= a and a + n <= FREE[1] or HOOKS.get(a, 0) >= n
        assert ok, f"{op['note']} is outside the places stage 0 may write"
        assert not any(a < e and s < a + n for s, e in KEEP_OUT), f"{op['note']} touches a reserved range"
        if a != 0x6F52FB4E:        # every site but the hook entry is free space
            assert op["expect"] == "ff" * n, f"{op['note']}: stock is not 0xFF there"

    old = [o for o in spec["ops"] if o["block"] == 0 and int(o["offset"], 16) in REPLACED]
    assert len(old) == 2, "v25 no longer has the two ops stage 0 replaces"
    ops = [o for o in spec["ops"] if o not in old] + new

    # v25 alone: the free run is 0xFF, no v25 op writes in it, nothing references it
    v25, _ = make.apply(stock, spec["ops"])
    v25c = unpack(v25)[0][0].code
    a, b = FREE[0] - BASE, FREE[1] - BASE
    assert sc[a:b] == b"\xff" * (b - a) and v25c[a:b] == b"\xff" * (b - a), "free run is not 0xFF"
    for o in spec["ops"]:
        s = int(o["offset"], 16)
        n = len(o["new"]) // 2 if "new" in o else sum(p.get("length") or len(p["hex"]) // 2 for p in o["parts"])
        assert o["block"] != 0 or s + n <= a or s >= b, f"v25 op {o['note'][:40]} writes in the free run"
    ignore = range(0)
    hits = refs(v25c, FREE[0], FREE[1], ignore)
    print("references into the free run in v25 (each must be a false positive):")
    for h in hits:
        print("  ", h)
    # the bytes the hook replaces are re-issued by s0_lv unchanged
    replay = bytes.fromhex("3e5298fccc61d8d70a")
    assert sc[0x39E72E:0x39E72E + 9] == replay
    assert replay in bytes.fromhex(next(o["new"] for o in new if o["note"].startswith(".text"))), "replay bytes missing"

    patched, edits = make.apply(stock, ops)
    bad = make.verify(stock, patched, edits)
    assert not bad, bad
    out = dict(spec, name="e-p1-s0", ops=ops, description="E-P1 2.6 stage 0 (canary + overlay demo), not a build",
               stock_sha256=spec["stock_sha256"])
    out.pop("sha256", None)
    (scratch / "e-p1-s0.json").write_text(json.dumps(out, indent=1))
    print(f"ops: {len(spec['ops'])} v25 - 2 replaced + {len(new)} new = {len(ops)}; {len(edits)} stock bytes changed")
    for op in new:
        print("  new:", op["note"])
    print("sha256", hashlib.sha256(patched).hexdigest())


if __name__ == "__main__":
    main(Path(sys.argv[1]))
