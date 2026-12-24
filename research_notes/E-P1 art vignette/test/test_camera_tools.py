"""The #113 camera-test helpers: the look files follow docs/look-files.md, the measurement reads a vignette and colour.

    uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest --with pillow python -m pytest "research_notes/E-P1 art vignette/test"
"""
import struct, sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import make_looks as ml


def test_the_files_have_the_layout_flags_and_tables(tmp_path):
    made = ml.main(tmp_path)
    assert sorted(p.relative_to(tmp_path).as_posix() for p in made) == ["none/ART2.LUT", "none/ART5.LUT", "vig/ART2.LUT", "vig/ART5.LUT", "vig/ART6.LUT"]
    for p in made:
        b = p.read_bytes()
        vig = p.parent.name == "vig"
        assert len(b) == 722 and b[:4] == b"LUT1" and struct.unpack_from("<H", b, 6)[0] == (40 if vig else 32)
        assert list(struct.unpack_from("<256H", b, 16)) == ml.LINEAR and b[528:574] == bytes(46) and b[702:706] == bytes(4)
        table = list(struct.unpack_from("<64H", b, 574))
        assert table == (ml.PIN_HOLE if vig else [0] * 64)
        name = b[706:722].rstrip(b"\0").decode()
        assert name == ml.SETS[p.parent.name][p.stem] and b[706 + len(name):] == bytes(16 - len(name))
    assert all(a >= b for a, b in zip(ml.PIN_HOLE, ml.PIN_HOLE[1:])) and ml.PIN_HOLE[24] == 47


def test_a_name_over_15_characters_is_refused():
    with pytest.raises(AssertionError):
        ml.look(ml.LINEAR, None, "A" * 16)
    assert struct.unpack_from("<H", ml.look(ml.LINEAR), 6)[0] == 0


def test_the_measurement_reads_corners_centre_and_colour():
    Image = pytest.importorskip("PIL.Image")
    import vig_measure as vm
    img = Image.new("RGB", (400, 300), (200, 200, 200))
    assert vm.measure(img) == (1.0, 0)
    for x, y in ((0, 0), (380, 0), (0, 285), (380, 285)):
        img.paste((20, 20, 20), (x, y, x + 20, y + 15))
    ratio, spread = vm.measure(img)
    assert abs(ratio - 0.1) < 1e-6 and spread == 0
    img.paste((220, 180, 150), (190, 142, 210, 157))
    assert vm.measure(img)[1] == 40


# ---- #164: gaps found by the 2.7 mutation run ----

def test_the_header_word_before_the_flags_is_0_and_no_name_is_16_zero_bytes():
    b = ml.look(ml.LINEAR)
    assert b[4:6] == bytes(2) and struct.unpack_from("<H", b, 6)[0] == 0 and b[-16:] == bytes(16)


def test_names_of_1_and_15_characters_fit():
    assert ml.look(ml.LINEAR, name="A")[-16:] == b"A" + bytes(15)
    assert ml.look(ml.LINEAR, name="X" * 15)[-16:] == b"X" * 15 + bytes(1)


def test_main_makes_a_missing_folder_and_runs_again_over_its_own_files(tmp_path):
    out = tmp_path / "a" / "b"
    first = ml.main(out)
    assert ml.main(out) == first and all(p.exists() for p in first)
