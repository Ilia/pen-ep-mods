"""Generate the E-P5 boot lab in build/ from the pinned om-emu E-PM2 sources."""
from hashlib import sha256
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_e085 import ROOT, SRC, bit_search, port

# Instruction pairs and data votes for the sites used by this body only.
# See issue-181-e-p5-emulator-parity.md for the manual corrections.
ADDRESS = {
    0x603F4674: 0x6040D764, 0x60404674: 0x6041D764, 0x60415538: 0x6043F4E4,
    0x60416374: 0x6044060C, 0x6041637C: 0x60440614, 0x6041637E: 0x60440616,
    0x6041762C: 0x604422B4, 0x60419FDC: 0x60444E14, 0x6041A00C: 0x60444E44,
    0x7E421020: 0x7E101020, 0x7E4213F7: 0x7E10148C, 0x7E4217E6: 0x7E10187B,
    0x7E425FA8: 0x7E106031, 0x7E426045: 0x7E1060CE, 0x7E42627B: 0x7E106304,
    0x7E426511: 0x7E106651, 0x7E426B5D: 0x7E106D51, 0x7E426D4B: 0x7E106F3F,
    0x7E430000: 0x7E110000, 0x7E436825: 0x7E117147, 0x7E43683D: 0x7E11715F,
    0x7E440000: 0x7E130000, 0x7E44966C: 0x7E131662, 0x7E44B051: 0x7E133F9E,
    0x7E44EB5B: 0x7E13837D, 0x7E4519C5: 0x7E13B2F0, 0x7E451B69: 0x7E13B494,
    0x7E4580BD: 0x7E141AAF, 0x7E4584A4: 0x7E145167, 0x7E4585DC: 0x7E145286,
    0x7E46144E: 0x7E14FDFA, 0x7E462465: 0x7E150DE6, 0x7E463275: 0x7E151D59,
    0x7E4632AA: 0x7E151D99, 0x7E4632FF: 0x7E151DF3, 0x7E463334: 0x7E151E28,
    0x7E466435: 0x7E1552E0, 0x7E466448: 0x7E1552F3, 0x7E468324: 0x7E157C68,
    0x7E4686E8: 0x7E15802C, 0x7E469CDF: 0x7E15B449, 0x7E469D76: 0x7E15B4E9,
    0x7E469D93: 0x7E15B506, 0x7E5018FC: 0x7E1C5B54, 0x7E502705: 0x7E1439CC,
    0x7E503A6E: 0x7E144E6B, 0x7E53E792: 0x7E202FF9,
    0x7E5C1B5B: 0x7E28DD3C, 0x7E5C1B9F: 0x7E28DD80, 0x7E5CE3E1: 0x7E29CFE5,
    0x7E5CEABB: 0x7E29D7B9, 0x7E628303: 0x7E2F89D2, 0x7E67E493: 0x7E354852,
    0x7E67E5BB: 0x7E354985, 0x7EBA752B: 0x7E8913D5, 0x8FF0008C: 0x8FF00090,
}


