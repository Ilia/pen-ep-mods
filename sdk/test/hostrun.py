"""The host (gcov) builds of the SDK's pure C: the same sources against a RAM model (test/host_hw.c) and the generated
host fakes, for line / branch coverage and the failure paths the simulator cannot reach.

    hostrun.prepare(scratch, units, defines) -> objects;  run(p, scenarios) -> [exit codes]
units: ("c", path relative to sdk/); `rename` renames libc names for rt/rt.c. A scenario is passed to the test as argv[1].
"""
import subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SDK = HERE.parent
sys.path.insert(0, str(SDK))
import build, gen_fw, gen_ld
from build import Refuse

CC = ["cc", "-std=gnu11", "-O0", "-g", "-m64", "-DHOST", "-fno-builtin", "-Wall", "-Wextra", "-Wno-unused-function"]
RENAME = ["-Dmemcpy=rt_memcpy", "-Dmemset=rt_memset", "-Dmemcmp=rt_memcmp", "-Dstrlen=rt_strlen"]


def generate(scratch: Path) -> Path:
    gen = scratch / "gen"
    gen.mkdir(parents=True, exist_ok=True)
    for name, text in gen_fw.outputs(gen_fw.load(SDK / "fw_api.toml")).items():
        (gen / name).write_text(text)
    (gen / "layout_gen.h").write_text(gen_ld.render_header(gen_ld.load()))
    return gen


def compile_one(rel: str, use: Path, obj: Path, gen: Path, defines: dict, coverage: bool, rename: bool) -> Path:
    o = obj / (Path(rel).stem + ".o")
    cmd = [*CC, *(["--coverage"] if coverage else []), *(RENAME if rename else []), *[f"-D{k}={v}" for k, v in defines.items()],
           "-I", SDK / "include", "-I", gen, "-I", HERE, "-I", SDK / "features/ov", "-I", Path(rel).parent and SDK / Path(rel).parent,
           "-c", use, "-o", o]
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        raise Refuse(f"host cc failed on {rel}:\n{r.stderr}")
    return o


def prepare(scratch: Path, units: list[str], defines: dict | None = None, coverage: bool = True, rename: bool = False) -> dict:
    gen = generate(scratch)
    obj = scratch / "obj"
    obj.mkdir(exist_ok=True)
    objs = {rel: compile_one(rel, gen / "fake_host.c" if rel == "gen/fake_host.c" else SDK / rel, obj, gen, defines or {}, coverage,
                             rename and rel == "rt/rt.c") for rel in units}
    return {"scratch": scratch, "gen": gen, "units": units, "objs": objs, "defines": defines or {}, "coverage": coverage, "rename": rename}


def run_prepared(p: dict, scenarios, swap: tuple[str, Path] | None = None, work: Path | None = None) -> list[int]:
    work = work or p["scratch"]
    objs = dict(p["objs"])
    if swap:
        work.mkdir(parents=True, exist_ok=True)
        objs[swap[0]] = compile_one(swap[0], swap[1], work, p["gen"], p["defines"], False, p["rename"] and swap[0] == "rt/rt.c")
    exe = work / "host.exe"
    r = subprocess.run(["cc", "-m64", *(["--coverage"] if p["coverage"] and not swap else []), *map(str, objs.values()), "-o", str(exe)],
                       capture_output=True, text=True)
    if r.returncode:
        raise Refuse(f"host link failed:\n{r.stderr}")
    return [run_exe(exe, s, work) for s in scenarios]


def run_exe(exe: Path, scenario, work: Path) -> int:
    """Exit code of one scenario; a hang (a mutant that loops for ever) is 124."""
    try:
        return subprocess.run([str(exe), str(scenario)], capture_output=True, timeout=20, cwd=work).returncode
    except subprocess.TimeoutExpired:
        return 124
