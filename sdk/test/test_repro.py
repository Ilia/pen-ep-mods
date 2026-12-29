"""T7 and T6: the SDK builds what the camera has already passed, and the builds it publishes are the pinned ones."""
import json
import tomllib

import pytest

import build
from conftest import REPO, SDK, needs_stock, needs_toolchain

S0_SHA = "ed100c41c38efd3d96bccc6136d2e7ccbb5c721135d5b03af452bcff3aa7601f"      # builds/e-p1-v26-s0.json, camera-passed


@needs_toolchain
@needs_stock
def test_the_sdk_rebuilds_the_camera_passed_stage_zero_byte_for_byte(built):
    rep, scratch = built("s0-repro")
    assert rep["sha256"] == S0_SHA and rep["ops"] == 195
    assert json.loads((scratch / "e-p1-s0.json").read_text())["ops"] == json.loads((REPO / "builds/e-p1-v26-s0.json").read_text())["ops"]


@needs_toolchain
@needs_stock
@pytest.mark.parametrize("recipe", ["sdk0", "ov", "battdiag"])
def test_each_build_is_the_one_pinned_in_builds(built, recipe):
    rep, scratch = built(recipe)
    spec = tomllib.loads((SDK / "specs" / f"{recipe}.toml").read_text())
    pinned = json.loads((REPO / "builds" / f"{spec['name']}.json").read_text())
    assert rep["sha256"] == pinned["sha256"]
    assert json.loads((scratch / f"{spec['name']}.json").read_text())["ops"] == pinned["ops"]


@needs_toolchain
@needs_stock
def test_a_second_build_in_another_directory_is_identical(built, tmp_path):
    rep, _ = built("sdk0")
    assert build.build(SDK / "specs/sdk0.toml", tmp_path)["sha256"] == rep["sha256"]


@needs_toolchain
@needs_stock
def test_a_digit_changes_one_byte_of_the_image_and_6_none(built, tmp_path):
    """#179: the first weight of the canary's table; sum 2 + 2 + 3 = 7."""
    ops = {d: json.loads((built("sdk0")[1] if d is None else tmp_path / str(d)).joinpath("e-p1-v26-sdk0.json").read_text())["ops"]
           for d in (None, 6, 7) if d is None or build.build(SDK / "specs/sdk0.toml", tmp_path / str(d), digit=d)}
    assert ops[6] == ops[None]
    diff = [(a, b) for a, b in zip(ops[None], ops[7]) if a != b]
    assert len(ops[7]) == len(ops[None]) and len(diff) == 1
    was, now = (bytes.fromhex(o["new"]) for o in diff[0])
    at = [i for i, (a, b) in enumerate(zip(was, now)) if a != b]
    assert len(was) == len(now) and len(at) == 1
    assert (was[at[0]:at[0] + 4], now[at[0]:at[0] + 4]) == (b"\x01\x01\x01\x40", b"\x02\x01\x01\x40")


@needs_toolchain
def test_the_c_refuses_a_digit_of_two_characters(tmp_path):
    import hostrun
    gen = hostrun.generate(tmp_path, "e068")
    cc = lambda d: build.sh(f"{build.TC}gcc", f"-DSDK_DIGIT={d}", "-E", SDK / "features/canary/canary.c", "-I", SDK / "include", "-I", gen,
                            "-o", tmp_path / "x")
    for d in (0, 9):
        cc(d)
    for d in (-1, 10):
        with pytest.raises(build.Refuse, match="SDK_DIGIT is one character"):
            cc(d)


def recipe_with(tmp_path, source: str, extra: str = ""):
    src = tmp_path / "bad.c"
    src.write_text(source)
    text = (SDK / "specs/sdk0.toml").read_text().replace('file = "features/demo/demo.c"', f'file = "{src}"')
    (tmp_path / "r.toml").write_text(text + extra)
    return tmp_path / "r.toml"


@needs_toolchain
@needs_stock
def test_a_variable_without_an_initial_value_is_refused(tmp_path):
    r = recipe_with(tmp_path, '#include "sdk.h"\nint counter __attribute__((section(".bss.x")));\nvoid s0_tick(void) { counter++; }\n')
    with pytest.raises(build.Refuse, match=r"\.bss must be empty"):
        build.build(r, tmp_path / "s")


@needs_toolchain
@needs_stock
def test_code_over_the_recipes_budget_is_refused(tmp_path):
    big = "#include \"sdk.h\"\nvolatile unsigned x;\nvoid s0_tick(void)\n{\n" + "".join(f"\tx = x * {i} + {i};\n" for i in range(2, 400)) + "}\n"
    with pytest.raises(build.Refuse, match=r"\.text is over this build's budget"):
        build.build(recipe_with(tmp_path, big), tmp_path / "s")


@needs_toolchain
@needs_stock
def test_a_symbol_that_moved_from_its_fixed_address_is_refused(tmp_path):
    r = recipe_with(tmp_path, '#include "sdk.h"\nvoid s0_tick(void) { }\n', '\n[[link.fixed]]\nsymbol = "_s0_tick"\naddr = 0x6F334300\n')
    with pytest.raises(build.Refuse, match="_s0_tick must stay at 0x6f334300"):
        build.build(r, tmp_path / "s")


@needs_toolchain
@needs_stock
@pytest.mark.parametrize("expect, msg", [('sha256 = "00"', "the build is [0-9a-f]{64}, the recipe expects 00"), ("ops = 1", r"\d+ ops, the recipe expects 1")])
def test_a_wrong_expected_sha_or_op_count_is_refused(tmp_path, expect, msg):
    text = (SDK / "specs/sdk0.toml").read_text().replace("[expect]\n", f"[expect]\n{expect}\n")
    (tmp_path / "a.toml").write_text(text)
    with pytest.raises(build.Refuse, match=msg):
        build.build(tmp_path / "a.toml", tmp_path / "s")


# ---- the other bodies (#177): stub images over their stock files --------------------------------------------------------

@needs_toolchain
@pytest.mark.parametrize("recipe", ["e070-stub", "e070-stub-lv", "e085-stub"])
def test_each_stub_of_another_body_is_the_one_pinned_in_builds(built, recipe):
    spec = tomllib.loads((SDK / "specs" / f"{recipe}.toml").read_text())
    if not (REPO / "firmware" / build.body_of(spec).stock).exists():
        pytest.skip("stock file not present")
    rep, _ = built(recipe)
    pinned = json.loads((REPO / "builds" / f"{spec['name']}.json").read_text())
    assert rep["sha256"] == pinned["sha256"] and "NOT FOR A CAMERA" in pinned["description"]


@needs_toolchain
def test_an_e_p3_image_without_the_raised_copy_end_is_refused(tmp_path):
    if not (REPO / "firmware" / build.bodies.load("e085").stock).exists():
        pytest.skip("stock file not present")
    (tmp_path / "r.toml").write_text((SDK / "specs/e085-stub.toml").read_text().replace('ops = ["copy_end"]\n', ""))
    with pytest.raises(build.Refuse, match=r"is only in RAM with op copy_end"):
        build.build(tmp_path / "r.toml", tmp_path / "s")
