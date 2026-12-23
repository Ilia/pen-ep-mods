"""CRAP = comp^2 * (1 - cov)^3 + comp per JavaScript function (threshold 30), from V8 block coverage (NODE_V8_COVERAGE).

    NODE_V8_COVERAGE=<dir> node ... ; python3 -I js_crap.py <file.mjs> <dir> [<dir> ...]

Coverage of a function = its non-blank source characters (nested functions left out) that ran in at least one of the runs.
Complexity = 1 + if / for / while / case / catch / ternary / && / || / ?? in the same characters (strings and comments are
not parsed out: an approximation that can only raise it).
"""
import json, re, sys
from pathlib import Path

TOKENS = re.compile(r"\bif\b|\bfor\b|\bwhile\b|\bcase\b|\bcatch\b|&&=?|\|\|=?|\?\?=?|\?(?![.?:])")


def counts(src: str, dirs: list[str], name: str) -> tuple[list[int], list[tuple[str, int, int]]]:
    """Per-character max count over the runs, and the functions (name, start, end) of the file."""
    best, funcs = [0] * len(src), {}
    for d in dirs:
        for f in Path(d).glob("*.json"):
            for r in json.loads(f.read_text())["result"]:
                if not r["url"].endswith("/" + name):
                    continue
                here = [0] * len(src)
                for fn in r["functions"]:
                    lo, hi = fn["ranges"][0]["startOffset"], fn["ranges"][0]["endOffset"]
                    if fn["functionName"] or lo:
                        funcs[(lo, hi)] = fn["functionName"] or f"<anonymous {lo}>"
                    for rg in fn["ranges"]:
                        here[rg["startOffset"]:rg["endOffset"]] = [rg["count"]] * (rg["endOffset"] - rg["startOffset"])
                best = [max(a, b) for a, b in zip(best, here)]
    return best, [(n, lo, hi) for (lo, hi), n in funcs.items()]


def crap(src: str, best: list[int], funcs: list[tuple[str, int, int]]) -> list[tuple[str, int, float, float]]:
    out = []
    for name, lo, hi in funcs:
        inner = [(a, b) for _, a, b in funcs if lo < a and b <= hi and (a, b) != (lo, hi)]
        own = [i for i in range(lo, hi) if not src[i].isspace() and not any(a <= i < b for a, b in inner)]
        text = "".join(src[i] for i in own)
        cov = sum(best[i] > 0 for i in own) / len(own) if own else 1.0
        c = 1 + len(TOKENS.findall(text))
        out.append((name, c, cov, c * c * (1 - cov) ** 3 + c))
    return out


if __name__ == "__main__":
    path = Path(sys.argv[1])
    src = path.read_text()
    best, funcs = counts(src, sys.argv[2:], path.name)
    for name, c, cov, k in sorted(crap(src, best, funcs), key=lambda r: -r[3]):
        print(f"{name:28} comp {c:3}  cov {cov:5.0%}  CRAP {k:7.1f}{'  OVER 30' if k > 30 else ''}")
