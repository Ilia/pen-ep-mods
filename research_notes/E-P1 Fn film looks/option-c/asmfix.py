"""Assemble one .s with mn10300-elf-as and resolve PC-relative relocations (as research_notes/E-P1 SD loader/stage3/fix3.py)."""
import struct, subprocess, os
T = '/Users/ilia/Source/firmware/camera/code/firmware/build/toolchain/bin/'
def assemble(src, base, ext):
    d = os.path.dirname(src); stem = os.path.splitext(os.path.basename(src))[0]
    o = os.path.join(d, stem + '.o')
    subprocess.run([T + 'mn10300-elf-as', '-o', o, src], check=True)
    ob = o[:-2] + '.bin'
    subprocess.run([T + 'mn10300-elf-objcopy', '-O', 'binary', '-j', '.text', o, ob], check=True)
    b = bytearray(open(ob, 'rb').read())
    syms = {}
    for l in subprocess.run([T + 'mn10300-elf-objdump', '-t', o], capture_output=True, text=True).stdout.splitlines():
        f = l.split()
        if len(f) >= 5 and '.text' in f[:4]: syms[f[-1]] = int(f[0], 16) + base
    for l in subprocess.run([T + 'mn10300-elf-readelf', '-r', o], capture_output=True, text=True).stdout.splitlines():
        f = l.split()
        if len(f) >= 4 and f[2] == 'R_MN10300_ALIGN': continue      # assembler-internal, layout already final
        if len(f) >= 5 and f[2].startswith('R_MN10300_'):
            assert f[2].startswith('R_MN10300_PCREL'), l
            P = int(f[0], 16); name = f[4]; A = int(f[-1])
            S = ext[name] if name in ext else base + int(f[3], 16)   # local (incl. relaxation .L0^A_n) = its value
            v = S + A - (base + P)
            if f[2].endswith('32'): struct.pack_into('<i', b, P, v)
            elif f[2].endswith('16'): struct.pack_into('<h', b, P, v)
            else:
                assert -128 <= v < 128, l
                b[P] = v & 0xff
    return bytes(b), syms
