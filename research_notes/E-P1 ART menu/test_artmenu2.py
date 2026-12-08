"""Checks for build_artmenu2.py (e-p1-v26-artmenu2) and harness.S; every expected value is written out by hand from the stock disassembly.
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_artmenu2.py -q
The simulator tests run the REAL block-0 code (variant function 0x6F3E1F60, condition engine 0x6F35D71F) of the built image in mn10300-elf-run."""
import json, re, struct, subprocess, sys
from pathlib import Path
import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import build_artmenu2 as B
import simlib
sys.path.insert(0, str(B.ROOT / "tools"))
import make, merge_specs
from oe import unpack

BASE = 0x6F191420
TOOLS = B.ROOT / "build/toolchain/bin"
SPEC = B.ROOT / "builds/e-p1-v26-artmenu2.json"
V25 = json.loads((B.ROOT / "builds/e-p1-v25.json").read_text())
FL08 = json.loads((B.ROOT / "builds/e-p1-v26-fl08.json").read_text())
STOCK = (B.ROOT / "firmware" / V25["stock"]).read_bytes()
B0 = unpack(STOCK)[0][0].code
PARTS = ("fl08", "sa-both2", "ar6bx")
CTX = 0x6F4BDF30                                  # menu context table, 44 x 24 B: {u16 screen, u16 item, u32 variant, ...}
REC = 0x6F3E7DAC                                  # grey-condition records, 12 B: {u32 item, u32 list ptr, u8 n, 3 pad}
PRED = 0x6F3E7780                                 # predicate table, u32 code pointers
SCREENS = 0x6F4778AC                              # screen descriptors, 24 B each, index 1..40
# the three rows: item -> (record, stock list pointer, stock list, new list pointer, new list)
ROWS = {30: (0x6F3E85D4, 0x6F3E7BFE, [3, 4, 8, 9, 10, 11], 0x6F3304C0, [3, 4, 9, 10, 11]),
        264: (0x6F3E8364, 0x6F3E7B00, [4, 8, 9, 10, 11], 0x6F3304C1, [4, 9, 10, 11]),
        399: (0x6F3E8580, 0x6F3E7BDC, [4, 8, 9, 10, 11], 0x6F3304C1, [4, 9, 10, 11])}
# settings of the dial positions (168, 408, 35, 65): 168 = dial group (1 = SCN/ART), 408 = 0 SCN / 1 ART, 35 = mode code, 65 = movie flag
ART, SCN, P, MART, IAUTO = (1, 1, 70, 0), (1, 0, 19, 0), (0, 1, 3, 0), (2, 1, 78, 0), (2, 0, 67, 0)
MODES = {"ART": ART, "SCN": SCN, "P": P, "movie ART": MART, "iAUTO": IAUTO}
VARIANT = {"ART": 0, "SCN": 1, "P": 0, "movie ART": 2, "iAUTO": 0}          # artmenu2 (stock: ART is 2)
SCREEN_OF = {0: 5, 1: 6, 2: 7}                                              # ctx table entries 26, 27, 28
# greyed (1) / enabled (0) per item and mode, in the order of MODES; produced by the real engine in the simulator, written out here
GREY_NEW = {30: (0, 1, 0, 1, 0), 264: (0, 1, 0, 1, 0), 399: (0, 1, 0, 1, 0), 2215: (1, 1, 0, 1, 1), 267: (1, 1, 0, 1, 1),
            417: (0, 0, 0, 1, 1), 36: (0, 1, 0, 0, 0)}
GREY_V25 = {**GREY_NEW, 30: (1, 1, 0, 1, 0), 264: (1, 1, 0, 1, 0), 399: (1, 1, 0, 1, 0)}


def u32(b, a): return struct.unpack_from("<I", b, a - BASE)[0]
def u16(b, a): return struct.unpack_from("<H", b, a - BASE)[0]


def dis(code: bytes, start: int, stop: int, tmp_path) -> str:
    p = tmp_path / "d.bin"
    p.write_bytes(code)
    out = subprocess.run([str(TOOLS / "mn10300-elf-objdump"), "-D", "-b", "binary", "-m", "am33-2", f"--adjust-vma={BASE:#x}",
                          f"--start-address={start:#x}", f"--stop-address={stop:#x}", str(p)], capture_output=True, text=True, check=True).stdout
    return "\n".join(re.sub(r"^(\S+:)\t[0-9a-f ]+\t", r"\1\t", l) for l in out.splitlines() if re.match(r"^[0-9a-f]+:\t", l))   # "addr:\tmnemonic operands"


