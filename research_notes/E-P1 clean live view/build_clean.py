"""Build the read-only E068 INFO/key diagnostic probe from pinned stage 0."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STAGE0 = ROOT / "research_notes/E-P1 2.6 stage 0"
sys.path.insert(0, str(ROOT / "tools"))
import elf_ops
import make

NAME = "e-p1-v27-cleanp"
CONTROL = "ed100c41c38efd3d96bccc6136d2e7ccbb5c721135d5b03af452bcff3aa7601f"
BASE = elf_ops.BASE
REPLACED = {0x205e0,0x39e72e,0x1a2de0,0x1a89e0}
CFLAGS = "-Os -ffreestanding -mno-mult-bug -fno-common -ffunction-sections -fdata-sections -fno-zero-initialized-in-bss -fstack-usage -Wall -Wextra".split()


def assemble(scratch):
    tools = ROOT / "build/toolchain/bin/mn10300-elf-"
    src = HERE / "src"
    def run(tool,*args):
        subprocess.run([f"{tools}{tool}",*map(str,args)],cwd=scratch,check=True)
    run("gcc",*CFLAGS,"-I",src,"-I",STAGE0/"src","-c",src/"clean.c","-o","clean.o")
    run("as",src/"fw.S","-o","fw.o")
    run("as",src/"entry.S","-o","entry.o")
    run("ld","-T",src/"clean.ld","--gc-sections","-Map=clean.map","-o","clean.elf",
        "entry.o","fw.o","clean.o")
    symbols = {}
    text = subprocess.check_output([f"{tools}nm","-n","clean.elf"],cwd=scratch,text=True)
    for line in text.splitlines():
        fields = line.split()
        if len(fields) == 3:
            symbols[fields[2]] = int(fields[0],16)
    return (scratch/"clean.elf").read_bytes(), symbols


def operations(base, stock_code, elf, symbols):
    sections = {name:(addr,data) for name,addr,data in elf_ops.sections(elf)}
    if set(sections) != {".startup",".lvhook",".keyhook",".text",".data"}:
        raise SystemExit(f"unexpected sections: {set(sections)}")
    text_addr, text = sections[".text"]
    data_addr, data = sections[".data"]
    if not 0x6F334200 <= text_addr or text_addr + len(text) > 0x6F334200 + 0x1200:
        raise SystemExit("probe text outside its reserved run")
    if data_addr != 0xAF339E00 or not 28 <= len(data) <= 64:
        raise SystemExit("unexpected probe data layout")
    if len(sections[".startup"][1]) != 23 or len(sections[".lvhook"][1]) != 9:
        raise SystemExit("stage-0 hook layout changed")
    hook = sections[".keyhook"][1]
    target = 0x6F1C201F + struct.unpack_from("<i",hook,1)[0]
    if len(hook) != 5 or hook[0] != 0xDC or target != symbols.get("clean_key"):
        raise SystemExit("bad key hook")
    if not text_addr <= target < text_addr + len(text):
        raise SystemExit("key body outside probe text")
    if bytes.fromhex("3e5298fccc61d8d70a") not in text:
        raise SystemExit("live-view replay missing")

    keep = [op for op in base["ops"] if op["block"] or int(op["offset"],16) not in REPLACED]
    if len(keep) != len(base["ops"]) - len(REPLACED):
        raise SystemExit("unexpected stage-0 operations")
    new = elf_ops.to_ops(elf,stock_code)
    for op in new:
        op["note"] = "#51: INFO/key diagnostic probe; " + op["note"]
        off = int(op["offset"],16)
        if off == 0x30bff and op["expect"] != "82aa00c905":
            raise SystemExit("key hook stock bytes changed")
        if off not in (0x30bff,0x39e72e) and op["expect"] != "ff" * (len(op["new"])//2):
            raise SystemExit("probe writes non-erased stock space")
    return keep + new


def build():
    base = json.loads((ROOT/"builds/e-p1-v26-s0.json").read_text())
    stock = (ROOT/"firmware"/base["stock"]).read_bytes()
    if hashlib.sha256(stock).hexdigest() != base["stock_sha256"]:
        raise SystemExit("wrong E068 stock")
    control, _ = make.apply(stock,base["ops"])
    if hashlib.sha256(control).hexdigest() != CONTROL:
        raise SystemExit("wrong stage-0 control")
    with TemporaryDirectory() as d:
        elf, symbols = assemble(Path(d))
    ops = operations(base,make.unpack(stock)[0][0].code,elf,symbols)
    image, edits = make.apply(stock,ops)
    errors = make.verify(stock,image,edits)
    if errors:
        raise SystemExit(errors)
    base.update(name=NAME,ops=ops,sha256=hashlib.sha256(image).hexdigest(),
                description="E-P1 #51: read-only INFO/key diagnostic probe on stage 0. BODY 2.6.")
    return base


if __name__ == "__main__":
    spec = build()
    Path(sys.argv[1]).write_text(json.dumps(spec,indent=1)+"\n")
    print(spec["name"],spec["sha256"])
