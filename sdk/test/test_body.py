"""#177: sdk/body.py, the three body folders, and what the generators make of each: loading and refusals, body_gen.h / .inc,
golden copies per body, every body's table against its own stock file, the parts of the link script that depend on the body,
and the shared C compiled with every body's numbers."""
import re
import tomllib

import pytest

import body
import build
import gen_fw
import gen_ld
from conftest import E068, REPO, SDK, needs_toolchain
from test_exact import check_golden

CODES = ["e068", "e070", "e085"]


# ---- loading ----------------------------------------------------------------------------------------------------------

def test_the_bodies_and_their_places():
    assert body.bodies() == CODES
    b = body.load("e070")
    assert (b.code, b.name, b.base, b.ram) == ("e070", "E-P2", 0x6F181420, (0x60000000, 0x60500000))
    assert b.path == SDK / "bodies/e070" and b.layout()["base"] == b.base and b.table()["func"][0]["name"] == "fw_plane_clear"


def good() -> str:
    return ('code = "e999"\nname = "X"\nstock = "S"\nstock_sha256 = "h"\nblock = [16, 32]\nram = [0, 8]\n'
            '[const]\nA_1 = { v = 0, src = "s" }\nB = { v = 0xFFFFFFFF, src = "t" }\n')


def put(tmp_path, text):
    (tmp_path / "e999").mkdir(exist_ok=True)
    (tmp_path / "e999/body.toml").write_text(text)
    return tmp_path


def test_load_refuses_unknown_bodies_and_malformed_files(tmp_path):
    b = body.load("e999", put(tmp_path, good()))
    assert b.block == (16, 32) and b.const["B"]["v"] == 0xFFFFFFFF and b.path == tmp_path / "e999"
    with pytest.raises(body.BodyError, match="no body 'e1': sdk/bodies has e999"):
        body.load("e1", tmp_path)
    for old, new, msg in [('name = "X"\n', "", "must have exactly"), ('name = "X"\n', 'name = "X"\nmore = 1\n', "must have exactly"),
                          ('code = "e999"', 'code = "e998"', "body.toml says code 'e998'"), ("A_1", "a_1", "constant a_1 needs"),
                          ("v = 0,", "v = -1,", "constant A_1"), ("0xFFFFFFFF", "0x100000000", "constant B"), ("v = 0,", 'v = "0",', "constant A_1"),
                          ("v = 0,", "v = true,", "constant A_1"), ('src = "s"', 'src = ""', "constant A_1"), ("v = 0, ", "", "constant A_1")]:
        assert old in good()
        with pytest.raises(body.BodyError, match=msg):
            body.load("e999", put(tmp_path, good().replace(old, new, 1)))
    with pytest.raises(body.BodyError) as e:                            # the message lists the fields, comma-separated
        body.load("e999", put(tmp_path, good().replace('name = "X"\n', "", 1)))
    assert str(e.value) == f"e999: body.toml must have exactly {', '.join(body.FIELDS)}" and "exactly code, name, " in str(e.value)


def test_literals_header_and_include():
    assert [body.literal(v) for v in (0, 60, 0x5FFFFFFF, 0x60000000, 0xAEE20000)] == ["0", "60", "1610612735", "0x60000000u", "0xaee20000u"]
    b = body.Body("e999", "X", "S", "h", (16, 32), (0, 8), {"A": {"v": 7, "src": "seven"}})
    assert body.render_header(b).splitlines()[1:] == ["#ifndef BODY_GEN_H", "#define BODY_GEN_H", "#define SDK_BODY_E999 1   /* X */", "",
                                                      "#ifndef A", "#define A 7   /* seven */", "#endif", "#endif"]
    fn = {"name": "fw_info", "regs": ["d2"], "frame": 8}
    t = {"func": [{**fn, "name": "fw_other"}, fn], "data": [{"name": "CELL", "addr": 0x60000010}]}
    lay = {"region": {"startup": {}, "lvhook": {"stock": "00ff"}}}
    assert body.render_inc(b, t, lay).splitlines()[1:] == ["\t.set\tSDK_BODY, 0x999", "\t.set\tA, 0x7", "\t.set\tCELL, 0x60000010", "\t.set\tHAVE_STARTUP, 1",
        "\t.set\tHAVE_LVHOOK, 1", "\t.macro\tLV_REPLAY", "\t.byte\t0x00, 0xff", "\t.endm", "\t.macro\tCALL_FW_INFO", "\tcall\tFWA_fw_info,[d2],8", "\t.endm"]
    bare = body.render_inc(b, {"func": []}, {"region": {}})
    assert "HAVE_" not in bare and ".macro" not in bare and "CELL" not in bare


