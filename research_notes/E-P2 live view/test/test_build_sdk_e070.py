"""build_sdk_e070.py (#136): how the recipe is adapted to a base, the marks body op, the whole build and the command line."""
import json, sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import build_sdk_e070 as bs                         # noqa: E402

B = bs.B
TEXT = bs.RECIPE.read_text()
op = lambda addr, new, n=None: {"block": 0, "offset": hex(addr - B), "expect": "ff" * (len(new) // 2), "new": new, "note": "x"}


def test_over_stock_asks_for_the_three_named_ops():
    out = bs.adapt(TEXT, None, [])
    assert 'ops = ["startcall", "body_digit", "body_major"]' in out and "base =" not in out and "SD_BODY = " not in out


def test_a_base_with_the_digits_and_a_stub_keeps_them_and_replaces_its_stub():
    base = [op(0x6F1BB2FB, "dd0567ffff0004"), op(0x6F395BD8, "2c3500"), op(0x6F395BCC, "2c3200"), op(bs.STARTUP, "8036")]
    out = bs.adapt(TEXT, Path("/x/base.json"), base)
    assert "ops = []" in out and 'base = "/x/base.json"' in out and f"replaced = [{hex(bs.STARTUP - B)}]" in out and "SD_BODY = " not in out


def test_the_film_only_hook_and_its_tail_go_and_the_loader_is_called():
    base = [op(bs.LVHOOK, "dc0c90c5ffcbcbcbcb"), op(bs.FILM_TAIL, "00"), op(bs.SD_BODY - 0xC, "00" * 0x20)]
    out = bs.adapt(TEXT, Path("/b.json"), base)
    assert f"replaced = [{hex(bs.LVHOOK - B)}, {hex(bs.FILM_TAIL - B)}]" in out and f"SD_BODY = {bs.SD_BODY:#x}" in out


def test_refusals():
    with pytest.raises(bs.Refuse, match="no look loader"):
        bs.adapt(TEXT, Path("/b.json"), [op(bs.LVHOOK, "dc00000000cbcbcbcb")])
    with pytest.raises(bs.Refuse, match="op body_digit wants"):
        bs.adapt(TEXT, Path("/b.json"), [op(0x6F395BD8, "2c3400")])
    with pytest.raises(bs.Refuse, match="not the recipe"):
        bs.adapt(TEXT.replace('ops = ["startcall", "body_digit", "body_major"]', "ops = []"), None, [])


def test_the_marks_body_op(tmp_path):
    stock0 = bs.unpack((bs.ROOT / "firmware" / bs.rows_e070.STOCK).read_bytes())[0][0].code
    o = bs.marks_body(tmp_path, stock0)
    assert int(o["offset"], 16) == 0x6F354600 - B and 0 < len(o["new"]) // 2 <= 0x800 and "fae20404" in o["new"] and "fae00606" in o["new"]
    with pytest.raises(bs.Refuse, match="one op over 0xFF"):
        bs.marks_body(tmp_path, stock0[:0x6F354600 - B] + b"\0" * 0x800 + stock0[0x6F354E00 - B:])


def test_the_build_and_its_command_line(tmp_path, capsys):
    r = bs.build(tmp_path / "b")
    assert r["spec"]["name"] == bs.NAME and "sha256" not in r["spec"] and r["ops"] == len(r["spec"]["ops"]) and "BODY 2.6" in r["spec"]["description"]
    assert json.loads((tmp_path / "b" / f"{bs.NAME}.json").read_text()) == r["spec"]
    assert r["spec"] == json.loads((bs.ROOT / "builds/e-p2-v27-sdk.json").read_text()), "builds/e-p2-v27-sdk.json is not what the builder makes"
    assert bs.main([]) == 2
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"ops": [op(0x6F395BD8, "2c3400")]}))
    assert bs.main([str(tmp_path / "c"), f"--base={bad}"]) == 1 and "refusing" in capsys.readouterr().out
    assert bs.main([str(tmp_path / "d"), "--name=t", "--digit=7"]) == 0
    assert "BODY 2.7" in json.loads((tmp_path / "d/t.json").read_text())["description"]


# ---- added by the mutation run of 2026-12-25 (E-P2 2.7 candidate) ----

HOOK = [op(bs.LVHOOK, "dc0c90c5ffcbcbcbcb"), op(bs.FILM_TAIL, "00")]
NO_LOADER = r"^the base hooks live view at 0x6F559FF4 but has no look loader at 0x6F1B300C$"


def test_the_look_loader_window_edges():
    """an op that starts at the loader holds it; one that ends just before it does not; one 0x11 bytes long from 0x10 before reaches it"""
    assert f"SD_BODY = {bs.SD_BODY:#x}" in bs.adapt(TEXT, Path("/b.json"), HOOK + [op(bs.SD_BODY, "00" * 4)])
    with pytest.raises(bs.Refuse, match=NO_LOADER):
        bs.adapt(TEXT, Path("/b.json"), HOOK + [op(bs.SD_BODY - 4, "00" * 4)])
    assert "SD_BODY = " in bs.adapt(TEXT, Path("/b.json"), HOOK + [op(bs.SD_BODY - 0x10, "00" * 0x11)])


