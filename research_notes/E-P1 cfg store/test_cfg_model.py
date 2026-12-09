"""pytest for cfg_model.py (the #92 reference model); fast, the mutation oracle for cfg_model.py."""
import struct, zlib
from pathlib import Path

import pytest

import cfg_model

HERE = Path(__file__).resolve().parent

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


