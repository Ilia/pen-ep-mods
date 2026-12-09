"""pytest for the #92 builder and model; also runs the simulator scenarios and the host coverage run.

    python3 -m pytest "research_notes/E-P1 cfg store/test_cfg.py"      (from the repo root, ~1 min: builds three firmwares)
"""
import copy, hashlib, json, re, struct, subprocess, sys, zlib
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools"))
import build_cfg, cfg_model, crap_cfg, make
from oe import unpack

BASE = 0x6F191420
B = ROOT / "build/toolchain/bin/mn10300-elf-"


# ---- the model ----

def test_model_matches_hand_records():
    f = [0] * 30
    f[5] = 0x1234
    s1 = cfg_model.slot(1, f)
    assert s1[0] == 0x43500101 and s1[31] == zlib.crc32(struct.pack("<31I", *s1[:31]))
    f[6] = 0xABCD
    s2 = cfg_model.slot(2, f)
    scen = (HERE / "test/scen.c").read_text()          # the constants the simulator scenarios compare against
    assert f"REC1_CRC = 0x{s1[31]:08X}u" in scen and f"REC2_CRC = 0x{s2[31]:08X}u" in scen


@pytest.mark.parametrize("sa, sb, want", [(254, 255, "B"), (255, 0, "B"), (0, 1, "B"), (7, 7, "A"), (255, 127, "A"), (0, 127, "B"),
                                           (0, 128, "A"), (128, 0, "A"), (5, 4, "A"), (100, 228, "A")])
def test_boot_choice(sa, sb, want):
    a, b = cfg_model.slot(sa, [1] * 30), cfg_model.slot(sb, [2] * 30)
    assert cfg_model.boot(a, b)[0] == want


def test_boot_one_or_none_valid():
    a, b = cfg_model.slot(9, [1] * 30), cfg_model.slot(8, [2] * 30)
    bad = list(a)
    bad[3] ^= 4
    assert cfg_model.boot(bad, b) == ("B", 8)
    assert cfg_model.boot(a, [0] * 32) == ("A", 9)
    assert cfg_model.boot(bad, [0] * 32) == (None, 0)
    assert cfg_model.get(bad, [0] * 32, 3) == 0
    for w in (cfg_model.slot(9, [1] * 30, ver=2), cfg_model.slot(9, [1] * 30, ver=0), cfg_model.slot(9, [1] * 30, magic=0x4351)):
        assert cfg_model.seq_of(w) is None             # a well-formed foreign record is invalid


def test_set_rules():
    a, b = cfg_model.slot(255, [0] * 30), [0] * 32
    assert cfg_model.set_(a, b, 30, 1) == (1, None, None)
    assert cfg_model.set_(a, b, 4, 0) == (2, None, None)
    rc, tgt, new = cfg_model.set_(a, b, 4, 9)
    assert (rc, tgt, new[0], new[5]) == (0, "B", 0x43500100, 9)       # seq wraps 255 -> 0
    assert new[31] == zlib.crc32(struct.pack("<31I", *new[:31]))
    assert cfg_model.set_([0] * 32, [0] * 32, 0, 1)[1] == "A"          # nothing stored: the first record goes to A


def test_vectors_cover_every_case():
    v = cfg_model.vectors(2000)
    rcs = {x[4] for x in v}
    assert rcs == {0, 1, 2}
    acts = {cfg_model.boot(x[0], x[1])[0] for x in v}
    assert acts == {"A", "B", None}
    assert {x[5] for x in v} == {None, "A", "B"}
    assert any(x[0] != [0] * 32 and cfg_model.seq_of(x[0]) is None and cfg_model.seq_of(x[1]) is not None for x in v)
    assert len(cfg_model.pack(v)) == 2000 * 520
    assert cfg_model.pack(v) == cfg_model.pack(cfg_model.vectors(2000))   # deterministic


# ---- the builder ----