def image(ops):
    patched, edits = make.apply(STOCK, ops)
    assert make.verify(STOCK, patched, edits) == []
    return unpack(patched)[0][0].code


def part_ops(name): return json.loads((B.ROOT / f"builds/e-p1-v26-{name}.json").read_text())["ops"]


@pytest.fixture(scope="module")
def built():
    spec = json.loads(SPEC.read_text())
    merged, rep = merge_specs.merge(V25["ops"], {n: part_ops(n) for n in PARTS + ("artmenu2",)})
    return {"spec": spec, "b0": image(spec["ops"]), "v25": image(V25["ops"]), "artmenu": image(part_ops("artmenu")),
            "merged": image(merged), "merge_report": rep}


def groups(b, screen):
    """[(header item, [items])] of a Custom Menu screen (template = descriptor word 1, 9 group pointers)."""
    tpl = u32(b, SCREENS + 24 * screen + 4)
    out = []
    for i in range(9):
        g = u32(b, tpl + 4 * i)
        items, n = u32(b, g + 4), u32(b, g + 8)
        out.append((u32(b, g), [u16(b, items + 2 * j) for j in range(n)]))
    return out


def records(b):
    out = {}
    for i in range(256):
        r = REC + 12 * i
        n = b[r + 8 - BASE]
        out[u32(b, r)] = (r, u32(b, r + 4), list(b[u32(b, r + 4) - BASE:u32(b, r + 4) - BASE + n]))
    return out


def test_ops_are_v25_plus_variant_list_and_three_records(built):
    ops, v = built["spec"]["ops"], V25["ops"]
    digit = next(o for o in FL08["ops"] if o["offset"] == "0x205E0")
    assert [o["offset"] for o in v if o not in ops] == ["0x205E0"] and [o for o in ops[:len(v)] if o not in v] == [digit]
    assert [o["offset"] for o in ops[len(v):]] == ["0x250B9B", "0x19F0A0", "0x2571B8", "0x256F48", "0x257164"]
    assert built["spec"]["name"] == "e-p1-v26-artmenu2" and "sha256" not in built["spec"] and built["spec"]["stock_sha256"] == V25["stock_sha256"]
    assert built["spec"]["stock"] == V25["stock"] and len(ops) == len(v) + 5 and all(o["block"] == 0 for o in ops[len(v):])


def test_new_ops_are_these_bytes(built):
    new = {o["offset"]: (o["expect"], o["new"]) for o in built["spec"]["ops"][-5:]}
    assert new == {"0x250B9B": ("ca25", "ca20"),                                    # bra +0x25 -> bra +0x20 (0x6F3E1FE0 -> 0x6F3E1FDB)
                   "0x19F0A0": ("ffffffffff", "0304090a0b"),                         # list [3, 4, 9, 10, 11]
                   "0x2571B8": ("fe7b3e6f06", "c004336f05"),                         # item 30:  ptr 0x6F3E7BFE n 6 -> ptr 0x6F3304C0 n 5
                   "0x256F48": ("007b3e6f05", "c104336f04"),                         # item 264: ptr 0x6F3E7B00 n 5 -> ptr 0x6F3304C1 n 4
                   "0x257164": ("dc7b3e6f05", "c104336f04")}                         # item 399: ptr 0x6F3E7BDC n 5 -> ptr 0x6F3304C1 n 4
    for o in built["spec"]["ops"][-5:]:
        assert len(o["expect"]) == len(o["new"]) and o["note"]


def test_committed_spec_is_regenerated(tmp_path):
    B.main(str(tmp_path / "x.json"))
    assert (tmp_path / "x.json").read_text() == SPEC.read_text()


def test_command_line_writes_the_named_file(tmp_path):
    r = subprocess.run([sys.executable, "-I", str(HERE / "build_artmenu2.py"), str(tmp_path / "y.json")], capture_output=True, text=True, check=True)
    assert r.stdout == f"{tmp_path / 'y.json'}: 198 ops\n"
    assert (tmp_path / "y.json").read_text() == SPEC.read_text()


def test_layout_shares_equal_lists_and_tails(monkeypatch):
    monkeypatch.setattr(B, "ITEMS", {1: (0, 0, [], [5, 6]), 2: (0, 0, [], [5, 6]), 3: (0, 0, [], [6]), 4: (0, 0, [], [7])})
    where, blob = B.layout()
    assert blob == bytes([5, 6, 7]) and where == {1: B.LISTS, 2: B.LISTS, 3: B.LISTS + 1, 4: B.LISTS + 2}


