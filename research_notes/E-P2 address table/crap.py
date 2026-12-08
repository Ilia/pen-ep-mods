"""CRAP = comp^2 * (1 - cov)^3 + comp per function (threshold 30), from a coverage.py JSON report.

    coverage run --data-file=/tmp/cov.dat -m pytest . ; coverage json --data-file=/tmp/cov.dat -o /tmp/cov.json
    python3 -I crap.py /tmp/cov.json addrmap.py gen_table.py
"""
import ast, json, sys


def complexity(fn: ast.AST) -> int:
    n = 1
    for x in ast.walk(fn):
        if isinstance(x, (ast.If, ast.IfExp, ast.For, ast.While, ast.ExceptHandler, ast.comprehension)):
            n += 1 + (len(x.ifs) if isinstance(x, ast.comprehension) else 0)
        elif isinstance(x, ast.BoolOp):
            n += len(x.values) - 1
    return n


def crap(path: str, executed: set[int], missing: set[int]) -> list[tuple[str, int, float, float]]:
    out = []
    for fn in ast.walk(ast.parse(open(path).read())):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            lines = {x.lineno for x in ast.walk(fn) if isinstance(x, ast.stmt) and x is not fn} & (executed | missing)
            cov = len(lines & executed) / len(lines) if lines else 1.0
            c = complexity(fn)
            out.append((fn.name, c, cov, c * c * (1 - cov) ** 3 + c))
    return out


if __name__ == "__main__":
    rep = json.load(open(sys.argv[1]))
    for path in sys.argv[2:]:
        f = next(v for k, v in rep["files"].items() if k.endswith(path))
        for name, c, cov, k in sorted(crap(path, set(f["executed_lines"]), set(f["missing_lines"])), key=lambda r: -r[3]):
            print(f"{path:14} {name:22} comp {c:3}  cov {cov:5.0%}  CRAP {k:7.1f}{'  OVER 30' if k > 30 else ''}")
