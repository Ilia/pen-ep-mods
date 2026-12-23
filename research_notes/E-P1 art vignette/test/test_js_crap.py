"""js_crap.py on a synthetic V8 block-coverage report: own characters only, best of the runs, the complexity tokens."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import js_crap as jc

SRC = "function f(a){ if (a && b) { x(); } else { y(); } const g = () => a ?? 1; return a ? 1 : 2; }\n"


def report(tmp, name, ranges):
    d = tmp / name
    d.mkdir()
    (d / "c.json").write_text(json.dumps({"result": [{"url": "file:///x/m.mjs", "functions": ranges},
                                                     {"url": "file:///x/other.mjs", "functions": [{"functionName": "z", "ranges": [{"startOffset": 0, "endOffset": 5, "count": 1}]}]}]}))
    return str(d)


def test_coverage_is_the_best_of_the_runs_and_nested_functions_are_their_own(tmp_path):
    lo, hi = 0, len(SRC) - 1
    g0 = SRC.index("() =>")
    g1 = SRC.index(";", g0)
    els = SRC.index("{ y(); }"), SRC.index("{ y(); }") + 8
    module = {"functionName": "", "ranges": [{"startOffset": 0, "endOffset": len(SRC), "count": 1}]}
    f = lambda els_count: {"functionName": "f", "ranges": [{"startOffset": lo, "endOffset": hi, "count": 1},
                                                          {"startOffset": els[0], "endOffset": els[1], "count": els_count}]}
    g = {"functionName": "g", "ranges": [{"startOffset": g0, "endOffset": g1, "count": 0}]}
    one = report(tmp_path, "one", [module, f(0), g])
    best, funcs = jc.counts(SRC, [one], "m.mjs")
    rows = {n: (c, cov) for n, c, cov, _ in jc.crap(SRC, best, funcs)}
    own = [i for i in range(lo, hi) if not SRC[i].isspace() and not g0 <= i < g1]
    missed = sum(1 for i in own if els[0] <= i < els[1])
    assert rows["f"] == (4, (len(own) - missed) / len(own))           # 1 + if, &&, ternary ?; the ?? is g's
    assert rows["g"] == (2, 0.0)
    two = report(tmp_path, "two", [module, f(3), g])
    best, funcs = jc.counts(SRC, [one, two], "m.mjs")
    rows = {n: (c, cov, k) for n, c, cov, k in jc.crap(SRC, best, funcs)}
    assert rows["f"][1] == 1.0 and rows["f"][2] == 4.0 and rows["g"][2] == 2 * 2 + 2


def test_optional_chaining_is_not_a_branch():
    assert jc.TOKENS.findall("a?.b; c ?? d; e ? f : g; h || i; j &&= k; case 1: while (x) for (;;) try {} catch {}") == \
        ["??", "?", "||", "&&=", "case", "while", "for", "catch"]
