"""Build and run an SDK C test in the simulator (mn10300-elf-run), the way the camera links it (gen_ld.py --harness).

    simrun.run("sdk0", scratch, units=[...], link={...}) -> exit code of the test program (0 = pass, 100 + n = check n
    failed first, 5 = the cycle cap: a hang). units are ("c" | "asm" | "thunks" | "fake", path relative to sdk/); files under
    sdk/test/ are linked as t_<name>.o (the harness region of the link script), the rest as the product objects.
    `swap` maps a source path to a replacement file (the mutation runner).
"""
import subprocess, sys, tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
SDK = HERE.parent
sys.path.insert(0, str(SDK))
import build, gen_fw, gen_ld

MEM = ["0x6F1B0000,0x10000", "0x6F1E0000,0x2000", "0x6F330000,0x30000", "0x6F520000,0x20000", "0x60000000,0x400000", "0xAEE20000,0x20000",
       "0xAF330000,0x10000", "0xAF360000,0x20000"]


def generate(scratch: Path, link: dict) -> Path:
    gen = scratch / "gen"
    gen.mkdir(parents=True, exist_ok=True)
    table = gen_fw.load(SDK / "fw_api.toml")
    lay = gen_ld.load()
    for name, text in gen_fw.outputs(table).items():
        (gen / name).write_text(text)
    (gen / "sdk.ld").write_text(gen_ld.render(lay, link, harness=True))
    (gen / "layout_gen.h").write_text(gen_ld.render_header(lay))
    return gen


def compile_one(kind: str, rel: str, src: Path, use: Path, obj: Path, gen: Path, defines: dict) -> Path:
    """One unit -> its object (named as the link script expects); `use` is the file really compiled (a mutant, say)."""
    ver = tomllib.loads((SDK / "VERSIONS").read_text())
    pre = "t_" if (rel.startswith("test/") or kind == "fake") and not src.stem.startswith("t_") else ""
    o = obj / (pre + src.stem + ".o")
    inc = ["-I", SDK / "include", "-I", gen, "-I", HERE, "-I", src.parent, "-I", SDK / "features/ov"]
    if kind == "c":
        defs = [f"-D{k}={v}" for k, v in defines.items()]
        build.sh(f"{build.TC}gcc", *ver["cflags"].split(), *defs, *inc, "-c", use, "-o", o)
    else:
        build.sh(f"{build.TC}as", *inc, use, "-o", o)
    return o


def source(kind: str, rel: str, gen: Path) -> Path:
    return {"thunks": gen / "fw_thunks.S", "fake": gen / "fake_gen.S"}.get(kind) or SDK / rel


def prepare(scratch: Path, units, link: dict, defines: dict | None = None) -> dict:
    """Generate and compile everything once; run_prepared links and runs (with one unit swapped, for mutation runs)."""
    scratch.mkdir(parents=True, exist_ok=True)
    gen = generate(scratch, link)
    obj = scratch / "obj"
    obj.mkdir(exist_ok=True)
    objs = {rel or k: compile_one(k, rel, source(k, rel, gen), source(k, rel, gen), obj, gen, defines or {}) for k, rel in units}
    return {"scratch": scratch, "gen": gen, "units": list(units), "objs": objs, "defines": defines or {}}


def run_prepared(p: dict, name: str, swap: tuple[str, Path] | None = None, cycles: int = 20_000_000, work: Path | None = None) -> int:
    work = work or p["scratch"] / "obj"
    objs = dict(p["objs"])
    if swap:                                    # compile the replacement into `work`, link the rest from the base objects
        work.mkdir(parents=True, exist_ok=True)
        kind = next(k for k, rel in p["units"] if rel == swap[0])
        o = compile_one(kind, swap[0], source(kind, swap[0], p["gen"]), swap[1], work, p["gen"], p["defines"])
        objs[swap[0]] = o
        for rel, base_o in p["objs"].items():
            if rel != swap[0]:
                link_o = work / base_o.name
                if not link_o.exists():
                    link_o.symlink_to(base_o)
    elf = work / f"{name}.elf"
    elf.unlink(missing_ok=True)
    # input-file patterns of the link script (t_*.o) are matched against the names as given: link from the object directory
    build.sh(f"{build.TC}ld", "-L", p["gen"], "-T", p["gen"] / "sdk.ld", "--gc-sections", "-o", elf, *[o.name for o in objs.values()], cwd=work)
    cmd = [f"{build.TC}run", "--watch-cycles-int", str(cycles)]
    for m in MEM:
        cmd += ["--memory-region", m]
    return subprocess.run(cmd + [str(elf)], capture_output=True, text=True).returncode


def run(name: str, scratch: Path, units, link: dict, defines: dict | None = None, swap: dict | None = None,
        cycles: int = 20_000_000) -> int:
    p = prepare(scratch, units, link, defines)
    return run_prepared(p, name, next(iter(swap.items())) if swap else None, cycles)
