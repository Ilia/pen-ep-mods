#!/bin/sh
# Assembles fdget.S at 0x6F32E3D0 with the harness and runs it in the simulator. Exit 0 = pass. Prints the stub bytes.
#   research_notes/E-P1\ face\ detect\ MF/run.sh <scratch-dir>
set -eu
here=$(cd "$(dirname "$0")" && pwd)
O=${1:?usage: run.sh <scratch-dir>}; mkdir -p "$O"
B=${TOOLBIN:-$(cd "$here/../.." && pwd)/build/toolchain/bin}
$B/mn10300-elf-as "$here/fdget.S" -o "$O/fdget.o"; $B/mn10300-elf-as "$here/harness.S" -o "$O/harness.o"
cat > "$O/test.ld" <<'L'
ENTRY(_start)
MEMORY { harness (rx) : ORIGIN = 0x6F350000, LENGTH = 0x1000
         code (rx) : ORIGIN = 0x6F32E3D0, LENGTH = 0x30
         tget (rx) : ORIGIN = 0x6F1C0401, LENGTH = 0x100 }
SECTIONS { .h : { harness.o(.text) } > harness
           .text : { fdget.o(.text) } > code
           .t_get : { harness.o(.t_get) } > tget }
L
cd "$O"
$B/mn10300-elf-ld -T test.ld -o test.elf harness.o fdget.o
$B/mn10300-elf-objcopy -O binary -j .text test.elf fdget.bin
set +e
$B/mn10300-elf-run --watch-cycles-int 2000000 --memory-region 0x6F1C0000,0x10000 --memory-region 0x6F32E000,0x1000 \
	--memory-region 0x6F350000,0x10000 --memory-region 0x60000000,0x400000 test.elf
rc=$?
echo "test exit code $rc (0 = pass; 100 + n = case n failed first; 5 = hang)"
exit $rc
