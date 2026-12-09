"""Host coverage and CRAP of the #92 C code.

    python3 -I "research_notes/E-P1 cfg store/crap_cfg.py" <scratch-dir>

Builds the scenarios of test/scen.c on the host (test/glue_host.c includes src/cfg.c and the hook C file), runs them with the
model's 2,000 vectors, reads gcov's per-function line and branch coverage, and prints CRAP = comp^2 * (1 - cov)^3 + comp per
function (comp = 1 + decision points counted from the source, cov = the lower of line and branch coverage), threshold 30.
Exit 1 if a function is over it. Needs the host cc and gcov (Xcode command line tools).
"""
import re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cfg_model

SRC = HERE / "src"


def run(scratch: Path, main_c: str, core: bool, vec: Path) -> Path:
    d = scratch / ("core" if core else "probe")
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob("*.gc*"):                             # stale counters of an earlier build make gcov report zeros
        old.unlink()
    exe = d / "t"
    cc = ["cc", "-O0", "-g", "--coverage", "-DCFG_HOST", f'-DMAIN_C="{main_c}"', f"-I{HERE / 'test'}", f"-I{SRC}"] + (["-DWANT_CORE"] if core else [])
    subprocess.run(cc + [str(HERE / "test/glue_host.c"), str(HERE / "test/scen.c"), "-o", str(exe)], check=True, cwd=d)
    r = subprocess.run([str(exe), str(vec)] if core else [str(exe)], cwd=d, capture_output=True, text=True)
    assert r.returncode == 0, f"host scenarios failed: {r.stdout}{r.stderr}"
    subprocess.run(["gcov", "-b", "t-glue_host.gcda"], cwd=d, capture_output=True, text=True, check=True)
    return d


def parse(gcov_file: Path) -> dict:
    """{function: (line coverage, branch coverage)} from a .gcov file (gcov -b): lines with a count / executable lines, branches taken / branches."""
    res, cur = {}, None
    for line in gcov_file.read_text().splitlines():
        m = re.match(r"function (\w+) called", line)
        if m:
            cur = res.setdefault(m[1], [0, 0, 0, 0])      # lines hit, lines, branches taken, branches
            continue
        if cur is None:
            continue
        m = re.match(r"\s*(\S+):\s*\d+:", line)
        if m and m[1] != "-":
            cur[1] += 1
            cur[0] += m[1] != "#####" and m[1] != "=====" 
        m = re.match(r"branch\s+\d+ (taken (\d+)%|never executed)", line)
        if m:
            cur[3] += 1
            cur[2] += bool(m[2]) and int(m[2]) > 0
    return {k: (v[0] / v[1] if v[1] else 1.0, v[2] / v[3] if v[3] else 1.0) for k, v in res.items()}


def functions(path: Path) -> dict:
    """{name: complexity} of the top-level functions of a C file: 1 + if / for / while / case / && / || / ?."""
    src = re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"', " ", path.read_text(), flags=re.S)
    out = {}
    for m in re.finditer(r"^(?:static\s+)?(?:__attribute__\(\(\w+\)\)\s+)?[\w ]+?\**\s*(\w+)\(([^)]*)\)\s*\n\{", src, flags=re.M):
        body = src[m.end():src.index("\n}", m.end())]
        out[m[1]] = 1 + len(re.findall(r"\b(?:if|for|while|case)\b|&&|\|\||\?", body))
    return out


def main(scratch: Path) -> int:
    scratch.mkdir(parents=True, exist_ok=True)
    vec = scratch / "vectors.bin"
    vec.write_bytes(cfg_model.pack(cfg_model.vectors(2000)))
    rows, bad = [], 0
    for main_c, core, files in (("cfg_main.c", True, ("cfg.c", "cfg_main.c")), ("cfg0.c", False, ("cfg0.c",))):
        d = run(scratch, main_c, core, vec)
        for f in files:
            cov = parse(d / f"{f}.gcov")
            for name, comp in functions(SRC / f).items():
                lc, bc = cov[name]
                c = min(lc, bc)
                crap = comp ** 2 * (1 - c) ** 3 + comp
                rows.append((f, name, comp, lc, bc, crap))
                bad += crap > 30
    print(f"{'file':12} {'function':10} comp  lines  branches  CRAP")
    for f, n, comp, lc, bc, crap in rows:
        print(f"{f:12} {n:10} {comp:4d} {lc:6.1%} {bc:8.1%}  {crap:5.1f}")
    print(f"max CRAP {max(r[5] for r in rows):.1f} (threshold 30)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
