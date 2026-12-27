"""Throwaway text mutation testing of src/ring.c with the simulator script (test/scenarios.py) as the oracle.

    python3 -I mutate_ring.py <scratch-dir> [jobs] [ring|ring2|ring3|ring5|s0mf]       (default ring: src/ring.c, the first probe)

ring2 = src/ring2.c with the ringprobe2 script (test/scenarios.py build(v2=True), test/run.sh VARIANT=2); s0mf = only s0_tick of
src/s0mf.c (the rest is stage 0's, tested by its own harness) with the same script and variant. ring3 = src/ring3.c with the ringprobe3 script
(build(v3=True), VARIANT=3); ring5 = src/ring5.c with the ringprobe5 script (build(v5=True), VARIANT=5).

One mutant per operator / constant / deleted statement of the code lines of ring.c (comments, includes and the format
strings are left alone: a changed string shows on the screen and is covered by every screen check). A mutant is killed when
test/run.sh fails (exit code != 0); a mutant that does not compile is invalid and not counted. Prints the survivors.
"""
import re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE / "test/run.sh"
TARGETS = {"ring": ("ring.c", 0, None), "ring2": ("ring2.c", 2, None), "ring3": ("ring3.c", 3, None), "ring5": ("ring5.c", 5, None), "s0mf": ("s0mf.c", 2, "int s0_tick(void)")}   # file, script variant (0 = ringprobe, 2, 3), first mutated text
sys.path.insert(0, str(HERE / "test"))
import scenarios
TARGETS["ring6"] = ("ring6.c", 6, None)
TARGETS["ring7"] = ("ring7.c", 7, None)
TARGETS["ring8"] = ("ring8.c", 8, None)
TARGETS["ring9"] = ("ring9.c", 9, None)
TARGETS["ring10"] = ("ring10.c", 10, None)
TARGETS["ring11"] = ("ring11.c", 11, None)
TARGETS["ring12"] = ("ring12.c", 12, None)
TARGETS["ring13"] = ("ring13.c", 13, None)
TARGETS["ring14"] = ("ring14.c", 14, None)
TARGETS["ring15"] = ("ring15.c", 15, None)
TARGETS["ring16"] = ("ring16.c", 16, None)
TARGETS["ring17"] = ("ring17.c", 17, None)
TARGETS["ring18"] = ("ring18.c", 18, None)
TARGETS["ring19"] = ("ring19.c", 19, None)
TARGETS["ring20"] = ("ring20.c", 20, None)
TARGETS["ring21"] = ("ring21.c", 21, None)
TARGETS["ring22"] = ("ring22.c", 22, None)
TARGETS["ring23"] = ("ring23.c", 23, None)
TARGETS["ring24"] = ("ring24.c", 24, None)
TARGETS["ring25"] = ("ring25.c", 25, None)
TARGETS["ring27"] = ("ring27.c", 27, None)
TARGETS["ring28"] = ("ring27.c", 28, None)
TARGETS["ring29"] = ("ring29.c", 29, None)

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


def mutants(src: str, first: str | None = None):
    """(start, end, replacement, what) for the code lines of src (with `first`: only those after the line that contains it)"""
    masked = code_mask(src)
    pos = 0
    start = src.index(first) if first else 0
    for line in src.splitlines(keepends=True):
        end = pos + len(line)
        m = masked[pos:end]
        if end > start and not m.lstrip().startswith("#include") and m.strip():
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
            if re.match(r"\s+[\w>\-\[\]. *]+(=|\+=|\+\+|--)[^;]*;\s*$", m) and not re.match(r"\s*(unsigned|struct|char|const|volatile|static|return|for|while|if)\b", m):
                yield pos + len(m) - len(m.lstrip()), end - 1, ";", "statement deleted"
        pos = end


def run_one(args):
    i, (a, b, rep, what), src, scratch, target = args
    d = scratch / f"m{i}"
    d.mkdir(parents=True, exist_ok=True)
    mut = src[:a] + rep + src[b:]
    (d / "ring.c").write_text(mut)
    name, v2, _ = TARGETS[target]
    cmd = [str(RUN), str(d), "" if name == "s0mf.c" else str(d / "ring.c"), str(scratch / "script.h")] + ([str(d / "ring.c")] if name == "s0mf.c" else [])
    comp = subprocess.run(cmd, capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"} | ({"VARIANT": str(v2)} if v2 else {}))
    out = comp.stdout + comp.stderr
    line = src[:a].count("\n") + 1
    status = "invalid" if "test exit code" not in out else "killed" if comp.returncode else "SURVIVED"
    subprocess.run(["rm", "-rf", str(d)])
    return status, line, what, src.splitlines()[line - 1].strip()


def main(scratch: Path, jobs: int = 4, target: str = "ring") -> int:
    scratch.mkdir(parents=True, exist_ok=True)
    name, v2, first = TARGETS[target]
    if 7 <= v2 <= 25:
        import scenarios7
        scenarios7.stock(scratch)
        script = __import__(f"scenarios{v2}").build()
    elif v2 in (27, 28):
        import scenarios27
        script = scenarios27.build(scratch, contact=v2 == 28)
    elif v2 == 29:
        import scenarios29
        script = scenarios29.build(scratch)
    elif v2 == 6:
        import scenarios6
        script = scenarios6.build()
    else:
        script = scenarios.build(v2 == 2, v2 == 3, v2 == 5)
    (scratch / "script.h").write_text(scenarios.header(script))
    src = (HERE / "src" / name).read_text()
    if v2 in (27, 28):
        src = re.sub(r"#ifdef CONTACT\n(.*?)(?:#else\n(.*?))?#endif\n",
                     lambda m: m[1] if v2 == 28 else m[2] or "", src, flags=re.S)
    for header in ("live.h", "repeat.h", "receive.h", "aperture.h", "rotation.h", "postshot.h"):
        include = f'#include "{header}"'
        if include in src:
            src = src.replace(include, (HERE / "src" / header).read_text())
    if 7 <= v2 <= 25:
        header = (HERE / "src/private.h").read_text()
        if v2 == 9:  # the S-AF-only helpers are not linked in this variant
            header = header[:header.index("#ifdef TRACE_GATES")] + header[header.index("static unsigned word"):]
        if v2 == 25:
            # ring25 defines ANY_LENS and not TRACE_GATES. Don't count
            # mutants in the branches the compiler removes.
            header = re.sub(r"#ifdef TRACE_GATES.*?#else\n", "#if 1\n", header, flags=re.S)
            header = re.sub(r"#ifdef ANY_LENS(.*?)#else.*?#endif", r"\1", header, flags=re.S)
        src = src.replace('#include "private.h"', header)
    todo = [(i, m, src, scratch, target) for i, m in enumerate(mutants(src, first))]
    jobs = max(1, min(jobs, MAX_JOBS))  # hard cap: the Mac mini crashed under wider runs
    os.nice(10)
    with ThreadPoolExecutor(jobs) as ex:
        res = list(ex.map(run_one, todo))
    valid = [r for r in res if r[0] != "invalid"]
    dead = [r for r in valid if r[0] == "killed"]
    print(f"{len(res)} mutants, {len(res) - len(valid)} invalid, {len(valid)} valid, {len(dead)} killed "
          f"({100 * len(dead) / len(valid):.1f}%)")
    for st, line, what, text in res:
        if st == "SURVIVED":
            print(f"  survivor line {line}: {what}    | {text}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 4, sys.argv[3] if len(sys.argv) > 3 else "ring"))
