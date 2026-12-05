import struct, subprocess, sys
T = '/Users/ilia/Source/firmware/camera/code/firmware/build/toolchain/bin/'
def build(name, base, fixes):
    subprocess.run([T + 'mn10300-elf-as', '-o', name + '.o', name + '.s'], check=True)
    subprocess.run([T + 'mn10300-elf-objcopy', '-O', 'binary', '-j', '.text', name + '.o', name + '.raw'], check=True)
    b = bytearray(open(name + '.raw', 'rb').read())
    sy = {l.split()[-1]: int(l.split()[0], 16) for l in subprocess.run([T + 'mn10300-elf-objdump', '-t', name + '.o'], capture_output=True, text=True).stdout.splitlines() if ' .text\t' in l}
    for l in subprocess.run([T + 'mn10300-elf-readelf', '-rW', name + '.o'], capture_output=True, text=True).stdout.splitlines():
        f = l.split()
        if len(f) >= 5 and f[2].startswith('R_MN10300_'):
            P, S = int(f[0], 16), int(f[3], 16); A = int(f[-1], 16) * (-1 if f[-2] == '-' else 1); v = S + A - P
            if f[2] == 'R_MN10300_PCREL8': assert -128 <= v < 128, l; b[P] = v & 0xFF
            elif f[2] == 'R_MN10300_PCREL16': struct.pack_into('<h', b, P, v)
            elif f[2] == 'R_MN10300_PCREL32': struct.pack_into('<i', b, P, v)
            else: sys.exit('unhandled ' + l)
    for lab, (op, target) in fixes.items():
        assert b[sy[lab]] == op, lab
        t = sy[target] if isinstance(target, str) else target - base
        struct.pack_into('<i', b, sy[lab] + 1, t - sy[lab])
    open(name + '.bin', 'wb').write(b); print(name, len(b), 'B')
build('loader6', 0x6F1B3000, {'c0': (0xdd, 'C'), 'j0': (0xdc, 0x6F1B1F20), 'c1': (0xdd, 0x6F1BC9E7), 'c2': (0xdd, 0x6F1F74F7)})
build('setstub6', 0x6F1B4000, {'g0': (0xdd, 0x6F1C0401), 'g1': (0xdd, 0x6F1B2200)})
