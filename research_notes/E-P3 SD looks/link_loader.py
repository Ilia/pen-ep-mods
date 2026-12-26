"""Assemble and link the E085 startup loader in the extended MAIN copy."""
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PREFIX = str(ROOT / "build/toolchain/bin/mn10300-elf-")
ENTRY = 0x6EA77000
FILE = 0xAEA78400
STATE = 0x6EA78810
LABELS = 0x6EA78900


def link():
    symbols = dict(lv_back=0x6E89AF70, fw_open=0x6E7B7518, fw_read=0x6E7B75D8,
                   fw_close=0x6E7B7540, _file=FILE, _started=STATE, _accepted=STATE + 1,
                   _named=STATE + 2, _labels=LABELS)
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        glue, obj, elf, raw, ld = [Path(tmp) / name for name in ("glue.o", "loader.o", "sd.elf", "sd.bin", "sd.ld")]
        ld.write_text(f"SECTIONS {{ . = {ENTRY:#x}; .loader : {{ *(.text*) *(.rodata*) *(.data*) }} "
                      ".zero : { *(.bss*) *(COMMON) } ASSERT(SIZEOF(.zero) == 0, \"unexpected BSS\") }")
        run([PREFIX + "as", "-o", glue, HERE / "loader.S"], check=True)
        run([PREFIX + "gcc", "-Os", "-ffreestanding", "-fno-builtin", "-Wall", "-Werror",
             "-c", HERE / "loader.c", "-o", obj], check=True)
        run([PREFIX + "ld", "-T", ld, "-e", "entry", *(f"--defsym={k}={v:#x}" for k, v in symbols.items()),
             glue, obj, "-o", elf], check=True)
        run([PREFIX + "objcopy", "-O", "binary", "-j", ".loader", elf, raw], check=True)
        code = raw.read_bytes()
        if not code or ENTRY + len(code) > 0x6EA78000:
            raise ValueError("SD loader exceeds reserved space")
        return code


if __name__ == "__main__":
    Path(sys.argv[1]).write_bytes(link())
