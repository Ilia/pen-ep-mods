"""Check 3 for an E-P3 build: the emulator runs a camera can't be bricked by. Exit 0 when every check passes.

    python3 -I emulator/check_e085.py [PATCHED_BIN]      (default build/e-p3-no-ibis/OLY_E_085_1600_0000_0000.BIN)

1 boot      stock and patched both finish start-up (Usr1_3, ':-)', no fault, no updater detour, no refused access)
2 differs   the patched report differs from stock only in the stabiliser lines EPM2Mod declares for its no-ibis
3 way back  patched installed + OK held + the stock file on the card: the update completes, and the flash then holds
            every block of the stock file, byte for byte
4 control   the same flash compared with the patched file: 3 bytes differ, all in the main block (the check can fail)
5 accepted  stock installed + the patched file: found, checked and unpacked as the stock file is, up to the stabiliser step
6 refused   patched installed + the patched file with one byte flipped: checksum error, no firmware block written
"""
import re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NODE, DRIVER = ROOT / "build/node/bin/node", ROOT / "emulator/boot-e085.mjs"
STOCK = ROOT / "firmware/OLY_E_085_1600_0000_0000.BIN"
TMP = ROOT / "build/check-e085"


def run(*args: str) -> str:
    return subprocess.run([NODE, DRIVER, *map(str, args)], capture_output=True, text=True, timeout=1800).stdout


def card(name: str, data: bytes) -> Path:
    d = TMP / name
    (d / "DCOLYMP").mkdir(parents=True, exist_ok=True)
    (d / "DCOLYMP/E0859999.BIN").write_bytes(data)
    return d


def body(report: str) -> list[str]:
    """The report lines that must be equal between two boots: no timings, no image line, no hook counts."""
    keep = []
    for l in report.splitlines():
        if l.startswith(("stop:", "stand-ins", "I2C", "GIO pins", "console (")):
            continue
        keep.append(l)
    return keep


def main() -> int:
    patched = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build/e-p3-no-ibis/OLY_E_085_1600_0000_0000.BIN"
    TMP.mkdir(parents=True, exist_ok=True)
    results = []
    try:
        rs, rp = run("report", STOCK), run("report", patched)
        results.append(("boot: stock", "STAGE 2: PASS" in rs))
        results.append(("boot: patched", "STAGE 2: PASS" in rp))
        stab = re.compile(r"damage info\]:(Not SUCCESS|Damage OFF) : 823c")
        only = [l for l in body(rs) if l not in body(rp)], [l for l in body(rp) if l not in body(rs)]
        bc_s = re.search(r"BC transactions (\d+)", rs).group(1)
        bc_p = re.search(r"BC transactions (\d+)", rp).group(1)
        results.append(("differs only in the stabiliser fault lines", all(stab.search(l) for l in only[0]) and not only[1]))
        results.append((f"stabiliser controller transactions {bc_s} -> {bc_p}", bc_p == "0" and bc_s != "0"))

        back = run("update", patched, "--card", card("stock", STOCK.read_bytes()), "--ms", 6000, "--expect", STOCK)
        results.append(("way back: BURE_FUZAI, WRITE_OK", "BURE_FUZAI" in back and "TYPE_FIRMUP_WRITE_OK" in back))
        results.append(("way back: flash == stock file", "FLASH: every block of the expected file is in flash" in back))
        ctl = run("update", patched, "--card", TMP / "stock", "--ms", 6000, "--expect", patched)
        results.append(("control: 3 bytes differ in the main block only",
                        "OE 0x0100 at 0x402c0000: 3 bytes differ" in ctl and ctl.count("IDENTICAL") == 3 and "FLASH: MISMATCH" in ctl))

        acc = run("update", STOCK, "--card", card("patched", patched.read_bytes()), "--ms", 3000)
        results.append(("accepted by the stock updater", all(s in acc for s in ("Binary file Hakken", "USR Gets", "BURE Gets", "TYPE_FIRMUP_WRITE_BURE"))
                        and "checksum_error" not in acc))

        bad = bytearray(patched.read_bytes()); bad[0x100000] ^= 0x01
        ref = run("update", patched, "--card", card("corrupt", bytes(bad)), "--ms", 6000, "--expect", patched)
        results.append(("damaged file refused", "checksum_error" in ref and "Shippai" in ref and "TYPE_FIRMUP_WRITE_USR" not in ref))
        results.append(("damaged file: firmware untouched", "FLASH: every block of the expected file is in flash" in ref))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    print(f"{sum(ok for _, ok in results)}/{len(results)} passed")
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    sys.exit(main())
