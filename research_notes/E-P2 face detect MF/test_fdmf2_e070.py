"""#135 checks for build_fdmf2_e070.py (e-p2-v27-fdmf); the expected bytes are the table of docs/specs/issue-135-e-p2-face-detect-mf.md section 3.
    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest test_fdmf2_e070.py -q
"""
import json, struct, subprocess, sys
from pathlib import Path
import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import build_fdmf2_e070 as B
sys.path.insert(0, str(B.ROOT / "tools"))
import make, merge_specs
from oe import unpack

STOCK = (B.ROOT / "firmware" / B.STOCK).read_bytes()
B0 = unpack(STOCK)[0][0].code
SPEC = B.ROOT / "builds" / "e-p2-v27-fdmf.json"
HEX = ("fcc811910000c91b87f1d28024dd2dff0000c00ca001c810fccc119100008df1e8dc03d6e5ff00dfc00c"
       "f8fefc8024dd0bff0000c00ca001c80afcdcd755386ff0f0df0004")
SITE_NEW = {0x6F2168A2: "dd5ed21400c00c", 0x6F220728: "ddd8331400c00c", 0x6F23D74B: "ddb5631200c00c",
            0x6F25AF9C: "dd648b1000c00c", 0x6F373F0A: "ddf6fbfeffc00c"}


def test_code_is_the_spec_table_and_the_assembled_source(tmp_path):
    assert B.code().hex() == HEX
    assert B.assembled(tmp_path / "a") == B.code()