def test_ops_refuses_a_second_digit_op():
    one, two = {"offset": "0x205E0", "n": 1}, {"offset": "0x205E0", "n": 2}
    assert B.ops([one], [one])[:1] == [one]
    with pytest.raises(AssertionError):
        B.ops([one, two], [one])
    with pytest.raises(StopIteration):
        B.ops([one], [{"offset": "0x205E1"}])


def test_main_defaults_to_builds_under_root(tmp_path, monkeypatch, capsys):
    (tmp_path / "builds").mkdir()
    for n in ("e-p1-v25", "e-p1-v26-fl08"):
        (tmp_path / "builds" / f"{n}.json").write_text((B.ROOT / "builds" / f"{n}.json").read_text())
    monkeypatch.setattr(B, "ROOT", tmp_path)
    B.main()
    assert (tmp_path / "builds/e-p1-v26-artmenu2.json").read_text() == SPEC.read_text()
    assert capsys.readouterr().out == f"{tmp_path / 'builds/e-p1-v26-artmenu2.json'}: 198 ops\n"


def test_block0_differs_from_v25_only_at_digit_branch_list_and_records(built):
    a, b = built["v25"], built["b0"]
    diff = {BASE + i for i in range(len(a)) if a[i] != b[i]}
    digit = {BASE + i for i in range(0x205E0, 0x205F2) if a[i] != b[i]}
    assert digit and b[0x205E0:0x205E2] == bytes.fromhex("8036")           # mov 0x36,d0: minor digit 6, as fl08 / sa-both2 / ar6bx
    # the pointer's top byte 0x6F is the same before and after; its three low bytes and the count change
    rec = {BASE + 0x2571B8 - 4 + k for k in (4, 5, 6, 8)} | {0x6F3E8364 + k for k in (4, 5, 6, 8)} | {0x6F3E8580 + k for k in (4, 5, 6, 8)}
    rec = {0x6F3E85D4 + k for k in (4, 5, 6, 8)} | {0x6F3E8364 + k for k in (4, 5, 6, 8)} | {0x6F3E8580 + k for k in (4, 5, 6, 8)}
    assert diff - digit == {0x6F3E1FBC} | {0x6F3304C0 + k for k in range(5)} | rec


def test_variant_branch_disassembly(built, tmp_path):
    stock, new = dis(B0, 0x6F3E1FB9, 0x6F3E1FE0, tmp_path), dis(built["b0"], 0x6F3E1FB9, 0x6F3E1FE0, tmp_path)
    assert "bra\t0x6f3e1fe0" in stock and "bra\t0x6f3e1fdb" not in stock
    assert "bra\t0x6f3e1fdb" in new and "bra\t0x6f3e1fe0" not in new
    tail = dis(built["b0"], 0x6F3E1FDB, 0x6F3E1FE4, tmp_path)
    for frag in ("6f3e1fdb:\tclr\td0", "cmp\t83,d1", "bne\t0x6f3e1ffb", "6f3e1fe0:\tmov\t2,d0"):
        assert frag in tail, (frag, tail)
    # the ART path arrives with d1 = setting 408 = 1 (0/1 value list), so `cmp 83,d1` falls to the return with d0 = 0
    body = dis(B0, 0x6F3E1FA6, 0x6F3E1FBB, tmp_path)
    for frag in ("mov\t408,d0", "call\t0x6f34ca1e,[d2,d3],12", "mov\td0,d1", "mov\t1,d0", "cmp\t0,d1", "beq\t0x6f3e1ffb"):
        assert frag in body, (frag, body)


def callers(target):
    """Addresses of the `call target` instructions in stock block 0 (0xDD: 32-bit displacement, 0xCD: 16-bit displacement)."""
    out = []
    for i in range(len(B0) - 8):
        d = struct.unpack_from("<i", B0, i + 1)[0] if B0[i] == 0xDD else struct.unpack_from("<h", B0, i + 1)[0] if B0[i] == 0xCD else None
        if d is not None and BASE + i + d == target:
            out.append(BASE + i)
    return out


def test_only_the_custom_tab_handler_asks_the_variant_function_with_mask_8(tmp_path):
    assert callers(0x6F3E1F60) == [0x6F3E1A80, 0x6F3E38BF, 0x6F3E3BA5]        # the push 0x6F3E1A6D, 0x6F3E38B4 and the lookup 0x6F3E3B91
    pushes = callers(0x6F3E1A6D)
    assert len(pushes) == 10
    with_mask_8 = [hex(a) for a in pushes if bytes([0x85, 0x08]) in B0[a - BASE - 8:a - BASE]]    # `mov 8,d1` just before the call
    assert with_mask_8 == ["0x6f3bc9fd"]
    text = dis(B0, 0x6F3BC9F5, 0x6F3BCA02, tmp_path)
    for frag in ("mov\t2107,d0", "mov\t8,d1", "call\t0x6f3e1a6d,[d2,d3,a2,a3],40"):
        assert frag in text, (frag, text)


