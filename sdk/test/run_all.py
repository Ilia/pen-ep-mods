"""All simulator suites of the SDK, one line each.   python3 -I sdk/test/run_all.py <absolute scratch dir>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostrun, simrun

REG = {"registry": True}
ENTRY = [("asm", "hook/entry.S"), ("c", "hook/tick.c"), ("c", "rt/rt.c"), ("c", "rt/text.c"), ("c", "rt/osd.c")]
T = lambda n: ("c", f"test/{n}.c")
COMMON = [("asm", "test/t_crt0.S"), ("asm", "test/t_run.S"), ("asm", "test/t_stock.S"), ("thunks", ""), ("fake", "")]

# the 2.7 widgets; the frame table and the text table lie in the tests' RAM
WIDGETS = {"OV_WIDGETS": "1", "OV_DEFAULT": "0", "FONT_EXTRA": "1", "FRAMES": "0x60320000u", "FILM_TEXTS": "0x60330000u", "OSD_FONTS": "0x60340000u",
           "SA_SET": "0x60350000u", "SA_HOLES": "0x60350004u"}
BATT = {"OV_DEFAULT": "(OV_LABEL|OV_BATT)", "OV_WITH_BATT": 1}       # as sdk/specs/battdiag.toml

SUITES = {
    "abi": dict(units=COMMON + [T("t_abi")], link={}),
    "rt": dict(units=COMMON[:3] + [("c", "rt/rt.c"), T("t_rt")], link={}),
    "tick": dict(units=COMMON + [("asm", "hook/entry.S"), ("c", "hook/tick.c"), T("t_tick")],
                 link={**REG, "owner": "t_owner", "post": "t_post"}),
    "tick0": dict(units=COMMON + [("asm", "hook/entry.S"), ("c", "hook/tick.c"), T("t_tick")], defines={"NO_ENTRIES": 1},
                  link={**REG, "owner": "t_owner", "post": "t_post"}),
    "tickdef": dict(units=COMMON + [("asm", "hook/entry.S"), ("c", "hook/tick.c"), T("t_tick")], defines={"DEFAULTS": 1, "NO_ENTRIES": 1}, link=REG),
    "sdk0": dict(units=COMMON + ENTRY + [("c", "features/canary/canary.c"), ("c", "features/demo/demo.c"), T("t_sdk0")],
                 link={**REG, "owner": "s0_tick"}),
    "ov": dict(units=COMMON + ENTRY + [("c", "features/canary/canary.c"), ("c", "features/ov/ov.c"), T("t_ov")],
               link={**REG, "owner": "ov_tick", "post": "ov_post"}, defines={"OV_DEFAULT": "(OV_LABEL|OV_PROBE)"}, cycles=400_000_000),
    "widgets": dict(units=COMMON + ENTRY + [("c", "features/canary/canary.c"), ("c", "features/ov/ov.c"), ("c", "features/film/film.c"),
                                            ("c", "features/meter/meter.c"), ("c", "features/batt/pct.c"), T("t_widgets")],
                    link={**REG, "owner": "ov_tick"}, defines=WIDGETS, cycles=4_000_000_000),
    "batt": dict(units=COMMON + ENTRY + [("c", "features/canary/canary.c"), ("c", "features/ov/ov.c"), ("c", "features/batt/batt.c"),
                                         ("asm", "features/batt/batt_cap.S"), ("asm", "test/t_battrun.S"), T("t_batt")],
                 link={**REG, "owner": "ov_tick", "post": "ov_post"}, defines=BATT, cycles=400_000_000),
}


# host (gcov) suites: sources, the test, scenarios (exit code of each must be 0)
H = lambda n: f"test/{n}.c"
HOST = {
    "h_canary": dict(units=["features/canary/canary.c", "hook/tick.c", H("host_hw"), H("t_canary"), "gen/fake_host.c"], scen=range(27)),
    "h_ov": dict(units=["features/ov/ov.c", "rt/text.c", "features/canary/canary.c", H("host_hw"), H("t_ov"), "gen/fake_host.c"],
                 scen=[0], defines={"OV_DEFAULT": "(OV_LABEL|OV_PROBE)"}),
    "h_widgets": dict(units=["features/ov/ov.c", "features/film/film.c", "features/meter/meter.c", "features/batt/pct.c", "rt/text.c", "rt/osd.c", "features/canary/canary.c",
                             H("host_hw"), H("t_widgets"), "gen/fake_host.c"], scen=[0], defines=WIDGETS),
    "h_sdk0": dict(units=["features/demo/demo.c", "rt/text.c", "features/canary/canary.c", H("host_hw"), H("t_sdk0"), "gen/fake_host.c"], scen=[0]),
    "h_batt": dict(units=["features/ov/ov.c", "features/batt/batt.c", "rt/text.c", "features/canary/canary.c", H("host_hw"), H("t_batt"),
                          "gen/fake_host.c"], scen=[0], defines=BATT),
    "h_rt": dict(units=["rt/rt.c", H("host_hw"), H("t_rt")], scen=[0], rename=True),
}


# The suites that run again on another body's tables, as `<suite>@<code>`. The E-P2 is the E-P1's generation: every suite. The
# widgets' battery samples are written for the E-P1's scale, so that suite keeps it; h_curve checks each body's own. The E-P3
# has no plane path, camera font or frame format yet (sdk/bodies/e085/body.toml): the ABI, the chain and the late start-up.
LAZY = dict(units=COMMON + [("asm", "hook/entry.S"), ("c", "hook/tick.c"), ("c", "hook/lazy.c"), ("c", "features/canary/canary.c"), T("t_lazy")], link=REG)
# #179: the suites that read the start-up digit, again with the 7 of the final 2.7 (every other suite is the default, 6)
SUITES |= {f"{n}7": {**SUITES[n], "defines": {**SUITES[n].get("defines", {}), "SDK_DIGIT": 7}} for n in ("sdk0", "ov")}
HOST["h_canary7"] = {**HOST["h_canary"], "defines": {"SDK_DIGIT": 7}}
HOST |= {f"h_canary{d}": {**HOST["h_canary"], "defines": {"SDK_DIGIT": d}} for d in (0, 9)}   # the ends of the range: weight 5 (sum 10) and 4
SUITES |= {f"{n}@e070": {**s, "code": "e070"} for n, s in list(SUITES.items()) if n != "rt"}
SUITES |= {f"{n}@e085": {**SUITES[n], "code": "e085"} for n in ("abi", "tick", "tick0", "tickdef")} | {"lazy@e085": {**LAZY, "code": "e085"},
                                                                                                         "lazy7@e085": {**LAZY, "defines": {"SDK_DIGIT": 7}, "code": "e085"}}
HOST["h_curve"] = dict(units=["features/batt/pct.c", "rt/osd.c", H("host_hw"), H("t_curve"), "gen/fake_host.c"], scen=[0], defines={"OV_WIDGETS": "1"})
HOST |= {f"{n}@e070": {**h, "code": "e070"} for n, h in list(HOST.items()) if n != "h_rt"}
for t in (SUITES, HOST):
    n = "widgets@e070" if t is SUITES else "h_widgets@e070"
    t[n] = {**t[n], "defines": {**t[n]["defines"], "BATT_LOW": "552", "BATT_FULL": "745"}}


# #136 BATTERY % RAW (E-P2 only: OV_DIAG_ROW in sdk/specs/e070-ov.toml)
DIAG = {"OV_WIDGETS": "1", "FONT_EXTRA": "1"}
SUITES["diag@e070"] = dict(units=COMMON + ENTRY + [("c", "features/canary/canary.c"), ("c", "features/batt/pct.c"), ("c", "features/batt/diag.c"), T("t_diag")],
                           link=REG, defines=DIAG, cycles=400_000_000, code="e070")
# the compositor with the RAW row compiled in, on the widget tests (the RAW value itself is t_diag's and the E070 gate's widget replay)
SUITES["widgets_diag@e070"] = {**SUITES["widgets@e070"], "units": SUITES["widgets@e070"]["units"][:-1] + [("c", "features/batt/diag.c"), T("t_widgets")],
                               "defines": {**SUITES["widgets@e070"]["defines"], "OV_DIAG_ROW": "1"}}
HOST["h_widgets_diag@e070"] = {**HOST["h_widgets@e070"], "units": ["features/batt/diag.c", *HOST["h_widgets@e070"]["units"]],
                               "defines": {**HOST["h_widgets@e070"]["defines"], "OV_DIAG_ROW": "1"}}
# the redraw key from the power-on state (t_diagkey.c: the maxima start at 0, the gate's minimum at 0xFF)
SUITES["diagkey@e070"] = {**SUITES["diag@e070"], "units": SUITES["diag@e070"]["units"][:-1] + [T("t_diagkey")]}
HOST["h_diagkey@e070"] = dict(units=["features/batt/diag.c", "features/batt/pct.c", "rt/text.c", "rt/osd.c", H("host_hw"), H("t_diagkey"), "gen/fake_host.c"],
                              scen=[0], defines=DIAG, code="e070")
HOST["h_diag@e070"] = dict(units=["features/batt/diag.c", "features/batt/pct.c", "rt/text.c", "rt/osd.c", H("host_hw"), H("t_diag"), "gen/fake_host.c"],
                           scen=[0], defines=DIAG, code="e070")


def main(scratch: Path) -> int:
    bad = 0
    for name, s in SUITES.items():
        rc = simrun.run(name, scratch / name.replace("@", "_"), **s)
        print(f"{name}: {'pass' if rc == 0 else f'FAIL exit code {rc}'}")
        bad += rc != 0
    for name, h in HOST.items():
        p = hostrun.prepare(scratch / name.replace("@", "_"), h["units"], h.get("defines"), rename=h.get("rename", False), code=h.get("code", "e068"))
        rcs = hostrun.run_prepared(p, h["scen"])
        print(f"{name}: {'pass' if not any(rcs) else f'FAIL exit codes {rcs}'}")
        bad += any(rcs)
    return bad


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
