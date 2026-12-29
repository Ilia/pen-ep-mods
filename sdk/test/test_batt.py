"""#42 stage A, e-p1-v26-batt-diag: the capture hook op, the stub, where its state lives, and that nothing else claims
its bytes (docs/specs/issue-42-battery-percentage.md 4.1, 4.4)."""
import json
import re
import struct

import pytest

import build
import gen_ld
from build import TC
from conftest import BASE, E068, REPO, needs_stock, needs_toolchain

SITE, STOCK_ENTRY = 0x6F1E0FA5, "8215a501c90a"          # mov d0,d2; extbu d1; cmp 1,d1; bne 0x6F1E0FB3


def ops_at(ops, lo, hi):
    out = []
    for o in ops:
        a = int(o["offset"], 16)
        n = len(o.get("new", o.get("expect", ""))) // 2 or 1
        if o.get("block", 0) == 0 and a < hi - BASE and lo - BASE < a + n:
            out.append(o)
    return out


@pytest.fixture(scope="module")
def bd(built):
    rep, scratch = built("battdiag")
    return rep, scratch, json.loads((scratch / "e-p1-v26-batt-diag.json").read_text())


@needs_toolchain
@needs_stock
def test_the_hook_op_expects_the_stock_entry_and_jumps_to_the_stub(bd):
    _, scratch, spec = bd
    (hook,) = ops_at(spec["ops"], SITE, SITE + 6)
    assert hook["offset"] == hex(SITE - BASE) == "0x4fb85" and hook["expect"] == STOCK_ENTRY
    new = bytes.fromhex(hook["new"])
    stub = int(re.search(r"^([0-9a-f]+) T batt_cap$", build.sh(f"{TC}nm", scratch / "sdk.elf"), re.M)[1], 16)
    assert new[0] == 0xDC and SITE + struct.unpack_from("<i", new, 1)[0] == stub and new[5] == 0xCB


@needs_toolchain
@needs_stock
def test_the_stub_is_the_replayed_entry_plus_three_stores(bd):
    _, scratch, _ = bd
    dis = build.sh(f"{TC}objdump", "-d", "--no-show-raw-insn", scratch / "sdk.elf")
    body = [l for l in dis[dis.index("<batt_cap>:"):].splitlines() if re.match(r"\s*[0-9a-f]+:\t", l)][:11]
    got = [re.sub(r"\s+", " ", l.split(":", 1)[1].split("<")[0]).strip() for l in body]
    sym = {n: int(a, 16) for a, n in re.findall(r"^([0-9a-f]+) [DdTtA] _?(batt_\w+|BATT_\w+)$", build.sh(f"{TC}nm", scratch / "sdk.elf"), re.M)}
    raw, mode, seq = (f"{sym[n]:x}" for n in ("batt_raw", "batt_mode", "batt_seq"))
    assert got[:9] == ["mov d0,d2", f"movhu d0,({raw}", "extbu d1", f"movbu d1,({mode}", f"movbu ({seq}", "inc d0",
                       f"movbu d0,({seq}", "cmp 1,d1", got[8]] and got[8].startswith("bne")
    assert got[9:12] == [f"jmp {sym['BATT_CHK_EQ1']:x}", f"jmp {sym['BATT_CHK_NE1']:x}"]
    assert (sym["BATT_CHK_EQ1"], sym["BATT_CHK_NE1"]) == (0x6F1E0FAB, 0x6F1E0FB3)


@needs_toolchain
@needs_stock
def test_the_capture_state_is_in_data_a_and_shares_no_byte(bd):
    _, scratch, _ = bd
    lay = E068.layout()
    lo, hi = gen_ld.span(lay["region"]["data_a"])
    hi -= lay["region"]["data_a"]["reserve_tail"]
    nm = build.sh(f"{TC}nm", "-S", "-n", scratch / "sdk.elf")
    cells = [(int(a, 16) & 0x0FFFFFFF, int(n, 16), name) for a, n, name in re.findall(r"^(af[0-9a-f]+) ([0-9a-f]+) [Dd] (\w+)$", nm, re.M)]
    mine = {name: (a, n) for a, n, name in cells if "batt" in name}
    assert sorted(mine) == ["_batt_mode", "_batt_raw", "_batt_seq"] and mine["_batt_raw"][1] == 2 and mine["_batt_raw"][0] % 2 == 0
    taken = [b for a, n, _ in cells for b in range(a, a + n)]
    assert len(taken) == len(set(taken)) and all(lo <= b < hi for b in taken)
    assert not {c & 0x0FFFFFFF for c in lay["canary_bytes"]} & set(taken)


