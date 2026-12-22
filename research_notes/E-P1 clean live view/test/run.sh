#!/bin/sh
# Build and run the real INFO/key probe in mn10300-elf-run.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
O=${1:?usage: run.sh <scratch-dir>}; mkdir -p "$O"
B=$root/build/toolchain/bin
CF="-Os -ffreestanding -mno-mult-bug -fno-common -ffunction-sections -fdata-sections -fno-zero-initialized-in-bss"
SRC=${PROBE_SRC:-$here/../src}
STAGE0=$root/research_notes/E-P1\ 2.6\ stage\ 0/src
"$B/mn10300-elf-gcc" $CF -I"$SRC" -I"$STAGE0" -c "$SRC/clean.c" -o "$O/clean.o"
"$B/mn10300-elf-as" "$SRC/fw.S" -o "$O/fw.o"
"$B/mn10300-elf-as" "$SRC/entry.S" -o "$O/entry.o"
"$B/mn10300-elf-gcc" $CF -I"$SRC" -I"$STAGE0" -c "$here/harness.c" -o "$O/harness.o"
"$B/mn10300-elf-as" "$here/fake.S" -o "$O/fake.o"
"$B/mn10300-elf-as" "$here/crt0.S" -o "$O/crt0.o"
cd "$O"
"$B/mn10300-elf-ld" -T "$here/test.ld" -o test.elf crt0.o harness.o fake.o entry.o fw.o clean.o
set +e
"$B/mn10300-elf-run" --watch-cycles-int 20000000 --memory-region 0x6F1B0000,0x10000 \
	--memory-region 0x6F1C0000,0x10000 --memory-region 0x6F330000,0x30000 \
	--memory-region 0x6F520000,0x20000 --memory-region 0x60000000,0x400000 \
	--memory-region 0xAEE20000,0x20000 --memory-region 0xAF330000,0x10000 \
	--memory-region 0xAF360000,0x20000 test.elf
rc=$?
echo "test exit code $rc (0 = pass; 100 + n = check n failed first; 5 = hang)"
exit $rc
