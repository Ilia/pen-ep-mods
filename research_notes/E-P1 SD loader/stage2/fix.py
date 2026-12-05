import struct, subprocess
T = '/Users/ilia/Source/firmware/camera/code/firmware/build/toolchain/bin/'
BASE, RPC, PEAK = 0x6F1B3000, 0x6F1BC9E7, 0x6F1B1F20
b = bytearray(open('loader2.raw', 'rb').read())
sy = {l.split()[-1]: int(l.split()[0], 16) for l in subprocess.run([T + 'mn10300-elf-objdump', '-t', 'loader2.o'], capture_output=True, text=True).stdout.splitlines() if ' .text\t' in l}
for l in subprocess.run([T + 'mn10300-elf-readelf', '-r', 'loader2.o'], capture_output=True, text=True).stdout.splitlines():
    f = l.split()
    if len(f) >= 7 and f[2] == 'R_MN10300_PCREL8':
        P, S, A = int(f[0], 16), int(f[3], 16), int(f[-1]); v = S + A - P; assert -128 <= v < 128; b[P] = v & 0xFF
assert b[sy['c0']] == 0xdd and b[sy['j0']] == 0xdc and b[sy['c1']] == 0xdd
struct.pack_into('<i', b, sy['c0'] + 1, sy['C'] - sy['c0'])
struct.pack_into('<i', b, sy['j0'] + 1, PEAK - (BASE + sy['j0']))
struct.pack_into('<i', b, sy['c1'] + 1, RPC - (BASE + sy['c1']))
open('loader2.bin', 'wb').write(b); print(len(b), 'B')
