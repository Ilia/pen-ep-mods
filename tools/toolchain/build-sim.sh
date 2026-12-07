#!/bin/sh
# Builds the GDB 17.2 instruction-set simulator for mn10300-elf (mn10300-elf-run, base MN10300 ISA plus AM33) into
# build/toolchain, for the C toolchain's ABI tests (research_notes/E-P1 2.6 stage 0). Same recipe and sha256 as fovea's
# toolchain/build.sh. Simulator only, no gdb.
#
#   tools/toolchain/build-sim.sh <scratch-dir>      # delete <scratch-dir> after
set -eu
scratch=${1:?usage: build-sim.sh <scratch-dir>}
root=$(cd "$(dirname "$0")/../.." && pwd)
prefix=$root/build/toolchain
gdb=gdb-17.2
sha=1c036c0d72e4b3d1fb5c94c88632add6f9d76f4d7c4d2ea793c12a9f19a3228c
jobs=${JOBS:-$(sysctl -n hw.ncpu 2>/dev/null || nproc)}
mkdir -p "$scratch/dl" "$scratch/src" "$scratch/build-sim"
[ -f "$scratch/dl/$gdb.tar.xz" ] || curl -sSfL "https://ftp.gnu.org/gnu/gdb/$gdb.tar.xz" -o "$scratch/dl/$gdb.tar.xz"
[ "$(shasum -a 256 "$scratch/dl/$gdb.tar.xz" | cut -d' ' -f1)" = "$sha" ] || { echo "sha256 mismatch" >&2; exit 1; }
[ -d "$scratch/src/$gdb" ] || tar -C "$scratch/src" -xf "$scratch/dl/$gdb.tar.xz"
PATH="$prefix/bin:$PATH"; export PATH
cd "$scratch/build-sim"
"$scratch/src/$gdb/configure" --target=mn10300-elf --prefix="$prefix" \
	--disable-nls --disable-werror --disable-gdb --disable-gdbserver --enable-sim \
	--disable-libdecnumber --disable-gprofng --with-system-zlib --without-zstd
make -j"$jobs" all-sim
# GDB 17.2's generated mn10300 engine asserts nr_cpus == 1 and trips on every program (the count it is handed is not 1);
# a single-CPU simulator, so drop the assertion and rebuild.
sed -i.bak 's/SIM_ASSERT (nr_cpus == 1);/SIM_ASSERT (1);/' sim/mn10300/engine.c
make -j"$jobs" all-sim
make install-sim
ls "$prefix/bin/mn10300-elf-run"
