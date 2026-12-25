"""T6, T9: sdk/build.py's checks, each on a small hand-made input (no compiler needed unless the test says so)."""
import hashlib
import json
import struct
from pathlib import Path

import pytest

import build
import gen_ld
from build import Refuse
from conftest import BASE, E068, REPO, SDK, needs_stock, needs_toolchain

LAY = {"base": BASE, "keep_out": [[0x6F334300, 0x6F334310]],
       "region": {"core": {"origin": 0x6F334200, "length": 0x200, "kind": "code"},
                  "data": {"origin": 0xAF339E00, "length": 0x10, "kind": "data"},
                  "hook": {"origin": 0x6F52FB4E, "length": 9, "kind": "hook"}}}


def op(addr, new, expect=None, note=".text x"):
    n = len(new) // 2
    return {"block": 0, "offset": hex(addr - BASE), "expect": expect if expect is not None else "ff" * n, "new": new, "note": note}


# ---- sh / environment ------------------------------------------------------------------------------------------------

def test_sh_returns_stdout_and_names_a_failing_tool():
    assert build.sh("echo", "hi") == "hi\n"
    with pytest.raises(Refuse, match=r"^false failed:"):
        build.sh("false")
    with pytest.raises(Refuse, match=r"cannot run /nonexistent/tool"):
        build.sh("/nonexistent/tool")
    assert build.sh("pwd", cwd="/") == "/\n"


def test_check_env_refuses_a_relative_scratch_directory_first():
    with pytest.raises(Refuse, match="must be an absolute path, not rel/dir"):
        build.check_env({}, "x", {}, Path("rel/dir"))


def fake_sh(gcc, ld):
    def sh(tool, *a, **k):
        return (gcc if str(tool).endswith("gcc") else ld) + "\nmore\n"
    return sh


def test_check_env_compares_compiler_assembler_and_table(monkeypatch, tmp_path):
    ver = {"gcc": "G", "binutils": "B", "api_table": {"x": "H"}}
    monkeypatch.setattr(build.gen_fw, "table_hash", lambda t: "H")
    monkeypatch.setattr(build, "sh", fake_sh("G", "B"))
    build.check_env(ver, "x", {}, tmp_path)
    monkeypatch.setattr(build, "sh", fake_sh("G2", "B"))
    with pytest.raises(Refuse, match="gcc is 'G2', sdk/VERSIONS pins 'G'"):
        build.check_env(ver, "x", {}, tmp_path)
    monkeypatch.setattr(build, "sh", fake_sh("G", "B2"))
    with pytest.raises(Refuse, match="binutils is 'B2', sdk/VERSIONS pins 'B'"):
        build.check_env(ver, "x", {}, tmp_path)
    monkeypatch.setattr(build, "sh", fake_sh("G", "B"))
    monkeypatch.setattr(build.gen_fw, "table_hash", lambda t: "H2")
    with pytest.raises(Refuse, match="x fw_api.toml hash H2 is not the one in sdk/VERSIONS"):
        build.check_env(ver, "x", {}, tmp_path)


@needs_toolchain
def test_the_pinned_versions_match_the_installed_toolchain(tmp_path):
    import tomllib
    import gen_fw
    ver = tomllib.loads((SDK / "VERSIONS").read_text())
    build.check_env(ver, "e068", E068.table(), tmp_path)


# ---- sources, units -------------------------------------------------------------------------------------------------

def test_unit_files_maps_kinds_and_refuses_a_missing_source(tmp_path):
    spec = {"unit": [{"kind": "thunks"}, {"kind": "c", "file": "rt/rt.c"}, {"kind": "asm", "file": "hook/entry.S"}]}
    (tmp_path / "fw_thunks.S").write_text("")
    assert build.unit_files(spec, tmp_path) == [("thunks", tmp_path / "fw_thunks.S"), ("c", build.HERE / "rt/rt.c"), ("asm", build.HERE / "hook/entry.S")]
    with pytest.raises(Refuse, match="missing source .*fw_thunks.S"):
        build.unit_files(spec, tmp_path / "nowhere")
    with pytest.raises(Refuse, match="missing source .*nope.c"):
        build.unit_files({"unit": [{"kind": "c", "file": "nope.c"}]}, tmp_path)


