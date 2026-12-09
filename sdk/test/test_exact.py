"""Exact wording and boundaries: every refusal message verbatim, every default of a missing key, every edge of a range, and
a golden copy of each generated file (what the compiler, linker and simulator are given). UPDATE_GOLDEN=1 rewrites the
golden files after a deliberate change; read the diff before committing it."""
import copy
import os
import re
from pathlib import Path

import pytest

import build
import gen_fw
import gen_ld
from build import BASE, Refuse
from conftest import REPO, SDK, needs_stock
from test_build import LAY, op
from test_gen_fw import TABLE, row, with_row

GOLDEN = Path(__file__).resolve().parent / "golden"


def refused(exc, fn, *a, **k) -> str:
    with pytest.raises(exc) as e:
        fn(*a, **k)
    return str(e.value)


# ---- golden copies of the generated files ---------------------------------------------------------------------------------

def check_golden(name: str, text: str) -> None:
    f = GOLDEN / name
    if os.environ.get("UPDATE_GOLDEN"):
        GOLDEN.mkdir(exist_ok=True)
        f.write_text(text)
    assert text == f.read_text(), f"{name} differs from its golden copy (UPDATE_GOLDEN=1 to accept)"


@pytest.mark.parametrize("name", sorted(gen_fw.outputs(TABLE)))
def test_golden_synthetic_table(name):
    check_golden(f"synthetic_{name}", gen_fw.outputs(TABLE)[name])


@pytest.mark.parametrize("name", sorted(gen_fw.outputs(TABLE)))
def test_golden_real_table(name):
    check_golden(f"real_{name}", gen_fw.outputs(gen_fw.load(SDK / "fw_api.toml"))[name])


LINKS = {"plain": {}, "sdk0": {"registry": True, "owner": "s0_tick", "text_budget": 0xA00},
         "ov": {"registry": True, "owner": "ov_tick", "post": "ov_post", "text_budget": 0xC00, "data_budget": 0x10,
                "fixed": [{"symbol": "_ov_tick", "addr": 0x6F334200}]}}


@pytest.mark.parametrize("name", sorted(LINKS))
def test_golden_link_scripts(name):
    lay = gen_ld.load(SDK / "layout.toml")
    check_golden(f"sdk_{name}.ld", gen_ld.render(lay, LINKS[name]))
    check_golden(f"sdk_{name}_harness.ld", gen_ld.render(lay, LINKS[name], True))


def test_golden_layout_header():
    check_golden("layout_gen.h", gen_ld.render_header(gen_ld.load(SDK / "layout.toml")))


# ---- gen_fw -----------------------------------------------------------------------------------------------------------

def test_missing_keys_use_their_defaults():
    r = {k: v for k, v in row("fw_int").items() if k not in ("ret", "args", "set")}
    gen_fw.check_func(r)
    assert gen_fw.proto(r) == "void fw_int(void);"
    host = gen_fw.render_fake_host({"func": [r]})
    assert host.endswith("void fw_int(void)\n{\n\tfk_log[0]++;\n\tfk_log[1] = 0;\n\tfk_log[2] = 0;\n\tfk_log[3] = 0;\n\tfk_log[4] = 0;\n\t;\n}\n")
    assert gen_fw.validate({}) is None
    gen_fw.validate({"func": [row("fw_int")]})
    gen_fw.validate({"sym": [{"name": "A", "addr": 0x6F191420, "src": "x"}]})
    gen_fw.validate({"data": [{"name": "B", "addr": 0x60000000, "width": 1, "src": "x"}]})
    assert refused(gen_fw.TableError, gen_fw.validate, {"sym": [{"name": "A", "addr": 1}, {"name": "A", "addr": 2}]}) == "duplicate name"
    assert refused(gen_fw.TableError, gen_fw.validate, {"data": [{"name": "A", "addr": 7, "width": 1}, {"name": "B", "addr": 7, "width": 1}]}) == "duplicate addr"
    assert refused(gen_fw.TableError, gen_fw.validate, {"sym": [{"name": "A", "addr": 0x6F191420}], "data": [{"name": "A", "addr": 0x60000000}]}) == "duplicate name"


