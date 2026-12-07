"""Assemble desc.s (mn10300-elf-as), resolve branch relocations and the closing jmp, write desc.bin (0xFF in the gap)."""
import struct, subprocess, sys
T = '/Users/ilia/Source/firmware/camera/code/firmware/build/toolchain/bin/'
BASE, RETURN = 0x6F33A000, 0x6F567156
subprocess.run([T + 'mn10300-elf-as', '-o', 'desc.o', 'desc.s'], check=True)
subprocess.run([T + 'mn10300-elf-objcopy', '-O', 'binary', '-j', '.text', 'desc.o', 'desc.raw'], check=True)
b = bytearray(open('desc.raw', 'rb').read())
sy = {l.split()[-1]: int(l.split()[0], 16) for l in subprocess.run([T + 'mn10300-elf-objdump', '-t', 'desc.o'], capture_output=True, text=True).stdout.splitlines() if ' .text\t' in l}
for l in subprocess.run([T + 'mn10300-elf-readelf', '-rW', 'desc.o'], capture_output=True, text=True).stdout.splitlines():
    f = l.split()
    if len(f) >= 5 and f[2].startswith('R_MN10300_'):
        P, S = int(f[0], 16), int(f[3], 16); A = int(f[-1], 16) * (-1 if f[-2] == '-' else 1); v = S + A - P
        if f[2] == 'R_MN10300_PCREL8': assert -128 <= v < 128, l; b[P] = v & 0xFF
        else: sys.exit('unhandled ' + l)
assert b[sy['J']] == 0xdc
struct.pack_into('<i', b, sy['J'] + 1, RETURN - BASE - sy['J'])
end = sy['J'] + 5
assert all(x == 0 for x in b[end:sy['TAB2']]) and sy['TAB2'] == 0x80
b[end:sy['TAB2']] = b'\xff' * (sy['TAB2'] - end)
open('desc.bin', 'wb').write(b); print(len(b), 'B, code ends', hex(end))
