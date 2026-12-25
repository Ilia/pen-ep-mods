"""CRAP = comp^2 * (1 - cov)^3 + comp per Python function (threshold 30), from coverage.py line + branch data (#164, 2.7 release run).

    cd <project dir> && uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest --with coverage [--with pillow] \
        python -I "<repo>/research_notes/E-P1 2.7 mutation/pycrap.py" <source.py,...> <pytest args...>

The generalised research_notes/E-P1 menu contract/crap_menu.py: comp = 1 + if / elif / for / while / except / ternary / comprehension
(+ its ifs) / extra and-or operands of the function body (nested functions counted in their parent too: an approximation that can only
raise it); cov = (covered lines + covered branches) / (lines + branches) of the function. Prints every function, worst first; exit 1
if any is over 30 or a test failed.
"""
import ast, json, subprocess, sys, tempfile
from pathlib import Path


def complexity(fn: ast.AST) -> int:
    n = 1
    for x in ast.walk(fn):
        if isinstance(x, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.IfExp, ast.comprehension)):
            n += 1 + (len(x.ifs) if isinstance(x, ast.comprehension) else 0)
        elif isinstance(x, ast.BoolOp):
            n += len(x.values) - 1
    return n


def functions(src: str) -> dict[str, int]:
    """qualified name (Class.method, outer.inner as coverage.py writes them) -> complexity"""
    out = {}

    def walk(node, prefix):
        for x in ast.iter_child_nodes(node):
            if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out[prefix + x.name] = complexity(x)
                walk(x, prefix + x.name + ".")
            elif isinstance(x, ast.ClassDef):
                walk(x, prefix + x.name + ".")
            else:
                walk(x, prefix)
    walk(ast.parse(src), "")
    return out


def crap(comp: int, cov: float) -> float:
    return comp * comp * (1 - cov) ** 3 + comp


def rows(data: dict, sources: dict[str, str]) -> list[tuple[float, str, int, float]]:
    """(CRAP, file:function, comp, cov) from a coverage.py JSON report, worst first"""
    out = []
    for key, d in data["files"].items():
        name = Path(key).name
        if name not in sources:
            continue
        comp = functions(sources[name])
        for fn, fd in d["functions"].items():
            if not fn or fn not in comp:
                continue
            s = fd["summary"]
            tot = s["num_statements"] + s["num_branches"]
            cov = (s["covered_lines"] + s["covered_branches"]) / tot if tot else 1.0
            out.append((crap(comp[fn], cov), f"{name}:{fn}", comp[fn], cov))
    return sorted(out, reverse=True)


def main(files: list[str], tests: list[str]) -> int:
    here = Path.cwd()
    with tempfile.TemporaryDirectory() as d:
        cov, js = Path(d) / ".coverage", Path(d) / "cov.json"
        tests_rc = subprocess.run([sys.executable, "-m", "coverage", "run", "--branch", "--data-file", str(cov), "--include", ",".join(str(here / f) for f in files),
                        "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests], cwd=here).returncode
        subprocess.run([sys.executable, "-m", "coverage", "json", "--data-file", str(cov), "-o", str(js)], cwd=here, check=True, capture_output=True)
        res = rows(json.loads(js.read_text()), {Path(f).name: (here / f).read_text() for f in files})
    for c, name, comp, cv in res:
        print(f"{c:6.1f}  comp {comp:2d}  cov {cv:6.1%}  {name}{'  OVER 30' if c > 30 else ''}")
    if tests_rc:
        print(f"the tests failed (pytest exit code {tests_rc})")
    return int(tests_rc != 0 or bool(res) and res[0][0] > 30)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1].split(","), sys.argv[2:]))
