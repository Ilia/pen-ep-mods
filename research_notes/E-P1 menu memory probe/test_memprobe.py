"""Checks for build_memprobe.py (e-p1-v27-memprobe); every expected value is written out by hand from the stock bytes.
    uv run --no-project --with pytest python -m pytest test_memprobe.py -q
"""
import json, struct, subprocess, sys
from pathlib import Path
import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import build_memprobe as B
sys.path.insert(0, str(B.ROOT / "tools"))
import make, merge_specs
from oe import unpack

BASE = 0x6F191420
BLOCK1 = 0xAFC6F920                      # block 1 load address (text table 0xAFE8F234 = block-1 offset 0x21F914)
SPEC = B.ROOT / "builds/e-p1-v27-memprobe.json"
V25 = json.loads((B.ROOT / "builds/e-p1-v25.json").read_text())
FL08 = json.loads((B.ROOT / "builds/e-p1-v26-fl08.json").read_text())
STOCK = (B.ROOT / "firmware" / V25["stock"]).read_bytes()
S0, S1 = (b.code for b in unpack(STOCK)[0][:2])


def rec(hexchars):                       # {n = 8, kind 1, 8 UTF-16 chars, 0}
    return bytes.fromhex("0800" "0100" + hexchars + "0000")


# (text index, stock row text, stock pointer, record address, string, record bytes), written out by hand
HAND = [
    (322, "EV STEP", "fed0e8af", 0x6F4BF000, "T 4BF000", rec("5400" "2000" "3400" "4200" "4600" "3000" "3000" "3000")),
    (336, "AELMetering", "44d2e8af", 0x6F4C9000, "H 4C9000", rec("4800" "2000" "3400" "4300" "3900" "3000" "3000" "3000")),
    (383, "ISO STEP", "e8dbe8af", 0x6F4CFFEA, "E 4CFFFF", rec("4500" "2000" "3400" "4300" "4600" "4600" "4600" "4600")),
]


def u32(code, off): return struct.unpack_from("<I", code, off)[0]
def u16(a): return struct.unpack_from("<H", S0, a - BASE)[0]
def entry(code, tid): return code[0x21F914 + 16 * tid:0x21F914 + 16 * tid + 16]


@pytest.fixture(scope="module")
def spec():
    return json.loads(SPEC.read_text())


@pytest.fixture(scope="module")
def built(spec):                         # slow (about a minute: make.verify walks the 21 MB image twice); the cheap tests above it run first
    patched, edits = make.apply(STOCK, spec["ops"])
    assert make.verify(STOCK, patched, edits) == []
    v25p, _ = make.apply(STOCK, V25["ops"])
    return {"blocks": unpack(patched)[0], "v25": unpack(v25p)[0]}


def test_hand_records_are_the_encoder_output():
    for _, _, _, _, text, r in HAND:
        assert B.record(text) == r and len(r) == 22
    assert B.record("AB") == bytes.fromhex("0200" "0100" "4100" "4200" "0000")
    assert B.record("") == bytes.fromhex("0000" "0100" "0000")


def test_constants_and_marker_addresses():
    assert (B.BASE, B.OLD_END, B.NEW_END, B.END_IMM, B.TEXT_TABLE, B.UNCACHED) == (0x6F191420, 0x6F4BE850, 0x6F4D0000, 0x6F1BB0C3, 0x21F914, 0x40000000)
    # T: first page above the old end (block-0 offset 0x32DBE0 = #27's), H: the proposed element table, E: ends on the last byte below the new end
    assert [B.where(a, t) for (_, _, t, a) in B.MARKERS] == [0x6F4BF000, 0x6F4C9000, 0x6F4CFFEA]
    assert B.where(0x6F4BF000, "XY") == 0x6F4BF000 and B.where(None, "XY") == 0x6F4D0000 - 10
    assert [(r, t, s) for r, t, s, _ in B.MARKERS] == [("EV STEP", 322, "T 4BF000"), ("AELMetering", 336, "H 4C9000"), ("ISO STEP", 383, "E 4CFFFF")]
    assert 0x6F4BF000 - BASE == 0x32DBE0 and 0x6F4CFFEA + 22 == 0x6F4D0000


def test_ops_are_v25_plus_digit_plus_seven(spec):
    ops = spec["ops"]
    digit = next(o for o in FL08["ops"] if o["offset"] == "0x205E0")
    assert digit["new"] == "8036fc8273da36afdd26ed36000004df0004" and digit["expect"] == "ff" * 18
    assert ops[:len(V25["ops"])] == [digit if o["offset"] == "0x205E0" else o for o in V25["ops"]]
    new = ops[len(V25["ops"]):]
    assert [(o["block"], int(o["offset"], 16)) for o in new] == [
        (0, 0x6F1BB0C3 - BASE), (0, 0x6F4BF000 - BASE), (1, 0x21F914 + 16 * 322), (0, 0x6F4C9000 - BASE), (1, 0x21F914 + 16 * 336),
        (0, 0x6F4CFFEA - BASE), (1, 0x21F914 + 16 * 383)]
    assert [o["offset"] for o in new][0] == "0x29CA3" and new[0]["expect"] == "50e84b6f" and new[0]["new"] == "00004d6f"
    assert new[1]["expect"] == "ff" * 22 and new[1]["new"] == HAND[0][5].hex()
    assert [new[2]["expect"], new[4]["expect"], new[6]["expect"]] == [h[2] for h in HAND]
    assert [new[2]["new"], new[4]["new"], new[6]["new"]] == ["00f04baf", "00904caf", "eaff4caf"]