@pytest.mark.parametrize("addr, ok", [(0x6F191420 - 1, False), (0x6F191420, True), (0x6F191420 + 0x600000 - 1, True), (0x6F191420 + 0x600000, False),
                                      (0x60000000 - 1, False), (0x60000000, True), (0x60400000 - 1, True), (0x60400000, False)])
def test_address_ranges_of_table_entries(addr, ok):
    t = {"sym": [{"name": "S", "addr": addr, "src": "x"}]}
    if ok:
        gen_fw.validate(t)
    else:
        assert refused(gen_fw.TableError, gen_fw.validate, t) == f"S: address {addr:#x} is outside block 0 / RAM"
    t = {"data": [{"name": "D", "addr": addr, "width": 1, "src": "x"}]}
    assert (refused(gen_fw.TableError, gen_fw.validate, t) if not ok else None) in (None, f"D: address {addr:#x} is outside block 0 / RAM")


def test_check_func_messages_are_exact():
    bad = lambda r: refused(gen_fw.TableError, gen_fw.check_func, r)
    nameless = {k: v for k, v in row("fw_int").items() if k != "name"}
    assert bad(nameless) == "?: missing name"
    assert bad({k: v for k, v in row("fw_int").items() if k != "addr"}) == "fw_int: missing addr"
    assert bad({k: v for k, v in row("fw_int").items() if k != "sig"}) == "fw_int: missing sig"
    assert bad(with_row("fw_int", status="maybe")) == "fw_int: status 'maybe'"
    assert bad(with_row("fw_int", ret="long")) == "fw_int: ret 'long'"
    assert bad(with_row("fw_int", regs=["d4"])) == "fw_int: bad register list ['d4']"
    assert bad(with_row("fw_int", regs=["d2", "d2"])) == "fw_int: bad register list ['d2', 'd2']"
    assert bad(with_row("fw_int", frame=10)) == "fw_int: frame 10 is not a multiple of 4 that holds the registers"
    assert bad(with_row("fw_int", frame=4)) == "fw_int: frame 4 is not a multiple of 4 that holds the registers"
    assert bad(with_row("fw_int", sig="0011")) == "fw_int: sig must be 10 bytes"


def test_a_frame_of_exactly_four_bytes_per_register_is_enough():
    gen_fw.check_func(with_row("fw_int", regs=["d2"], frame=4, args=[], set={}))
    gen_fw.check_func(with_row("fw_int", regs=["d2", "d3", "a2"], frame=12, args=[], set={}))
    gen_fw.check_func(with_row("fw_int", regs=[], frame=0, args=[], set={}))
    gen_fw.check_func(with_row("fw_int", regs=[], frame=8, args=[], set={}))


def test_check_thunk_messages_are_exact():
    bad = lambda **kw: refused(gen_fw.TableError, gen_fw.check_func, with_row("fw_int", **kw))
    three = [{"n": "a", "to": "d0"}, {"n": "b", "to": "d1"}, {"n": "c", "to": "a0"}]
    assert bad(args=three, set={}) == "fw_int: more than two C arguments need a block thunk (thunk = false until then)"
    gen_fw.check_func(with_row("fw_int", args=three[:2], set={}))
    assert bad(args=[{"n": "x", "to": "d2"}]) == "fw_int: stock registers must be one of ('d0', 'd1', 'a0', 'a1') and used once: ['d2', 'd1', 'a0']"
    assert bad(args=[{"n": "x", "to": "d0"}], set={"d0": 1}).startswith("fw_int: stock registers must be one of")
    assert bad(args=[{"n": "p", "to": "d1"}, {"n": "q", "to": "a0"}], set={}) == "fw_int: p -> d1 overwrites a later argument"
    gen_fw.check_func(with_row("fw_int", args=[{"n": "p", "to": "a1"}, {"n": "q", "to": "a0"}], set={}))
    gen_fw.check_func(with_row("fw_int", args=[{"n": "p", "to": "d0"}, {"n": "q", "to": "d1"}], set={}))
    gen_fw.check_func(with_row("fw_int", args=[{"n": "p", "to": "a0"}, {"n": "q", "to": "d1"}], set={}))      # arg 1 stays, arg 0 moves away
    assert bad(args=[{"n": "p", "to": "d0"}, {"n": "q", "to": "d0"}], set={}).startswith("fw_int: stock registers")
    assert refused(gen_fw.TableError, gen_fw.check_func, with_row("fw_leaf", frame=4)) == "fw_leaf: a leaf function has no register list and no frame"
    assert refused(gen_fw.TableError, gen_fw.check_func, with_row("fw_leaf", regs=["d2"], frame=4)) == "fw_leaf: a leaf function has no register list and no frame"
    gen_fw.check_func(with_row("fw_leaf"))
    gen_fw.check_func(with_row("fw_int", leaf=False))


