"""The simulator and host suites of the C, as pytest cases (the same runs as `python3 -I sdk/test/run_all.py`)."""
import pytest

import hostrun, run_all, simrun
from conftest import needs_toolchain


@needs_toolchain
@pytest.mark.parametrize("suite", sorted(run_all.SUITES))
def test_simulator_suite(suite, tmp_path):
    s = run_all.SUITES[suite]
    p = simrun.prepare(tmp_path, s["units"], s["link"], s.get("defines"), s.get("code", "e068"))
    assert simrun.run_prepared(p, suite, cycles=s.get("cycles", 20_000_000)) == 0


@pytest.mark.parametrize("suite", sorted(run_all.HOST))
def test_host_suite(suite, tmp_path):
    h = run_all.HOST[suite]
    p = hostrun.prepare(tmp_path, h["units"], h.get("defines"), coverage=False, rename=h.get("rename", False), code=h.get("code", "e068"))
    assert hostrun.run_prepared(p, h["scen"]) == [0] * len(list(h["scen"]))
