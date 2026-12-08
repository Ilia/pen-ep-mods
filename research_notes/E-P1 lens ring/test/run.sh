#!/bin/sh
# Builds the ring probe and the test harness and runs the script in the simulator. Exit code 0 = pass.
#   research_notes/E-P1\ lens\ ring/test/run.sh <scratch-dir> [ring.c] [script.h]
# ring.c defaults to ../src/ring.c (the mutation run passes a mutant); script.h to <scratch-dir>/script.h
set -eu
here=$(cd "$(dirname "$0")" && pwd)
O=${1:?usage: run.sh <scratch-dir> [ring.c] [script.h]}; mkdir -p "$O"
RING=${2:-$here/../src/ring.c}
SCRIPT=${3:-$O/script.h}
S0="$here/../../E-P1 2.6 stage 0"
B=${TOOLBIN:-$(cd "$here/../../.." && pwd)/build/toolchain/bin}
CF="-Os -ffreestanding -mno-mult-bug -fno-common -ffunction-sections -fdata-sections -fno-zero-initialized-in-bss"
mkdir -p "$O/inc"; cp "$SCRIPT" "$O/inc/script.h"
$B/mn10300-elf-gcc $CF -I"$S0/src" -c "$RING" -o "$O/ring.o"
$B/mn10300-elf-gcc $CF -I"$S0/src" -c "$S0/src/s0.c" -o "$O/s0.o"
$B/mn10300-elf-as "$S0/src/fw.S" -o "$O/fw.o"; $B/mn10300-elf-as "$here/../src/entry.S" -o "$O/entry.o"
$B/mn10300-elf-gcc $CF -I"$S0/src" -I"$O/inc" -c "$here/harness.c" -o "$O/harness.o"
$B/mn10300-elf-as "$here/fake.S" -o "$O/fake.o"; $B/mn10300-elf-as "$S0/test/crt0.S" -o "$O/crt0.o"
$B/mn10300-elf-ld -T "$here/test.ld" -o "$O/test.elf" "$O/crt0.o" "$O/harness.o" "$O/fake.o" "$O/entry.o" "$O/fw.o" "$O/s0.o" "$O/ring.o"
set +e
$B/mn10300-elf-run --watch-cycles-int 400000000 --memory-region 0x6F1B0000,0x10000 --memory-region 0x6F330000,0x30000 \
	--memory-region 0x6F520000,0x20000 --memory-region 0x60000000,0x400000 --memory-region 0xAEE20000,0x20000 \
	--memory-region 0xAF330000,0x20000 --memory-region 0xAF360000,0x20000 "$O/test.elf"
rc=$?
echo "test exit code $rc (0 = pass; 100 + n = op n of the script failed first; 5 = hang)"
exit $rc
