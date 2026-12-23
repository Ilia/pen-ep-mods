"""Version marker (BODY 2.6), stabiliser follows IS (#3), film name in EXIF (FL-08): E-P1 ops 0-3, 140, 141, 155, 156,
428, 429. Every E-P2 address below was read from the E-P2 stock bytes; the evidence is in each addr() call."""
from port_ep2 import TEXT_RAM, Port, addr, code, code_site, fix, op1, placed, reloc, same, setting, site, text

V, I = "V", "I"


def ports() -> list[Port]:
    """The version marker (BODY 2.6 on the FIRMWARE screen) with its start-up stub: the base of every E-P2 2.7 build."""
    out = []
    # --- version marker: app_dataosd_program_version_indicator, body branch (e-p2-no-ibis-v14 uses the minor digit site)
    out.append(same(0, 0x6F395BCC, V, "BODY major digit movbu (36,sp),d0: the instruction before v14's minor-digit site "
                                      "0x6F395BD8 (camera-passed in e-p2-no-ibis-v14); bytes f8b824 equal"))
    out.append(same(1, 0x6F395BD8, V, "BODY minor digit, the site of the camera-passed e-p2-no-ibis-v14 (f8b825)"))
    addr(0x6F36DA73, 0x6F395BD9, V, "immediate byte of the minor-digit `mov 0x35,d0` written by op 1 (E-P2 op 1 site + 1)")
    # start-up: E-P1 task uS2_2 0x6F1BB0EA `call 0x6F52072E,[],4` after both segment copies; E-P2 0x6F1BB2FB
    # `call 0x6F54DB08,[],4` (#127 curated row, fovea-port README Q3). The stub replays the E-P2 site's own call target.
    addr(0x6F52072E, 0x6F54DB08, V, "the call the E-P2 start-up site 0x6F1BB2FB makes (dd0d2839000004): the stub replays "
                                    "the E-P2 stock target, whatever its body")
    addr(0x6F1C0401, 0x6F1C1124, V, "settings getter (pair map + callers 1398/1384, fovea-port README 40/40)")
    out.append(code(2, V, "start-up stub: '6' into the minor digit, replay of the E-P2 start-up call"))
    out.append(code_site(3, 0x6F1BB2FB, V, "start-up call site after the two segment copies (#127 curated, fovea-port "
                                           "README); E-P2 dd0d2839000004 = E-P1 dd445636000004 with the target masked"))
    return out


def ports_is() -> list[Port]:
    """#128: stabiliser follows the IS setting (E-P1 #3, 2.5): bc_init redirect + stub, IS blink mask hook + stub."""
    out = []
    addr(0x6F1E5948, 0x6F1E69D3, V, "bc_init: the single call in the start-up task, E-P2 0x6F1BB118 (#127 curated)")
    addr(0x60191E2C, 0x60391EC8, V, "stabiliser type cell: the E-P2 setter 0x6F1BD178 `mov 1,d0; movhu d0,(0x60391EC8)` "
                                    "(bodies/e-p2/NOTES.md, camera-passed edit 1) and 2 of 2 references paired")
    s2 = setting(429)
    assert s2 == 431, s2      # IMAGE STABILIZER; the stubs read it by prm tag 0x3151, which is the same on both bodies
    rel = 0x6F1B4800 - 0x6F1BB118
    out.append(site(140, 0x6F1BB119, rel.to_bytes(4, "little", signed=True), V,
                    "rel32 of the bc_init call 0x6F1BB118 -> the stub 0x6F1B4800 (placed at its E-P1 address)",
                    counterpart="E-P2 0x6F1BB118 dd bbb80200 0004 = call 0x6F1E69D3,[],4, the E-P1 0x6F1BAF03 form"))
    out.append(code(141, V, "IBIS stub: getter (prm 0x3151, setting 429 -> 431 by tag), type cell, jmp bc_init"))
    addr(0x6F1E60A8, 0x6F1E7129, V, "status read called by the UI status wrapper (pair + callers 4/4; E-P2 wrapper "
                                    "0x6F377CC2 calls it with [d2],8)")
    addr(0x6F350C3B, 0x6F377CC9, V, "UI status wrapper, the instruction after its first call (`mov d0,d2`; the 40 bytes "
                                    "from 0x6F350C34 / 0x6F377CC2 decode the same with the call target masked)")
    out.append(code_site(155, 0x6F377CC2, V, "first 5 bytes of the wrapper's `call 0x6F1E7129,[d2],8` -> jmp stub"))
    out.append(code(156, V, "IS blink mask stub: status, getter, type cell, jmp back 0x6F377CC9"))
    return out


def ports_exif() -> list[Port]:
    """#132: film look name in ImageDescription (E-P1 FL-08): serialiser entry hook + stub (needs area_film's looks)."""
    out = []
    addr(0x6F567156, 0x6F593651, V, "Exif serialiser 0x6F59364C (fovea-port V: entry 430c2c4949, 4 callers) + 5")
    out.append(code_site(428, 0x6F59364C, V, "Exif serialiser entry -> jmp stub"))
    out.append(exif_stub())
    return out


ART_TEXTS = (58, 61, 60, 62, 59, 63)     # the stub table order: ART1..ART6 names (desc.s; route A order)


def exif_stub() -> Port:
    """op 429: code 0x6F33A000-0x6F33A066 + table 0x6F33A080 of 6 RAM text-table entry addresses."""
    o = op1(429)
    a2 = placed(o.a1)
    # ctx art-code offset: the two writers (route A getter call sites) store it at 28216 on the E-P1, 28416 on the E-P2
    # (seg A 0x6F2181A5 / 0x6F21F00F `movhu d0,(28416,a0)`, seg B 0x6F5531DE / 0x6F57F4DD `mov 28416,d3`); the serialiser's
    # type field moves the same +200 (0x6F56715B add 28144 / 0x6F593656 add 28344). ImageDescription stays ctx+1384: the
    # IFD0 template entry 0e01 0200 2000 0000 6805 0000 is the same (E-P1 0x6F5A733C, E-P2 0x6F5DEE78).
    fixes = {o.a1 + 2: fix("movhu (28216,a0),d2", "movhu (28416,a0),d2", "ctx art code +200 on the E-P2 (two writers)")}
    code2, ev = reloc(o.a1, o.new[:0x67], a2, fixes)
    tab = bytearray()
    for k, t in enumerate(ART_TEXTS):
        e1 = int.from_bytes(o.new[0x80 + 4 * k:0x84 + 4 * k], "little")
        assert e1 == 0xAFE8F234 + 16 * t, hex(e1)
        t2 = text(t)
        tab += (TEXT_RAM[1] + 16 * t2).to_bytes(4, "little")
        ev.append(f"table[{k}] text {t} -> {t2}: {e1:#x} -> {TEXT_RAM[1] + 16 * t2:#x}")
    new2 = code2 + o.new[0x67:0x80] + bytes(tab)
    return Port(429, 0, a2, new2, V, "ImageDescription stub: ctx 28216 -> 28416, RAM text table 0xAFEBF29C "
                                     "(block 1 0x2CAC3C + load address 0xAFBF4660)", ev)
