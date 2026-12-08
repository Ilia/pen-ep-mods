"""Throwaway text mutation testing of src/ring.c with the simulator script (test/scenarios.py) as the oracle.

    python3 -I mutate_ring.py <scratch-dir> [jobs]

One mutant per operator / constant / deleted statement of the code lines of ring.c (comments, includes and the format
strings are left alone: a changed string shows on the screen and is covered by every screen check). A mutant is killed when
test/run.sh fails (exit code != 0); a mutant that does not compile is invalid and not counted. Prints the survivors.
"""
import re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "src/ring.c"
RUN = HERE / "test/run.sh"
sys.path.insert(0, str(HERE / "test"))
import scenarios

# (regex for the token, replacement); applied to code text only (strings and comments blanked first)
RULES = [(r"(?<![<>=!-])<=(?!=)", "<"), (r"(?<![<>])<(?![<=])", "<="), (r"(?<![<>=!-])>=(?!=)", ">"), (r"(?<![->])>(?![>=])", ">="),
         (r"==", "!="), (r"!=", "=="), (r"&&", "||"), (r"\|\|", "&&"), (r"(?<![|])\|(?![|])", "&"), (r"(?<=[\w)\]]) & ", " | "),
         (r"(?<![+])\+(?![+=])", "-"), (r"(?<=[\w)\] ]) - (?=[\w(])", " + "), (r"\+\+", "--"), (r">>", "<<"), (r"<<", ">>"),
         (r"(?<=[\w)\]]) \* (?=[\w(])", " + "), (r"\+=", "-="), (r"(?<![\w])!(?!=)", "")]
NUM = re.compile(r"\b(0x[0-9A-Fa-f]+u?|\d+)\b")


def code_mask(text: str) -> str:
    """text with comments and string / char literals replaced by spaces (same length)"""
    return re.sub(r'/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', lambda m: " " * len(m.group()), text, flags=re.S)


def mutants(src: str):
    masked = code_mask(src)
    pos = 0
    for line in src.splitlines(keepends=True):
        end = pos + len(line)
        m = masked[pos:end]
        if not m.lstrip().startswith("#include") and m.strip():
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
    i, (a, b, rep, what), src, scratch = args
    d = scratch / f"m{i}"
    d.mkdir(parents=True, exist_ok=True)
    mut = src[:a] + rep + src[b:]
    (d / "ring.c").write_text(mut)
    comp = subprocess.run([str(RUN), str(d), str(d / "ring.c"), str(scratch / "script.h")], capture_output=True, text=True)
    out = comp.stdout + comp.stderr
    line = src[:a].count("\n") + 1
    status = "invalid" if "test exit code" not in out else "killed" if comp.returncode else "SURVIVED"
    subprocess.run(["rm", "-rf", str(d)])
    return status, line, what, src.splitlines()[line - 1].strip()


def main(scratch: Path, jobs: int = 4) -> int:
    scratch.mkdir(parents=True, exist_ok=True)
    (scratch / "script.h").write_text(scenarios.header(scenarios.build()))
    src = SRC.read_text()
    todo = [(i, m, src, scratch) for i, m in enumerate(mutants(src))]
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
    sys.exit(main(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 4))
