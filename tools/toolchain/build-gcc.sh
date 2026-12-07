#!/bin/sh
# Builds GCC 16.2.0 (C only, freestanding, no libc) for mn10300-elf into build/toolchain, next to the binutils 2.43.1
# already there. Same recipe and sha256 as fovea's toolchain/build.sh (github.com/leanderkuehnel0/fovea, MIT); only the
# binutils and the GDB simulator are left out. Base MN10300 ISA only (one multilib), as the E-P1 code is.
#
#   tools/toolchain/build-gcc.sh <scratch-dir>      # about 15-30 min, about 3.5 GB in <scratch-dir>; delete it after
#
# Needs network (ftp.gnu.org, gcc.gnu.org for GMP/MPFR/MPC) and a host C/C++ compiler. Result: build/toolchain/bin/mn10300-elf-gcc.
set -eu
scratch=${1:?usage: build-gcc.sh <scratch-dir>}
root=$(cd "$(dirname "$0")/../.." && pwd)
prefix=$root/build/toolchain
gcc=gcc-16.2.0
sha=e6738e29597f733270731aa90600f37ffdc045079dfc27ec7e8192cc81085c3e
jobs=${JOBS:-$(sysctl -n hw.ncpu 2>/dev/null || nproc)}
mkdir -p "$scratch/dl" "$scratch/src" "$scratch/build"
[ -f "$scratch/dl/$gcc.tar.xz" ] || curl -sSfL "https://ftp.gnu.org/gnu/gcc/$gcc/$gcc.tar.xz" -o "$scratch/dl/$gcc.tar.xz"
[ "$(shasum -a 256 "$scratch/dl/$gcc.tar.xz" | cut -d' ' -f1)" = "$sha" ] || { echo "sha256 mismatch" >&2; exit 1; }
if [ ! -d "$scratch/src/$gcc" ]; then
	tar -C "$scratch/src" -xf "$scratch/dl/$gcc.tar.xz"
	(cd "$scratch/src/$gcc" && ./contrib/download_prerequisites --no-graphite)
fi
PATH="$prefix/bin:$PATH"; export PATH
cd "$scratch/build"
"$scratch/src/$gcc/configure" --target=mn10300-elf --prefix="$prefix" \
	--enable-languages=c --without-headers --disable-multilib \
	--disable-nls --disable-shared --disable-threads --disable-lto \
	--disable-libssp --disable-libquadmath --disable-libgomp --disable-libatomic \
	--disable-decimal-float --disable-bootstrap
make -j"$jobs" all-gcc all-target-libgcc
make install-gcc install-target-libgcc
"$prefix/bin/mn10300-elf-gcc" --version | head -1
