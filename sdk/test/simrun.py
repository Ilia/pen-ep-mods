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
import body, build

PAGE = 0x10000


def memory(b: body.Body) -> list[str]:
    """`start,length` of the simulator's memory: the body's RAM, every region of its layout, the test region, the plane, the
    FIRMWARE digit's page, in whole pages, joined where they meet."""
    lay = b.layout()
    spans = [b.ram] + [(r["origin"], r["origin"] + r["length"]) for r in [*lay["region"].values(), lay["harness"]]]
    p, d = (b.const.get(n, {}).get("v") for n in ("PLANE_ADDR", "VERSION_DIGIT"))
    spans += [(p, p + b.const["PLANE_PITCH"]["v"] * b.const["PLANE_H"]["v"])] + ([(d, d + 1)] if d else [])
    out: list[list[int]] = []
    for lo, hi in sorted((lo // PAGE * PAGE, -(-hi // PAGE) * PAGE) for lo, hi in spans):
        if out and lo <= out[-1][1]:
            out[-1][1] = max(out[-1][1], hi)
        else:
            out.append([lo, hi])
    return [f"{lo:#x},{hi - lo:#x}" for lo, hi in out]


def generate(scratch: Path, link: dict, code: str) -> Path:
    b = body.load(code)
    build.generate({"link": link}, b, b.layout(), b.table(), scratch / "gen", harness=True)
    return scratch / "gen"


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


def prepare(scratch: Path, units, link: dict, defines: dict | None = None, code: str = "e068") -> dict:
    """Generate and compile everything once; run_prepared links and runs (with one unit swapped, for mutation runs)."""
    scratch.mkdir(parents=True, exist_ok=True)
    gen = generate(scratch, link, code)
    obj = scratch / "obj"
    obj.mkdir(exist_ok=True)
    objs = {rel or k: compile_one(k, rel, source(k, rel, gen), source(k, rel, gen), obj, gen, defines or {}) for k, rel in units}
    return {"scratch": scratch, "gen": gen, "units": list(units), "objs": objs, "defines": defines or {}, "mem": memory(body.load(code))}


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
    for m in p["mem"]:
        cmd += ["--memory-region", m]
    return subprocess.run(cmd + [str(elf)], capture_output=True, text=True).returncode


def run(name: str, scratch: Path, units, link: dict, defines: dict | None = None, swap: dict | None = None,
        cycles: int = 20_000_000, code: str = "e068") -> int:
    p = prepare(scratch, units, link, defines, code)
    return run_prepared(p, name, next(iter(swap.items())) if swap else None, cycles)