def test_context_table_maps_the_variants_to_screens_5_6_7():
    ent = lambda i: [u16(B0, CTX + 24 * i + 2 * j) for j in range(12)]
    assert [ent(i)[:2] + [u32(B0, CTX + 24 * i + 4)] for i in (26, 27, 28)] == [[5, 0x83B, 0], [6, 0x83B, 1], [7, 0x83B, 2]]
    assert ent(26)[4:] == ent(27)[4:] == ent(28)[4:] == [0, 0x60, 0, 0, 0, 0, 0x3B52, 0x6F3E]     # the same handler 0x6F3E3B52 for all three
    assert [i for i in range(44) if u16(B0, CTX + 24 * i + 2) == 0x83B] == [26, 27, 28]


def test_screens_6_and_7_are_5_without_rows(built):
    g5, g6, g7 = (groups(B0, s) for s in (5, 6, 7))
    assert [h for h, _ in g5] == list(range(2107, 2116)) == [h for h, _ in g7]
    assert g5[0][1] == [36, 256, 257, 118, 267, 55, 417] and g5[4][1] == [90, 2, 158, 9, 221, 175, 360, 272, 261, 2215]
    assert g7[0][1] == [36, 256, 257, 118, 55, 417] and g7[4][1] == [90, 2, 158, 9, 221, 175, 360, 272, 261]
    assert all(a == b for i, (a, b) in enumerate(zip(g5, g7)) if i not in (0, 4))
    assert g6[0][1] == [256, 55, 417]
    # the rows: artmenu2 alone (on v25) has PEAKING in screen 5 group A only; merged with sa-both2 it also has PEAKING LVL and ZEBRA; screens 6 and 7 never
    assert groups(built["b0"], 5)[0][1] == [36, 256, 257, 118, 267, 55, 417, 264]
    assert groups(built["merged"], 5)[0][1] == [36, 256, 257, 118, 267, 55, 417, 264, 399, 30]
    for b in (built["b0"], built["merged"]):
        assert groups(b, 7) == g7 and groups(b, 6) == g6


def test_condition_lists_lose_only_the_art_predicate(built):
    old, new = records(built["v25"]), records(built["b0"])
    assert len(old) == len(new) == 256
    for item, (rec, optr, olist, nptr, nlist) in ROWS.items():
        assert old[item] == (rec, optr, olist) and new[item] == (rec, nptr, nlist)
        assert [p for p in olist if p not in nlist] == [8] and [p for p in nlist if p not in olist] == [] and nlist == [p for p in olist if p != 8]
    assert {k: v for k, v in old.items() if k not in ROWS} == {k: v for k, v in new.items() if k not in ROWS}
    assert records(built["merged"]) == new
    # BULB FOCUSING keeps predicate 8 (greyed in ART), BRACKETING does not have it (greyed by predicate 19)
    assert 8 in new[267][2] and 8 not in new[2215][2] and 19 in new[2215][2]


def test_predicate_ids_are_what_the_notes_say(tmp_path):
    want = {3: 0x6F35D9B5, 4: 0x6F35D9D0, 8: 0x6F35DB4E, 9: 0x6F35DBD9, 10: 0x6F35DAC9, 11: 0x6F35DAAF}
    assert {k: u32(B0, PRED + 4 * k) for k in want} == want
    art = dis(B0, 0x6F35DB4E, 0x6F35DB78, tmp_path)                           # 168 == 1 and 408 == 1
    for frag in ("mov\t168,d0", "cmp\t1,d0", "mov\t408,d0", "mov\t1,d2"):
        assert frag in art, (frag, art)
    assert "mov\t35,d0" in dis(B0, 0x6F35DBD9, 0x6F35DC07, tmp_path)           # movie ART: mode 78..83
    scn = dis(B0, 0x6F35DAC9, 0x6F35DAFF, tmp_path)                           # SCN (168 == 1, 408 == 0) and mode != 14
    assert "mov\t168,d0" in scn and "mov\t408,d0" in scn and "cmp\t14,d0" in scn


def cases(variant_of):
    v = [(*MODES[m], variant_of[m]) for m in MODES]
    return v


