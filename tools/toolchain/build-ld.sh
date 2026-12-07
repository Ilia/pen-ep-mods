#!/bin/sh
# Builds only the GNU linker (mn10300-elf-ld) of binutils 2.43.1, the version of the as/objdump already in
# build/toolchain (README: configure --target=mn10300-elf --with-system-zlib --without-zstd --disable-nls
# --disable-werror --disable-gdb --disable-sim). The tarball's sha256 below was taken on first download (2026-12-07).
#
#   tools/toolchain/build-ld.sh <scratch-dir>      # a few minutes; delete <scratch-dir> after
set -eu
scratch=${1:?usage: build-ld.sh <scratch-dir>}
root=$(cd "$(dirname "$0")/../.." && pwd)
prefix=$root/build/toolchain
bu=binutils-2.43.1
sha=13f74202a3c4c51118b797a39ea4200d3f6cfbe224da6d1d95bb938480132dfd
jobs=${JOBS:-$(sysctl -n hw.ncpu 2>/dev/null || nproc)}
mkdir -p "$scratch/dl" "$scratch/src" "$scratch/build-ld"
[ -f "$scratch/dl/$bu.tar.xz" ] || curl -sSfL "https://ftp.gnu.org/gnu/binutils/$bu.tar.xz" -o "$scratch/dl/$bu.tar.xz"
[ "$(shasum -a 256 "$scratch/dl/$bu.tar.xz" | cut -d' ' -f1)" = "$sha" ] || { echo "sha256 mismatch" >&2; exit 1; }
[ -d "$scratch/src/$bu" ] || tar -C "$scratch/src" -xf "$scratch/dl/$bu.tar.xz"
cd "$scratch/build-ld"
"$scratch/src/$bu/configure" --target=mn10300-elf --prefix="$prefix" --with-system-zlib --without-zstd \
	--disable-nls --disable-werror --disable-gdb --disable-gdbserver --disable-sim --disable-gprof --disable-gprofng
make -j"$jobs" MAKEINFO=true all-ld
make MAKEINFO=true install-ld
"$prefix/bin/mn10300-elf-ld" --version | head -1
