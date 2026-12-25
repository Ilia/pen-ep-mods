"""#133 tests for area_fn.py: the E-P1 proof, the E-P2 source changes, the data recipe, the refusals and the committed part spec.
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_area_fn.py -q     (through calm.sh)
"""
import json, re, struct, sys
from pathlib import Path
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import port_ep2 as p      # noqa: E402
import area_fn as F       # noqa: E402


@pytest.fixture(scope="module")
def built():
    ports = p.collect(["area_base", "area_film", "area_filmhook", "area_fn"])
    return ports, p.build_spec(ports, "e-p2-v27-fn", None)


@pytest.fixture(scope="module")
def e2(tmp_path_factory):
    _, lc = F.one_row(p.P2, F.E2["SD"][0], F.E2["LC"], 175)
    return F.code(F.E2, lc, tmp_path_factory.mktemp("e2")), lc


def text(blob, base):
    return [t for _, _, t in p.disasm(blob, base, base, base + len(blob))]


def test_e1_sources_give_the_shipped_bytes(tmp_path):
    c = F.check_e1(tmp_path)
    assert c["gate"] == p.PB1.at(0x6F332B00, 409) and c["key"] == p.PB1.at(0x6F333000, 42) and c["rhs"] == p.PB1.at(0x6F1B4900, 148)


def test_committed_spec_is_the_port(built):
    ports, spec = built
    want = json.loads((p.ROOT / "builds" / "e-p2-v27-fn.json").read_text())["ops"]
    assert [(o["offset"], o.get("new")) for o in spec["ops"]] == [(o["offset"], o.get("new")) for o in want]
    assert len([x for x in ports if x.a2 is None]) == 11            # 9 of area_fn, 2 of area_film


def test_e2_gate_swaps_both_descriptors_and_keeps_no_e1_id(e2):
    c, lc = e2
    t = text(c["gate"], F.E2["GATE"])
    assert t[0] == f"mov ({F.E2['DEPTH']:#x}),d0" and t[1] == "cmp 0,d0" and t[2].startswith("bne")
    for sd in F.E2["SD"]:
        stores = [x for x in t if re.fullmatch(r"mov d0,\((0x[0-9a-f]+|\d+)\)", x) and int(x[8:-1], 0) in (sd, sd + 4, sd + 8, sd + 12)]
        assert len(stores) == 8, (hex(sd), stores)
    for v in (lc["tmpl"], lc["states"], lc["p3"], 0x6F4A5730, 0x6F4A5AB4, 0x6F4A5418, 0x6F4A579C, 0x6F4A5764, 0x6F4A5AE8):
        assert any(str(v) in x or hex(v) in x for x in t), hex(v)
    for x in t + text(c["key"], F.E2["KEY"]):
        if x.startswith(("mov ", "cmp ")):
            assert not set(p.nums(x)) & set(F.OLD_IDS), x
    assert "cmp 175,d0" in t and "cmp 398,d0" in t and "mov 151,d2" in text(c["key"], F.E2["KEY"])


def test_e2_calls_use_e2_forms(e2):
    c, _ = e2
    targets = F.check_calls(c["gate"], F.E2["GATE"]) + F.check_calls(c["rhs"], F.E2["CODE"])
    assert any(x.startswith("0x6f3383d5[d2],8") for x in targets)          # the post function (I by pair): its form is an E-P2 form
    assert any(x.startswith("0x6f3bdc1d") for x in targets)


def test_refusals_of_the_source_changes():
    with pytest.raises(p.Refused, match="not 2"):
        F.subst("mov\t1,d0\n", [("mov\t1,d0", "mov\t2,d0", 2)])
    with pytest.raises(p.Refused, match="not 8"):
        F.two_descriptors("\tmov\tFN_N,d0\n\tmov\td0,(SD39)\n")
    with pytest.raises(p.Refused, match="without its value"):
        F.two_descriptors("\tclr\td0\n\tmov\td0,(SD39)\n")
    with pytest.raises(p.Refused, match="GATE"):
        F.depth_guard("GATE:\tclr\td0\n", 1)
    src = "".join(f"\tmov\t{v},d0\n\tmov\td0,(SD39{o})\n" for v, o in (("FN_N", ""), ("FN_TMPL", "+4"), ("ST_N", ""), ("ST_P3", "+12")) * 2)
    out = F.two_descriptors(src)
    assert out.count("(SDB") == 8 and "\tmov\tSTB_P3,d0\n\tmov\td0,(SDB+12)" in out


def test_one_row_recipe(e2):
    _, lc = e2
    blob, at = F.one_row(p.P2, F.E2["SD"][0], F.E2["LC"], 175)
    s1 = struct.unpack_from("<13I", blob, at["states"] - F.E2["LC"] + 52)
    assert s1[:8] == (0xFFFF, 0, 0xFFFF, 0, 0x200001, 0x6F40D461, 0x200001, 0x6F40D3EC)
    assert struct.unpack_from("<6H", blob, at["p3"] - F.E2["LC"]) == (0x851, 0, 175, 1, 2000, 0)
    assert struct.unpack_from("<4I", blob, at["group"] - F.E2["LC"]) == (0x851, at["items"] + 2, 1, at["flags"])
    with pytest.raises(p.Refused, match="13-state"):
        F.one_row(p.P2, F.E2["SD"][0] + 4, F.E2["LC"], 175)                  # a word off: the count reads as a pointer


def test_picker_element_and_free_refusals():
    assert F.picker_element(0x6F334100, 1247)[2:4] == struct.pack("<H", 1247)
    assert _differs()
    with pytest.raises(p.Refused, match="not a one-record"):
        F.picker_element(0x6F332600, 1)
    with pytest.raises(p.Refused, match="not free"):
        F.free(0x6F343000 - 4, 8)
    with pytest.raises(p.Refused, match="not free"):
        F.free(0x6F3E0CC5, 4)


def _differs() -> bool:
    """A record whose fields no stock picker record has is refused (x position moved)."""
    r = bytearray(p.PB1.at(0x6F334100, 48))
    struct.pack_into("<H", r, 4, 999)
    keep = p.PB1.at
    p.PB1.at = lambda a, n: bytes(r) if a == 0x6F334100 else keep(a, n)
    try:
        F.picker_element(0x6F334100, 1247)
    except p.Refused:
        return True
    finally:
        p.PB1.at = keep
    return False


def test_check_calls_and_ids_refuse():
    blob = b"\xdd" + struct.pack("<i", 0x6F373A3A - 0x6F343900) + b"\x80\x08"       # call GETRAW,[d2],8: no E-P2 caller uses it
    with pytest.raises(p.Refused, match="callers"):
        F.check_calls(blob, 0x6F343900)
    with pytest.raises(p.Refused, match="E-P1 id"):
        F.check_ids(p.asm1("cmp 174,d0"), 0x6F343900)