def grey_cases(table):
    return [(item, *MODES[m], table[item][i]) for item in table for i, m in enumerate(MODES)]


def test_the_faked_function_is_the_stock_settings_getter(tmp_path):
    assert simlib.GETTER == 0x6F34CA1E and simlib.BASE == BASE and simlib.FAKE == 0x6F700800
    text = dis(B0, 0x6F34CA1E, 0x6F34CA25, tmp_path)
    for frag in ("6f34ca1e:\tmov\td0,d3", "exthu\td3", "mov\t6000,d1", "cmp\td1,d3"):
        assert frag in text, (frag, text)
    assert simlib.ROOT == B.ROOT and simlib.TOOLS == TOOLS


def test_simulator_artmenu2_variant_and_conditions(built, tmp_path):
    assert simlib.run_sim(built["b0"], cases(VARIANT), grey_cases(GREY_NEW), tmp_path / "a") == 0
    for m, want in VARIANT.items():
        assert SCREEN_OF[want] == {"ART": 5, "SCN": 6, "P": 5, "movie ART": 7, "iAUTO": 5}[m]


def test_simulator_merged_build_behaves_the_same(built, tmp_path):
    assert simlib.run_sim(built["merged"], cases(VARIANT), grey_cases(GREY_NEW), tmp_path / "m") == 0


def test_simulator_stock_control_and_the_old_artmenu_byte(built, tmp_path):
    stock = {**VARIANT, "ART": 2}                                          # stock: the ART dial gives variant 2 = screen 7
    assert simlib.run_sim(built["v25"], cases(stock), grey_cases(GREY_V25), tmp_path / "s") == 0
    assert simlib.run_sim(built["v25"], cases(VARIANT), [], tmp_path / "s2") == 101 + list(MODES).index("ART")   # and the new table fails there
    # e-p1-v26-artmenu (rc3, #121) changed the chooser 0x6F3BCE3C only: the variant function still says screen 7 for ART
    assert simlib.run_sim(built["artmenu"], cases(stock), [], tmp_path / "o") == 0
    assert simlib.run_sim(built["b0"], cases(stock), [], tmp_path / "n") == 101 + list(MODES).index("ART")
    # and PEAKING stays greyed in ART whatever the screen: the list has predicate 8 in v25 and in artmenu
    assert simlib.run_sim(built["artmenu"], [], [(264, *ART, 1)], tmp_path / "o2") == 0


def test_free_space_is_free_unreferenced_loaded_and_unclaimed():
    lo, hi = B.LISTS, B.LISTS + 5
    assert B0[lo - BASE:hi - BASE] == b"\xff" * 5 and B0[lo - BASE - 8:lo - BASE + 24] == b"\xff" * 32     # 0xFF around it too (0x6F3304B8-0x6F3304DF)
    assert 0x6F1A0000 <= lo and hi <= 0x6F34A000                           # kernel range: copied at reset on both paths
    for i in range(len(B0) - 3):                                           # no 32-bit word of stock points into it (any alias, any offset)
        v = struct.unpack_from("<I", B0, i)[0]
        assert not (v >> 28 in (6, 0xA) and lo - 4 <= (v & 0x0FFFFFFF | 0x60000000) < hi), hex(BASE + i)
    claims = []
    for f in sorted((B.ROOT / "builds").glob("*.json")):                   # no other build writes there
        for o in json.loads(f.read_text())["ops"]:
            if f.name != SPEC.name and not f.name.startswith("e-p1-v26-rc") and o["block"] == 0:
                n = len(o["new"]) // 2 if "new" in o else sum(p.get("length", len(p.get("hex", "")) // 2) for p in o["parts"])
                s = int(o["offset"], 16) + BASE
                assert not (s < hi and lo < s + n), (f.name, o["offset"])
                claims.append((s, s + n))
    assert not (0x6F32E3B2 <= lo < 0x6F32E400)                             # fdmf2 owns 0x6F32E3B2-0x6F32E3FF
    readme = (B.ROOT / "docs/specs/README.md").read_text()
    assert "0x6F3304C0-0x6F3304C4" in readme and "#123" in readme


def test_no_conflict_with_the_other_2_6_parts(built):
    assert built["merge_report"]["conflicts"] == []
    specs = {n: part_ops(n) for n in PARTS + ("artmenu2", "fdmf2")}
    ops, rep = merge_specs.merge(V25["ops"], specs)
    assert rep["conflicts"] == [] and len(ops) > len(V25["ops"])
    image(ops)                                                             # applies and verifies against stock
