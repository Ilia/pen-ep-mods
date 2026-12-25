"""Throwaway text mutation testing of one SDK C file with a simulator suite as the oracle (the approach of
research_notes/E-P1 lens ring/mutate_ring.py and stage 0, generalised: any file, any suite of sdk/test/run_all.py).

    python3 -I sdk/tools/cmut.py <suite[,suite...]> <source relative to sdk/> <absolute scratch dir> [jobs] [--first TEXT]

One mutant per operator / constant / deleted statement of the code lines of the file (comments, includes and string
literals are left alone). The suite is built once; a mutant recompiles only the one file and relinks. Killed = the suite
fails or hangs; a mutant that does not compile is invalid and not counted. Prints the score and every survivor. Before the
run the unchanged source goes through the same path as a mutant and must survive: a suite that fails there (a cycle cap too
small for it, say) would count every mutant as killed (#164: the widgets suite at a quarter of its cycles did).
"""
import re, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
SDK = HERE.parent
sys.path.insert(0, str(SDK / "test"))
import hostrun, run_all, simrun
from build import Refuse

import os
MAX_JOBS = 2  # mutation workers at most: wider runs crashed the Mac mini (2026-12-09)

# (regex for the token, replacement); applied to code text only (strings and comments blanked first)
RULES = [(r"(?<![<>=!-])<=(?!=)", "<"), (r"(?<![<>])<(?![<=])", "<="), (r"(?<![<>=!-])>=(?!=)", ">"), (r"(?<![->])>(?![>=])", ">="),
         (r"==", "!="), (r"!=", "=="), (r"&&", "||"), (r"\|\|", "&&"), (r"(?<![|])\|(?![|])", "&"), (r"(?<=[\w)\]]) & ", " | "),
         (r"(?<![+])\+(?![+=])", "-"), (r"(?<=[\w)\] ]) - (?=[\w(])", " + "), (r"\+\+", "--"), (r">>", "<<"), (r"<<", ">>"),
         (r"(?<=[\w)\]]) \* (?=[\w(])", " + "), (r"\+=", "-="), (r"(?<![\w])!(?!=)", "")]
NUM = re.compile(r"\b(0x[0-9A-Fa-f]+u?|\d+)\b")


def code_mask(text: str) -> str:
    """text with comments and string / char literals replaced by spaces (same length)"""
    return re.sub(r'/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', lambda m: " " * len(m.group()), text, flags=re.S)


def line_mutants(m: str, pos: int):
    for rx, rep in RULES:
        for hit in re.finditer(rx, m):
            yield pos + hit.start(), pos + hit.end(), rep, f"{rx!r} -> {rep!r}"
    for hit in NUM.finditer(m):
        t = hit.group()
        if m.lstrip().startswith("#define") and t == "1":
            continue
        v = int(t.rstrip("u"), 16 if t.startswith("0x") else 10)
        for nv in {v + 1, v ^ 1 if v > 1 else v - 1 if v else 1}:
            if nv != v and nv >= 0:
                yield pos + hit.start(), pos + hit.end(), (hex(nv) if t.startswith("0x") else str(nv)) + ("u" if t.endswith("u") else ""), f"{t} -> {nv:#x}"


def mutants(src: str, first: str | None = None):
    """(start, end, replacement, what) for the code lines of src (with `first`: only those after the line that contains it)"""
    masked = code_mask(src)
    pos = 0
    start = src.index(first) if first else 0
    for line in src.splitlines(keepends=True):
        end = pos + len(line)
        m = masked[pos:end]
        if end > start and not m.lstrip().startswith("#include") and m.strip():
            yield from line_mutants(m, pos)
            if re.match(r"\s+[\w>\-\[\]. *]+(=|\+=|\+\+|--)[^;]*;\s*$", m) and not re.match(r"\s*(unsigned|struct|char|const|volatile|static|return|for|while|if)\b", m):
                yield pos + len(m) - len(m.lstrip()), end - 1, ";", "statement deleted"
        pos = end


def run_one(args):
    i, (a, b, rep, what), src, preps, rel, work = args
    d = work / f"m{i}"
    d.mkdir(parents=True, exist_ok=True)
    f = d / Path(rel).name
    f.write_text(src[:a] + rep + src[b:])
    status = "SURVIVED"
    try:
        for suite, prep in preps.items():           # killed as soon as one suite fails or hangs
            if suite.startswith("h_"):
                dead = any(hostrun.run_prepared(prep, run_all.HOST[suite]["scen"], (rel, f), d / suite))
            else:
                dead = simrun.run_prepared(prep, suite, (rel, f), run_all.SUITES[suite].get("cycles", 20_000_000), d / suite)
            if dead:
                status = "killed"
                break
    except Refuse:
        status = "invalid"
    shutil.rmtree(d, ignore_errors=True)
    line = src[:a].count("\n") + 1
    return status, line, what, src.splitlines()[line - 1].strip()


def main(suites: str, rel: str, scratch: Path, jobs: int, first: str | None) -> int:
    preps = {}
    for suite in suites.split(","):
        if suite.startswith("h_"):
            h = run_all.HOST[suite]
            preps[suite] = hostrun.prepare(scratch / "base" / suite, h["units"], h.get("defines"), coverage=False, rename=h.get("rename", False), code=h.get("code", "e068"))
            ok = not any(hostrun.run_prepared(preps[suite], h["scen"]))
        else:
            s = run_all.SUITES[suite]
            preps[suite] = simrun.prepare(scratch / "base" / suite, s["units"], s["link"], s.get("defines"), s.get("code", "e068"))
            ok = simrun.run_prepared(preps[suite], suite, cycles=s.get("cycles", 20_000_000)) == 0
        if not ok:
            print(f"the unmutated suite {suite} does not pass")
            return 1
    src = (SDK / rel).read_text()
    todo = [(i, m, src, preps, rel, scratch / "work") for i, m in enumerate(mutants(src, first))]
    if run_one((-1, (0, 0, "", "nothing"), src, preps, rel, scratch / "work"))[0] != "SURVIVED":
        print(f"the unchanged {rel} does not survive {suites}: the suites cannot judge its mutants")
        return 1
    jobs = max(1, min(jobs, MAX_JOBS))  # hard cap: the Mac mini crashed under wider runs
    os.nice(10)
    with ThreadPoolExecutor(jobs) as ex:
        res = list(ex.map(run_one, todo))
    valid = [r for r in res if r[0] != "invalid"]
    dead = [r for r in valid if r[0] == "killed"]
    print(f"{rel} ({suites}): {len(res)} mutants, {len(res) - len(valid)} invalid, {len(valid)} valid, {len(dead)} killed "
          f"({100 * len(dead) / max(1, len(valid)):.1f}%)")
    for st, line, what, text in res:
        if st == "SURVIVED":
            print(f"  survivor line {line}: {what}    | {text}")
    shutil.rmtree(scratch, ignore_errors=True)
    return 0


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    first = sys.argv[sys.argv.index("--first") + 1] if "--first" in sys.argv else None
    if first:
        a.remove(first)
    sys.exit(main(a[0], a[1], Path(a[2]), int(a[3]) if len(a) > 3 else 4, first))
