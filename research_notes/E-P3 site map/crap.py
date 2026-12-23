"""CRAP (comp^2 * (1 - cov)^3 + comp, threshold 30) of the Python functions in this folder, from a coverage.py JSON
report (run pytest with --cov-branch --cov-report=json:FILE) and an AST decision count.

    python3 -I "research_notes/E-P3 site map/crap.py" FILE.json e3map.py loadmap.py ...

Complexity = 1 + if/for/while/except/with-items-free decision points: `if`, `elif`, `for`, `while`, `except`, boolean
operators (each extra operand), conditional expressions and comprehension `if`s. Coverage = the lower of the
function's line coverage and branch coverage (branches = coverage.py's arcs that start inside the function). Exit 1 if
a function is over 30.
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def complexity(fn: ast.AST) -> int:
    n = 1
    for node in ast.walk(fn):
        if isinstance(node, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.IfExp)):
            n += 1
        elif isinstance(node, ast.BoolOp):
            n += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            n += len(node.ifs)
    return n


def functions(src: str) -> list[tuple[str, int, int, int]]:
    """(qualified name, first body line, last line, complexity) of every def (nested defs inside methods included)."""
    out = []
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append((node.name, node.body[0].lineno, node.end_lineno, complexity(node)))
    return out


def crap(comp: int, cov: float) -> float:
    return comp * comp * (1 - cov) ** 3 + comp


def coverage_of(data: dict, first: int, last: int) -> float:
    """Lower of line and branch coverage over [first, last] in one file's coverage.py record (1.0 when it has neither)."""
    exe = set(data.get("executed_lines", []))
    miss = set(data.get("missing_lines", []))
    lines = [ln for ln in exe | miss if first <= ln <= last]
    line_cov = sum(ln in exe for ln in lines) / len(lines) if lines else 1.0
    ex_b = [b for b in data.get("executed_branches", []) if first <= b[0] <= last]
    mi_b = [b for b in data.get("missing_branches", []) if first <= b[0] <= last]
    tot = len(ex_b) + len(mi_b)
    br_cov = len(ex_b) / tot if tot else 1.0
    return min(line_cov, br_cov)


def report(cov_json: dict, files: list[str]) -> list[tuple[str, str, int, float, float]]:
    rows = []
    for f in files:
        rec = cov_json["files"].get(f) or cov_json["files"].get(str(HERE / f))
        if rec is None:
            raise SystemExit(f"{f}: not in the coverage report")
        for name, first, last, comp in functions((HERE / f).read_text()):
            c = coverage_of(rec, first, last)
            rows.append((f, name, comp, c, crap(comp, c)))
    return rows


def main(argv: list[str]) -> int:
    rows = report(json.loads(Path(argv[0]).read_text()), argv[1:])
    print("| File | Function | Complexity | Coverage | CRAP |\n|---|---|---|---|---|")
    for f, name, comp, c, cr in sorted(rows, key=lambda r: -r[4]):
        print(f"| {f} | {name} | {comp} | {c:.0%} | {cr:.1f} |")
    over = [r for r in rows if r[4] > 30]
    print(f"\nmax CRAP {max(r[4] for r in rows):.1f}; over 30: {len(over)}")
    return 1 if over else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
