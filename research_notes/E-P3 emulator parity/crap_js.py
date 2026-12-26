"""CRAP (comp^2 * (1 - cov)^3 + comp, threshold 30) of JavaScript functions from a node lcov report (#175).

    python3 -I "research_notes/E-P3 emulator parity/crap_js.py" LCOV [ROOT]

A function is an lcov FN record (its first line); it ends where the next FN of the same file starts at the same or a
lower indentation, or at the file's end. Complexity = 1 + the `if`, `for`, `while`, `case`, `catch`, `&&`, `||`, `??`
and `?` in its lines that are not inside a nested function (comments and strings blanked). Coverage = the lower of line
coverage (DA) and branch coverage (BRDA; none reported = full) over those lines. Exit 1 when a function is over 30.
"""
import re, sys
from pathlib import Path

DECISION = re.compile(r"\b(?:if|for|while|case|catch)\b|&&|\|\||\?\?|\?(?![.?])")


def blank(src: str) -> str:
    """Comments, strings and template literals as spaces (lengths and line breaks kept)."""
    out, i, n = list(src), 0, len(src)
    while i < n:
        c = src[i]
        if src.startswith("//", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2) + 2
        elif c in "'\"`":
            j = i + 1
            while j < n and src[j] != c:
                j += 2 if src[j] == "\\" else 1
            j += 1
        elif c == "/" and re.search(r"(?:[(,=:!&|?;{}\[]|\breturn)\s*$", src[max(0, i - 20):i]):   # a regex literal
            j = i + 1
            while j < n and src[j] not in "/\n":
                j += 2 if src[j] == "\\" else 1
            j += 1
        else:
            i += 1
            continue
        for k in range(i, min(j, n)):
            if out[k] != "\n":
                out[k] = " "
        i = j
    return "".join(out)


def parse(lcov: str) -> dict:
    files, cur = {}, None
    for line in lcov.splitlines():
        tag, _, val = line.partition(":")
        if tag == "SF":
            cur = files.setdefault(val, {"fn": [], "da": {}, "br": {}})
        elif tag == "FN":
            ln, name = val.split(",", 1)
            cur["fn"].append((int(ln), name))
        elif tag == "DA":
            ln, hits = val.split(",")[:2]
            cur["da"][int(ln)] = int(hits)
        elif tag == "BRDA":
            ln, _, _, taken = val.split(",")
            cur["br"].setdefault(int(ln), []).append(taken not in ("-", "0"))
    return files


def crap(comp: int, cov: float) -> float:
    return comp * comp * (1 - cov) ** 3 + comp


def report(files: dict, root: Path) -> list[tuple[str, str, int, int, float, float]]:
    rows = []
    for sf, d in files.items():
        lines = blank((root / sf).read_text()).splitlines()
        fns = sorted(set(d["fn"]))
        indent = lambda ln: len(lines[ln - 1]) - len(lines[ln - 1].lstrip())

        def last(k: int, limit: int) -> int:
            """The last line of function k: its own line when that line closes every brace it opens (a one-line function)."""
            s = fns[k][0]
            if lines[s - 1].count("{") <= lines[s - 1].count("}") and not lines[s - 1].rstrip().endswith(("=>", "(", ",")):
                return s
            return min(limit, next((t - 1 for t, _ in fns[k + 1:] if indent(t) <= indent(s)), len(lines)))

        for k, (start, name) in enumerate(fns):
            end = last(k, len(lines))
            inner = [(s, last(j, end)) for j, (s, _) in enumerate(fns) if start < s <= end]
            own = [ln for ln in range(start, end + 1) if not any(a <= ln <= b for a, b in inner)]
            comp = 1 + sum(len(DECISION.findall(lines[ln - 1])) for ln in own)
            da = [d["da"][ln] > 0 for ln in range(start, end + 1) if ln in d["da"]]
            br = [t for ln in range(start, end + 1) for t in d["br"].get(ln, [])]
            cov = min(sum(da) / len(da) if da else 1.0, sum(br) / len(br) if br else 1.0)
            rows.append((sf, name, start, comp, cov, crap(comp, cov)))
    return rows


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path.cwd()
    rows = report(parse(Path(argv[0]).read_text()), root)
    for sf, name, ln, comp, cov, c in sorted(rows, key=lambda r: -r[5]):
        print(f"{c:6.1f}  comp {comp:3}  cov {cov:5.1%}  {sf}:{ln} {name}")
    worst = max((r[5] for r in rows), default=0)
    print(f"{len(rows)} functions, max CRAP {worst:.1f}, over 30: {sum(r[5] > 30 for r in rows)}")
    return 1 if worst > 30 else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