def test_compile_unit_flags_defines_and_missing_stack_usage_file(monkeypatch, tmp_path):
    calls = []

    def sh(*a, **k):
        calls.append([str(x) for x in a])
        if "-o" in a and str(a[-1]).endswith(".su-ok.o"):
            Path(str(a[-1])).with_suffix(".su").write_text("")
    monkeypatch.setattr(build, "sh", sh)
    spec = {"define": {"OV_DEFAULT": "(1|2)"}}
    ver = {"cflags": "-Os -Wall"}
    src = tmp_path / "a.c"
    with pytest.raises(Refuse, match="gcc left no stack-usage file for a.c"):
        build.compile_unit(3, "c", src, spec, ver, tmp_path / "gen", tmp_path)
    c = calls[0]
    assert c[0].endswith("gcc") and c[1:3] == ["-Os", "-Wall"] and "-DOV_DEFAULT=(1|2)" in c and c[-4:] == ["-c", str(src), "-o", str(tmp_path / "03_a.o")]
    assert c[c.index("-I") + 1] == str(build.HERE / "include") and str(tmp_path / "gen") in c and str(tmp_path) in c
    (tmp_path / "03_a.su").write_text("")
    assert build.compile_unit(3, "c", src, spec, ver, tmp_path / "gen", tmp_path) == tmp_path / "03_a.o"
    calls.clear()
    assert build.compile_unit(12, "asm", tmp_path / "e.S", spec, ver, tmp_path / "gen", tmp_path) == tmp_path / "12_e.o"
    assert calls[0][0].endswith("-as") and "-Os" not in calls[0] and calls[0][-3:] == [str(tmp_path / "e.S"), "-o", str(tmp_path / "12_e.o")]


