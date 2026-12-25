"""CRAP (comp^2 * (1 - cov)^3 + comp, threshold 30) of the SDK's C functions, from the host gcov run and a decision count.

    python3 -I sdk/tools/crap.py <scratch dir of sdk/test/run_all.py>

Complexity = 1 + the number of `if`, `for`, `while`, `case`, `&&`, `||` and `?` in the function body (comments and strings
blanked). Coverage = the lower of line coverage and branch coverage of the function (gcov -b on the host build; branches
that gcov does not report count as none), merged over every host suite that compiles the file. Functions of hand-written
assembly have no C complexity and are not listed. Exit 1 when a function is over 30.
"""
import re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SDK = HERE.parent
sys.path.insert(0, str(HERE))
from cmut import code_mask

FILES = ["features/ov/ov.c", "features/film/film.c", "features/meter/meter.c", "features/batt/batt.c", "features/batt/pct.c", "features/batt/diag.c", "features/canary/canary.c", "features/demo/demo.c", "hook/tick.c", "hook/lazy.c", "rt/text.c", "rt/osd.c", "rt/rt.c"]
DECISION = re.compile(r"\b(?:if|for|while|case)\b|&&|\|\||\?")


def functions(src: str) -> list[tuple[str, int, int, int]]:
    """(name, first line, last line, complexity) of the functions defined at column 0 (K&R-style braces on their own line)."""
    masked = code_mask(src)
    lines, out, i = masked.splitlines(), [], 0
    while i < len(lines):
        m = re.match(r"^[A-Za-z_][\w \*]*?\b(\w+)\([^;{]*\)\s*$", lines[i])
        if m and i + 1 < len(lines) and lines[i + 1].startswith("{"):
            j = next(k for k in range(i + 1, len(lines)) if lines[k].startswith("}"))
            out.append((m[1], i + 1, j + 1, 1 + len(DECISION.findall("\n".join(lines[i + 1:j])))))
            i = j
        i += 1
    return out


def gcov_lines(obj: Path, stem: str) -> dict[int, tuple[int, list[int]]]:
    """line -> (execution count or -1 if the line has no code, [taken count per branch]) from `gcov -b` on one object."""
    subprocess.run(["gcov", "-b", "-c", obj.name], cwd=obj.parent, capture_output=True)
    f = next(obj.parent.glob(f"{stem}.c.gcov"), None)
    out: dict[int, tuple[int, list[int]]] = {}
    if f is None:
        return out
    cur = 0
    for line in f.read_text().splitlines():
        m = re.match(r"\s*([\d#=*-]+)\*?:\s*(\d+):", line)
        if m:
            cur = int(m[2])
            c = m[1].strip("*")
            out[cur] = (-1 if c == "-" else 0 if "#" in c or "=" in c else int(c), [])
        elif line.startswith("branch") and cur in out:
            t = re.search(r"taken (\d+)", line)
            out[cur][1].append(int(t[1]) if t else 0)
    return out


def merged(scratch: Path, rel: str) -> dict[int, tuple[int, list[int]]]:
    total: dict[int, tuple[int, list[int]]] = {}
    stem = Path(rel).stem
    for obj in sorted(scratch.glob(f"h_*/obj/{stem}.o")):
        for ln, (c, br) in gcov_lines(obj, stem).items():
            oc, obr = total.get(ln, (-1, []))
            if c >= 0:
                oc = max(oc, 0) + c
            n = max(len(obr), len(br))
            total[ln] = (oc, [a + b for a, b in zip(obr + [0] * (n - len(obr)), br + [0] * (n - len(br)))])
    return total


def row(rel: str, fn: tuple[str, int, int, int], cov: dict) -> tuple[str, int, float, float, float]:
    name, a, b, comp = fn
    code = [cov[k] for k in range(a, b + 1) if k in cov and cov[k][0] >= 0]
    lines = sum(c > 0 for c, _ in code) / len(code) if code else float(bool(cov))          # no gcov data for the file at all: nothing ran
    branches = [t for _, br in code for t in br]
    br = sum(t > 0 for t in branches) / len(branches) if branches else float(bool(cov))
    c = min(lines, br)
    return name, comp, lines, br, comp * comp * (1 - c) ** 3 + comp


def main(scratch: Path) -> int:
    worst, rows = 0.0, []
    for rel in FILES:
        cov = merged(scratch, rel)
        for fn in functions((SDK / rel).read_text()):
            r = row(rel, fn, cov)
            rows.append((rel, *r))
            worst = max(worst, r[4])
    print(f"{'function':32} {'comp':>4} {'lines':>6} {'branch':>6} {'CRAP':>6}")
    for rel, name, comp, ln, br, crap in rows:
        print(f"{rel.split('/')[-1] + ':' + name:32} {comp:4d} {ln:6.0%} {br:6.0%} {crap:6.1f}{'  OVER 30' if crap > 30 else ''}")
    print(f"max CRAP {worst:.1f}")
    return int(worst > 30)


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
