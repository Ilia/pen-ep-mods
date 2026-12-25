#!/bin/sh
# #135: the E-P1 fdmf2.S and its simulator harness (research_notes/E-P1 face detect MF/harness2.S, both unchanged) linked at the E-P2
# addresses: code 0x6F363B00, settings getter 0x6F1C1124, info getter 0x6F373A3A, stock grey condition 0x6F3855D7. Exit 0 = pass.
#   research_notes/E-P2\ face\ detect\ MF/run_e070.sh <scratch-dir> [source.S]     (a broken source must fail: the tests do that)
set -eu
here=$(cd "$(dirname "$0")" && pwd)
ep1="$here/../E-P1 face detect MF"
O=${1:?usage: run_e070.sh <scratch-dir> [source.S]}; mkdir -p "$O"
SRC=${2:-$ep1/fdmf2.S}
B=${TOOLBIN:-$(cd "$here/../.." && pwd)/build/toolchain/bin}
$B/mn10300-elf-as "$SRC" -o "$O/fdmf2.o"; $B/mn10300-elf-as "$ep1/harness2.S" -o "$O/harness2.o"
cat > "$O/test_e070.ld" <<'L'
ENTRY(_start)
MEMORY { harness (rx) : ORIGIN = 0x6F350000, LENGTH = 0x1000
         code (rx) : ORIGIN = 0x6F363B00, LENGTH = 0x45
         tget (rx) : ORIGIN = 0x6F1C1124, LENGTH = 0x100
         tinfo (rx) : ORIGIN = 0x6F373A3A, LENGTH = 0x100
         tcond (rx) : ORIGIN = 0x6F3855D7, LENGTH = 0x100 }
SECTIONS { .h : { harness2.o(.text) } > harness
           .text : { fdmf2.o(.text) } > code
           .t_get : { harness2.o(.t_get) } > tget
           .t_info : { harness2.o(.t_info) } > tinfo
           .t_cond : { harness2.o(.t_cond) } > tcond }
L
cd "$O"
$B/mn10300-elf-ld -T test_e070.ld -o test_e070.elf harness2.o fdmf2.o
$B/mn10300-elf-objcopy -O binary -j .text test_e070.elf fdmf2.bin
set +e
$B/mn10300-elf-run --watch-cycles-int 2000000 --memory-region 0x6F1C1000,0x1000 --memory-region 0x6F350000,0x1000 \
	--memory-region 0x6F363000,0x1000 --memory-region 0x6F373000,0x1000 --memory-region 0x6F385000,0x1000 \
	--memory-region 0x60000000,0x400000 test_e070.elf
rc=$?
echo "test exit code $rc (0 = pass; 100 + n = case n failed first; 5 = hang)"
exit $rc
