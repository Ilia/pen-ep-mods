#!/bin/sh
# Builds the ring probe and the test harness and runs the script in the simulator. Exit code 0 = pass.
#   [VARIANT=2] [REPORT=1] research_notes/E-P1\ lens\ ring/test/run.sh <scratch-dir> [ring.c] [script.h] [s0.c]
# ring.c defaults to ../src/ring.c (the mutation run passes a mutant); script.h to <scratch-dir>/script.h.
# VARIANT=2 is ringprobe2: ../src/ring2.c, stage 0's s0 as ../src/s0mf.c, the thunk ringcmd.S, the memory map test2.ld.
# VARIANT=3 is ringprobe3: the same with ../src/ring3.c and test3.ld.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
O=${1:?usage: run.sh <scratch-dir> [ring.c] [script.h]}; mkdir -p "$O"
S0="$here/../../E-P1 2.6 stage 0"
if [ "${VARIANT:-1}" != 1 ]; then
	RING=${2:-$here/../src/ring${VARIANT}.c}; S0C=${4:-$here/../src/s0mf.c}; LD=test${VARIANT}.ld; EXTRA="$O/ringcmd.o"
else
	RING=${2:-$here/../src/ring.c}; S0C=${4:-$S0/src/s0.c}; LD=test.ld; EXTRA=
fi
SCRIPT=${3:-$O/script.h}
B=${TOOLBIN:-$(cd "$here/../../.." && pwd)/build/toolchain/bin}
CF="-Os -ffreestanding -mno-mult-bug -fno-common -ffunction-sections -fdata-sections -fno-zero-initialized-in-bss"
mkdir -p "$O/inc"; cp "$SCRIPT" "$O/inc/script.h"
$B/mn10300-elf-gcc $CF -I"$S0/src" -c "$RING" -o "$O/ring.o"
$B/mn10300-elf-gcc $CF -I"$S0/src" -c "$S0C" -o "$O/s0.o"
[ -z "$EXTRA" ] || $B/mn10300-elf-as "$here/../src/ringcmd.S" -o "$EXTRA"
$B/mn10300-elf-as "$S0/src/fw.S" -o "$O/fw.o"; $B/mn10300-elf-as "$here/../src/entry.S" -o "$O/entry.o"
$B/mn10300-elf-gcc $CF -DREPORT=${REPORT:-0} -I"$S0/src" -I"$O/inc" -c "$here/harness.c" -o "$O/harness.o"
$B/mn10300-elf-as "$here/fake.S" -o "$O/fake.o"; $B/mn10300-elf-as "$S0/test/crt0.S" -o "$O/crt0.o"
$B/mn10300-elf-ld -T "$here/$LD" -o "$O/test.elf" "$O/crt0.o" "$O/harness.o" "$O/fake.o" "$O/entry.o" "$O/fw.o" "$O/s0.o" "$O/ring.o" $EXTRA
set +e
$B/mn10300-elf-run --watch-cycles-int 400000000 --memory-region 0x6F1B0000,0x10000 --memory-region 0x6F330000,0x30000 \
	--memory-region 0x6F520000,0x20000 --memory-region 0x60000000,0x400000 --memory-region 0xAEE20000,0x20000 \
	--memory-region 0xAF330000,0x20000 --memory-region 0xAF360000,0x20000 "$O/test.elf"
rc=$?
echo "test exit code $rc (0 = pass; 100 + 7 bits of the first failing op (REPORT=0 low, 1 high); 5 = hang)"
exit $rc
