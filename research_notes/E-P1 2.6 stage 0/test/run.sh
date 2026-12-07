#!/bin/sh
# Builds s0 and the test harness and runs it in the simulator. Exit code 0 = pass.
#   research_notes/E-P1\ 2.6\ stage\ 0/test/run.sh <scratch-dir>
set -eu
here=$(cd "$(dirname "$0")" && pwd)
O=${1:?usage: run.sh <scratch-dir>}; mkdir -p "$O"
B=/Users/ilia/Source/firmware/camera/code/firmware/build/toolchain/bin
CF="-Os -ffreestanding -mno-mult-bug -fno-common -ffunction-sections -fdata-sections -fno-zero-initialized-in-bss"
cd "$here/../src"
$B/mn10300-elf-gcc $CF -c s0.c -o "$O/s0.o"
$B/mn10300-elf-as fw.S -o "$O/fw.o"; $B/mn10300-elf-as entry.S -o "$O/entry.o"
cd "$here"
$B/mn10300-elf-gcc $CF -I../src -c harness.c -o "$O/harness.o"
$B/mn10300-elf-as fake.S -o "$O/fake.o"; $B/mn10300-elf-as crt0.S -o "$O/crt0.o"
cd "$O"
$B/mn10300-elf-ld -T "$here/test.ld" -o test.elf crt0.o harness.o fake.o entry.o fw.o s0.o
set +e
$B/mn10300-elf-run --watch-cycles-int 20000000 --memory-region 0x6F1B0000,0x10000 --memory-region 0x6F330000,0x30000 \
	--memory-region 0x6F520000,0x20000 --memory-region 0x60000000,0x400000 --memory-region 0xAEE20000,0x20000 \
	--memory-region 0xAF330000,0x10000 --memory-region 0xAF360000,0x20000 test.elf
rc=$?
echo "test exit code $rc (0 = pass; 100 + n = check n failed first; 5 = hang)"
exit $rc