@pytest.fixture(scope="module")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("b92")
    return {n: (build_cfg.build(d, n, False), json.loads((d / f"{n}.json").read_text())) for n in build_cfg.BUILDS}, d


def test_ops_are_base_plus_new_rows(built):
    res, d = built
    base = json.loads((ROOT / "builds/e-p1-v26-s0.json").read_text())
    elf_offs = {0x205E0, 0x39E72E, 0x1A2DE0, 0x1A89E0}
    kept = [o for o in base["ops"] if int(o["offset"], 16) not in elf_offs]
    assert len(kept) == len(base["ops"]) - 4
    for name, (digest, spec) in res.items():
        assert spec["ops"][:len(kept)] == kept                                     # every other base op verbatim, in order
        new = spec["ops"][len(kept):]
        extra = 1 if name.endswith("cfgr") else 0
        assert len(new) == {"e-p1-v26-cfg0": 4, "e-p1-v26-cfg": 6, "e-p1-v26-cfgr": 7}[name] + extra
        assert spec["sha256"] == digest and list(spec)[:5] == ["name", "description", "stock", "stock_sha256", "sha256"]
        for o in new[:len(new) - extra]:                                           # all but the ALL RESET call-site patch
            a, n = BASE + int(o["offset"], 16), len(o["new"]) // 2
            assert any(lo <= a and a + n <= hi for lo, hi in build_cfg.ALLOWED)


def test_builds_differ_only_where_the_row_says(built):
    res, _ = built
    stock = (ROOT / "firmware" / build_cfg.STOCK).read_bytes()
    img = {}
    for name, (_, spec) in res.items():
        p, e = make.apply(stock, spec["ops"])
        assert not make.verify(stock, p, e)
        img[name] = unpack(p)[0][0].code
    cfg, cfgr, cfg0 = img["e-p1-v26-cfg"], img["e-p1-v26-cfgr"], img["e-p1-v26-cfg0"]
    diff = [i for i in range(len(cfg)) if cfg[i] != cfgr[i]]
    spans = [(i + BASE) for i in diff]
    assert all(0x6F336600 <= a < 0x6F336700 or 0x6F38D507 <= a < 0x6F38D50E for a in spans)       # cfgr = cfg + stub + the call site only
    assert any(0x6F38D507 <= a < 0x6F38D50E for a in spans) and any(0x6F336600 <= a < 0x6F336622 for a in spans)
    unit0 = cfg0[0x6F336400 - BASE:0x6F3366FC - BASE]
    assert unit0 == b"\xff" * 0x2FC                 # cfg0 has no unit and no `s`: the claimed run stays 0xFF up to its `done` byte


def test_reset_site_calls_the_stub(built):
    _, spec = built[0]["e-p1-v26-cfgr"]
    op = spec["ops"][-1]
    new = bytes.fromhex(op["new"])
    assert BASE + int(op["offset"], 16) == 0x6F38D507 and op["expect"] == "dd4efcfbff0004"
    assert new[0] == 0xDD and new[5:] == b"\x00\x04" and len(new) == 7
    assert 0x6F38D507 + struct.unpack("<i", new[1:5])[0] == 0x6F336600


def test_builder_refuses_a_moved_site(tmp_path, monkeypatch):
    monkeypatch.setattr(build_cfg, "RESET_STOCK", bytes.fromhex("dd4efcfbff0005"))
    with pytest.raises(AssertionError):
        build_cfg.build(tmp_path, "e-p1-v26-cfgr", False)


def test_builder_refuses_a_claim_overlap(tmp_path, monkeypatch):
    monkeypatch.setattr(build_cfg, "readme_rows", lambda: [("| 0x6F336500-0x6F336510 | #99 something |", [(0x6F336500, 0x6F336511)])])
    with pytest.raises(AssertionError, match="overlaps the #92 claim"):
        build_cfg.build(tmp_path, "e-p1-v26-cfg", False)