def test_build_makes_its_folder_nested_and_may_reuse_it(tmp_path, monkeypatch):
    class Stop(Exception):
        pass

    def stop(*a):
        raise Stop

    monkeypatch.setattr(bs, "adapt", stop)
    out = tmp_path / "a" / "b"
    for _ in range(2):
        with pytest.raises(Stop):
            bs.build(out)
        assert out.is_dir()


def test_the_marks_body_assembles_and_links_checked(tmp_path, monkeypatch):
    """a failing as or ld stops the build: a stale sa_e070.elf in a reused folder must never be taken"""
    stock0 = bs.unpack((bs.ROOT / "firmware" / bs.rows_e070.STOCK).read_bytes())[0][0].code
    calls, real = [], bs.subprocess.run

    def rec(cmd, **kw):
        calls.append((Path(str(cmd[0])).name, kw))
        return real(cmd, **kw)

    monkeypatch.setattr(bs.subprocess, "run", rec)
    bs.marks_body(tmp_path, stock0)
    assert calls == [("mn10300-elf-as", {"check": True}), ("mn10300-elf-ld", {"check": True})]


@pytest.mark.parametrize("change, ok", [({}, True), ({"n": 0x800}, True), ({"n": 0x801}, False), ({"two": True}, False),
                                        ({"at": 2}, False), ({"expect": "00"}, False)])
def test_the_marks_body_is_one_op_over_ff_at_its_place_at_most_0x800_bytes(tmp_path, monkeypatch, change, ok):
    stock0 = bs.unpack((bs.ROOT / "firmware" / bs.rows_e070.STOCK).read_bytes())[0][0].code
    n = change.get("n", 0x100)
    one = {"block": 0, "offset": hex(bs.MARKS[0] - B + change.get("at", 0)), "expect": change.get("expect", "ff") * n, "new": "00" * n}
    monkeypatch.setattr(bs.elf_ops, "to_ops", lambda *a: [one, dict(one)] if change.get("two") else [one])
    if ok:
        assert bs.marks_body(tmp_path, stock0)["new"] == one["new"]
    else:
        with pytest.raises(bs.Refuse, match=r"^the marks body must be one op over 0xFF at 0x6F354600, at most 0x800 bytes$"):
            bs.marks_body(tmp_path, stock0)


def test_main_reads_its_options_writes_builds_only_with_write_and_prints_a_summary(tmp_path, monkeypatch, capsys):
    seen = []

    def fake(out, base, name, digit):
        seen.append((out, base, name, digit))
        return {"spec": {"name": name, "ops": [1]}, "sha256": "ab", "ops": 3, "sdk": {"new": [(".data", 4), (".text.x", 12)]}, "arena": 0x6F000010}

    monkeypatch.setattr(bs, "build", fake)
    monkeypatch.setattr(bs, "ROOT", tmp_path)
    (tmp_path / "builds").mkdir()
    assert bs.main(["--base=/x/a=b.json", "--write", str(tmp_path / "s")]) == 0      # options first; a value with '=' in it
    assert seen[-1] == (tmp_path / "s", Path("/x/a=b.json").resolve(), bs.NAME, 6)
    assert (tmp_path / "builds" / f"{bs.NAME}.json").read_text() == json.dumps({"name": bs.NAME, "ops": [1]}, indent=1) + "\n"
    assert capsys.readouterr().out == f"{bs.NAME}: 3 ops, .text 12 B, arena used to 0x6f000010, sha256 ab\n"
    assert bs.main([str(tmp_path / "t"), "--name=m", "--digit=7"]) == 0 and seen[-1] == (tmp_path / "t", None, "m", 7)
    assert not (tmp_path / "builds/m.json").exists()
    capsys.readouterr()
    assert bs.main([]) == 2 and capsys.readouterr().out == bs.__doc__ + "\n"


def test_the_scratch_spec_is_written_as_the_builds_are(tmp_path):
    """the spec in the scratch folder has the layout of builds/*.json (indent 1, one newline at the end)"""
    r = bs.build(tmp_path / "b")
    assert (tmp_path / "b" / f"{bs.NAME}.json").read_text() == json.dumps(r["spec"], indent=1) + "\n"


def test_the_final_candidate_is_what_the_builder_makes_over_the_classic_half(tmp_path):
    """builds/e-p2-v27.json (the E-P2 2.7 candidate) = build_sdk_e070.py --base=builds/e-p2-v27-classic.json --name=e-p2-v27 --digit=7"""
    r = bs.build(tmp_path / "f", (bs.ROOT / "builds/e-p2-v27-classic.json").resolve(), "e-p2-v27", 7)
    assert r["spec"] == json.loads((bs.ROOT / "builds/e-p2-v27.json").read_text()), "builds/e-p2-v27.json is not what the builder makes"


def test_beta_uses_the_final_candidate_without_the_diagnostic_panel():
    beta, final = (json.loads((bs.ROOT / f"builds/{name}.json").read_text()) for name in ("e-p2-v27-beta1", "e-p2-v27"))
    assert beta["name"] == "e-p2-v27-beta1"
    for key in ("stock", "stock_sha256", "ops"):
        assert beta[key] == final[key]
    assert "OV_DIAG_ROW" not in TEXT and "features/batt/diag.c" not in TEXT