def test_call_sites_edges():
    n = 0x40
    code = bytearray(n)
    code[n - 4] = 0xCD                         # a call that does not fit
    assert list(gen_fw.call_sites(bytes(code))) == []
    code = bytearray(n)
    code[0] = 0xDD                             # at the very first byte
    assert [c[3] for c in gen_fw.call_sites(bytes(code))] == [gen_fw.BLOCK_BASE]
    code = bytearray(n)
    code[n - 6], code[n - 5] = 0xDD, 0xCD      # a truncated dd does not stop the scan: the cd after it is complete
    assert [c[3] for c in gen_fw.call_sites(bytes(code))] == [gen_fw.BLOCK_BASE + n - 5]
    code = bytearray(n)
    code[10] = 0xDD
    code[11:15] = (-4 & 0xFFFFFFFF).to_bytes(4, "little")        # a negative displacement is a backward call
    code[15], code[16] = 0xE0, 12
    assert list(gen_fw.call_sites(bytes(code))) == [(gen_fw.BLOCK_BASE + 6, 0xE0, 12, gen_fw.BLOCK_BASE + 10)]


def test_main_usage_exit_codes_files_and_hash_line(tmp_path, capsys, monkeypatch):
    assert gen_fw.main([]) == 2
    assert capsys.readouterr().out == gen_fw.__doc__ + "\n"
    assert gen_fw.main([str(tmp_path / "a/b/c")]) == 0
    assert capsys.readouterr().out == f"{len(gen_fw.thunks(gen_fw.load(SDK / 'fw_api.toml')))} thunks, table hash " \
        f"{gen_fw.table_hash(gen_fw.load(SDK / 'fw_api.toml'))[:16]}\n"
    assert sorted(p.name for p in (tmp_path / "a/b/c").iterdir()) == ["fake_gen.S", "fake_host.c", "fw_gen.h", "fw_syms.ld", "fw_tab.h", "fw_thunks.S"]


