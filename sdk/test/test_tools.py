"""sdk/tools/cmut.py (C mutant generator) and sdk/tools/crap.py (CRAP from gcov): the parts that need no compiler."""
import sys
from pathlib import Path

import pytest

from conftest import SDK

sys.path.insert(0, str(SDK / "tools"))
import cmut
import crap


def apply(src, m):
    s, e, rep, _ = m
    return src[:s] + rep + src[e:]


def mutated(src, **k):
    return sorted(apply(src, m) for m in cmut.mutants(src, **k))


# ---- cmut's oracle (#164) --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("needs, rc", [(100, 0), (101, 1)])
def test_cmut_judges_with_the_full_cycles_and_refuses_a_suite_that_kills_the_unchanged_file(monkeypatch, tmp_path, capsys, needs, rc):
    """a fake simulator: hangs (5) below `needs` cycles, fails (101) when the file is not the original"""
    (tmp_path / "f.c").write_text("int f(int a)\n{\n\treturn a + 1 < 3;\n}\n")
    monkeypatch.setattr(cmut, "SDK", tmp_path)
    monkeypatch.setattr(cmut.os, "nice", lambda n: 0)
    monkeypatch.setitem(cmut.run_all.SUITES, "fake", {"units": [], "link": {}, "cycles": 100})
    monkeypatch.setattr(cmut.simrun, "prepare", lambda *a: {})

    def sim(p, name, swap=None, cycles=0, work=None):
        if swap is None:
            return 0                                    # the suite on its own passes
        return 5 if cycles < needs else 101 if swap[1].read_text() != (tmp_path / "f.c").read_text() else 0
    monkeypatch.setattr(cmut.simrun, "run_prepared", sim)
    assert cmut.main("fake", "f.c", tmp_path / "s", 2, None) == rc
    out = capsys.readouterr().out
    if rc == 0:
        n = len(list(cmut.mutants((tmp_path / "f.c").read_text())))
        assert f"{n} mutants, 0 invalid, {n} valid, {n} killed (100.0%)" in out
    else:
        assert "the unchanged f.c does not survive fake" in out and "killed" not in out


# ---- cmut ---------------------------------------------------------------------------------------------------------------

def test_code_mask_blanks_comments_strings_and_chars_keeping_the_length():
    t = 'a = "x<y"; /* 1 < 2 */ b = \'<\'; // keep\nc = "q\\"<";'
    m = cmut.code_mask(t)
    assert len(m) == len(t) and "<" not in m and m.startswith("a =") and "// keep" in m and m.rstrip().endswith(";")
    assert cmut.code_mask('x = "a/*b*/c";') == 'x = ' + " " * 9 + ";"


def test_comparison_operators_flip_but_shifts_and_arrows_are_not_comparisons():
    assert "if (a <= b) x;\n" in {apply("if (a < b) x;\n", m) for m in cmut.mutants("if (a < b) x;\n")}
    got = {m[3] for m in cmut.mutants("if (a < b) x;\n")}
    assert "'(?<![<>])<(?![<=])' -> '<='" in got
    for src, rx in (("a = b << 2;\n", "'(?<![<>])<(?![<=])'"), ("p->q = 1;\n", "'(?<![->])>(?![>=])'"), ("a = b >> 2;\n", "'(?<![->])>(?![>=])'")):
        assert not any(w.startswith(rx) for _, _, _, w in cmut.mutants(src)), src
    assert any(w.startswith("'(?<![<>=!-])<=(?!=)'") for *_, w in cmut.mutants("if (a <= b) x;\n"))
    assert any(w.startswith("'(?<![<>=!-])>=(?!=)'") for *_, w in cmut.mutants("if (a >= b) x;\n"))


def test_each_rule_produces_its_replacement():
    cases = {"if (a == b) x;\n": "if (a != b) x;\n", "if (a != b) x;\n": "if (a == b) x;\n", "if (a && b) x;\n": "if (a || b) x;\n",
             "if (a || b) x;\n": "if (a && b) x;\n", "x = a | b;\n": "x = a & b;\n", "x = a & b;\n": "x = a | b;\n", "x = a + b;\n": "x = a - b;\n",
             "x = a - b;\n": "x = a + b;\n", "x = a >> b;\n": "x = a << b;\n", "x = a << b;\n": "x = a >> b;\n", "x = a * b;\n": "x = a + b;\n",
             "x += b;\n": "x -= b;\n", "if (!a) x;\n": "if (a) x;\n", "i++;\n": "i--;\n"}
    for src, want in cases.items():
        assert want in {apply(src, m) for m in cmut.mutants(src)}, src


