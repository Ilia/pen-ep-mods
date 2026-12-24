"""build.build() with every collaborator replaced by a recorder: the order of the checks, what each one is given, what is
written where, and each refusal of the final comparison. The collaborators themselves are tested in test_build.py."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import body
import build
from build import Refuse

STOCK_BYTES = b"stock bytes"
SPEC_TEXT = '''name = "e-p1-fake"
body = "e0"
description = "a fake build"
base = "builds/base.json"
replaced = [1, 2]
[expect]
refs = 3
[link]
registry = true
[[unit]]
kind = "asm"
file = "a.S"
[[unit]]
kind = "c"
file = "b.c"
'''


class Rig:
    def __init__(self, monkeypatch, tmp_path, spec_text=SPEC_TEXT, drift=(), probe_error=None):
        self.calls = []
        self.root = tmp_path / "root"
        (self.root / "builds").mkdir(parents=True)
        (self.root / "firmware").mkdir()
        (self.root / "firmware" / "S.BIN").write_bytes(STOCK_BYTES)
        self.base = {"name": "base", "stock": "S.BIN", "stock_sha256": hashlib.sha256(STOCK_BYTES).hexdigest(), "ops": [{"o": "base"}]}
        (self.root / "builds/base.json").write_text(json.dumps(self.base))
        self.recipe = tmp_path / "r.toml"
        self.recipe.write_text(spec_text)
        self.scratch = tmp_path / "scratch"
        self.table = {"func": [{"name": "fw_x", "status": "camera"}]}
        self.lay = {"base": 0x6F000000, "region": {}}
        (tmp_path / "e0").mkdir()
        self.body = body.Body("e0", "E-0", "S.BIN", hashlib.sha256(STOCK_BYTES).hexdigest(), (0x6F000000, 0x6F100000), (0x60000000, 0x60100000), {}, tmp_path / "e0")
        self.new = [{"note": ".text at 1", "new": "aabb"}, {"note": ".data at 2", "new": "cc"}]
        self.sc = b"block0"
        self.v25c = b"v25block0"
        self.ops = [{"o": "final"}]
        self.sha = "f" * 64
        self.gen_dir = self.scratch / "gen"
        m = monkeypatch
        m.setattr(build, "ROOT", self.root)
        m.setattr(build, "body_of", self.rec("body_of", self.body))
        m.setattr(body.Body, "table", self.rec("table", self.table))
        m.setattr(body.Body, "layout", self.rec("layout", self.lay))
        m.setattr(build.gen_fw, "validate", self.rec("gen_fw.validate", None))
        m.setattr(build.gen_fw, "table_hash", lambda t: "HASH")
        m.setattr(build.gen_fw, "check_stock", self.rec("check_stock", list(drift)))
        m.setattr(build.gen_ld, "select", self.rec("select", self.lay))
        m.setattr(build, "check_sites", self.rec("check_sites", None))
        m.setattr(build, "check_needs", self.rec("check_needs", None))
        m.setattr(build, "body_ops", self.rec("body_ops", [{"o": "named"}]))
        m.setattr(build, "check_env", self.rec("check_env", None))
        m.setattr(build, "generate", self.rec("generate", None))
        m.setattr(build, "unit_files", self.rec("unit_files", [("asm", Path("A")), ("c", Path("B"))]))
        m.setattr(build, "compile_unit", self.rec("compile_unit", None, ret=lambda *a: Path(f"obj{a[0]}")))
        m.setattr(build, "link", self.rec("link", Path("the.elf")))
        m.setattr(build, "unpack", lambda b: self.calls.append(("unpack", b)) or [[SimpleNamespace(code=self.sc)]])
        m.setattr(build, "used_rows", self.rec("used_rows", {"fw_x"}))
        m.setattr(build, "check_probe", self.rec("check_probe", None))
        m.setattr(build.elf_ops, "to_ops", self.rec("to_ops", self.new))
        m.setattr(build, "check_ops", self.rec("check_ops", None))
        m.setattr(build, "check_base", self.rec("check_base", self.v25c))
        m.setattr(build, "check_refs", self.rec("check_refs", None))
        m.setattr(build, "check_hook", self.rec("check_hook", None))
        m.setattr(build, "assemble", self.rec("assemble", [{"o": "assembled"}]))
        m.setattr(build, "merged", self.rec("merged", self.ops))
        m.setattr(build, "prove", self.rec("prove", self.sha))
        m.setattr(build, "stack_report", self.rec("stack_report", {"f": 4}))
        self.elf_bytes = None
        if probe_error:
            m.setattr(build, "check_probe", lambda *a: (_ for _ in ()).throw(Refuse(probe_error)))

    def rec(self, name, value, ret=None):
        def f(*a, **k):
            self.calls.append((name, a, k))
            return ret(*a) if ret else value
        return f

    def names(self):
        return [c[0] for c in self.calls]

    def call(self, name):
        return next(c for c in self.calls if c[0] == name)


@pytest.fixture
def rig(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path)
    (tmp_path / "the.elf").write_bytes(b"ELF")
    monkeypatch.setattr(build, "link", r.rec("link", tmp_path / "the.elf"))
    return r


def test_the_steps_run_in_order_with_what_each_one_needs(rig):
    rep = build.build(rig.recipe, rig.scratch)
    n = rig.names()
    order = ["body_of", "table", "gen_fw.validate", "layout", "select", "check_env", "generate", "unit_files", "compile_unit", "compile_unit", "link",
             "unpack", "check_stock", "check_sites", "used_rows", "check_probe", "to_ops", "check_ops", "check_base", "check_refs", "check_hook",
             "body_ops", "assemble", "merged", "check_needs", "prove", "stack_report"]
    assert n == order
    spec = build.tomllib.loads(SPEC_TEXT)
    assert rig.call("check_env")[1] == (build.tomllib.loads((build.HERE / "VERSIONS").read_text()), "e0", rig.table, rig.scratch)
    assert rig.call("generate")[1] == (spec, rig.body, rig.lay, rig.table, rig.scratch / "gen")
    assert rig.call("gen_fw.validate")[1] == (rig.table, rig.body) and rig.call("select")[1] == (rig.lay, {"registry": True})
    assert rig.call("unit_files")[1] == (spec, rig.scratch / "gen")
    assert [c[1][:2] for c in rig.calls if c[0] == "compile_unit"] == [(0, "asm"), (1, "c")]
    assert rig.call("compile_unit")[1][2:] == (Path("A"), spec, build.tomllib.loads((build.HERE / "VERSIONS").read_text()), rig.scratch / "gen", rig.scratch / "obj")
    assert rig.call("link")[1] == ([Path("obj0"), Path("obj1")], rig.scratch / "gen", rig.scratch)
    assert rig.call("unpack")[1] == STOCK_BYTES
    assert rig.call("check_stock")[1] == (rig.table, rig.sc, 0x6F000000)
    assert rig.call("check_sites")[1] == (rig.lay, rig.sc) and rig.call("body_ops")[1] == (spec, rig.lay)
    assert rig.call("check_needs")[1] == (rig.lay, rig.new, rig.ops)
    assert rig.call("used_rows")[1] == (rig.scratch.parent / "the.elf",)
    assert rig.call("check_probe")[1] == (rig.table, False, {"fw_x"})
    assert rig.call("to_ops")[1] == (b"ELF", rig.sc, 0x6F000000)
    assert rig.call("check_ops")[1] == (rig.new, rig.lay)
    assert rig.call("check_base")[1] == (spec, rig.base, STOCK_BYTES, rig.lay, rig.sc)
    assert rig.call("check_refs")[1] == (spec, rig.v25c, rig.lay)
    assert rig.call("check_hook")[1] == (rig.lay, rig.new)
    assert rig.call("assemble")[1] == (spec, rig.base, [{"o": "named"}, *rig.new])
    assert rig.call("merged")[1] == (spec, rig.base, [{"o": "assembled"}])
    assert rig.call("prove")[1] == (STOCK_BYTES, rig.ops)
    assert rig.call("stack_report")[1] == (rig.scratch / "obj",)
    assert rep == {"sha256": rig.sha, "ops": 1, "new": [(".text at 1", 2), (".data at 2", 1)], "stack": {"f": 4}, "api_table": "HASH"}


def test_the_scratch_has_gen_and_obj_and_the_spec_but_builds_is_untouched_without_a_write_mode(rig):
    build.build(rig.recipe, rig.scratch)
    assert (rig.scratch / "gen").is_dir() and (rig.scratch / "obj").is_dir()
    out = json.loads((rig.scratch / "e-p1-fake.json").read_text())
    assert out == {"name": "e-p1-fake", "description": "a fake build", "stock": "S.BIN", "stock_sha256": rig.base["stock_sha256"], "ops": rig.ops}
    assert list((rig.root / "builds").iterdir()) == [rig.root / "builds/base.json"]


@pytest.mark.parametrize("mode, pinned", [("plain", False), ("pin", True)])
def test_a_write_mode_writes_builds_name_json_pinned_only_for_pin(rig, mode, pinned):
    build.build(rig.recipe, rig.scratch, mode)
    out = json.loads((rig.root / "builds/e-p1-fake.json").read_text())
    assert out["ops"] == rig.ops and out["name"] == "e-p1-fake"
    assert ("sha256" in out) is pinned and (out.get("sha256") == rig.sha if pinned else True)
    assert list(out)[:4] == ["name", "description", "stock", "stock_sha256"]


def test_nothing_is_written_when_a_check_refuses(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, probe_error="boom")
    (tmp_path / "the.elf").write_bytes(b"ELF")
    monkeypatch.setattr(build, "link", r.rec("link", tmp_path / "the.elf"))
    with pytest.raises(Refuse, match="boom"):
        build.build(r.recipe, r.scratch, "pin")
    assert not (r.root / "builds/e-p1-fake.json").exists() and not (r.scratch / "e-p1-fake.json").exists()


def test_the_wrong_stock_file_is_refused_before_anything_reads_it(rig):
    (rig.root / "firmware" / "S.BIN").write_bytes(b"other")
    with pytest.raises(Refuse, match="firmware/S.BIN is not the stock file of body e0"):
        build.build(rig.recipe, rig.scratch)
    assert "unpack" not in rig.names()


def test_a_table_that_drifted_from_stock_is_refused_with_every_line(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, drift=["f: 1 callers, table says 2", "g: bad"])
    (tmp_path / "the.elf").write_bytes(b"ELF")
    monkeypatch.setattr(build, "link", r.rec("link", tmp_path / "the.elf"))
    with pytest.raises(Refuse) as e:
        build.build(r.recipe, r.scratch)
    assert str(e.value) == "e0 fw_api.toml no longer matches stock block 0:\n  f: 1 callers, table says 2\n  g: bad"
    assert "check_probe" not in r.names()


def test_diagnostic_recipes_tell_check_probe_so(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, spec_text="diagnostic = true\n" + SPEC_TEXT)
    (tmp_path / "the.elf").write_bytes(b"ELF")
    monkeypatch.setattr(build, "link", r.rec("link", tmp_path / "the.elf"))
    build.build(r.recipe, r.scratch)
    assert r.call("check_probe")[1][1] is True


@pytest.mark.parametrize("expect, msg", [
    ('sha256 = "00"', "the build is " + "f" * 64 + ", the recipe expects 00"),
    ("ops = 7", "1 ops, the recipe expects 7"),
])
def test_an_expectation_that_does_not_hold_is_refused_and_writes_nothing(monkeypatch, tmp_path, expect, msg):
    r = Rig(monkeypatch, tmp_path, spec_text=SPEC_TEXT.replace("[expect]\n", f"[expect]\n{expect}\n"))
    (tmp_path / "the.elf").write_bytes(b"ELF")
    monkeypatch.setattr(build, "link", r.rec("link", tmp_path / "the.elf"))
    with pytest.raises(Refuse) as e:
        build.build(r.recipe, r.scratch, "pin")
    assert str(e.value) == msg
    assert not (r.scratch / "e-p1-fake.json").exists() and not (r.root / "builds/e-p1-fake.json").exists()


def test_expectations_that_hold_pass(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, spec_text=SPEC_TEXT.replace("[expect]\n", f'[expect]\nsha256 = "{"f" * 64}"\nops = 1\n'))
    (tmp_path / "the.elf").write_bytes(b"ELF")
    monkeypatch.setattr(build, "link", r.rec("link", tmp_path / "the.elf"))
    assert build.build(r.recipe, r.scratch)["ops"] == 1


def test_a_recipe_without_link_selects_with_an_empty_link_table(monkeypatch, tmp_path):
    r = Rig(monkeypatch, tmp_path, spec_text=SPEC_TEXT.replace("[link]\nregistry = true\n", ""))
    (tmp_path / "the.elf").write_bytes(b"ELF")
    monkeypatch.setattr(build, "link", r.rec("link", tmp_path / "the.elf"))
    build.build(r.recipe, r.scratch)
    assert r.call("select")[1] == (r.lay, {})


def test_the_digit_of_the_caller_reaches_every_compile(rig):
    build.build(rig.recipe, rig.scratch, digit=7)
    assert [c[1][3]["define"] for c in rig.calls if c[0] == "compile_unit"] == [{"SDK_DIGIT": 7}] * 2
