"""pycrap.py: complexity count, qualified names, the formula and the report reading.   python3 -m pytest test_pycrap.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pycrap

SRC = '''
def flat():
    return 1

def busy(a, b):
    if a and b or a:
        for x in range(3):
            while x:
                x -= 1
    try:
        pass
    except ValueError:
        pass
    return [y for y in a if y if b], (1 if a else 2)

class K:
    def m(self):
        def inner():
            if self:
                return 1
        return inner
'''


def test_complexity_counts_every_decision():
    f = pycrap.functions(SRC)
    # busy: 1 + if + 2 extra bool operands (a and b, ... or a) + for + while + except + comprehension (1 + 2 ifs) + ternary = 11
    assert f == {"flat": 1, "busy": 11, "K.m": 2, "K.m.inner": 2}


def test_formula_at_the_ends_and_between():
    assert pycrap.crap(5, 1.0) == 5 and pycrap.crap(5, 0.0) == 30 and pycrap.crap(4, 0.5) == 4 * 4 * 0.125 + 4


def test_rows_read_coverage_json_worst_first_and_skip_other_files():
    data = {"files": {
        "/x/a.py": {"functions": {
            "": {"summary": {"num_statements": 3, "num_branches": 0, "covered_lines": 3, "covered_branches": 0}},
            "flat": {"summary": {"num_statements": 1, "num_branches": 0, "covered_lines": 1, "covered_branches": 0}},
            "busy": {"summary": {"num_statements": 6, "num_branches": 4, "covered_lines": 3, "covered_branches": 2}},
            "K.m": {"summary": {"num_statements": 0, "num_branches": 0, "covered_lines": 0, "covered_branches": 0}},
            "gone": {"summary": {"num_statements": 1, "num_branches": 0, "covered_lines": 0, "covered_branches": 0}}}},
        "/x/other.py": {"functions": {"flat": {"summary": {"num_statements": 1, "num_branches": 0, "covered_lines": 0, "covered_branches": 0}}}}}}
    r = pycrap.rows(data, {"a.py": SRC})
    assert [n for _, n, _, _ in r] == ["a.py:busy", "a.py:K.m", "a.py:flat"]
    assert r[0] == (11 * 11 * 0.5 ** 3 + 11, "a.py:busy", 11, 0.5) and r[1][3] == 1.0 and r[2] == (1.0, "a.py:flat", 1, 1.0)


def test_main_exits_1_when_a_test_fails_and_0_when_all_pass(tmp_path, monkeypatch, capsys):
    import pytest
    pytest.importorskip("coverage")
    monkeypatch.chdir(tmp_path)
    (tmp_path / "m164.py").write_text("def f(a):\n    return 1 if a else 2\n")
    for body, rc in (("m164.f(1) == 1 and m164.f(0) == 2", 0), ("m164.f(1) == 3", 1)):
        (tmp_path / "test_m164.py").write_text(f"import sys\nsys.path.insert(0, {str(tmp_path)!r})\nimport m164\ndef test_f():\n    assert {body}\n")
        assert pycrap.main(["m164.py"], ["test_m164.py"]) == rc
        assert ("the tests failed" in capsys.readouterr().out) == bool(rc)