@needs_stock
def test_main_check_prints_every_drift_line_and_fails(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(gen_fw, "check_stock", lambda t, code: ["first problem", "second problem"])
    assert gen_fw.main([str(tmp_path / "y"), "--check"]) == 1
    assert capsys.readouterr().out == "first problem\nsecond problem\n"


# ---- gen_ld -------------------------------------------------------------------------------------------------------------

def test_layout_without_keep_out_or_canary_bytes_is_valid_and_has_no_canary_defines():
    lay = {"region": {"core": {"origin": 0x6F334200, "length": 16, "kind": "code"}}}
    gen_ld.validate(lay)
    h = gen_ld.render_header(lay)
    assert "SDK_CANARY" not in h and h.splitlines()[3:] == ["#define SDK_CORE_ORIGIN 0x6f334200u", "#endif"]


def test_keep_out_uses_both_of_its_ends_and_a_canary_byte_must_be_inside_a_data_region():
    lay = copy.deepcopy(gen_ld.load(SDK / "layout.toml"))
    lay["keep_out"] = [[0x6F334000, 0x6F334201]]
    assert refused(gen_ld.LayoutError, gen_ld.validate, lay) == "region core overlaps keep_out 0x6f334000-0x6f334201"
    lay["keep_out"] = [[0x6F334000, 0x6F334200]]
    gen_ld.validate(lay)
    lay["keep_out"] = [[0x6F336000 - 1, 0x6F336010]]
    assert refused(gen_ld.LayoutError, gen_ld.validate, lay) == "region core overlaps keep_out 0x6f335fff-0x6f336010"
    lay = copy.deepcopy(gen_ld.load(SDK / "layout.toml"))
    lay["canary_bytes"] = [0xAF339E00 + 0x60]                    # one past data_a
    assert refused(gen_ld.LayoutError, gen_ld.validate, lay) == "canary byte 0xaf339e60 is in no data region"
    lay["canary_bytes"] = [0xAF339E5F, 0xAF339E00, 0xAF339EBF + 0x70 - 1]
    gen_ld.validate(lay)


def test_main_usage_nested_output_and_file_names(tmp_path, capsys):
    assert gen_ld.main([]) == 2 and capsys.readouterr().out == gen_ld.__doc__ + "\n"
    assert gen_ld.main([str(tmp_path / "a/b")]) == 0
    assert sorted(p.name for p in (tmp_path / "a/b").iterdir()) == ["layout_gen.h", "sdk.ld"]
    assert gen_ld.main([str(tmp_path / "a/b")]) == 0                       # an existing directory is fine
    assert gen_ld.main(["--x"]) == 2


# ---- build ------------------------------------------------------------------------------------------------------------------

def test_check_env_hash_message_names_the_table_hash_and_the_pin(monkeypatch, tmp_path):
    monkeypatch.setattr(build, "sh", lambda tool, *a: "G\n" if str(tool).endswith("gcc") else "B\n")
    monkeypatch.setattr(build.gen_fw, "table_hash", lambda t: "H1" if t == {"t": 1} else "wrong")
    assert refused(Refuse, build.check_env, {"gcc": "G", "binutils": "B", "api_table": "H0"}, {"t": 1}, tmp_path) == \
        "fw_api.toml hash H1 is not the one in sdk/VERSIONS (H0)"


def test_check_hook_messages_are_exact():
    from test_build import hook_case, REPLAY
    spec, sc, new = hook_case()
    assert refused(Refuse, build.check_hook, spec, sc, new[:2]) == "the image has no start-up stub, live-view hook or .text"
    assert refused(Refuse, build.check_hook, {"hook": {"site": 0x21, "replay": REPLAY}}, sc, new) == "the bytes at the hook site are not the replayed bytes"
    new[2] = {"note": ".text at z", "new": "1122"}
    assert refused(Refuse, build.check_hook, spec, sc, new) == "the replayed hook bytes are missing from .text"


def test_check_ops_goes_on_after_a_hook_region_and_works_without_keep_out():
    bad = op(0x6F334200, "aa", expect="00", note="late")
    hook = op(0x6F52FB4E, "00" * 9, expect="3e5298fccc61d8d70a", note="hook")
    assert refused(Refuse, build.check_ops, [hook, bad], LAY) == "late: stock is not 0xFF there"
    lay = {k: v for k, v in LAY.items() if k != "keep_out"}
    build.check_ops([op(0x6F334300, "aa")], lay)


def test_compile_unit_command_lines_are_exact(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(build, "sh", lambda *a, **k: calls.append([str(x) for x in a]))
    gen, src, obj = tmp_path / "gen", tmp_path / "src" / "a.c", tmp_path / "obj"
    obj.mkdir()
    (obj / "03_a.su").write_text("")
    build.compile_unit(3, "c", src, {"define": {"A": "1", "B": "(2|3)"}}, {"cflags": "-Os -Wall"}, gen, obj)
    tc = str(build.TC)
    assert calls[0] == [f"{tc}gcc", "-Os", "-Wall", "-DA=1", "-DB=(2|3)", "-I", str(build.HERE / "include"), "-I", str(gen), "-I", str(src.parent),
                        "-c", str(src), "-o", str(obj / "03_a.o")]
    calls.clear()
    (obj / "04_a.su").write_text("")
    build.compile_unit(4, "c", src, {}, {"cflags": "-Os"}, gen, obj)
    assert calls[0] == [f"{tc}gcc", "-Os", "-I", str(build.HERE / "include"), "-I", str(gen), "-I", str(src.parent), "-c", str(src), "-o", str(obj / "04_a.o")]
    calls.clear()
    build.compile_unit(5, "asm", tmp_path / "x" / "e.S", {}, {"cflags": "-Os"}, gen, obj)
    assert calls[0] == [f"{tc}as", "-I", str(build.HERE / "include"), "-I", str(gen), "-I", str(tmp_path / "x"), str(tmp_path / "x/e.S"), "-o", str(obj / "05_e.o")]
    (obj / "06_b.su").write_text("")
    # the stack-usage file is looked for under its lower-case .su suffix
    assert refused(Refuse, build.compile_unit, 7, "c", tmp_path / "b.c", {}, {"cflags": ""}, gen, obj) == "gcc left no stack-usage file for b.c"


def test_link_command_line_is_exact(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(build, "sh", lambda *a, **k: calls.append([str(x) for x in a]) or (tmp_path / "sdk.elf").write_text("x"))
    assert build.link([tmp_path / "a.o", tmp_path / "b.o"], tmp_path / "gen", tmp_path) == tmp_path / "sdk.elf"
    assert calls == [[f"{build.TC}ld", "-L", str(tmp_path / "gen"), "-T", str(tmp_path / "gen/sdk.ld"), "--gc-sections", f"-Map={tmp_path / 'sdk.map'}",
                      "-o", str(tmp_path / "sdk.elf"), str(tmp_path / "a.o"), str(tmp_path / "b.o")]]
    monkeypatch.setattr(build, "sh", lambda *a, **k: None)
    (tmp_path / "sdk.elf").unlink()
    assert refused(Refuse, build.link, [], tmp_path / "gen", tmp_path) == "the link produced no ELF"


def test_used_rows_asks_nm_about_the_elf(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(build, "sh", lambda *a, **k: calls.append([str(x) for x in a]) or "")
    assert build.used_rows(tmp_path / "x.elf") == set()
    assert calls == [[f"{build.TC}nm", str(tmp_path / "x.elf")]]


def test_generate_makes_missing_parents_and_accepts_an_existing_directory(tmp_path):
    import gen_fw as g
    lay, table = gen_ld.load(SDK / "layout.toml"), g.load(SDK / "fw_api.toml")
    build.generate({}, lay, table, tmp_path / "a/b/c")
    build.generate({}, lay, table, tmp_path / "a/b/c")
    assert (tmp_path / "a/b/c/sdk.ld").exists()


def test_main_usage_and_the_four_deepest_frames(monkeypatch, capsys):
    assert build.main([]) == 2 and capsys.readouterr().out == build.__doc__ + "\n"
    rep = {"sha256": "S", "ops": 3, "new": [], "stack": {"a": 1, "b": 5, "c": 4, "d": 3, "e": 2}, "api_table": "0" * 20}
    monkeypatch.setattr(build, "build", lambda r, s, w: rep)
    build.main(["r", "/s"])
    assert "deepest C function frames: {'b': 5, 'c': 4, 'd': 3, 'e': 2}\n" in capsys.readouterr().out


def test_merged_messages_are_exact(monkeypatch, tmp_path, capsys):
    import json
    monkeypatch.setattr(build, "ROOT", tmp_path)
    base = {"stock": "S", "stock_sha256": "aa", "ops": []}
    mk = lambda n, off, new: {"name": n, "stock": "S", "stock_sha256": "aa", "ops": [{"block": 0, "offset": off, "expect": "ff", "new": new, "note": n}]}
    for n, off in (("o", "0x10"), ("p", "0x30")):
        (tmp_path / f"{n}.json").write_text(json.dumps(mk(n, off, "01")))
    build.merged({"name": "me", "merge": {"specs": ["o.json", "p.json"]}}, base, [{"block": 0, "offset": "0x20", "expect": "ff", "new": "02", "note": "m"}])
    assert capsys.readouterr().out == "merged with o, p: 0 change(s) dropped for this recipe, 0 shared\n"
    (tmp_path / "q.json").write_text(json.dumps(mk("q", "0x10", "09")))
    msg = refused(Refuse, build.merged, {"name": "me", "merge": {"specs": ["o.json", "q.json"]}}, base, [])
    assert msg.startswith("merge conflicts:\n  ") and len(msg.splitlines()) >= 2


def test_prove_passes_the_edits_to_verify_and_joins_what_it_reports(monkeypatch):
    seen = []
    monkeypatch.setattr(build.make, "apply", lambda s, ops: ("PATCHED", "EDITS"))
    monkeypatch.setattr(build.make, "verify", lambda s, p, e: seen.append((s, p, e)) or ["bad one", "bad two"])
    assert refused(Refuse, build.prove, b"S", []) == "verify:\n  bad one\n  bad two"
    assert seen == [(b"S", "PATCHED", "EDITS")]
    monkeypatch.setattr(build.make, "apply", lambda s, ops: (b"PATCHED", "EDITS"))
    monkeypatch.setattr(build.make, "verify", lambda s, p, e: [])
    import hashlib
    assert build.prove(b"S", []) == hashlib.sha256(b"PATCHED").hexdigest()


def test_spec_json_carries_the_ops_verbatim():
    import json
    ops = [{"block": 0, "offset": "0x1", "expect": "ff", "new": "00", "note": "n"}]
    assert json.loads(build.spec_json({"name": "n", "description": "d"}, {"stock": "S", "stock_sha256": "h"}, ops, None))["ops"] == ops


# ---- what the first round of mutation testing found missing ---------------------------------------------------------

def test_the_defaults_of_generate_and_asserts_are_the_stock_link_not_the_harness(tmp_path):
    import gen_fw as g
    build.generate({}, gen_ld.load(SDK / "layout.toml"), g.load(SDK / "fw_api.toml"), tmp_path)
    assert "ENTRY(s0_startup)" in (tmp_path / "sdk.ld").read_text()
    assert gen_ld.asserts({}) == gen_ld.asserts({}, False)
    assert '\tASSERT(SIZEOF(.lvhook) == 9, "the hook must replace exactly the 9 bytes of whole instructions at 0x6F52FB4E")' in gen_ld.asserts({})


def test_header_and_syms_of_a_table_with_only_functions():
    t = {"func": [row("fw_int")]}
    assert gen_fw.render_syms(t) == "/* generated by sdk/gen_fw.py: stock addresses the thunks and hooks call */\nFWA_fw_int = 0x6f191520;\n"
    assert "#define" not in gen_fw.render_header(t).replace("#define FW_GEN_H", "")


def test_host_fake_arrays_are_sized_for_at_least_one_row():
    assert "unsigned fk_log[8], fk_ret[1], fk_tab[32];" in gen_fw.render_fake_host({"func": [row("fw_int")]})
    assert "unsigned fk_log[8], fk_ret[1], fk_tab[32];" in gen_fw.render_fake_host({"func": []})
    assert "unsigned fk_log[16], fk_ret[2], fk_tab[64];" in gen_fw.render_fake_host({"func": [row("fw_int"), row("fw_ptr")]})


def test_main_into_an_existing_directory(tmp_path):
    assert gen_fw.main([str(tmp_path)]) == 0 and gen_fw.main([str(tmp_path)]) == 0


@pytest.mark.skipif(not (Path(gen_fw.HERE).parent / "firmware/OLY_E_068_1402_0000_0000.BIN").exists() or not (Path(gen_fw.HERE).parent / "tools/oe.py").exists(),
                    reason="stock firmware file, or tools/ beside the sdk (not so in the mutmut copy), not present")
def test_check_runs_standalone_with_nothing_on_the_import_path(tmp_path):
    import subprocess, sys
    r = subprocess.run([sys.executable, "-I", str(Path(gen_fw.HERE) / "gen_fw.py"), str(tmp_path / "n"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0 and "22 rows match stock block 0" in r.stdout, r.stderr


def test_a_spec_without_expectations_builds(monkeypatch, tmp_path):
    from test_build_flow import Rig, SPEC_TEXT
    r = Rig(monkeypatch, tmp_path, spec_text=SPEC_TEXT.replace("[expect]\nrefs = 3\n", ""))
    (tmp_path / "the.elf").write_bytes(b"ELF")
    monkeypatch.setattr(build, "link", r.rec("link", tmp_path / "the.elf"))
    assert build.build(r.recipe, r.scratch)["ops"] == 1


def test_a_scratch_that_already_has_gen_and_obj_is_reused(monkeypatch, tmp_path):
    from test_build_flow import Rig
    r = Rig(monkeypatch, tmp_path)
    (tmp_path / "the.elf").write_bytes(b"ELF")
    monkeypatch.setattr(build, "link", r.rec("link", tmp_path / "the.elf"))
    (r.scratch / "gen").mkdir(parents=True)
    (r.scratch / "obj").mkdir()
    build.build(r.recipe, r.scratch)


def test_build_reports_sizes_as_whole_numbers_and_the_hash_of_the_real_table(monkeypatch, tmp_path):
    from test_build_flow import Rig
    r = Rig(monkeypatch, tmp_path)
    (tmp_path / "the.elf").write_bytes(b"ELF")
    monkeypatch.setattr(build, "link", r.rec("link", tmp_path / "the.elf"))
    monkeypatch.setattr(build.gen_fw, "table_hash", lambda t: "OK" if t is r.table else "WRONG TABLE")
    rep = build.build(r.recipe, r.scratch)
    assert rep["api_table"] == "OK" and [type(n) for _, n in rep["new"]] == [int, int]


def test_assemble_and_the_stock_check_messages_are_exact(monkeypatch, tmp_path):
    assert refused(Refuse, build.assemble, {"replaced": [9]}, {"ops": []}, []) == "the base build no longer has the ops this recipe replaces"
    from test_build_flow import Rig
    r = Rig(monkeypatch, tmp_path)
    (r.root / "firmware" / "S.BIN").write_bytes(b"other")
    assert refused(Refuse, build.build, r.recipe, r.scratch) == "the stock file is not the one the base spec names"


def test_check_base_looks_at_regions_after_a_hook_region(monkeypatch):
    from types import SimpleNamespace
    lay = {"region": {"hook": {"origin": 0x6F52FB4E, "length": 9, "kind": "hook"}, "core": {"origin": 0x6F334200, "length": 0x10, "kind": "code"}}}
    bad = bytearray(b"\xff" * 0x400000)
    bad[0x6F334200 - BASE] = 0
    monkeypatch.setattr(build.make, "apply", lambda s, ops: (bytes(bad), None))
    monkeypatch.setattr(build, "unpack", lambda v: [[SimpleNamespace(code=v)]])
    assert refused(Refuse, build.check_base, {}, {"ops": []}, b"", lay, b"\xff" * 0x400000) == "region core is not 0xFF in stock and in the base build"


def test_merged_joins_several_conflicts_one_per_line(monkeypatch, tmp_path):
    monkeypatch.setattr(build.merge_specs, "merge", lambda base_ops, parts, take: ([], {"conflicts": ["first", "second"], "dropped": [], "dups": []}))
    assert refused(Refuse, build.merged, {"name": "me", "merge": {"specs": []}}, {"stock": "S", "stock_sha256": "aa", "ops": []}, []) == \
        "merge conflicts:\n  first\n  second"


def test_refs_edges_the_range_start_is_inside_and_a_call_at_the_very_first_byte_counts():
    import struct
    lo, hi = 0x6F334200, 0x6F334400
    b = bytearray(0x20)
    struct.pack_into("<I", b, 8, lo)                                   # exactly the first address of the range
    assert build.refs(bytes(b), lo, hi) == [f"word {lo:#x} at {BASE + 8:#x}"]
    b = bytearray(0x20)
    b[0] = 0xDD
    struct.pack_into("<i", b, 1, lo - BASE)                            # at offset 0, aimed at the first address
    assert build.refs(bytes(b), lo, hi) == [f"rel32 0xdd at {BASE:#x}"]
    b = bytearray(0x20)
    b[6] = 0xDD
    struct.pack_into("<i", b, 7, lo - (BASE + 6))
    assert build.refs(bytes(b), lo, hi) == [f"rel32 0xdd at {BASE + 6:#x}"]


def test_check_refs_adds_up_the_references_of_every_code_region(capsys):
    import struct
    lay = {"region": {"a": {"origin": 0x6F334200, "length": 0x100, "kind": "code"}, "b": {"origin": 0x6F335000, "length": 0x100, "kind": "code"}}}
    v = bytearray(0x40)
    struct.pack_into("<I", v, 4, 0x6F334210)
    struct.pack_into("<I", v, 12, 0x6F335010)
    build.check_refs({"expect": {"refs": 2}}, bytes(v), lay)
    assert "base build: 2 (recipe expects 2)" in capsys.readouterr().out
