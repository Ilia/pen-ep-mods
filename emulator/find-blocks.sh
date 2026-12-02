#!/bin/sh
# Run the E-P3 boot, and while it stops on a refused MMIO access, declare that 1 MiB block plain and run again.
# Prints each block found with the access that found it, then the last run's verdict.
#   emulator/find-blocks.sh BIN [boot-e085.mjs args...]
cd "$(dirname "$0")/.." || exit 2
extra=""
for i in $(seq 1 30); do
  out=$(E085_EXTRA="$extra" build/node/bin/node emulator/boot-e085.mjs report "$@" 2>&1)
  ref=$(printf '%s\n' "$out" | sed -n 's/^refused MMIO: \([rw]\) 0x\([0-9a-f]*\)\/[0-9]* pc \(0x[0-9a-f]*\).*/\1 \2 \3/p' | head -1)
  [ -z "$ref" ] && break
  set -- "$@"; addr=$(echo "$ref" | cut -d' ' -f2); base=$(printf '%x' $(( 0x$addr & 0xFFF00000 )))
  echo "block 0x$base  (first: $ref)"
  extra="${extra:+$extra,}$base"
done
printf '%s\n' "$out" | grep -E '^stop|^refused|^cpu1|^STAGE|GIO pins'
echo "E085_EXTRA=$extra"
