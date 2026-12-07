"""Opus verification (2026-12-07): the test the mutation run found missing. A zebra label that is too long for text 418's record but short
enough for relocate_dial_texts' 28 B (7-11 chars) must be refused, not silently relocate 419-421 and leave 418 as DIAL P."""
import pytest
from test_build_sa import SPEC, STOCK, V25_BIN, elf, sa  # noqa: F401  (elf is the session fixture)


def test_mid_length_zebra_label_is_refused(elf):
    with pytest.raises(AssertionError, match="only the sens label"):
        sa.build_list(["zebra"], SPEC, STOCK, V25_BIN, elf, {"zebra": "ZEBRA LVL"})


def test_main_without_label_writes_the_three_pinned_lists(tmp_path):
    """main()'s default path (no --label) had no test: swapping a name/feature pair in its `todo` survived mutation."""
    import json
    from test_build_sa import PINNED, swapped_pinned
    sa.main(tmp_path)
    assert sorted(p.name for p in tmp_path.glob("e-p1-sa-*.json")) == ["e-p1-sa-both.json", "e-p1-sa-sens.json", "e-p1-sa-zebra.json"]
    for name in ("sens", "zebra", "both"):
        lst = json.loads((tmp_path / f"e-p1-sa-{name}.json").read_text())
        assert lst["name"] == f"e-p1-sa-{name}" and swapped_pinned(name, lst["ops"]) == PINNED[name]["ops"]