# ---- every body -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("code", CODES)
def test_golden_files_of_each_body(code):
    b = body.load(code)
    t, lay = b.table(), b.layout()
    link = {"registry": True, "owner": "ov_tick"}
    files = {**body.outputs(b, t, lay), "layout_gen.h": gen_ld.render_header(lay), "sdk.ld": gen_ld.render(lay, link),
             "sdk_harness.ld": gen_ld.render(lay, link, True), "fw_gen.h": gen_fw.render_header(t), "fw_syms.ld": gen_fw.render_syms(t), "fw_thunks.S": gen_fw.render_thunks(t)}
    for name in ("body_gen.h", "body_gen.inc") if code == "e068" else [n for n in files if n != "ctx.h"]:      # the rest of e068: test_exact.py
        check_golden(f"{code}_{name}", files[name])


@pytest.mark.parametrize("code", CODES)
def test_each_table_and_layout_validates_and_matches_its_own_stock_file(code):
    import oe
    b = body.load(code)
    t, lay = b.table(), b.layout()
    gen_fw.validate(t, b)
    gen_ld.validate(lay)
    assert tomllib.loads((SDK / "VERSIONS").read_text())["api_table"][code] == gen_fw.table_hash(t)
    assert f"{b.stock_sha256}  {b.stock}" in (REPO / "firmware/SHA256SUMS").read_text()
    if not (REPO / "firmware" / b.stock).exists():
        pytest.skip(f"firmware/{b.stock} is not present")
    sc = oe.unpack((REPO / "firmware" / b.stock).read_bytes())[0][0].code
    assert b.base + len(sc) <= b.block[1]
    assert gen_fw.check_stock(t, sc, b.base) == []
    build.check_sites(lay, sc)
    for n, r in lay["region"].items():
        lo = (r["origin"] & 0x0FFFFFFF | 0x60000000) - b.base
        assert "stock" in r or sc[lo:lo + r["length"]] == b"\xff" * r["length"], n
        assert (r["kind"] == "hook") or "stock" not in r


def test_a_table_does_not_fit_another_body():
    e2 = body.load("e070")
    with pytest.raises(gen_fw.TableError, match="is outside block 0 / RAM"):
        gen_fw.validate(e2.table(), E068)                   # the RAM bound of the E-P1 refuses the E-P2's cells
    with pytest.raises(gen_fw.TableError, match="is outside block 0 / RAM"):
        gen_fw.validate(body.load("e085").table(), e2)


@pytest.mark.parametrize("code", CODES)
def test_the_marks_colours_never_touch_a_stock_colour_and_both_marks_read_as_zebra(code):
    c = {n: x["v"] for n, x in body.load(code).const.items()}
    ours = [c[n] for n in ("PAL_PEAK", "PAL_ZEBRA", "PAL_OUTLINE", "PAL_WARN", "PAL_GREEN", "PAL_YELLOW") if n in c]
    assert len(set(ours)) == len(ours) and all(max(2, c["PAL_FIRST"]) <= v < 8 for v in ours)
    if "SA_SET" in c:                                       # the assembled marks body ORs the two (sa.S)
        assert c["PAL_PEAK"] | c["PAL_ZEBRA"] == c["PAL_ZEBRA"]
    assert c["PLANE_PITCH"] >= c["PLANE_W"] and c["PLANE_W"] % 4 == 0 and c["PLANE_H"] == 240


def test_the_claims_of_the_other_e_p3_and_e_p2_builds_are_kept_out():
    for code, spans in (("e085", [(0x6EA7D800, 0x6EA7E000), (0x6EA7E000, 0x6EA7E800), (0x6EA7F000, 0x6EA7F010)]),
                        ("e070", [(0x6F342800, 0x6F342C00), (0x6F354600, 0x6F354E20), (0x6F359600, 0x6F35B600), (0x6F4F0000, 0x6F4F8000)])):
        b = body.load(code)
        for lo, hi in spans:
            assert any(k[0] <= lo and hi <= k[1] for k in b.layout()["keep_out"]), hex(lo)


# ---- what the link script takes from the body -------------------------------------------------------------------------

