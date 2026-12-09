"""CRAP for menu.py and build_menu.py: comp^2 * (1 - cov)^3 + comp per function (threshold 30), from pytest-cov line and branch data.

    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest --with coverage python crap_menu.py [test files...]

comp = 1 + decision points of the function body (if / elif / for / while / except / and / or / ternary / comprehension if / assert-free), cov = covered
(lines + branches) / (lines + branches) of the function, from coverage.py's JSON report. Prints every function, worst first; exit 1 if any is over 30.
"""
import ast, json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ["menu.py", "build_menu.py"]


def complexity(fn: ast.AST) -> int:
    n = 1
    for x in ast.walk(fn):
        if isinstance(x, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.IfExp, ast.comprehension)):
            n += 1 + (len(x.ifs) if isinstance(x, ast.comprehension) else 0)
        elif isinstance(x, ast.BoolOp):
            n += len(x.values) - 1
    return n


def functions(path: Path) -> dict[str, int]:
    tree = ast.parse(path.read_text())
    return {x.name: complexity(x) for x in ast.walk(tree) if isinstance(x, ast.FunctionDef)}


def main(tests: list[str]) -> int:
    out = HERE / ".crap_cov.json"
    subprocess.run([sys.executable, "-m", "coverage", "run", "--branch", "--data-file", str(HERE / ".coverage"), "--include", ",".join(str(HERE / f) for f in FILES),
                    "-m", "pytest", "-q", "-p", "no:cacheprovider", *(tests or [str(HERE / "test/test_menu.py")])], cwd=HERE, check=True)
    subprocess.run([sys.executable, "-m", "coverage", "json", "--data-file", str(HERE / ".coverage"), "-o", str(out)], cwd=HERE, check=True, capture_output=True)
    data = json.loads(out.read_text())
    rows = []
    for f in FILES:
        comp = functions(HERE / f)
        for key, d in data["files"].items():
            if Path(key).name != f:
                continue
            for name, fd in d["functions"].items():
                if not name:
                    continue
                s = fd["summary"]
                tot = s["num_statements"] + s["num_branches"]
                cov = (s["covered_lines"] + s["covered_branches"]) / tot if tot else 1.0
                c = comp[name.split(".")[-1]]
                rows.append((c * c * (1 - cov) ** 3 + c, name, c, cov, f))
    rows.sort(reverse=True)
    for crap, name, c, cov, f in rows:
        print(f"{crap:6.1f}  comp {c:2d}  cov {cov:6.1%}  {f}:{name}")
    out.unlink()
    (HERE / ".coverage").unlink()
    return int(rows[0][0] > 30)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