def test_logical_or_is_not_also_mutated_as_a_bitwise_or_and_ne_is_not_a_not():
    assert not any("(?<![|])" in w for *_, w in cmut.mutants("if (a || b) x;\n"))
    assert not any(w.startswith("'(?<![\\\\w])!(?!=)'") for *_, w in cmut.mutants("if (a != b) x;\n"))


def test_numbers_get_their_successor_and_their_low_bit_flipped_and_keep_their_form():
    mut = lambda src: {apply(src, m) for m in cmut.mutants(src)}
    assert mut("x = 5;\n") == {"x = 6;\n", "x = 4;\n"}
    assert mut("x = 0x10u;\n") == {"x = 0x11u;\n"}                 # 0x10 + 1 and 0x10 ^ 1 coincide
    assert mut("x = 0;\n") == {"x = 1;\n"}
    assert mut("x = 1;\n") == {"x = 2;\n", "x = 0;\n"}
    assert mut("x = 2;\n") == {"x = 3;\n"}
    assert mut("x = 0x7;\n") == {"x = 0x8;\n", "x = 0x6;\n"}


def test_define_of_one_is_left_alone_and_includes_comments_and_blank_lines_are_skipped():
    assert list(cmut.mutants("#define ON 1\n")) == []
    assert list(cmut.mutants('#include "a<b>.h"\n')) == []
    assert list(cmut.mutants("/* a < b */\n\n   \n")) == []
    assert [m[3] for m in cmut.mutants("#define N 7\n")] != []


def test_statement_deletion_for_assignments_only():
    src = "void f(void)\n{\n\tx = 1;\n\tp->q += 2;\n\ti++;\n\tunsigned y = 3;\n\treturn z;\n\tfor (;;)\n\t\tg();\n}\n"
    dels = [apply(src, m) for m in cmut.mutants(src) if m[3] == "statement deleted"]
    assert len(dels) == 3
    assert sorted(d.splitlines()[i] for d in dels for i in (2, 3, 4) if d.splitlines()[i] == "\t;") == ["\t;", "\t;", "\t;"]
    assert all(src.count("\n") == d.count("\n") for d in dels)
    assert {m[2] for m in cmut.mutants(src) if m[3] == "statement deleted"} == {";"}


def test_first_limits_mutation_to_the_lines_from_the_one_that_contains_it():
    src = "a = 1;\nb = 2;\nc = 3;\n"
    assert {m[0] for m in cmut.mutants(src, first="b = 2")} and min(m[0] for m in cmut.mutants(src, first="b = 2")) >= src.index("b = 2")
    assert min(m[0] for m in cmut.mutants(src)) == src.index("1")


# ---- crap ---------------------------------------------------------------------------------------------------------------

C = """static int f(int a)
{
	if (a && b)
		return 1;
	for (;;)
		while (c)
			x = y ? 1 : 2;
	switch (a) {
	case 1:
		break;
	}
	return 0;   /* if while case */
}

void g(void)
{
}
"""


def test_functions_found_with_complexity_and_lines():
    fs = crap.functions(C)
    assert [(n, a, b) for n, a, b, _ in fs] == [("f", 1, 13), ("g", 15, 17)]
    assert fs[0][3] == 1 + 6 and fs[1][3] == 1            # if, &&, for, while, ?, case ... (string and comment tokens do not count)


def test_a_call_expression_or_declaration_is_not_a_function():
    assert crap.functions("int x;\nvoid f(void);\nint a = g(1);\n") == []


def row(cov, comp=3):
    return crap.row("x.c", ("f", 1, 4, comp), cov)


def test_crap_formula_and_the_lower_of_line_and_branch_coverage():
    cov = {1: (1, []), 2: (1, [1, 0]), 3: (0, []), 4: (-1, [])}
    name, comp, lines, br, c = row(cov)
    assert (name, comp) == ("f", 3) and lines == pytest.approx(2 / 3) and br == 0.5
    assert c == pytest.approx(9 * 0.5 ** 3 + 3)
    full = {1: (1, []), 2: (3, [2, 1])}
    assert row(full)[4] == 3
    assert row({}, 5)[4] == 30                             # no gcov data at all: nothing ran (comp^2 + comp)
    assert row({9: (1, [])}, 5)[4] == 5                    # data for the file, none for this function (macros only): nothing to cover
    none = {1: (0, [0, 0])}
    assert row(none, 4)[4] == pytest.approx(16 + 4)