def test_spec_is_the_builders_output(spec, tmp_path):
    out = tmp_path / "s.json"
    B.main(str(out))
    assert json.loads(out.read_text()) == spec and out.read_text() == SPEC.read_text() and SPEC.read_text().endswith("}\n")
    s = spec
    assert (s["name"], s["stock"], s["stock_sha256"]) == ("e-p1-v27-memprobe", V25["stock"], V25["stock_sha256"])
    assert "sha256" not in s and s["description"].endswith("Not camera-tested, not pinned.")


def test_default_output_path(tmp_path, monkeypatch):
    for sub in ("firmware", "tools"):
        (tmp_path / sub).symlink_to(B.ROOT / sub)
    (tmp_path / "builds").mkdir()
    for f in ("e-p1-v25.json", "e-p1-v26-fl08.json"):
        (tmp_path / "builds" / f).write_text((B.ROOT / "builds" / f).read_text())
    monkeypatch.setattr(B, "ROOT", tmp_path)
    B.main()
    assert (tmp_path / "builds/e-p1-v27-memprobe.json").read_text() == SPEC.read_text()


def test_command_line(tmp_path):
    out = tmp_path / "cli.json"
    r = subprocess.run([sys.executable, "-I", str(HERE / "build_memprobe.py"), str(out)], capture_output=True, text=True, check=True)
    assert r.stdout == f"{out}: 200 ops\n" and out.read_text() == SPEC.read_text()


def test_the_copy_end_instruction_is_what_the_notes_say():
    # task uS2_2 at 0x6F1BB0C1: mov OLD_END,d0 (fc cc imm32) / add -1865719808,d0 (fc c0 00 60 cb 90) / mov 259,d1 / call 0x6F1BE54D (DMA copy) [d2,a2],80
    assert S0[0x6F1BB0C1 - BASE:0x6F1BB0D5 - BASE].hex() == "fccc50e84b6f" "fcc00060cb90" "2d0301" "cd7d34a050"
    # a0 = 0xAF34A000 (destination), a1 = 0x80218C00 (flash source = block-0 offset 0x1B8BE0 + 0x80060020)
    assert S0[0x6F1BB0B5 - BASE:0x6F1BB0C1 - BASE].hex() == "fcdc00a034af" "fcdd008c2180"
    assert (0x6F4BE850 + 0x90CB6000) & 0xFFFFFFFF == 0x174850 == 0x6F4BE850 - 0x6F34A000
    assert (0x6F4D0000 + 0x90CB6000) & 0xFFFFFFFF == 0x186000 == 0x6F4D0000 - 0x6F34A000
    assert 0x6F34A000 - BASE == 0x1B8BE0 and 0x80218C00 - 0x1B8BE0 == 0x80060020


def test_markers_and_imm_are_stock_ff_or_old_end(built):
    b0 = built["blocks"][0].code
    for _, _, _, addr, _, r in HAND:
        assert S0[addr - BASE:addr - BASE + 22] == b"\xff" * 22
        assert b0[addr - BASE:addr - BASE + 22] == r
    assert S0[0x6F1BB0C3 - BASE:0x6F1BB0C7 - BASE].hex() == "50e84b6f" and b0[0x6F1BB0C3 - BASE:0x6F1BB0C7 - BASE].hex() == "00004d6f"
    assert S0[0x6F4BE853 - BASE:0x6F50C000 - BASE] == b"\xff" * (0x6F50C000 - 0x6F4BE853)      # tail = flash filler up to seg B
    assert S0[0x6F4BE850 - BASE:0x6F4BE853 - BASE].hex() == "de0000"      # the last 3 data bytes are inside the new copy, outside the old


def test_pointers_and_records_round_trip(built):
    b0, b1 = built["blocks"][0].code, built["blocks"][1].code
    for tid, row, ptr, addr, text, r in HAND:
        e = entry(b1, tid)
        assert struct.unpack_from("<I", e)[0] == addr + 0x40000000          # uncached alias
        assert e[4:] == entry(S1, tid)[4:]                                  # only word 0 changes
        o = addr - BASE                                                     # follow the pointer through block 0 by hand
        n = u16_b(b0, o)
        assert b0[o + 4:o + 4 + 2 * n].decode("utf-16-le") == text and b0[o + 4 + 2 * n:o + 6 + 2 * n] == b"\0\0" and u16_b(b0, o + 2) == 1
        assert entry(S1, tid)[:4].hex() == ptr
        so = u32(entry(S1, tid), 0) - BLOCK1                                # stock record in block 1 is the named row text
        sn = u16_b(S1, so)
        assert S1[so + 4:so + 4 + 2 * sn].decode("utf-16-le") == row


