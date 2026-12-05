import struct, subprocess, sys
T = '/Users/ilia/Source/firmware/camera/code/firmware/build/toolchain/bin/'
BASE, RPC, PEAK = 0x6F1B3000, 0x6F1BC9E7, 0x6F1B1F20
b = bytearray(open('loader3.raw', 'rb').read())
sy = {l.split()[-1]: int(l.split()[0], 16) for l in subprocess.run([T + 'mn10300-elf-objdump', '-t', 'loader3.o'], capture_output=True, text=True).stdout.splitlines() if ' .text\t' in l}
n = 0
for l in subprocess.run([T + 'mn10300-elf-readelf', '-rW', 'loader3.o'], capture_output=True, text=True).stdout.splitlines():
    f = l.split()
    if len(f) >= 5 and f[2].startswith('R_MN10300_'):
        P, S = int(f[0], 16), int(f[3], 16)
        A = int(f[-1], 16) * (-1 if f[-2] == '-' else 1)
        v = S + A - P
        if f[2] == 'R_MN10300_PCREL8': assert -128 <= v < 128, (l, v); b[P] = v & 0xFF
        elif f[2] == 'R_MN10300_PCREL16': assert -32768 <= v < 32768, l; struct.pack_into('<h', b, P, v)
        elif f[2] == 'R_MN10300_PCREL32': struct.pack_into('<i', b, P, v)
        else: sys.exit('unhandled ' + l)
        n += 1
for c in ('c0', 'c1'): assert b[sy[c]] == 0xdd
assert b[sy['j0']] == 0xdc
struct.pack_into('<i', b, sy['c0'] + 1, sy['C'] - sy['c0'])
struct.pack_into('<i', b, sy['j0'] + 1, PEAK - (BASE + sy['j0']))
struct.pack_into('<i', b, sy['c1'] + 1, RPC - (BASE + sy['c1']))
open('loader3.bin', 'wb').write(b); print(len(b), 'B,', n, 'relocations')
