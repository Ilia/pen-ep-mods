"""pytest setup for this folder: the memory cap for test processes (and so for mutmut workers)."""
import ctypes, os, resource, shutil, sys, tempfile, threading, time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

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


# ---- a cache folder per test process ----------------------------------------------------------------------------------------------
# port_ep2.asm1 and area_vig.link write fixed file names (a.s, vig.o) into build/ep2-port. Mutation workers run at the same time, so
# one could assemble the other's text: a mutant killed for nothing (found 2026-12-26). The anchor pickle is copied, not rebuilt.
@pytest.fixture(scope="session", autouse=True)
def own_cache():
    import port_ep2, area_vig
    old = port_ep2.CACHE
    with tempfile.TemporaryDirectory(prefix="ep2-port-") as d:
        if (old / "anchors.pkl").exists():
            shutil.copy(old / "anchors.pkl", d)
        port_ep2.CACHE = area_vig.CACHE = Path(d)
        yield
        port_ep2.CACHE = area_vig.CACHE = old