def u16_b(code, off): return struct.unpack_from("<H", code, off)[0]


def test_only_the_intended_bytes_change(built):
    d0 = {i for i, (a, b) in enumerate(zip(built["v25"][0].code, built["blocks"][0].code)) if a != b}
    marks = {a - BASE + k for _, _, _, a, _, _ in HAND for k in range(22)}
    imm = {0x6F1BB0C3 - BASE + k for k in range(4) if "50e84b6f"[2 * k:2 * k + 2] != "00004d6f"[2 * k:2 * k + 2]}
    assert d0 == marks | imm | {0x205E0 + 1}                               # + the '5' -> '6' of the start-up stub
    assert imm == {0x29CA3, 0x29CA4, 0x29CA5}                              # 4B -> 4D, 50 -> 00, e8 -> 00 (6F is unchanged)
    d1 = {i for i, (a, b) in enumerate(zip(built["v25"][1].code, built["blocks"][1].code)) if a != b}
    assert {(i - 0x21F914) // 16 for i in d1} == {322, 336, 383} and all((i - 0x21F914) % 16 < 4 for i in d1)
    assert all(built["v25"][k].code == built["blocks"][k].code for k in (2, 3))


def test_the_three_texts_are_used_only_by_their_row_and_popup():
    def elem(eid):
        a, out = u32(S0, 0x6F45AA0C - BASE + 4 * eid), []
        while True:
            w = struct.unpack_from("<12H", S0, a - BASE)
            if not any(w):
                return out
            out.append(w); a += 24
    users = {}
    for eid in range(4708):
        for w in elem(eid):
            for gui in ((w[4],) if w[0] == 8 and w[1] == 45 else (w[1],) if w[0] == 3 else ()):
                users.setdefault(gui, set()).add(eid)
    assert users[378] == {269, 271} and users[392] == {291, 293} and users[439] == {386, 387}   # GUI = text index + 56
    items, t = {}, 0x6F4616D2
    while u16(t) != 2000:
        items[u16(t)] = u16(t + 2); t += 4
    assert (items[90], items[158], items[221]) == (269, 291, 386)           # the Custom Menu E items EV STEP, AEL METERING, ISO STEP
    grp = 0x6F46E960                                                       # group E {id, ptr items, n, ptr flags}
    lst = u32(S0, grp + 4 - BASE)
    assert u32(S0, grp + 8 - BASE) == 10 and [u16(lst + 2 * i) for i in range(10)] == [90, 2, 158, 9, 221, 175, 360, 272, 261, 2215]


def test_no_other_build_writes_these_bytes():
    mine = [(0, 0x29CA3, 0x29CA7)] + [(0, a - BASE, a - BASE + 22) for _, _, _, a, _, _ in HAND] + [(1, 0x21F914 + 16 * t, 0x21F914 + 16 * t + 4) for t in (322, 336, 383)]
    for f in sorted((B.ROOT / "builds").glob("e-p1-v2[5-7]*.json")):
        if f.name == SPEC.name:
            continue
        for o in json.loads(f.read_text())["ops"]:
            n = len(o["new"]) // 2 if "new" in o else sum(p["length"] if "copy" in p else len(p["hex"]) // 2 for p in o["parts"])
            lo = int(o["offset"], 16)
            for k, a, b in mine:
                assert not (o["block"] == k and lo < b and a < lo + n), f"{f.name} {o['offset']} overlaps {a:#x}"


def test_merges_without_conflict_with_s0_and_with_fdmf2():
    base = json.loads((B.ROOT / "builds/e-p1-v25.json").read_text())["ops"]
    mine = json.loads(SPEC.read_text())["ops"]
    s0 = json.loads((B.ROOT / "builds/e-p1-v26-s0.json").read_text())["ops"]
    ops, rep = merge_specs.merge(base, {"s0": s0, "memprobe": mine}, take="s0")
    assert rep["conflicts"] == [] and sum(o["offset"] == "0x29CA3" for o in ops) == 1 and sum(o["block"] == 1 for o in ops) >= 3
    fd = json.loads((B.ROOT / "builds/e-p1-v26-fdmf2.json").read_text())["ops"]
    ops2, rep2 = merge_specs.merge(base, {"fdmf2": fd, "memprobe": mine})
    assert rep2["conflicts"] == [] and len(ops2) == len(base) + 7 + (len(fd) - len(base))


def test_readme_claim_row_is_in_the_clash_index():
    t = (B.ROOT / "docs/specs/README.md").read_text()
    row = next(line for line in t.splitlines() if "#89 memory probe" in line and line.startswith("| 0x6F4BF000"))
    for needle in ("0x6F4C9000", "0x6F4CFFEA-0x6F4CFFFF", "0x6F1BB0C3", "text table entries 322, 336, 383", "e-p1-v27-memprobe"):
        assert needle in row
