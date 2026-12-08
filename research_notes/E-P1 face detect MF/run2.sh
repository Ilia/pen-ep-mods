#!/bin/sh
# Assembles fdmf2.S at 0x6F32E3B2 with harness2.S and runs it in the simulator. Exit 0 = pass. Prints nothing but the exit code line.
#   research_notes/E-P1\ face\ detect\ MF/run2.sh <scratch-dir> [fdmf2.S]
set -eu
here=$(cd "$(dirname "$0")" && pwd)
O=${1:?usage: run2.sh <scratch-dir> [source.S]}; mkdir -p "$O"
SRC=${2:-$here/fdmf2.S}
B=${TOOLBIN:-$(cd "$here/../.." && pwd)/build/toolchain/bin}
$B/mn10300-elf-as "$SRC" -o "$O/fdmf2.o"; $B/mn10300-elf-as "$here/harness2.S" -o "$O/harness2.o"
cat > "$O/test2.ld" <<'L'
ENTRY(_start)
MEMORY { harness (rx) : ORIGIN = 0x6F350000, LENGTH = 0x1000
         code (rx) : ORIGIN = 0x6F32E3B2, LENGTH = 0x4E
         tget (rx) : ORIGIN = 0x6F1C0401, LENGTH = 0x100
         tinfo (rx) : ORIGIN = 0x6F34CA1E, LENGTH = 0x100
         tcond (rx) : ORIGIN = 0x6F35DB34, LENGTH = 0x100 }
SECTIONS { .h : { harness2.o(.text) } > harness
           .text : { fdmf2.o(.text) } > code
           .t_get : { harness2.o(.t_get) } > tget
           .t_info : { harness2.o(.t_info) } > tinfo
           .t_cond : { harness2.o(.t_cond) } > tcond }
L
cd "$O"
$B/mn10300-elf-ld -T test2.ld -o test2.elf harness2.o fdmf2.o
$B/mn10300-elf-objcopy -O binary -j .text test2.elf fdmf2.bin
set +e
$B/mn10300-elf-run --watch-cycles-int 2000000 --memory-region 0x6F1C0000,0x10000 --memory-region 0x6F32E000,0x1000 --memory-region 0x6F34C000,0x1000 \
	--memory-region 0x6F350000,0x10000 --memory-region 0x60000000,0x400000 test2.elf
rc=$?
echo "test exit code $rc (0 = pass; 100 + n = case n failed first; 5 = hang)"
exit $rc