def test_dropping_a_hook_region_discards_its_section_and_moves_the_entry():
    lay = E068.layout()
    t = gen_ld.render(gen_ld.select(lay, {"drop": ["startup", "battcap"]}), {})
    assert "ENTRY(s0_lvhook)" in t and "SIZEOF(.startup)" not in t and "} > startup" not in t and "*(.gnu*) *(.startup) *(.battcap) }" in t
    t = gen_ld.render(gen_ld.select(lay, {"drop": ["lvhook"]}), {})
    assert "ENTRY(s0_startup)" in t and "SIZEOF(.lvhook)" not in t and "*(.gnu*) *(.lvhook) }" in t
    assert gen_ld.select(lay, {}) == lay and "lvhook" in lay["region"]
    for bad in ("core", "nope"):
        with pytest.raises(gen_ld.LayoutError, match=f"drop: {bad} is not a hook region of this body"):
            gen_ld.select(lay, {"drop": [bad]})


def test_default_symbols_and_the_recipes_addresses():
    lay = {"default_sym": {"A": "sdk_none", "B": "sdk_none"}}
    assert gen_ld.symbols({}, {}) == []
    assert gen_ld.symbols(lay, {"sym": {"B": 0x6F354600}}) == ["A = sdk_none;", "B = 0x6f354600;"]
    with pytest.raises(gen_ld.LayoutError, match=r"sym: C, D is not in this body's \[default_sym\]"):
        gen_ld.symbols(lay, {"sym": {"D": 1, "C": 1}})
    t = gen_ld.render(body.load("e070").layout(), {"sym": {"PEAK_BODY": 0x6F354600}})
    assert "INCLUDE fw_syms.ld\nSD_BODY = sdk_none;\nPEAK_BODY = 0x6f354600;\n" in t
    assert "sdk_none" not in gen_ld.render(body.load("e070").layout(), {}, True)            # the tests bring their own doubles


def test_the_command_lines_take_a_body(tmp_path, capsys):
    assert gen_fw.main([str(tmp_path), "--body", "e085"]) == 0 and gen_ld.main([str(tmp_path), "--body", "e085"]) == 0
    assert "0x6e630d6b" in (tmp_path / "fw_syms.ld").read_text() and "0x6ea6d000" in (tmp_path / "sdk.ld").read_text()
    assert gen_fw.body_arg(["x"])[1].code == "e068" and gen_fw.body_arg(["--body", "e070", "x", "--check"])[0] == ["x", "--check"]
    with pytest.raises(body.BodyError, match="^no body '':"):          # --body with nothing after it asks for the body ''
        gen_fw.body_arg(["x", "--body"])
    # --body and its code are cut out wherever they stand, the rest kept in order
    assert gen_fw.body_arg(["a", "b", "--body", "e070", "c", "d"])[0] == ["a", "b", "c", "d"]
    assert gen_fw.body_arg(["--body", "e070", "x", "y", "z"])[0] == ["x", "y", "z"]


# ---- the shared sources -----------------------------------------------------------------------------------------------

def code_text(p) -> str:
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", p.read_text(), flags=re.S)


def test_no_address_of_a_body_stands_in_the_shared_sources():
    seen = []
    for d in ("features", "rt", "hook", "include"):
        for p in (SDK / d).rglob("*.[chS]"):
            seen += [f"{p.name}: {a}" for a in re.findall(r"0x[6A][0-9A-Fa-f]{7}\b", code_text(p))]
            assert "SDK_BODY_" not in code_text(p), p.name       # a feature asks for a number, never which body it is on
    assert seen == []


COMPILES = {"e068": {"ov", "ov_widgets", "film", "meter", "pct", "osd", "demo", "text"}, "e085": {"ov", "demo", "text"}}
COMPILES["e070"] = COMPILES["e068"]
SOURCES = {"ov": ("features/ov/ov.c", {}), "ov_widgets": ("features/ov/ov.c", {"OV_WIDGETS": "1"}), "film": ("features/film/film.c", {"OV_WIDGETS": "1"}),
           "meter": ("features/meter/meter.c", {"OV_WIDGETS": "1"}), "pct": ("features/batt/pct.c", {"OV_WIDGETS": "1"}), "osd": ("rt/osd.c", {"FONT_EXTRA": "1"}),
           "demo": ("features/demo/demo.c", {}), "text": ("rt/text.c", {})}


@needs_toolchain
@pytest.mark.parametrize("code", CODES)
def test_the_shared_c_compiles_where_the_body_has_its_numbers_and_only_there(code, tmp_path):
    b = body.load(code)
    build.generate({}, b, b.layout(), b.table(), tmp_path / "gen")
    ver = tomllib.loads((SDK / "VERSIONS").read_text())
    ok = set()
    for name, (src, defs) in SOURCES.items():
        try:
            build.compile_unit(0, "c", SDK / src, {"define": defs}, ver, tmp_path / "gen", tmp_path)
            ok.add(name)
        except build.Refuse as e:
            assert "undeclared" in str(e)                   # a missing number, by name
    assert ok == COMPILES[code]
