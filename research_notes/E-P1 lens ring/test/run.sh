#!/bin/sh
# Builds the ring probe and the test harness and runs the script in the simulator. Exit code 0 = pass.
#   [VARIANT=2] [REPORT=1] research_notes/E-P1\ lens\ ring/test/run.sh <scratch-dir> [ring.c] [script.h] [s0.c]
# ring.c defaults to ../src/ring.c (the mutation run passes a mutant); script.h to <scratch-dir>/script.h.
# VARIANT=2 is ringprobe2: ../src/ring2.c, stage 0's s0 as ../src/s0mf.c, the thunk ringcmd.S, the memory map test2.ld.
# VARIANT=3 is ringprobe3: the same with ../src/ring3.c and test3.ld.
# VARIANT=5 is ringprobe5: ring5.c, askcmd.S (the ask thunks and the reply-dispatcher hook), test5.ld and fake5.S; no ring-command thunk (the ring-on is never sent).
set -eu
here=$(cd "$(dirname "$0")" && pwd)
O=${1:?usage: run.sh <scratch-dir> [ring.c] [script.h]}; mkdir -p "$O"
S0="$here/../../E-P1 2.6 stage 0"
if [ "${VARIANT:-1}" != 1 ]; then
	RING=${2:-$here/../src/ring${VARIANT}.c}; S0C=${4:-$here/../src/s0mf.c}; LD=test${VARIANT}.ld; EXTRA="$O/ringcmd.o"
	[ "$VARIANT" != 5 ] || EXTRA="$O/askcmd.o $O/fake5.o"
	case "$VARIANT" in 6|27|28|29) EXTRA="$O/observe.o $O/fake6.o"; LD=test6.ld ;; esac
	case "$VARIANT" in 7|8|9|10|11|12|13|14|15|16|17|18|19|20|21|22|23|24|25) EXTRA="$O/capability.o $O/fake7.o"; LD=test7.ld ;; esac
else
	RING=${2:-$here/../src/ring.c}; S0C=${4:-$S0/src/s0.c}; LD=test.ld; EXTRA=
fi
SCRIPT=${3:-$O/script.h}
B=${TOOLBIN:-$(cd "$here/../../.." && pwd)/build/toolchain/bin}
CF="-Os -ffreestanding -mno-mult-bug -fno-common -ffunction-sections -fdata-sections -fno-zero-initialized-in-bss"
mkdir -p "$O/inc"; cp "$SCRIPT" "$O/inc/script.h"
BOUNDS=
LEGACY=
case "${VARIANT:-1}" in 6|27) LEGACY="--defsym LEGACY=1" ;; esac
if [ "${VARIANT:-1}" = 28 ]; then
	RING=${2:-$here/../src/ring27.c}
	CF="$CF -DCONTACT"
fi
if { [ "$LD" = test7.ld ] || [ "${VARIANT:-1}" -ge 27 ]; } && [ -n "${2:-}" ]; then
	BOUNDS="-fsanitize=bounds -fsanitize-undefined-trap-on-error"
fi
$B/mn10300-elf-gcc $CF $BOUNDS -I"$S0/src" -I"$here/../src" -c "$RING" -o "$O/ring.o"
if [ "${VARIANT:-1}" -ge 27 ]; then
	$B/mn10300-elf-as -I "$(dirname "$SCRIPT")" "$here/fake27.S" -o "$O/entry.o"
	CORE=
else
	$B/mn10300-elf-gcc $CF -I"$S0/src" -c "$S0C" -o "$O/s0.o"
	$B/mn10300-elf-as "$S0/src/fw.S" -o "$O/fw.o"; $B/mn10300-elf-as "$here/../src/entry.S" -o "$O/entry.o"
	CORE="$O/fw.o $O/s0.o"
fi
if [ "$LD" = test7.ld ]; then
	$B/mn10300-elf-as "${CAP_SRC:-$here/../src/capability.S}" -o "$O/capability.o"
	if [ "$VARIANT" = 9 ] || [ "$VARIANT" = 10 ] || { [ "$VARIANT" -ge 12 ] && [ "$VARIANT" -le 24 ]; }; then
		$B/mn10300-elf-as "${TIMER_SRC:-$here/../src/timer.S}" -o "$O/timer.o"
		EXTRA="$EXTRA $O/timer.o"
	fi
	if [ "$VARIANT" -ge 14 ] && [ "$VARIANT" -le 24 ]; then
		UI=avtable
		[ "$VARIANT" -lt 15 ] || UI=receive
		$B/mn10300-elf-as "${UI_SRC:-$here/../src/$UI.S}" -o "$O/$UI.o"
		$B/mn10300-elf-as "$here/../src/av.S" -o "$O/av.o"
		EXTRA="$EXTRA $O/$UI.o $O/av.o"
		if [ "$VARIANT" -ge 16 ]; then
			$B/mn10300-elf-as "${TABLE_SRC:-$here/../src/table.S}" -o "$O/table.o"
			EXTRA="$EXTRA $O/table.o"
		fi
	fi
	FV=$VARIANT
	# ring25 is read-only like 8: no timer or UI substitutes in the harness.
	[ "$VARIANT" != 25 ] || FV=8
	$B/mn10300-elf-as --defsym VARIANT="$FV" -I "$(dirname "$SCRIPT")" "$here/fake7.S" -o "$O/fake7.o"
elif [ "$LD" = test6.ld ]; then
	$B/mn10300-elf-as $LEGACY "$here/../src/observe.S" -o "$O/observe.o"
	$B/mn10300-elf-as "$here/fake6.S" -o "$O/fake6.o"
elif [ "${VARIANT:-1}" = 5 ]; then
	$B/mn10300-elf-as "$here/../src/askcmd.S" -o "$O/askcmd.o"; $B/mn10300-elf-as "$here/fake5.S" -o "$O/fake5.o"
elif [ -n "$EXTRA" ]; then $B/mn10300-elf-as "$here/../src/ringcmd.S" -o "$EXTRA"; fi
$B/mn10300-elf-gcc $CF -DREPORT=${REPORT:-0} -I"$S0/src" -I"$O/inc" -c "$here/harness.c" -o "$O/harness.o"
$B/mn10300-elf-as "$here/fake.S" -o "$O/fake.o"; $B/mn10300-elf-as "$S0/test/crt0.S" -o "$O/crt0.o"
$B/mn10300-elf-ld -T "$here/$LD" -o "$O/test.elf" "$O/crt0.o" "$O/harness.o" "$O/fake.o" "$O/entry.o" $CORE "$O/ring.o" $EXTRA
set +e
$B/mn10300-elf-run --watch-cycles-int 400000000 --memory-region 0x6F1A0000,0x20000 --memory-region 0x6F330000,0xA0000 \
	--memory-region 0x6F4B0000,0x10000 --memory-region 0xAF1B0000,0x10000 \
	--memory-region 0x6F1C0000,0x20000 --memory-region 0x6F2F0000,0x10000 --memory-region 0x6F520000,0x20000 --memory-region 0x60000000,0x400000 --memory-region 0xAEE20000,0x20000 \
	--memory-region 0xAF330000,0x20000 --memory-region 0xAF360000,0x20000 "$O/test.elf"
rc=$?
echo "test exit code $rc (0 = pass; 100 + 7 bits of the first failing op (REPORT=0 low, 1 high); 5 = hang)"
exit $rc
