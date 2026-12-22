"""Generate the E068 crop-edge trial from the checked-in 2.6 parts and ar7b."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import elf_ops
import make
import merge_specs

NAME = "e-p1-v27-crop"
CONTROL = "ce4c846b9c8e8757b61a35734b80830177dc64c52ea977a6f52c64a76f3c98ec"
PARTS = ("fl08", "sa-both2", "ar7b", "fdmf2", "artmenu2")


def control(stock):
    def load(suffix):
        return json.loads((ROOT / f"builds/e-p1-v{suffix}.json").read_text())["ops"]

    ops, report = merge_specs.merge(load("25"), {k: load("26-" + k) for k in PARTS})
    if report["conflicts"]:
        raise SystemExit(report["conflicts"])
    if hashlib.sha256(make.apply(stock, ops)[0]).hexdigest() != CONTROL:
        raise SystemExit("not the verified 2.6 + ar7b control")
    return ops


def assemble(stock):
    tools = ROOT / "build/toolchain/bin"
    with tempfile.TemporaryDirectory() as d:
        obj, elf = Path(d) / "crop.o", Path(d) / "crop.elf"
        subprocess.run([tools / "mn10300-elf-as", "--defsym", "CROP=1", HERE / "src/sa.S", "-o", obj], check=True)
        subprocess.run([tools / "mn10300-elf-ld", "-T", HERE / "src/sa.ld", "-o", elf, obj], check=True)
        op, = elf_ops.to_ops(elf.read_bytes(), make.unpack(stock)[0][0].code)
    if (op["block"], op["offset"]) != (0, "0x24ae0") or not 561 < len(op["new"]) // 2 <= 0xc00:
        raise SystemExit("screen aids outside the reserved code range")
    if op["expect"] != "ff" * (len(op["new"]) // 2):
        raise SystemExit("screen aids must occupy erased stock space")
    op["note"] = "#163: sa_body with inward sampling on split crop cells (sa.S, CROP=1)"
    return op


def build():
    spec = json.loads((ROOT / "builds/e-p1-v26.json").read_text())
    stock = (ROOT / "firmware" / spec["stock"]).read_bytes()
    if hashlib.sha256(stock).hexdigest() != spec["stock_sha256"]:
        raise SystemExit("expected E-P1 stock 1.4")
    ops = control(stock)
    replacement = assemble(stock)
    index, = [i for i, op in enumerate(ops) if merge_specs.touch(op, replacement)]
    ops[index] = replacement
    patched, edits = make.apply(stock, ops)
    failures = make.verify(stock, patched, edits)
    if failures:
        raise SystemExit(failures)
    spec.update(name=NAME, description="E-P1 #163: 2.6 + ar7b (2:1, XPN), crop-aware peaking and zebra. BODY 2.6.",
                ops=ops, sha256=hashlib.sha256(patched).hexdigest())
    return spec


if __name__ == "__main__":
    out = Path(sys.argv[1])
    spec = build()
    out.write_text(json.dumps(spec, indent=1) + "\n")
    print(out, spec["sha256"])
