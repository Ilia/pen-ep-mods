import ctypes, os, resource, sys, threading, time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SDK = HERE.parent                      # the directory the modules are imported from (sdk/, or sdk/mutants/ under mutmut)
REPO = next(p for p in HERE.parents if (p / "tools/make.py").exists())      # the repository root, either way
sys.path[:0] = [str(SDK), str(HERE), str(REPO / "tools")]

import body


def __getattr__(name):
    """E068 (the body the unit tests use unless they say otherwise) and BASE (its block 0 address), loaded on first use: mutmut 3.10
    stops the whole run when loading conftest.py raises (pytest exit code 4), which body.load does under its forced-fail check"""
    if name == "E068":
        globals()["E068"] = body.load("e068")
        return globals()["E068"]
    if name == "BASE":
        return __getattr__("E068").base
    raise AttributeError(name)


TOOLCHAIN = (REPO / "build/toolchain/bin/mn10300-elf-gcc").exists()
STOCK = (REPO / "firmware/OLY_E_068_1402_0000_0000.BIN").exists()
needs_toolchain = pytest.mark.skipif(not TOOLCHAIN, reason="build/toolchain is not installed")
needs_stock = pytest.mark.skipif(not STOCK, reason="firmware/OLY_E_068_1402_0000_0000.BIN is not present")


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """Each recipe built once per test session: {recipe name: (report, scratch dir)}."""
    import build
    cache = {}

    def get(recipe: str):
        if recipe not in cache:
            scratch = tmp_path_factory.mktemp(recipe)
            cache[recipe] = (build.build(SDK / "specs" / f"{recipe}.toml", scratch), scratch)
        return cache[recipe]
    return get


# ---- memory cap ---------------------------------------------------------------------------------------------------------------
# On 2026-12-09 mutmut mutants that loop forever while appending to a list took this Mac down six times: four workers of
# 20-25 GB each on a 16 GB machine, reached in under 20 s of CPU, so mutmut's time limits never fired. Every pytest run
# (so every mutmut worker too) watches its own memory and ends itself at the cap. The same block sits in each conftest.py
# next to a [tool.mutmut] pyproject.toml; sdk/test/test_memcap.py checks it.
# The first version capped resident memory at 2 GB and did not stop the sixth crash: with four workers growing at once the
# machine ran out of free memory before any of them held 2 GB resident, and from then on the growth went to the compressor
# and to swap. So the measure is the footprint, which counts those too.
# Ceiling: the watcher needs the GIL, so one single C call that allocates past the cap is not caught. Run mutmut with
# --max-children 2 (the pyproject.toml key max_children is not read by mutmut 3.10) so the worst case stays at 2 x the cap.
MEM_CAP = 1536 << 20                   # bytes of memory footprint for one test process; the largest suite (tools/) needs 0.7 GB


def _mem() -> int:
    """memory footprint of this process in bytes: resident + compressed + swapped, Activity Monitor's "Memory" column"""
    if sys.platform != "darwin":
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024           # Linux: peak resident memory, in kB
    buf = (ctypes.c_uint64 * 40)()                                                    # rusage_info_v2; [9] is ri_phys_footprint
    ctypes.CDLL("/usr/lib/libproc.dylib").proc_pid_rusage(os.getpid(), 2, ctypes.byref(buf))
    return buf[9]


def _mem_cap(cap: int = MEM_CAP):
    while _mem() < cap:
        time.sleep(0.05)
    os.write(2, f"\nconftest: memory cap of {cap >> 20} MB passed, ending this test process\n".encode())
    os._exit(1)                        # mutmut reads exit code 1 as "killed"


def pytest_sessionstart(session):
    # one watcher per pytest run: mutmut forks a child per mutant, and threads do not survive a fork
    threading.Thread(target=_mem_cap, name="mem-cap", daemon=True).start()
