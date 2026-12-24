"""Assemble a film-name stub (mn10300-elf-as), resolve branch relocations and the closing jmp; the 152 B of the op (0xFF in the gap).

    python3 -I fix.py [desc.s | desc_en.s] [OUT_DIR]      # writes OUT_DIR/<name>.bin (default: next to this file)

desc.s is 2.6's stub (e-p1-v26 .. e-p1-v27-overlays16); desc_en.s the same with the English-pack guard (#164, from overlays17).
"""
import struct, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "tools/make.py").exists())
BASE, RETURN, TABLE, SIZE = 0x6F33A000, 0x6F567156, 0x80, 0x98


def build(src: Path, out: Path) -> bytes:
    """The stub's bytes, 0x6F33A000 .. 0x6F33A098: code, 0xFF up to the table at +0x80, the table."""
    t = str(ROOT / "build/toolchain/bin/mn10300-elf-")
    obj, raw = out / f"{src.stem}.o", out / f"{src.stem}.raw"
    subprocess.run([t + "as", "-o", obj, src], check=True)
    subprocess.run([t + "objcopy", "-O", "binary", "-j", ".text", obj, raw], check=True)
    b = bytearray(raw.read_bytes())
    sy = {l.split()[-1]: int(l.split()[0], 16) for l in subprocess.run([t + "objdump", "-t", obj], capture_output=True, text=True,
                                                                         check=True).stdout.splitlines() if " .text\t" in l}
    for l in subprocess.run([t + "readelf", "-rW", obj], capture_output=True, text=True, check=True).stdout.splitlines():
        f = l.split()
        if len(f) >= 5 and f[2].startswith("R_MN10300_"):
            p, s = int(f[0], 16), int(f[3], 16)
            v = s + int(f[-1], 16) * (-1 if f[-2] == "-" else 1) - p
            if f[2] != "R_MN10300_PCREL8":
                raise SystemExit("unhandled " + l)
            assert -128 <= v < 128, l
            b[p] = v & 0xFF
    assert b[sy["J"]] == 0xDC, "the closing jmp"
    struct.pack_into("<i", b, sy["J"] + 1, RETURN - BASE - sy["J"])
    end = sy["J"] + 5
    assert sy["TAB2"] == TABLE and all(x == 0 for x in b[end:TABLE]), "the code must end before the table at +0x80"
    b[end:TABLE] = b"\xff" * (TABLE - end)
    assert len(b) == SIZE, len(b)
    return bytes(b)


if __name__ == "__main__":
    src = HERE / (sys.argv[1] if len(sys.argv) > 1 else "desc.s")
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE
    data = build(src, out)
    (out / f"{src.stem}.bin").write_bytes(data)
    print(len(data), "B")