def test_gcov_lines_parse(tmp_path):
    (tmp_path / "a.o").write_text("")
    (tmp_path / "a.c.gcov").write_text("        -:    0:Source:a.c\n        -:    1:/* c */\n        4:    2:int f(void)\n"
                                       "branch  0 taken 3\nbranch  1 never executed\n    #####:    3:  x;\n       2*:    4:  y;\n"
                                       "    =====:    5:  z;\n")
    import subprocess
    orig = subprocess.run
    try:
        subprocess.run = lambda *a, **k: None
        got = crap.gcov_lines(tmp_path / "a.o", "a")
    finally:
        subprocess.run = orig
    assert got[1] == (-1, []) and got[2] == (4, [3, 0]) and got[3] == (0, []) and got[4] == (2, []) and got[5] == (0, [])
    assert crap.gcov_lines(tmp_path / "a.o", "missing") == {}


# ---- the drivers, on the host suites (no cross compiler needed) ----------------------------------------------------------------

def test_cmut_main_scores_the_runtime_library_against_its_host_suite(tmp_path, capsys):
    assert cmut.main("h_rt", "rt/rt.c", tmp_path / "s", 4, None) == 0
    out = capsys.readouterr().out
    import re
    m = re.match(r"rt/rt.c \(h_rt\): (\d+) mutants, (\d+) invalid, (\d+) valid, (\d+) killed \((\d+\.\d)%\)\n", out)
    assert m and int(m[1]) > 10 and int(m[3]) == int(m[1]) - int(m[2]) and int(m[4]) >= 0.9 * int(m[3])
    assert out.count("survivor line") == int(m[3]) - int(m[4])
    assert not (tmp_path / "s").exists()                        # the scratch is removed at the end


def test_cmut_main_refuses_a_suite_that_fails_unmutated(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cmut.hostrun, "run_prepared", lambda *a, **k: [1])
    assert cmut.main("h_rt", "rt/rt.c", tmp_path / "s", 1, None) == 1
    assert capsys.readouterr().out == "the unmutated suite h_rt does not pass\n"


def test_cmut_run_one_reports_a_survivor_with_its_line(tmp_path, monkeypatch):
    monkeypatch.setattr(cmut.hostrun, "run_prepared", lambda *a, **k: [0])
    src = "int f(void)\n{\n\treturn 1 + 2;\n}\n"
    st, line, what, text = cmut.run_one((0, (src.index("+"), src.index("+") + 1, "-", "w"), src, {"h_rt": {}}, "rt/rt.c", tmp_path))
    assert (st, line, what, text) == ("SURVIVED", 3, "w", "return 1 + 2;")
    monkeypatch.setattr(cmut.hostrun, "run_prepared", lambda *a, **k: [0, 1])
    assert cmut.run_one((1, (0, 3, "x", "w"), src, {"h_rt": {}}, "rt/rt.c", tmp_path))[0] == "killed"
    def refuse(*a, **k):
        raise cmut.Refuse("does not compile")
    monkeypatch.setattr(cmut.hostrun, "run_prepared", refuse)
    assert cmut.run_one((2, (0, 3, "x", "w"), src, {"h_rt": {}}, "rt/rt.c", tmp_path))[0] == "invalid"
    assert not (tmp_path / "m0").exists() and not (tmp_path / "m2").exists()


def test_crap_main_over_all_host_suites_reports_every_function_and_passes(tmp_path, capsys):
    import hostrun, run_all
    for name, h in run_all.HOST.items():
        p = hostrun.prepare(tmp_path / name.replace("@", "_"), h["units"], h.get("defines"), rename=h.get("rename", False), code=h.get("code", "e068"))
        assert hostrun.run_prepared(p, h["scen"]) == [0] * len(list(h["scen"]))
    assert crap.main(tmp_path) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0].split() == ["function", "comp", "lines", "branch", "CRAP"]
    assert "ov.c:ov_tick" in out and "OVER 30" not in out and out.splitlines()[-1].startswith("max CRAP ")


def test_crap_main_flags_a_function_nobody_ran(tmp_path, capsys):
    assert crap.main(tmp_path) == 1                         # no coverage data at all: every function is at 0 %
    out = capsys.readouterr().out
    assert "OVER 30" in out and out.splitlines()[-1].startswith("max CRAP ")


def test_a_host_scenario_that_hangs_is_reported_as_exit_124(tmp_path):
    import hostrun, subprocess
    (tmp_path / "h.c").write_text("int main(void) { for (;;); }\n")
    subprocess.run(["cc", str(tmp_path / "h.c"), "-o", str(tmp_path / "h")], check=True)
    orig = subprocess.run
    subprocess.run = lambda cmd, **k: orig(cmd, **{**k, "timeout": 1})
    try:
        assert hostrun.run_exe(tmp_path / "h", 0, tmp_path) == 124
    finally:
        subprocess.run = orig
    assert hostrun.run_exe(Path("/usr/bin/true"), 0, tmp_path) == 0
