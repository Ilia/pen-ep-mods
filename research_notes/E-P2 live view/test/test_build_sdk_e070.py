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
