"""The memory cap in conftest.py (the same block sits in every conftest.py next to a [tool.mutmut] pyproject.toml).

A process that grows past the cap is ended with exit code 1; one that stays under it runs to its end. The children here stop
growing by themselves after GROW_MB, so a broken cap fails the test instead of filling the machine.
"""
import subprocess, sys, threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
GROW_MB = 300
CHILD = """
import sys, threading, time
sys.path.insert(0, {here!r})
import conftest
assert 2**22 < conftest._mem() < 2**32, conftest._mem()            # bytes: an idle interpreter is tens of MB
threading.Thread(target=conftest._mem_cap, args=(conftest._mem() + {cap_mb} * 2**20,), daemon=True).start()
hog = []
for mb in range(1, {grow_mb} + 1):
    hog.append(bytearray(b"x") * 2**20)
    print(mb, flush=True)
    time.sleep(0.002)
"""


def child(cap_mb: int, grow_mb: int) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-c", CHILD.format(here=str(HERE), cap_mb=cap_mb, grow_mb=grow_mb)],
                          capture_output=True, text=True, timeout=120)


def test_a_process_that_grows_past_the_cap_is_ended_with_exit_code_1():
    r = child(cap_mb=100, grow_mb=GROW_MB)
    assert r.returncode == 1 and "memory cap" in r.stderr and "Traceback" not in r.stderr
    assert 100 < int(r.stderr.split("memory cap of ")[1].split()[0]) < 1000      # the message gives the cap in MB
    assert 100 <= int(r.stdout.split()[-1]) <= 200           # and promptly: it grows about 400 MB a second, the watcher looks every 50 ms


def test_a_process_that_stays_under_the_cap_runs_to_its_end():
    r = child(cap_mb=GROW_MB + 200, grow_mb=100)
    assert r.returncode == 0 and r.stderr == "" and r.stdout.split()[-1] == "100"


def test_every_pytest_run_starts_the_watcher_with_the_1536_MB_cap():
    import conftest
    assert conftest.MEM_CAP == 1536 * 2**20
    assert [t.daemon for t in threading.enumerate() if t.name == "mem-cap"] == [True]