def test_builder_refuses_writing_outside_the_claim(tmp_path, monkeypatch):
    monkeypatch.setattr(build_cfg, "ALLOWED", [(0x6F336400, 0x6F336500)])
    with pytest.raises(AssertionError, match="outside the places"):
        build_cfg.build(tmp_path, "e-p1-v26-cfg", False)


def test_make_refuses_a_changed_stock_expectation(built):
    _, spec = built[0]["e-p1-v26-cfg"]
    bad = copy.deepcopy(spec["ops"])
    i = next(i for i, o in enumerate(bad) if o["note"].startswith(".cfg"))
    bad[i]["expect"] = "00" * (len(bad[i]["new"]) // 2)
    stock = (ROOT / "firmware" / build_cfg.STOCK).read_bytes()
    with pytest.raises(SystemExit):
        make.apply(stock, bad)


def test_elf_layout(built):
    _, d = built
    for name in build_cfg.BUILDS:
        elf = d / name / "t.elf"
        nm = subprocess.run([f"{B}nm", elf], capture_output=True, text=True).stdout
        syms = {m[3]: int(m[1], 16) for m in re.finditer(r"^([0-9a-f]+) (\w) (\S+)$", nm, flags=re.M)}
        assert syms["_done"] == 0xAF3366FC
        if name != "e-p1-v26-cfg0":
            assert syms["_s"] == 0xAF3366F8 and syms["_cfg_get"] == 0x6F336400
            assert syms["_cfg_reset"] < 0x6F336600
        sz = subprocess.run([f"{B}size", "-A", elf], capture_output=True, text=True).stdout
        sizes = {m[1]: int(m[2]) for m in re.finditer(r"^(\.\w+)\s+(\d+)", sz, flags=re.M)}
        assert sizes.get(".bss", 0) == 0 and sizes.get(".cfg", 0) <= 512
    ms = lambda p: dict(re.findall(r"^\s+(\w+)\s+\(\w+\) : ORIGIN = (0x[0-9A-F]+)", p.read_text(), flags=re.M))
    prod, tst = ms(HERE / "src/cfg.ld"), ms(HERE / "test/test.ld")
    assert prod and all(tst[k] == v for k, v in prod.items())      # the test link uses the production memory map


def test_cfg_and_cfgr_share_one_unit(built):
    res, _ = built
    unit = lambda n: [o["new"] for o in res[n][1]["ops"] if o["note"].startswith(".cfg")]
    assert unit("e-p1-v26-cfg") == unit("e-p1-v26-cfgr") and len(unit("e-p1-v26-cfg")[0]) // 2 <= 512


def test_pinned_specs_match_the_build(built):
    res, _ = built
    for n, (digest, _) in res.items():
        p = ROOT / "builds" / f"{n}.json"
        if p.exists():                                  # written by `build_cfg.py --write`
            assert json.loads(p.read_text())["sha256"] == digest


# ---- the simulator scenarios and the host coverage run ----

@pytest.mark.parametrize("variant", [1, 2, 3, 4])
def test_simulator_scenarios(variant, tmp_path):
    vec = tmp_path / "vectors.bin"
    vec.write_bytes(cfg_model.pack(cfg_model.vectors(2000)))
    r = subprocess.run([str(HERE / "test/run.sh"), str(tmp_path / f"v{variant}"), str(variant), "", str(vec)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_host_crap_under_30(tmp_path):
    assert crap_cfg.main(tmp_path) == 0


def test_parse_and_complexity_helpers(tmp_path):
    g = tmp_path / "x.gcov"
    g.write_text("function f called 1 returned 100% blocks executed 100%\n        1:    5:int f(void)\n    #####:    6:x\nbranch  0 taken 50%\nbranch  1 never executed\n-:7:\n")
    assert crap_cfg.parse(g) == {"f": (0.5, 0.5)}
    src = tmp_path / "y.c"
    src.write_text("static int f(int a)\n{\n\tif (a && 1)\n\t\treturn a ? 1 : 2;\n\twhile (a) a--;\n\treturn 0;\n}\n")
    assert crap_cfg.functions(src) == {"f": 1 + 4}
