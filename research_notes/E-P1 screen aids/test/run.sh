#!/bin/sh
# Builds src/sa.S with the test doubles and runs it in the simulator. Exit 0 = pass.
#   research_notes/E-P1\ screen\ aids/test/run.sh <scratch-dir>
set -eu
here=$(cd "$(dirname "$0")" && pwd)
O=${1:?usage: run.sh <scratch-dir>}; mkdir -p "$O"
B=${TOOLBIN:-$(cd "$here/../../.." && pwd)/build/toolchain/bin}
$B/mn10300-elf-as "$here/../src/sa.S" -o "$O/sa.o"
$B/mn10300-elf-as "$here/crt0.S" -o "$O/crt0.o"; $B/mn10300-elf-as "$here/fake.S" -o "$O/fake.o"
$B/mn10300-elf-gcc -Os -ffreestanding -mno-mult-bug -fno-common -c "$here/harness.c" -o "$O/harness.o"
cd "$O"
$B/mn10300-elf-ld -T "$here/test.ld" -o test.elf crt0.o harness.o fake.o sa.o
set +e
$B/mn10300-elf-run --watch-cycles-int 2000000000 --memory-region 0x6F1B0000,0x10000 --memory-region 0x6F1C0000,0x10000 \
	--memory-region 0x6F350000,0x10000 --memory-region 0x6F520000,0x20000 --memory-region 0x6F590000,0x10000 \
	--memory-region 0x60000000,0x400000 --memory-region 0xAEE20000,0x20000 --memory-region 0xAE600000,0x400000 \
	--memory-region 0xAF1B0000,0x10000 test.elf
rc=$?
echo "test exit code $rc (0 = pass; 100 + n = check n failed first; 5 = hang)"
exit $rc