def test_simulator_runs_the_e070_link(tmp_path):
    r = subprocess.run([str(HERE / "run_e070.sh"), str(tmp_path)], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, r.stdout + r.stderr
    assert (tmp_path / "fdmf2.bin").read_bytes() == B.code()


def test_simulator_refuses_a_broken_source(tmp_path):
    bad = tmp_path / "bad.S"
    bad.write_text(B.SRC.read_text().replace("cmp\t1,d0\n\tbeq\toff", "cmp\t2,d0\n\tbeq\toff"))
    assert bad.read_text() != B.SRC.read_text()
    r = subprocess.run([str(HERE / "run_e070.sh"), str(tmp_path / "s"), str(bad)], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
    assert r.returncode != 0


def test_ops_are_code_five_sites_and_the_condition_word():
    ops = B.ops()
    assert [o["offset"] for o in ops] == ["0x1E26E0", "0x95482", "0x9F308", "0xBC32B", "0xD9B7C", "0x1F2AEA", "0x290370"]
    assert [o["new"] for o in ops[1:6]] == list(SITE_NEW.values())
    assert (ops[6]["expect"], ops[6]["new"]) == ("d755386f", "2a3b366f")
    assert all(o["note"].startswith("#135 ") for o in ops)


def test_stock_facts_hold():
    assert B.check_stock(B0) == []
    assert B.condition_users(B0, 19) == [364]
    assert B.condition_users(B0, 250) == []
    assert B.words_into(B0, B.CODE, B.CODE_LEN) == []
    w = bytes(B0[:16]) + struct.pack('<I', 0xAF363B44) + b'\x00' + struct.pack('<I', 0x6F363B00) + struct.pack('<I', 0x6F363B45)
    assert B.words_into(w, B.CODE, B.CODE_LEN) == [16, 21]


def test_check_stock_reports_each_broken_fact():
    b = bytearray(B0)
    b[0x6F2168A2 - B.BASE] = 0xCD                                  # site 1 no longer the call
    b[0x6F220728 - B.BASE - 1] ^= 1                                # the instruction before site 2
    struct.pack_into("<I", b, B.SLOT - B.BASE, 0x6F3855D8)         # condition word
    b[B.CODE - B.BASE + 3] = 0                                     # code range not free
    struct.pack_into("<I", b, 0x6F1B0000 - B.BASE, B.CODE + 8)     # a stock word into the code
    bad = B.check_stock(bytes(b))
    assert len(bad) == 5, bad
    assert any("0x6f2168a2: not" in x for x in bad) and any("0x6f220728: the instructions" in x for x in bad)
    assert any("condition 19 word" in x for x in bad) and any("not 0xFF" in x for x in bad) and any("points into" in x for x in bad)


def test_check_stock_reports_a_second_user_of_the_condition():
    b = bytearray(B0)
    t, _ = B.RULES[0]
    lst = struct.unpack_from("<I", b, t + 4 - B.BASE)[0]           # first record's list: put 19 in it
    first = struct.unpack_from("<H", b, t - B.BASE)[0]
    assert first != 364
    b[lst - B.BASE] = 19
    assert sorted(B.condition_users(bytes(b), 19)) == sorted([first, 364])
    assert any("listed by items" in x for x in B.check_stock(bytes(b)))


def test_build_applies_and_verifies(tmp_path):
    s = B.build(tmp_path / "b", STOCK)
    patched, edits = make.apply(STOCK, s["ops"])
    assert make.verify(STOCK, patched, edits) == []
    b0 = unpack(patched)[0][0].code
    diff = {B.BASE + i for i in range(len(B0)) if B0[i] != b0[i]}
    want = {B.CODE + i for i in range(B.CODE_LEN) if B.code()[i] != 0xFF}
    for site in B.SITES:
        old, new = struct.pack("<i", B.GETTER - site), struct.pack("<i", B.CODE - site)
        want |= {site + 1 + i for i in range(4) if old[i] != new[i]}
    want |= {B.SLOT + i for i in range(4) if struct.pack("<I", B.COND)[i] != struct.pack("<I", B.CND)[i]}
    assert diff == want
    assert s["name"] == "e-p2-v27-fdmf" and "sha256" not in s and s["description"].startswith("#135:")


def test_build_refuses_a_wrong_stock(tmp_path):
    other = (B.ROOT / "firmware" / "OLY_E_068_1402_0000_0000.BIN").read_bytes()
    with pytest.raises((B.Refused, SystemExit)):
        B.build(tmp_path / "b", other)


def test_build_refuses_when_the_assembly_differs(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "assembled", lambda scratch: b"\x00" * B.CODE_LEN)
    with pytest.raises(B.Refused, match="assembled"):
        B.build(tmp_path / "b", STOCK)


def test_main_usage_write_and_failure(tmp_path, capsys, monkeypatch):
    assert B.main([]) == 2 and B.main(["relative"]) == 2
    out = tmp_path / "x.json"
    assert B.main([str(tmp_path / "s"), "--write", str(out)]) == 0
    assert json.loads(out.read_text()) == B.spec()
    assert B.main([str(tmp_path / "s")]) == 0 and "all checks pass" in capsys.readouterr().out
    monkeypatch.setattr(B, "build", lambda scratch, stock: (_ for _ in ()).throw(B.Refused("x")))
    assert B.main([str(tmp_path / "s")]) == 1


def test_main_default_out(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "OUT", tmp_path / "d.json")
    assert B.main([str(tmp_path / "s"), "--write"]) == 0
    assert (tmp_path / "d.json").exists()


def test_committed_spec_is_regenerated():
    assert json.loads(SPEC.read_text()) == B.spec()


def test_no_overlap_with_the_other_e_p2_parts():
    """The part merges with every other E-P2 2.7 part spec without a byte conflict."""
    parts = {p.stem: json.loads(p.read_text())["ops"] for p in sorted((B.ROOT / "builds").glob("e-p2-v27-*.json"))
             if p.stem not in ("e-p2-v27-fdmf", "e-p2-v27-classic")}
    for name, ops in parts.items():
        _, rep = merge_specs.merge([], {name: ops, "fdmf": B.ops()})
        assert rep["conflicts"] == [], name


# ---- added by the mutation run of 2026-12-25 (E-P2 2.7 candidate) ----

def test_assembled_makes_a_nested_folder_and_checks_every_tool(tmp_path, monkeypatch):
    """a failing as / ld / objcopy must stop the build: the scratch folder may hold an older fdmf2.bin"""
    seen, real = [], B.subprocess.run

    def rec(cmd, **kw):
        seen.append((Path(cmd[0]).name, kw))
        return real(cmd, **kw)
    monkeypatch.setattr(B.subprocess, "run", rec)
    for _ in range(2):
        assert B.assembled(tmp_path / "a" / "b") == B.code()
    assert seen == [(f"mn10300-elf-{t}", {"check": True}) for t in ("as", "ld", "objcopy")] * 2


def test_words_into_takes_a_range_inside_one_page_of_block_0_only():
    assert B.words_into(b"", 0x6F363BF0, 16) == []                   # to the page's last byte
    for lo, n in ((0x6F363BF0, 17), (0x60363B00, 16)):               # one byte past it; not a code address
        with pytest.raises(AssertionError):
            B.words_into(b"", lo, n)


def test_a_stray_pointer_is_reported_at_its_address():
    b = bytearray(B0)
    struct.pack_into("<I", b, 0x6F1B0000 - B.BASE, B.CODE + 8)
    assert B.check_stock(bytes(b)) == ["stock word at 0x6f1b0000 points into the code range"]


def test_build_lists_every_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "assembled", lambda scratch: b"")
    monkeypatch.setattr(B, "check_stock", lambda b0: ["first"])
    with pytest.raises(B.Refused, match=r"^first; the assembled fdmf2.S differs from code\(\)$"):
        B.build(tmp_path / "b", STOCK)


def test_main_messages_and_file_layout(tmp_path, capsys, monkeypatch):
    assert B.main([]) == 2
    out = capsys.readouterr()
    assert out.out == "" and out.err == B.__doc__.split("\n\n")[1].strip() + "\n" and "build_fdmf2_e070.py" in out.err
    f = tmp_path / "x.json"
    assert B.main([str(tmp_path / "s"), "--write", str(f)]) == 0
    assert f.read_text() == SPEC.read_text() and capsys.readouterr().out.endswith(f"\nwrote {f}\n")
    monkeypatch.setattr(B, "build", lambda scratch, stock: (_ for _ in ()).throw(B.Refused("why")))
    assert B.main([str(tmp_path / "s")]) == 1
    out = capsys.readouterr()
    assert (out.out, out.err) == ("", "FAILED: why\n")