def body(text):
    # No division workaround, manufactured queue replies or IMG wait bypass.
    text = text[text.index("import { BootLab"):]
    text = text[:text.index("  // S-DIV0:")] + text[text.index("  // S-GIOIN:"):]
    # E108 has its own ADC thresholds. Let the native classifier run.
    text = text[:text.index("  // S-BATT:")] + text[text.index("  // observer: the firmware's error log"):]
    text = text[:text.index("  // S-TAKEAPI:")] + text[text.index("  // S-ACC ("):]
    text = text.replace("img = false, takeFake = [0x19], apiFake = ['80:5', '80:1'], ", "")
    # 0x7E140EB8 and 0x7E140F26 set EEROM and MODE lengths respectively.
    # Picture Mode at 0x6042E294 is in the second half of MODE.
    text = text.replace("0x10000 bytes each (D)", "0x20000 and 0x10000 bytes respectively")
    text = text.replace("['mode', 0x60404674], ['eerom', 0x603F4674]",
                        "['mode', 0x60404674, 0x20000], ['eerom', 0x603F4674, 0x10000]")
    text = text.replace("[k, a] of RAMBANKS", "[k, a, size] of RAMBANKS")
    # Validate both banks before the first write. A short second bank
    # must not leave the guest running with only MODE restored.
    start = text.index("    if (injected) return;")
    end = text.index("\n  });", start)
    text = text[:start] + """    if (injected) return;
    const pending = [];
    for (const [k, a, size] of RAMBANKS) {
      if (!flashState?.ram || !Object.hasOwn(flashState.ram, k)) continue;
      const bytes = base64Bytes(flashState.ram[k]);
      if (bytes.length !== size) throw new Error(`invalid E108 ${k} bank length`);
      pending.push([a, bytes]);
    }
    for (const [a, bytes] of pending) e.wr(a, bytes);
    injected = true;
    e.bankSaveSeen = true;""" + text[end:]
    text = text.replace("ram[k] = bytesBase64(e.rd(a, 0x10000))", "ram[k] = bytesBase64(e.rd(a, size))")
    # E108 adds a second callback before the command. The original
    # controller hook would read a function pointer as a command.
    text = text[:text.index("  // S-BC:")] + """  e.bcLog = [];
  e.hook(0x7E53E792, 'S-BC', () => {
    const q = R[A0] >>> 0, command = e.r16(q + 12);
    e.bcLog.push(command.toString(16));
    // Only command 5 registers 0x7E20311F (0x7E203089..96).
    if (command === 5) {
      if (e.r32(q + 8)) e.post(e.r32(q + 8), q, 0);
      // Entry 0x7E432A28 uses 0x7E2031A7 to copy H8 response byte 1.
      // Supply a healthy status even when the request slot is recycled.
      e.w8(q + 14, 0);
    }
    if (e.r32(q)) e.post(e.r32(q), q, 0);
    e.ret(0);
  });
""" + text[text.index("  // S-SDCMD:"):]
    text = text.replace("  // H-FAITHFULLOAD:", """  e.wr(IMAGE_BASE - 32, blocks.find(b => b.data === rom).head);
  // H-FAITHFULLOAD:""")
    # E108 0x7E159444 maps the logical bus to the physical controller.
    text = text.replace("  const i2cAsync =", """  const channel = n => e.r8(0x7e1bf8a0 + 20 * n);
  const i2cAsync =""")
    text = text.replace("const ch = R[D0] & 0xff,", "const ch = channel(R[D0] & 0xff),", 2)
    text = text.replace("ch = e.r8(q), dir", "ch = channel(e.r8(q)), dir")
    return text.replace("(R[SP] >>> 0) + 36", "(R[SP] >>> 0) + 40").replace("(36,sp)", "(40,sp)")


def generate(name, digest, adapt):
    source = (SRC / name).read_bytes()
    if sha256(source).hexdigest() != digest:
        raise ValueError(f"unexpected {name}: recheck the E108 translations")
    text = port(adapt(source.decode()), ADDRESS, set())
    text = text.replace("E085", "E108").replace("e085", "e108").replace("../../third_party/", "../third_party/")
    return "// Generated by gen_e108.py. Original commentary describes E101, not E108.\n" + text


def devices(text):
    # 0x7E153F6D writes microseconds at sp+8 and passes sp+4 to
    # 0x7E150DE6. Its load at 0x7E150E0A reads the second word.
    return bit_search(text).replace("lab.r32(lab.m.getRegs()[4] >>> 0)", "lab.r32((lab.m.getRegs()[4] + 4) >>> 0)")


if __name__ == "__main__":
    main = generate("e101.mjs", "63a0ba468aee443c0093499083ae55a1463dbe1c4f5a6ec7f5e5038d31a5df6c", body)
    dev = generate("e101dev.mjs", "37a465d15026b68dac1a2684d3dcd16b99d178466d2a236294d4804a773f843a", devices)
    out = ROOT / "build"
    out.mkdir(exist_ok=True)
    (out / "e108.mjs").write_text(main)
    (out / "e108dev.mjs").write_text(dev)
