#!/bin/sh
# Builds the #92 code and the harness and runs the scenarios in the simulator. Exit code 0 = pass.
#   research_notes/E-P1\ cfg\ store/test/run.sh <scratch-dir> <variant> [cfg.c] [vectors.bin]
# variant 1 cfg unit (scenarios + the model's vectors), 2 cfg_main.c self-test + entry.S, 3 cfg0.c probe,
# 4 cfgr stub (cfg_reset_hook). A mutation run passes a mutant of src/cfg.c (variants 1, 2, 4), cfg0.c (3) or cfg_main.c (2).
set -eu
here=$(cd "$(dirname "$0")" && pwd)
O=${1:?usage: run.sh <scratch-dir> <variant> [mutant.c] [vectors.bin]}; V=${2:?variant}; mkdir -p "$O"
B=${TOOLBIN:-$(cd "$here/../../.." && pwd)/build/toolchain/bin}/mn10300-elf-
CF="-Os -ffreestanding -mno-mult-bug -fno-common -ffunction-sections -fdata-sections -fno-zero-initialized-in-bss"
S="$here/../src"
CFGC=$S/cfg.c; MAINC=$S/cfg_main.c
case $V in 3) MAINC=$S/cfg0.c;; esac
if [ -n "${3:-}" ]; then case $V in 3) MAINC=$3;; 2) if grep -q selftest "$3"; then MAINC=$3; else CFGC=$3; fi;; *) CFGC=$3;; esac; fi
${B}gcc $CF -I"$S" -c "$CFGC" -o "$O/cfg.o"
${B}gcc $CF -I"$S" -c "$MAINC" -o "$O/main.o"
${B}as "$S/fw_cfg.S" -o "$O/fw_cfg.o"; ${B}as "$S/entry.S" -o "$O/entry.o"; ${B}as "$S/stub.S" -o "$O/stub.o"
${B}gcc $CF -DVARIANT=$V -I"$S" -I"$here" -c "$here/glue_sim.c" -o "$O/glue.o"
${B}gcc $CF -I"$S" -I"$here" -c "$here/scen.c" -o "$O/scen.o"
${B}as "$here/fake.S" -o "$O/fake.o"; ${B}as "$here/crt0.S" -o "$O/crt0.o"
VEC=${4:-$O/vectors.bin}
[ -f "$VEC" ] || : > "$VEC"
printf '\t.section .vec,"a"\n\t.global _vecs, _nvecs\n_nvecs:\n\t.long %s\n_vecs:\n\t.incbin "%s"\n' "$(( $(wc -c < "$VEC") / 520 ))" "$VEC" > "$O/vec.S"
${B}as "$O/vec.S" -o "$O/vec.o"
${B}ld -T "$here/test.ld" -o "$O/test.elf" "$O/crt0.o" "$O/glue.o" "$O/scen.o" "$O/fake.o" "$O/entry.o" "$O/fw_cfg.o" "$O/stub.o" "$O/main.o" "$O/cfg.o" "$O/vec.o" 2>&1 | grep -v "RWX permissions" || true
set +e
${B}run --watch-cycles-int ${CYCLES:-2000000000} --memory-region 0x6F1B0000,0x10000 --memory-region 0x6F330000,0x30000 \
	--memory-region 0x6F520000,0x20000 --memory-region 0x60000000,0x400000 --memory-region 0xAF330000,0x10000 \
	--memory-region 0xAF360000,0x20000 "$O/test.elf"
rc=$?
if [ $rc -ge 100 ] && [ $rc -lt 228 ]; then       # a check failed: run again for the high bits of its line number in scen.c / glue_sim.c
	${B}gcc $CF -DVARIANT=$V -DREPORT=1 -I"$S" -I"$here" -c "$here/glue_sim.c" -o "$O/glue1.o"
	cp "$O/glue.o" "$O/glue0.o"; cp "$O/glue1.o" "$O/glue.o"
	${B}ld -T "$here/test.ld" -o "$O/test1.elf" "$O/crt0.o" "$O/glue.o" "$O/scen.o" "$O/fake.o" "$O/entry.o" "$O/fw_cfg.o" "$O/stub.o" "$O/main.o" "$O/cfg.o" "$O/vec.o" 2>/dev/null
	${B}run --watch-cycles-int ${CYCLES:-2000000000} --memory-region 0x6F1B0000,0x10000 --memory-region 0x6F330000,0x30000 \
		--memory-region 0x6F520000,0x20000 --memory-region 0x60000000,0x400000 --memory-region 0xAF330000,0x10000 \
		--memory-region 0xAF360000,0x20000 "$O/test1.elf"
	hi=$?
	echo "first failing check: line $(( (hi - 100) * 128 + rc - 100 )) (scen.c, or glue_sim.c for the hook scenarios)"
fi
echo "test exit code $rc (0 = pass; 100+ = a check failed; 5 = hang)"
exit $rc