@needs_toolchain
@needs_stock
def test_no_other_build_writes_the_hook_and_the_rest_is_ovs_or_inside_the_shared_image(bd):
    _, _, spec = bd
    for p in sorted((REPO / "builds").glob("*.json")):
        if p.name not in ("e-p1-v26-batt-diag.json", "e-p1-v27-overlays9.json", "e-p1-v27-overlays10.json", "e-p1-v27-overlays11.json", "e-p1-v27-overlays12.json", "e-p1-v27-overlays13.json", "e-p1-v27-overlays14.json", "e-p1-v27-overlays15.json", "e-p1-v27-overlays16.json",
                          "e-p1-v27-beta1.json", "e-p1-v27.json"):   # stage A; the 2.7 alphas with stage B, and the releases made from overlays16
            assert not ops_at(json.loads(p.read_text())["ops"], SITE, SITE + 6), p.name
    ov = json.loads((REPO / "builds/e-p1-v26-ov.json").read_text())["ops"]
    lay = E068.layout()
    shared = [gen_ld.span(lay["region"][n]) for n in ("core", "data_a")]
    for o in spec["ops"]:
        if o not in ov and int(o["offset"], 16) != SITE - BASE:
            a = (BASE + int(o["offset"], 16)) & 0x0FFFFFFF
            assert any(lo <= a and a + len(o["new"]) // 2 <= hi for lo, hi in shared), o["note"]


def test_the_readme_claims_the_hook_site_only_for_42():
    text = (REPO / "docs/specs/README.md").read_text()
    table = text[text.index("## Claimed free space"):]
    for line in table.splitlines():
        for a, b in re.findall(r"0x([0-9A-F]{8})-(?:0x)?([0-9A-F]{2,8})", line):
            lo, hi = int(a, 16), int(a[:8 - len(b)] + b, 16) + 1
            if lo < SITE + 6 and SITE < hi:
                assert "#42" in line, line


def test_the_layout_declares_the_hook_as_six_bytes_at_the_site():
    r = E068.layout()["region"]["battcap"]
    assert (r["origin"], r["length"], r["kind"]) == (SITE, 6, "hook")


ICON_SITES = {"battmark": (0x6F37CFD2, "dd024dfdff0004"), "battop": (0x6F461F9C, "d334366f"), "batticn": (0x6F37FEA4, "cdc5e4c00c")}
FIRST = {"battmark": 12, "battop": 16, "batticn": 16}           # the first alpha that writes each icon hook


@pytest.mark.parametrize("region", ICON_SITES)
def test_the_icon_hooks_are_written_only_by_the_alphas_and_over_their_stock_bytes(region):
    at, stock = ICON_SITES[region]
    r = E068.layout()["region"][region]
    assert (r["origin"], r["length"], r["stock"]) == (at, len(stock) // 2, stock)
    for p in sorted((REPO / "builds").glob("*.json")):
        hit = ops_at(json.loads(p.read_text())["ops"], at, at + len(stock) // 2)
        m = re.fullmatch(r"e-p1-v27-overlays(\d+)\.json", p.name)
        if m and int(m[1]) >= FIRST[region] or p.name in ("e-p1-v27-beta1.json", "e-p1-v27.json"):     # the releases are overlays16
            assert len(hit) == 1 and hit[0]["expect"] == stock and int(hit[0]["offset"], 16) == at - BASE, p.name
        else:
            assert not hit, p.name


def test_overlays16_is_overlays15_with_the_two_icon_hooks_and_its_new_code_only():
    a, b = (json.loads((REPO / f"builds/e-p1-v27-overlays{n}.json").read_text())["ops"] for n in (15, 16))
    key = lambda o: (o["block"], o["offset"].lower())
    old, new = {key(o): o for o in a}, {key(o): o for o in b}
    added = [new[k]["note"] for k in new if k not in old]
    changed = [new[k]["note"] for k in new if k in old and new[k] != old[k]]
    assert set(old) <= set(new)
    assert sorted(n.split(" at ")[0] for n in added) == [".batticn", ".battop"]
    assert changed == [new[(0, hex(0x6F334200 - BASE))]["note"]], changed        # the shared C image (.text)