def test_link_arguments_and_the_missing_elf(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(build, "sh", lambda *a, **k: seen.append([str(x) for x in a]))
    with pytest.raises(Refuse, match="the link produced no ELF"):
        build.link([tmp_path / "a.o", tmp_path / "b.o"], tmp_path / "gen", tmp_path)
    a = seen[0]
    assert a[0].endswith("-ld") and a[1:3] == ["-L", str(tmp_path / "gen")] and a[3:5] == ["-T", str(tmp_path / "gen/sdk.ld")]
    assert "--gc-sections" in a and f"-Map={tmp_path / 'sdk.map'}" in a and a[-4:] == ["-o", str(tmp_path / "sdk.elf"), str(tmp_path / "a.o"), str(tmp_path / "b.o")] or a[-3:] == [str(tmp_path / "sdk.elf"), str(tmp_path / "a.o"), str(tmp_path / "b.o")]
    (tmp_path / "sdk.elf").write_text("old")                     # a stale ELF is removed before the link, so a failed link cannot pass
    monkeypatch.setattr(build, "sh", lambda *a, **k: (tmp_path / "sdk.elf").write_text("new"))
    assert build.link([], tmp_path / "gen", tmp_path) == tmp_path / "sdk.elf"
    seen.clear()
    monkeypatch.setattr(build, "sh", lambda *a, **k: None)
    with pytest.raises(Refuse):                                   # the stale one was deleted, the fake link wrote nothing
        build.link([], tmp_path / "gen", tmp_path)


def test_stack_report_reads_gcc_su_lines(tmp_path):
    (tmp_path / "a.su").write_text("a.c:12:6:foo\t40\tstatic\na.c:30:5:bar\t8\tdynamic,bounded\nnot a line\n")
    (tmp_path / "b.su").write_text("/x y/b.c:1:1:baz\t0\tstatic\n")
    assert build.stack_report(tmp_path) == {"foo": 40, "bar": 8, "baz": 0}
    assert build.stack_report(tmp_path / "none") == {}


def test_used_rows_reads_nm_output(monkeypatch, tmp_path):
    monkeypatch.setattr(build, "sh", lambda *a, **k: "6f334200 T _fw_get\n6f334210 t _fw_plane_show\n6f334220 T _s0_tick\n6f334230 U _fw_x\n6f334240 T _afw_y\n")
    assert build.used_rows(tmp_path / "x.elf") == {"fw_get", "fw_plane_show"}


def test_probe_rows_only_in_diagnostic_builds():
    table = {"func": [{"name": "fw_a", "status": "probe"}, {"name": "fw_b", "status": "camera"}, {"name": "fw_c", "status": "probe"}]}
    build.check_probe(table, False, {"fw_b"})
    build.check_probe(table, False, set())
    build.check_probe(table, True, {"fw_a"})
    with pytest.raises(Refuse, match=r"probe rows \['fw_a', 'fw_c'\] are linked into a build that is not marked diagnostic"):
        build.check_probe(table, False, {"fw_c", "fw_a", "fw_b"})


# ---- the ops -------------------------------------------------------------------------------------------------------

def test_region_of_uses_the_address_without_its_alias_and_the_whole_length():
    assert build.region_of(LAY, 0x6F334200, 0x200)[0] == "core"
    assert build.region_of(LAY, 0xAF334200, 1)[0] == "core"          # the uncached name of the same place
    assert build.region_of(LAY, 0x6F334200, 0x201) == (None, None)
    assert build.region_of(LAY, 0x6F3341FF, 1) == (None, None)
    assert build.region_of(LAY, 0x6F3343FF, 1)[0] == "core"
    assert build.region_of(LAY, 0xAF339E0F, 1)[0] == "data"
    assert build.region_of(LAY, 0x6F334300, 0x10)[0] == "core"


def test_check_ops_accepts_ops_over_ff_in_declared_regions():
    build.check_ops([op(0x6F334200, "aabb"), op(0xAF339E00, "01", note=".data"), op(0x6F334310, "01" * 0x20)], LAY)
    build.check_ops([op(0x6F52FB4E, "00" * 9, expect="3e5298fccc61d8d70a")], LAY)       # a hook region: stock bytes are the replayed ones


@pytest.mark.parametrize("o, msg", [
    (op(0x6F000000, "aa", note="n0"), "n0 is outside every declared region"),
    (op(0x6F3343FF, "aabb", note="n1"), "n1 is outside every declared region"),           # runs off the end of core
    (op(0x6F52FB50, "aa", expect="00", note="n2"), "n2 is not the start of hook region hook"),
    (op(0x6F52FB4E, "aa" * 10, expect="00" * 10, note="n3"), "n3 is outside every declared region"),
    (op(0x6F334300, "aa", note="n4"), "n4 touches a keep_out range"),
    (op(0x6F3342FF, "aa" * 2, note="n5"), "n5 touches a keep_out range"),                 # ends one byte into keep_out
    (op(0x6F334200, "aa", expect="00", note="n6"), "n6: stock is not 0xFF there"),
    (op(0x6F334201, "aabb", expect="ffee", note="n7"), "n7: stock is not 0xFF there"),
])
def test_check_ops_refusals(o, msg):
    with pytest.raises(Refuse) as e:
        build.check_ops([o], LAY)
    assert str(e.value) == msg


def test_check_ops_keep_out_edges():
    build.check_ops([op(0x6F3342F0, "aa" * 0x10)], LAY)                      # ends where keep_out starts (0x...4300): fine
    build.check_ops([op(0x6F334310, "aa")], LAY)                             # starts where it ends: fine
    lay = {**LAY, "keep_out": [[0x6F334210, 0x6F334220]]}
    build.check_ops([op(0x6F334220, "aa"), op(0x6F33420F, "aa")], lay)       # the byte after and the byte before are fine
    for a, n in ((0x6F33420F, 2), (0x6F33421F, 1), (0x6F334210, 1), (0x6F334218, 0x10)):
        with pytest.raises(Refuse, match="keep_out"):
            build.check_ops([op(a, "aa" * n)], lay)


# ---- references ------------------------------------------------------------------------------------------------------

def blob(n=0x40):
    return bytearray(n)


def test_refs_finds_words_at_any_byte_offset_and_any_alias():
    b = blob()
    struct.pack_into("<I", b, 3, 0x6F334210)             # unaligned, cached name
    struct.pack_into("<I", b, 20, 0xAF334300)            # the uncached name
    struct.pack_into("<I", b, 40, 0x6F334400)            # one past the range
    struct.pack_into("<I", b, 50, 0x6F3341FF)            # one before
    out = build.refs(bytes(b), 0x6F334200, 0x6F334400, BASE)
    assert out == [f"word 0x6f334210 at {BASE + 3:#x}", f"word 0xaf334300 at {BASE + 20:#x}"]


def test_refs_finds_a_word_in_the_last_four_bytes_and_ignores_a_truncated_one():
    b = blob(16)
    struct.pack_into("<I", b, 12, 0x6F334210)
    assert build.refs(bytes(b), 0x6F334200, 0x6F334400, BASE) == [f"word 0x6f334210 at {BASE + 12:#x}"]
    assert build.refs(bytes(b[:15]), 0x6F334200, 0x6F334400, BASE) == []


def test_refs_finds_calls_with_a_32_bit_displacement_in_either_form():
    b = blob()
    b[8] = 0xDD
    struct.pack_into("<i", b, 9, 0x6F334210 - (BASE + 8))
    b[24] = 0xDC
    struct.pack_into("<i", b, 25, 0x6F3342FF - (BASE + 24))
    b[40] = 0xDD
    struct.pack_into("<i", b, 41, 0x6F334400 - (BASE + 40))      # outside
    assert build.refs(bytes(b), 0x6F334200, 0x6F334400, BASE) == [f"rel32 0xdd at {BASE + 8:#x}", f"rel32 0xdc at {BASE + 24:#x}"]
    b = blob(9)
    b[4] = 0xDD
    struct.pack_into("<i", b, 5, 0x6F334210 - (BASE + 4))
    assert len(build.refs(bytes(b), 0x6F334200, 0x6F334400, BASE)) == 1          # the displacement ends the block exactly
    assert build.refs(bytes(b[:8]), 0x6F334200, 0x6F334400, BASE) == []


def test_refs_are_in_address_order_and_a_call_lower_than_the_range_is_not_a_ref():
    b = blob()
    b[30] = 0xDD
    struct.pack_into("<i", b, 31, 0x6F334210 - (BASE + 30))
    struct.pack_into("<I", b, 4, 0x6F334210)
    assert [r.split()[0] for r in build.refs(bytes(b), 0x6F334200, 0x6F334400, BASE)] == ["word", "rel32"]
    assert build.refs(bytes(blob()), 0x6F334200, 0x6F334400, BASE) == []


def test_check_refs_counts_only_code_regions_and_compares_with_the_recipe(capsys):
    v = blob()
    struct.pack_into("<I", v, 4, 0x6F334210)
    struct.pack_into("<I", v, 12, 0xAF339E00)            # data region: not counted
    build.check_refs({"expect": {"refs": 1}}, bytes(v), LAY)
    assert "references into the code regions in the base build: 1 (recipe expects 1)" in capsys.readouterr().out
    build.check_refs({}, bytes(v), LAY)
    assert capsys.readouterr().out.strip().endswith("build: 1")
    build.check_refs({"expect": {}}, bytes(v), LAY)
    with pytest.raises(Refuse, match="1 references into the free run from the base build, the recipe expects 0"):
        build.check_refs({"expect": {"refs": 0}}, bytes(v), LAY)
    with pytest.raises(Refuse, match="1 references .* expects 2"):
        build.check_refs({"expect": {"refs": 2}}, bytes(v), LAY)


# ---- hook / assemble / merge / prove -------------------------------------------------------------------------------------

REPLAY = "3e5298fccc61d8d70a"


def hook_case():
    lay = {"base": BASE, "region": {"startup": {"origin": 0x6F1B1A00, "length": 0x20, "kind": "hook"},
                                    "lvhook": {"origin": BASE + 0x20, "length": 9, "kind": "hook", "stock": REPLAY}}}
    new = [{"note": ".startup at x", "new": "00"}, {"note": ".lvhook at y", "new": "00"}, {"note": ".text at z", "new": "11" + REPLAY + "22"}]
    return lay, new


def test_check_hook_passes_and_names_each_failure():
    lay, new = hook_case()
    build.check_hook(lay, new)
    for less in (new[:2], new[1:], [new[0], new[2]]):
        with pytest.raises(Refuse, match="no start-up stub, live-view hook or .text"):
            build.check_hook(lay, less)
    new[2] = {"note": ".text at z", "new": "1122"}
    with pytest.raises(Refuse, match="replayed hook bytes are missing from .text"):
        build.check_hook(lay, new)
    new.append({"note": ".data at q", "new": REPLAY})                  # the replay in another section does not count
    with pytest.raises(Refuse, match="missing from .text"):
        build.check_hook(lay, new)


def test_check_hook_asks_only_for_the_hooks_the_layout_has():
    lay, new = hook_case()
    build.check_hook({**lay, "region": {"lvhook": lay["region"]["lvhook"]}}, new[1:])             # no start-up region: E-P3
    build.check_hook({**lay, "region": {"startup": lay["region"]["startup"]}}, [new[0], {"note": ".text at z", "new": "11"}])   # lvhook dropped
    with pytest.raises(Refuse, match="no start-up stub"):
        build.check_hook({**lay, "region": {}}, new[:2])


def test_check_sites_compares_every_hook_region_and_named_op_with_stock():
    lay, _ = hook_case()
    sc = bytearray(b"\xff" * 0x100)
    sc[0x20:0x29] = bytes.fromhex(REPLAY)
    sc[0x40:0x43] = b"\x01\x02\x03"
    lay["op"] = {"o": {"addr": BASE + 0x40, "stock": "010203", "new": "0a0b0c", "src": "s"}}
    build.check_sites(lay, bytes(sc))
    build.check_sites({"base": BASE, "region": {}}, b"")
    for at, msg in ((0x28, f"hook region lvhook: stock block 0 does not have {REPLAY} at {BASE + 0x20:#x}"),
                    (0x42, f"op o: stock block 0 does not have 010203 at {BASE + 0x40:#x}")):
        bad = bytearray(sc)
        bad[at] ^= 1
        with pytest.raises(Refuse) as e:
            build.check_sites(lay, bytes(bad))
        assert str(e.value) == msg
    lay["op"]["o"]["new"] = "0a0b"                                      # an op that changes the length
    with pytest.raises(Refuse, match="op o: stock"):
        build.check_sites(lay, bytes(sc))
    lay["region"]["lvhook"]["length"] = 10                              # a region longer than its stock bytes
    with pytest.raises(Refuse, match="hook region lvhook: stock"):
        build.check_sites(lay, bytes(sc))


def test_body_ops_are_the_layouts_named_ops_in_the_recipes_order():
    lay = {"base": BASE, "op": {n: {"addr": BASE + a, "stock": "01", "new": "02", "src": n.upper()} for n, a in (("p", 0x10), ("q", 0x20))}}
    assert build.body_ops({}, lay) == [] == build.body_ops({"ops": []}, {"base": BASE})
    assert build.body_ops({"ops": ["q", "p"]}, lay) == [
        {"block": 0, "offset": "0x20", "expect": "01", "new": "02", "note": "q: Q"}, {"block": 0, "offset": "0x10", "expect": "01", "new": "02", "note": "p: P"}]
    with pytest.raises(Refuse, match="op z is not in this body's layout.toml"):
        build.body_ops({"ops": ["z"]}, lay)
    with pytest.raises(Refuse, match="op z is not in this body's layout.toml"):      # a layout without any [op] table
        build.body_ops({"ops": ["z"]}, {"base": BASE})


def test_check_needs_wants_the_op_that_brings_a_region_into_ram():
    lay = {"base": BASE, "region": {"core": {"origin": BASE + 0x100, "length": 0x10, "kind": "code", "needs": "copy"},
                                    "free": {"origin": BASE + 0x200, "length": 0x10, "kind": "code"}},
           "op": {"copy": {"addr": BASE + 0x40, "stock": "01", "new": "0a", "src": "s"}}}
    code, copy = op(BASE + 0x100, "aa", note=".text"), {"block": 0, "offset": "0x40", "new": "0A"}
    build.check_needs(lay, [code], [code, copy])
    build.check_needs(lay, [op(BASE + 0x200, "aa"), op(BASE + 0x300, "aa")], [{"block": 0, "offset": "0x0"}])      # no need, no region; an op without `new`
    for wrong in ([], [{**copy, "new": "0b"}], [{**copy, "offset": "0x41"}], [{**copy, "block": 1}]):
        with pytest.raises(Refuse) as e:
            build.check_needs(lay, [code], [code, *wrong])
        assert str(e.value) == ".text is only in RAM with op copy, which neither the recipe nor its base has"
    # an op is in a region only with all of its bytes: 6 bytes from 0x10C overrun core (ends 0x110), so it is in no region and
    # needs nothing here (check_ops refuses it); its first 4 bytes alone would be in core
    build.check_needs(lay, [op(BASE + 0x10C, "aabbccddeeff")], [])


def test_body_of_and_base_of(monkeypatch, tmp_path):
    assert build.body_of({"body": "e070"}).name == "E-P2"
    with pytest.raises(Refuse, match="the recipe names no body: add body = one of e068, e070, e085"):
        build.body_of({})
    with pytest.raises(Refuse, match="no body 'e101': sdk/bodies has e068, e070, e085"):
        build.body_of({"body": "e101"})
    assert build.base_of({}, E068) == {"stock": E068.stock, "stock_sha256": E068.stock_sha256, "ops": []}
    monkeypatch.setattr(build, "ROOT", tmp_path)
    base = {"stock": E068.stock, "stock_sha256": E068.stock_sha256, "ops": [1]}
    (tmp_path / "b.json").write_text(json.dumps(base))
    assert build.base_of({"base": "b.json"}, E068) == base
    for field in ("stock", "stock_sha256"):
        (tmp_path / "b.json").write_text(json.dumps({**base, field: "other"}))
        with pytest.raises(Refuse, match="b.json is over .*, not the stock file of body e068"):
            build.base_of({"base": "b.json"}, E068)


def test_assemble_drops_exactly_the_replaced_ops_and_appends_the_new_ones():
    base = {"ops": [{"block": 0, "offset": "0x10", "x": 1}, {"block": 0, "offset": "0x20", "x": 2}, {"block": 1, "offset": "0x10", "x": 3},
                    {"block": 0, "offset": "0x30", "x": 4}]}
    got = build.assemble({"replaced": [0x10, 0x20]}, base, [{"n": 1}])
    assert got == [base["ops"][2], base["ops"][3], {"n": 1}]              # block 1's 0x10 is not block 0's
    with pytest.raises(Refuse, match="no longer has the ops this recipe replaces"):
        build.assemble({"replaced": [0x10, 0x99]}, base, [])
    with pytest.raises(Refuse):
        build.assemble({"replaced": [0x10]}, {"ops": [base["ops"][2]]}, [])
    assert build.assemble({}, base, [{"n": 1}]) == [*base["ops"], {"n": 1}]              # nothing replaced


def test_merged_without_a_merge_section_is_the_identity():
    ops = [{"a": 1}]
    assert build.merged({}, {}, ops) is ops


def test_merged_refuses_a_spec_over_another_stock_and_reports_conflicts(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(build, "ROOT", tmp_path)
    base = {"stock": "S.BIN", "stock_sha256": "aa", "ops": []}
    other = {"name": "o", "stock": "S.BIN", "stock_sha256": "aa", "ops": [{"block": 0, "offset": "0x10", "expect": "ff", "new": "01", "note": "o"}]}
    (tmp_path / "o.json").write_text(json.dumps(other))
    mine = [{"block": 0, "offset": "0x20", "expect": "ff", "new": "02", "note": "m"}]
    out = build.merged({"name": "me", "merge": {"specs": ["o.json"]}}, base, mine)
    assert {o["offset"] for o in out} == {"0x10", "0x20"}
    assert "merged with o: 0 change(s) dropped for this recipe, 0 shared" in capsys.readouterr().out
    for field, value in (("stock", "T.BIN"), ("stock_sha256", "bb")):
        (tmp_path / "o.json").write_text(json.dumps({**other, field: value}))
        with pytest.raises(Refuse, match="o.json is not over the base's stock file"):
            build.merged({"name": "me", "merge": {"specs": ["o.json"]}}, base, mine)
    (tmp_path / "o.json").write_text(json.dumps({**other, "ops": [{**other["ops"][0], "offset": "0x20", "new": "09"}]}))
    out = build.merged({"name": "me", "merge": {"specs": ["o.json"]}}, base, mine)          # the recipe's own change wins over another spec's
    assert [o["new"] for o in out] == ["02"] and "1 change(s) dropped" in capsys.readouterr().out
    (tmp_path / "p.json").write_text(json.dumps({**other, "name": "p", "ops": [{**other["ops"][0], "new": "05"}]}))
    (tmp_path / "o.json").write_text(json.dumps(other))
    with pytest.raises(Refuse, match="merge conflicts:\n  "):                                  # two others disagree and neither is ours
        build.merged({"name": "me", "merge": {"specs": ["o.json", "p.json"]}}, base, mine)


def test_prove_returns_the_sha_of_the_patched_file_and_refuses_what_make_refuses():
    stock = bytes(range(256)) * 4
    assert build.prove(stock, []) == hashlib.sha256(stock).hexdigest()
    with pytest.raises(Exception):
        build.prove(stock, [{"block": 0, "offset": "0x0", "expect": "ff", "new": "01", "note": "x"}])


def test_spec_json_with_and_without_a_pin_puts_sha256_after_stock_sha256():
    spec = {"name": "n", "description": "d"}
    base = {"stock": "S", "stock_sha256": "h"}
    j = build.spec_json(spec, base, [{"a": 1}], None)
    assert list(json.loads(j)) == ["name", "description", "stock", "stock_sha256", "ops"] and j.endswith("\n") and "\n \"ops\"" in j
    j = build.spec_json(spec, base, [], "abc")
    assert list(json.loads(j)) == ["name", "description", "stock", "stock_sha256", "sha256", "ops"] and json.loads(j)["sha256"] == "abc"


def test_generate_writes_the_thunks_the_link_script_and_the_header(tmp_path):
    import gen_fw
    build.generate({"link": {"registry": True}}, E068, E068.layout(), E068.table(), tmp_path / "g")
    names = sorted(p.name for p in (tmp_path / "g").iterdir())
    assert names == ["body_gen.h", "body_gen.inc", "ctx.h", "fake_gen.S", "fake_host.c", "fw_gen.h", "fw_syms.ld", "fw_tab.h", "fw_thunks.S", "layout_gen.h", "sdk.ld"]
    assert "_sdk_owner" in (tmp_path / "g/sdk.ld").read_text()
    build.generate({}, E068, E068.layout(), E068.table(), tmp_path / "h", harness=True)
    assert "ENTRY(_start)" in (tmp_path / "h/sdk.ld").read_text()


# ---- against real stock ---------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def real():
    """(stock, base spec, stock block 0, base build's block 0), computed once."""
    stock = (REPO / "firmware" / E068.stock).read_bytes()
    base = json.loads((REPO / "builds/e-p1-v25.json").read_text())
    sc = build.unpack(stock)[0][0].code
    return stock, base, sc, build.check_base({}, base, stock, E068.layout(), sc)


@needs_stock
def test_the_real_base_leaves_the_regions_alone_and_has_its_own_start_up_stub(real):
    stock, base, sc, v25c = real
    assert len(v25c) == len(sc) and v25c[0x205E0:0x205E4] != sc[0x205E0:0x205E4]


@needs_stock
def test_the_real_base_has_the_three_known_false_references_into_the_code_region(real):
    stock, base, sc, v25c = real
    build.check_refs({"expect": {"refs": 3}}, v25c, E068.layout())


@needs_stock
def test_assemble_finds_the_two_ops_stage_zero_replaces(real):
    stock, base, sc, v25c = real
    out = build.assemble({"replaced": [0x205E0, 0x39E72E]}, base, [])
    assert len(out) == len(base["ops"]) - 2


def test_check_base_refuses_a_dirty_region_in_stock_or_in_the_base_build(monkeypatch):
    from types import SimpleNamespace
    size = 0x400000
    clean = b"\xff" * size
    for region, addr, n in (("core", 0x6F334200, 0x1E00), ("data_a", 0xAF339E00, 0x60), ("data_b", 0xAF339E90, 0x130), ("startup", 0, 0)):
        lay = E068.layout()
        lo = (addr & 0x0FFFFFFF | 0x60000000) - BASE
        for where in (lo, lo + n - 1):                       # the first and the last byte of the region
            if not n:
                continue
            bad = bytearray(clean)
            bad[where] = 0
            for sc, v25 in ((bytes(bad), clean), (clean, bytes(bad))):
                monkeypatch.setattr(build.make, "apply", lambda s, ops, v25=v25: (v25, None))
                monkeypatch.setattr(build, "unpack", lambda v: [[SimpleNamespace(code=v)]])
                with pytest.raises(Refuse, match=f"region {region} is not 0xFF in stock and in the base build"):
                    build.check_base({}, {"ops": []}, b"", lay, sc)
    monkeypatch.setattr(build.make, "apply", lambda s, ops: (clean, None))
    monkeypatch.setattr(build, "unpack", lambda v: [[SimpleNamespace(code=v)]])
    assert build.check_base({}, {"ops": []}, b"", E068.layout(), clean) == clean


def test_check_base_does_not_look_past_either_end_of_a_region(monkeypatch):
    from types import SimpleNamespace
    lay = E068.layout()
    for off in (0x6F334200 - 1, 0x6F334200 + 0x1E00):         # the bytes just outside core
        bad = bytearray(b"\xff" * 0x400000)
        bad[off - BASE] = 0
        monkeypatch.setattr(build.make, "apply", lambda s, ops, v=bytes(bad): (v, None))
        monkeypatch.setattr(build, "unpack", lambda v: [[SimpleNamespace(code=v)]])
        build.check_base({}, {"ops": []}, b"", lay, b"\xff" * 0x400000)


# ---- the whole build ----------------------------------------------------------------------------------------------------

def test_main_usage_and_a_refusal_exit_code(tmp_path, capsys):
    assert build.main([]) == 2 and build.main(["--pin"]) == 2 and build.main(["a", "b", "c"]) == 2
    assert build.main([str(SDK / "specs/s0-repro.toml"), "rel/scratch"]) == 1
    assert "refusing: the scratch directory must be an absolute path" in capsys.readouterr().out


def test_main_passes_the_write_mode_through(monkeypatch, tmp_path, capsys):
    got = []
    rep = {"sha256": "S", "ops": 3, "new": [(".text at 1", 4)], "stack": {"f": 4, "g": 8}, "api_table": "0123456789abcdef0000"}
    monkeypatch.setattr(build, "build", lambda r, s, w: got.append((r, s, w)) or rep)
    assert build.main(["r.toml", "/s"]) == 0 and build.main(["r.toml", "/s", "--write-spec"]) == 0 and build.main(["r.toml", "/s", "--pin"]) == 0
    assert build.main(["r.toml", "/s", "--pin", "--write-spec"]) == 0
    assert [w for _, _, w in got] == [None, "plain", "pin", "pin"] and got[0][:2] == (Path("r.toml"), Path("/s"))
    out = capsys.readouterr().out.splitlines()
    assert out[:3] == ["ops 3, API table 0123456789abcdef", "  new: .text at 1", "deepest C function frames: {'g': 8, 'f': 4}"] and out[3] == "sha256 S"


# ---- the FIRMWARE minor digit (#179) ------------------------------------------------------------------------------------------

def test_a_recipe_without_a_digit_defines_nothing():
    spec = {"name": "x", "define": {"A": "1"}}
    assert build.with_digit(spec) is spec


@pytest.mark.parametrize("digit", [0, 6, 7, 9])
def test_the_digit_reaches_the_canary_as_a_define_and_the_callers_wins(digit):
    spec = {"name": "x", "digit": 3, "define": {"A": "1"}}
    assert build.with_digit(spec) == {"name": "x", "digit": 3, "define": {"A": "1", "SDK_DIGIT": 3}}
    assert build.with_digit(spec, digit)["define"] == {"A": "1", "SDK_DIGIT": digit} and spec["define"] == {"A": "1"}
    assert build.with_digit({"name": "x"}, digit) == {"name": "x", "digit": digit, "define": {"SDK_DIGIT": digit}}


@pytest.mark.parametrize("digit", [-1, 10, "7", 7.0, True])
def test_a_digit_that_is_not_one_character_is_refused(digit):
    for args in (({"digit": digit},), ({}, digit)):
        with pytest.raises(Refuse, match="the FIRMWARE screen has one character for it, 0 to 9"):
            build.with_digit(*args)


def test_the_digit_is_not_set_by_a_define():
    with pytest.raises(Refuse, match=r"^SDK_DIGIT is not a \[define\]: use the recipe's top-level `digit`$"):
        build.with_digit({"define": {"SDK_DIGIT": 7}})
