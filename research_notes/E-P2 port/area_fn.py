"""#133 (and #134's IMAGE ASPECT on Fn): Fn opens the film looks / steps the aspect, E-P2 1.3 port of E-P1 2.7 ops 140-170 and 482-497.

Design: docs/specs/issue-133-e-p2-fn-film-looks.md. Code is not relocated byte by byte: the camera-tested E-P1 sources
(research_notes/E-P1 Fn film looks/option-c-rc5/asm/rc5a.s, rc5b.s and research_notes/E-P1 Fn aspect/fnar.S) are assembled twice,
once with the E-P1 constants, which must give the E-P1 2.7 bytes of ops 151, 482 and 483 exactly (so the sources are the shipped
code), and once with the E-P2 constants (fn_facts.py), with two deliberate changes:
  1. the Fn values and setting ids in the source text (174 -> 175, 396 -> 398, 150 -> 151, 168 -> 169, 387 / 391 / 430 -> 389 / 393 /
     432) and the stock cells (ctx singleton, top table, default shooting table, current item), each substitution counted;
  2. BODY swaps the words of **both** Live Control descriptors 41 and 42 (E-P1: one, 39) and restores both, because which one the
     stock OK handler opens in P/A/S/M is not known (spec 3).
The data (Fn value list, op-52 list, picker lists and elements, the one-row Live Control) is rebuilt from E-P2 stock tables with the
E-P1 recipe (option-c-rc5/build.py, build_fnar.py); the one-row recipe applied to the E-P1 stock gives op 152's first bytes exactly.
New on the E-P2: the six film looks (codes 8-13) appended to the stock PICTURE MODE lists of the Live Control (column cell 4791, strip
2770, value texts 2983); the strip gets the frame and arrows of stock's strips with more than 7 entries (2026-12-26). Placement: 0x6F343000-0x6F343B3F (#127 0.5 claim, "Fn, to build"); R / H / SK at 0x6F1B4900 (pocket A, as the
E-P1); the request flag byte 0xAF1B4AA0 (RAM, as the E-P1).
"""
from __future__ import annotations

import re, struct, subprocess, sys, tempfile
from pathlib import Path

import port_ep2 as p
from port_ep2 import P1, P2, PB1, Port, Refused, drop, ep2_only

sys.path.insert(0, str(p.ROOT / "tools"))
import elf_ops                                # noqa: E402

RC5 = p.ROOT / "research_notes" / "E-P1 Fn film looks" / "option-c-rc5" / "asm"
FNAR = p.ROOT / "research_notes" / "E-P1 Fn aspect"
H = lambda *v: struct.pack(f"<{len(v)}H", *v)          # noqa: E731
I = lambda *v: struct.pack(f"<{len(v)}I", *v)          # noqa: E731

# ---- the two bodies' constants (E-P2: fn_facts.py, each asserted there against stock)
E1 = dict(SD=(0x6F477C54,), ST=((13, 0x6F4775BC, 0x6F4772A4, 0x6F4775F0),), LC=0x6F332600, CODE=0x6F1B4900, GATE=0x6F332B00,
          KEY=0x6F333000, PM=174, DEPTH=0x6018DD3C,
          EXT=dict(GETRAW=0x6F34CA1E, GETDISP=0x6F394668, GREY=0x6F35D71F, SET=0x6F39524F, PTAB=0x6F3BA35A, OKH=0x6F3C6DC7,
                   CODEPATH=0x6F3B7A6C, TAIL0=0x6F3B7A9C, POST=0x6F32E35D, OKBODY=0x6F3C6DCC, PREDRAW=0x6F3C9687, STEP=0x6F394534))
E2 = dict(SD=(0x6F4A6334, 0x6F4A634C), ST=((13, 0x6F4A5730, 0x6F4A5418, 0x6F4A5764), (13, 0x6F4A5AB4, 0x6F4A579C, 0x6F4A5AE8)),
          LC=0x6F343300, CODE=0x6F1B4900, GATE=0x6F343900, KEY=0x6F343B00, PM=175, DEPTH=0x6038F5B4,
          EXT=dict(GETRAW=0x6F373A3A, GETDISP=0x6F3BCFF0, GREY=0x6F3851BE, SET=0x6F3BDC1D, PTAB=0x6F3E35E1, OKH=0x6F3F044D,
                   CODEPATH=0x6F3E0CCA, TAIL0=0x6F3E0CFA, POST=0x6F3383D5, OKBODY=0x6F3F0452, PREDRAW=0x6F3F2D91, STEP=0x6F3BCEBC))
FLAG = 0xAF1B4AA0
FN_N = 2
# E-P1 source text -> E-P2 text, with the number of places each must change
SUBST_B = [("cmp\t0x60244248,a2", "cmp\t0x60457CC4,a2", 1), ("cmp\t0x6F4B18A0,d0", "cmp\t0x6F4E2278,d0", 1),
           ("cmp\t174,d0", "cmp\t175,d0", 1), ("mov\t174,d0", "mov\t175,d0", 1), ("mov\t174,d1", "mov\t175,d1", 3),
           ("mov\t168,d0", "mov\t169,d0", 1), ("cmp\t0x6F4B1988,a0", "cmp\t0x6F4E2360,a0", 1),
           ("mov\t387,d0", "mov\t389,d0", 3), ("mov\t391,d0", "mov\t393,d0", 3), ("mov\t430,d0", "mov\t432,d0", 3),
           ("(0x60244C16)", "(0x60458696)", 2)]
SUBST_FNAR = [("cmp\t174,d0", "cmp\t175,d0", 2), ("cmp\t174,d2", "cmp\t175,d2", 1), ("cmp\t396,d0", "cmp\t398,d0", 2),
              ("mov\t150,d2", "mov\t151,d2", 1)]
OLD_IDS = (174, 396, 387, 391, 430, 168, 150)

# ---- E-P2 tables (fn_facts.py)
VREC71, OP52_71, E1536 = 0x6F4D4E40, 0x6F48E7D8, 1536
FN = 0x6F343000
PLACE = dict(VALS=FN, OP52=FN + 0x20, LISTA=FN + 0xF0, LISTB=FN + 0x120, LISTC=FN + 0x170, E596=FN + 0x1B0, E597=FN + 0x1E0,
             E598=FN + 0x210, E602=FN + 0x240, E603=FN + 0x270, COL=FN + 0x400, STRIP=FN + 0x440, TEXT=FN + 0x480, STRIPEL=FN + 0x4C0)
END = FN + 0xB40


def assemble(src: str, base: int, syms: dict[str, int], scratch: Path, ext: dict[str, int] | None = None) -> tuple[bytes, dict[str, int]]:
    """Assemble one .text source at base: `syms` become `.set` constants (immediates, absolute cells), `ext` are link-time symbols
    (branch and call targets: a `.set` symbol would be taken pc-relative from address 0). Returns (bytes, label -> address)."""
    s, o, ld, elf, b = (scratch / n for n in ("a.s", "a.o", "a.ld", "a.elf", "a.bin"))
    s.write_text("".join(f"\t.set\t{k}, {v}\n" for k, v in syms.items()) + src)
    subprocess.run([p.TB / "mn10300-elf-as", "-o", o, s], check=True)
    ld.write_text("".join(f"{k} = {v:#x};\n" for k, v in (ext or {}).items()) + f"SECTIONS {{ .text {base:#x} : {{ *(.text) }} }}\n")
    subprocess.run([p.TB / "mn10300-elf-ld", "-T", ld, "-o", elf, o], check=True)
    subprocess.run([p.TB / "mn10300-elf-objcopy", "-O", "binary", "-j", ".text", elf, b], check=True)
    out = {}
    for line in subprocess.run([p.TB / "mn10300-elf-nm", elf], capture_output=True, text=True, check=True).stdout.splitlines():
        v, t, name = line.split()
        if t in "tT":
            out[name] = int(v, 16)
    return b.read_bytes(), out


def depth_guard(text: str, depth: int) -> str:
    """The camera-tested change of rc5 GATE (option-c-flash.md, Opus check: refuse while a Live Control / SCP screen is open):
    `mov (DEPTH),d0 / cmp 0,d0 / bne no` first. Its source was not kept; check_e1 proves the result is the shipped E-P1 GATE."""
    head = "GATE:\tmov\ta0,a2\n"
    if text.count(head) != 1:
        raise Refused("rc5b.s: GATE does not start with mov a0,a2")
    return text.replace(head, f"GATE:\tmov\t({depth:#x}),d0\n\tcmp\t0,d0\n\tbne\tno\n\tmov\ta0,a2\n")


def subst(text: str, table: list[tuple[str, str, int]]) -> str:
    for old, new, n in table:
        if text.count(old) != n:
            raise Refused(f"source has {text.count(old)} of {old!r}, not {n}")
        text = text.replace(old, new)
    return text


def two_descriptors(text: str) -> str:
    """BODY: every store into descriptor A (SD39) is followed by the same store into descriptor B (SDB); a restore of a stock word
    stores descriptor B's own stock word (STB_*). Exactly the four swap and four restore stores."""
    out, n, lines = [], 0, text.split("\n")
    for k, line in enumerate(lines):
        out.append(line)
        m = re.fullmatch(r"\tmov\td0,\(SD39(\+\d+)?\)", line)
        if not m:
            continue
        prev = re.fullmatch(r"\tmov\t(FN_\w+|ST_\w+),d0", lines[k - 1])
        if not prev:
            raise Refused(f"store into SD39 without its value: {lines[k - 1]!r}")
        if prev.group(1).startswith("ST_"):
            out.append(f"\tmov\tSTB_{prev.group(1)[3:]},d0")
        out.append(f"\tmov\td0,(SDB{m.group(1) or ''})")
        n += 1
    if n != 8:
        raise Refused(f"{n} descriptor stores, not 8")
    return "\n".join(out)


def consts(body: dict, lc: dict) -> dict[str, int]:
    st = body["ST"][0]
    c = dict(SD39=body["SD"][0], FN_N=FN_N, FN_TMPL=lc["tmpl"], FN_STATES=lc["states"], FN_P3=lc["p3"], ST_N=st[0],
             ST_TMPL=st[1], ST_STATES=st[2], ST_P3=st[3], FLAG=FLAG)
    if len(body["SD"]) > 1:
        b = body["ST"][1]
        c.update(SDB=body["SD"][1], STB_N=b[0], STB_TMPL=b[1], STB_STATES=b[2], STB_P3=b[3])
    return c


def code(body: dict, lc: dict, scratch: Path) -> dict:
    """GATE' / BODY, key function and R / H / SK for one body. E-P2: substitutions and the second descriptor."""
    ep2 = body is E2
    c, ext = consts(body, lc), body["EXT"]
    b_src = depth_guard((RC5 / "rc5b.s").read_text(), body["DEPTH"])
    if ep2:
        b_src = two_descriptors(subst(b_src, SUBST_B))
    gate, gsyms = assemble(b_src, body["GATE"], c, scratch, ext)
    fnar = (FNAR / "fnar.S").read_text()
    if ep2:
        fnar = subst(fnar, SUBST_FNAR)
    (scratch / "gate.bin").write_bytes(gate)
    (scratch / "fnar.S").write_text(fnar)
    (scratch / "fnar.ld").write_text(f"STEP = {body['EXT']['STEP']:#x};\nGETRAW = {body['EXT']['GETRAW']:#x};\nMEMORY {{\n"
                                     f"\tgate (rx) : ORIGIN = {body['GATE']:#x}, LENGTH = 0x500\n\tkey (rx) : ORIGIN = {body['KEY']:#x}, LENGTH = 0x40\n}}\n"
                                     "SECTIONS {\n\t.text : { *(.text) } > gate\n\t.key : { *(.key) } > key\n}\n")
    subprocess.run([p.TB / "mn10300-elf-as", "fnar.S", "-o", "fnar.o"], cwd=scratch, check=True)
    subprocess.run([p.TB / "mn10300-elf-ld", "-T", "fnar.ld", "-o", "fnar.elf", "fnar.o"], cwd=scratch, check=True)
    secs = {a: d for _, a, d in elf_ops.sections((scratch / "fnar.elf").read_bytes())}
    rhs, asyms = assemble((RC5 / "rc5a.s").read_text(), body["CODE"], c, scratch, {**ext, "GATE": gsyms["GATE"], "BODY": gsyms["BODY"]})
    return {"gate_rc5": gate, "gate": secs[body["GATE"]], "key": secs[body["KEY"]], "rhs": rhs, "R": asyms["R"], "H": asyms["H"],
            "SK": asyms["SK"], "GATE": gsyms["GATE"], "BODY": gsyms["BODY"]}


def one_row(body_img: p.Body, sd: int, base: int, pm: int) -> tuple[bytes, dict[str, int]]:
    """The one-row PICTURE MODE Live Control of option C (option-c-rc5/build.py), from descriptor sd of a stock image, at base."""
    n, tmpl, states, _p3 = struct.unpack("<4I", body_img.at(sd, 16))
    st = [list(struct.unpack("<13I", body_img.at(states + 52 * s, 52))) for s in range(3)]
    if n != 13 or st[0][6] != 2 or st[2][4] != 0x200002 or st[2][6] != 0x200002:
        raise Refused(f"descriptor {sd:#x} is not the 13-state Live Control shape")
    blob, at = bytearray(), {}

    def put(name: str, data: bytes) -> int:
        while len(blob) % 4:
            blob.append(0xFF)
        at[name] = base + len(blob)
        blob.extend(data)
        return at[name]
    items = put("items", H(0, pm)) + 2                       # a u16 pad before: state 0 reads items[-1]
    flags = put("flags", H(1, 0))
    group = put("group", I(0x851, items, 1, flags))
    put("tmpl", bytes(48))
    smap = put("smap", I(0x10000, 0x10100))
    t = bytearray(body_img.at(tmpl, 48))
    struct.pack_into("<I", t, 0, group)
    struct.pack_into("<I", t, 40, smap)
    blob[at["tmpl"] - base:at["tmpl"] - base + 48] = t
    s0, s1 = st[0][:], st[2][:]
    s0[6] = 1                                                # open event -> row 1 (the stock open handler stays)
    s1[0] = s1[2] = 0xFFFF
    s1[1] = s1[3] = 0                                        # up / down: no transition
    s1[4] = s1[6] = 0x200001                                 # left / right stay in row 1, stock row handlers
    put("states", b"".join(I(*s) for s in (s0, s1)))
    put("p3", H(0x851, 0, pm, 1, 2000, 0))
    return bytes(blob), at


def pairs(body_img: p.Body, a: int, n: int) -> list[tuple[int, int]]:
    return [struct.unpack("<2H", body_img.at(a + 4 * k, 4)) for k in range(n)]


def flat(lst) -> bytes:
    return b"".join(H(*x) for x in lst)


def rec_field(e: int, k: int, off: int) -> int:
    """E-P2 address of byte `off` of record k of element e."""
    return p.ETAB2[e] + 24 * k + off


def picker_element(src1: int, gui2: int) -> bytes:
    """An E-P1 new picker element (48 B: one record and the end record) with its GUI field mapped. Its other fields must be those
    of an E-P2 stock record of the picker (the E-P1 build copied them from stock records of element 1539's lists)."""
    r = bytearray(PB1.at(src1, 48))
    if r[24:] != bytes(24) or struct.unpack_from("<H", r, 0)[0] != 3:
        raise Refused(f"{src1:#x}: not a one-record kind-3 element")
    struct.pack_into("<H", r, 2, gui2)
    shape = bytes(r[4:24])
    stock = set()
    for k in (1, 2, 3):
        cnt, ptr = P2.u16(rec_field(E1536, k, 12)), P2.u32(rec_field(E1536, k, 20))
        for _v, e2 in pairs(P2, ptr, cnt):
            a2 = p.ETAB2[e2]
            if a2 >> 24 == 0x6F and P2.u16(a2) == 3:
                stock.add(P2.at(a2 + 4, 20))
    if shape not in stock:
        raise Refused(f"{src1:#x}: no E-P2 picker record has the fields {shape.hex()}")
    return bytes(r)


def long_strip(lst: int, count: int) -> bytes:
    """Element 2770 (Live Control PICTURE MODE strip) for a list longer than the 7 places: its stock records with the frame drawing and
    the arrows record of stock's White Balance strip 2784, which has the same places and step, and the new list and count."""
    old = [bytearray(P2.at(p.ETAB2[2770] + 24 * k, 24)) for k in range(6)]
    wb = [P2.at(p.ETAB2[2784] + 24 * k, 24) for k in range(7)]
    kinds = [struct.unpack_from("<HH", r) for r in wb]
    if old[5] != bytes(24) or wb[6] != bytes(24) or kinds[0] != (8, 218) or kinds[1][0] != 21 or kinds[2:6] != [(8, 189), (8, 190), (8, 191), (8, 217)]:
        raise Refused("strips 2770 / 2784: not the stock records")
    if [r[:14] for r in old[2:5]] != [r[:14] for r in wb[2:5]] or wb[1][2:4] != H(p.drawing(1090)):
        raise Refused("strips 2770 / 2784: other places, step or frame")
    old[1][2:4] = wb[1][2:4]
    for k in (2, 4):
        old[k][14:16], old[k][20:24] = H(count), I(lst)
    return b"".join(old[:5]) + wb[5] + bytes(24)


def free(a: int, n: int) -> None:
    if set(P2.at(a, n)) != {0xFF} or not (FN <= a and a + n <= END or 0x6F1B4900 <= a and a + n <= 0x6F1B4A00):
        raise Refused(f"{a:#x}+{n}: not free E-P2 space inside the #133 claim")


def shape(blob: bytes, base: int, n: int) -> list[tuple[str, int]]:
    """(mnemonic, length) of the instructions in the first n bytes."""
    return [(t.split()[0], len(b)) for _, b, t in p.disasm(blob, base, base, base + n)]


def check_e1(scratch: Path) -> dict:
    """The sources and the recipe with the E-P1 constants give the shipped E-P1 2.7 bytes (ops 151, 152's head, 482, 483)."""
    lc_bytes, lc = one_row(P1, E1["SD"][0], E1["LC"], E1["PM"])
    if PB1.at(E1["LC"], len(lc_bytes)) != lc_bytes:
        raise Refused("one-row recipe on E-P1 stock is not op 152's head")
    c = code(E1, lc, scratch)
    for name, a1, n in (("gate", E1["GATE"], 409), ("key", E1["KEY"], 42), ("rhs", E1["CODE"], 148)):
        if c[name] != PB1.at(a1, n):
            raise Refused(f"E-P1 {name}: the sources do not give the E-P1 2.7 bytes at {a1:#x}")
    return c


def check_calls(blob: bytes, base: int) -> list[str]:
    """Every call that leaves the blob uses a register list and frame that E-P2 callers of its target use; returns the targets."""
    seen = []
    for ad, _b, t in p.disasm(blob, base, base, base + len(blob)):
        m = p._CALLFORM.match(t)
        ours = lambda a: FN <= a < END or 0x6F1B4900 <= a < 0x6F1B4A00      # noqa: E731  (GATE / BODY: our own code)
        if m and not ours(int(m.group(1), 16)):
            tgt, fm = int(m.group(1), 16), (m.group(2), int(m.group(3)))
            if fm not in p.form2(tgt):
                raise Refused(f"{ad:#x} {t}: E-P2 callers of {tgt:#x} use {sorted(p.form2(tgt))}")
            seen.append(f"{tgt:#x}{m.group(2)},{m.group(3)}")
    return seen


def check_ids(blob: bytes, base: int) -> None:
    for ad, _b, t in p.disasm(blob, base, base, base + len(blob)):
        if re.match(r"(mov|cmp)\s", t) and any(v in OLD_IDS for v in p.nums(t)):
            raise Refused(f"{ad:#x} {t}: an E-P1 id is left")


def ports() -> list[Port]:
    scratch = Path(tempfile.mkdtemp(prefix="area_fn_", dir=p.CACHE if p.CACHE.exists() else None))
    pm = E2["PM"]
    c1 = check_e1(scratch)
    out: list[Port] = []

    def new(i, a2, data, conf, how, block=0):
        if block == 0:
            free(a2, len(data))
        out.append(Port(i, block, a2, data, conf, how))

    def patch(i, a2, data, stock_bytes, conf, how):
        if P2.at(a2, len(stock_bytes)) != stock_bytes:
            raise Refused(f"op {i}: E-P2 {a2:#x} holds {P2.at(a2, len(stock_bytes)).hex()}, not {stock_bytes.hex()}")
        out.append(Port(i, 0, a2, data, conf, how))

    # -- the one-row Live Control and the code
    lc_bytes, lc = one_row(P2, E2["SD"][0], E2["LC"], pm)
    new(("v27", 152), E2["LC"], lc_bytes, "V", "one-row PICTURE MODE Live Control from descriptor 41 by the option-C recipe (the same "
        "recipe on E-P1 descriptor 39 gives op 152's first bytes); its column cell / strip / lists are not needed: the E-P2 has stock ones")
    c = code(E2, lc, scratch)
    if shape(c["gate_rc5"], E2["GATE"], 0x82) != shape(c1["gate_rc5"], E1["GATE"], 0x82):
        raise Refused("E-P2 GATE's first 0x82 bytes do not have the E-P1 layout fnar.S splices into")
    for name, base in (("gate", E2["GATE"]), ("key", E2["KEY"]), ("rhs", E2["CODE"])):
        check_calls(c[name], base)
    check_ids(c["gate"], E2["GATE"])
    check_ids(c["key"], E2["KEY"])
    new(("v27", 482), E2["GATE"], c["gate"], "V", "GATE' / BODY: rc5b.s + fnar.S with E-P2 constants (ids and cells substituted, both "
        "descriptors 41 / 42 swapped and restored); the same sources with E-P1 constants give op 482 exactly")
    new(("v27", 483), E2["KEY"], c["key"], "V", "Fn row-key function (fnar.S .key): 175 -> 35, 398 -> 151, else 65535")
    new(("v27", 151), E2["CODE"], c["rhs"], "V", "R / H / SK: rc5a.s with E-P2 constants; the same source with E-P1 constants gives op 151")
    patch(("v27", 154), 0x6F3E0CC5, b"\xdc" + struct.pack("<i", c["R"] - 0x6F3E0CC5), bytes.fromhex("82aa00c832"), "V",
          "Fn release return 0x6F3E0CC5 (mov d0,d2 / cmp 0,d2 / beq 0x6F3E0CFA) -> jmp R (R replays them)")
    patch(("v27", 155), 0x6F3E186D, struct.pack("<i", c["SK"] - 0x6F3E186C), struct.pack("<i", 0x6F3F2D91 - 0x6F3E186C), "V",
          "class-5 pre-draw call 0x6F3E186C (call 0x6F3F2D91,[d2,a2],16) -> SK")
    patch(("v27", 156), 0x6F3F044D, b"\xdc" + struct.pack("<i", c["H"] - 0x6F3F044D), bytes.fromhex("cfe0f8fef0"), "V",
          "OK handler 0x6F3F044D (movm [d2,d3,a2],(sp) / add -16,sp) -> jmp H (H replays them)")
    # -- Fn value list, op-52 list, key function pointer, row icons
    vals = struct.unpack("<10H", P2.at(P2.u32(VREC71 + 4), 20))
    if vals[-1] != 2000:
        raise Refused(f"value list of 71 {vals}")
    vlist = H(*vals[:-1], pm, 398, 2000)
    new(("v27", 486), PLACE["VALS"], vlist, "V", "Fn assignment values: E-P2 stock nine + 175 PICTURE MODE, 398 IMAGE ASPECT, 2000")
    patch(("v27", 148), VREC71 + 4, I(PLACE["VALS"]), P2.at(VREC71 + 4, 4), "V", "value record 71: list pointer -> the 12-value list")
    patch(("v27", 487), VREC71 + 12, H(len(vlist)), H(20), "V", "value record 71: list size 20 -> 24")
    lst52, n52, keyfn = P2.u32(OP52_71 + 4), P2.u32(OP52_71 + 8), P2.u32(OP52_71 + 12)
    e366 = p.element(366)
    if n52 != 16:
        raise Refused(f"op-52 list of 71 has {n52} records")
    new(("v27", 140), PLACE["OP52"], P2.at(lst52, 12 * 16) + struct.pack("<HHIHH", 1, 0, pm, e366, 0), "V",
        f"op-52 list of 71: E-P2 stock 16 records + {{1, 0, 175, {e366}, 0}} (element 366 -> {e366}, aligned)")
    patch(("v27", 146), OP52_71 + 4, I(PLACE["OP52"]), I(lst52), "V", "op-52 entry of 71: list pointer -> the 17-record copy")
    patch(("v27", 147), OP52_71 + 8, I(17), I(16), "V", "op-52 entry of 71: count 16 -> 17")
    patch(("v27", 484), OP52_71 + 12, I(E2["KEY"]), I(keyfn), "V", "op-52 entry of 71: key function -> ours")
    patch(("v27", 169), rec_field(713, 0, 8), H(p.image(1348)), H(749), "V", "element 713 (key 35 icon): blank 749 -> ART 1 icon")
    patch(("v27", 485), rec_field(714, 0, 8), H(p.image(1389)), H(749), "V", "element 714 (key 151 icon): blank 749 -> 4:3 icon")
    # -- picker elements in dormant slots (E-P1 594 / 595 / 596 / 600 / 601 -> E-P2 596 / 597 / 598 / 602 / 603)
    for i, src1, e1, gui2, key in ((("v27", 142), 0x6F331088, 594, p.gui(424), "E596"), (("v27", 162), 0x6F334130, 595, p.gui(406), "E597"),
                                   (("v27", 161), 0x6F334100, 596, p.image(1348), "E598"), (("v27", 488), 0x6F333040, 600, p.image(1389), "E602"),
                                   (("v27", 493), 0x6F333070, 601, p.gui(452), "E603")):
        new(i, PLACE[key], picker_element(src1, gui2), "V", f"Fn picker element {p.element(e1)} (E-P1 {e1}), GUI {gui2}")
    slot_ops = {596: ("v27", 145), 597: ("v27", 167), 598: ("v27", 168), 602: ("v27", 489), 603: ("v27", 494)}
    for e2, i in slot_ops.items():
        a = p.ELEM_TABLE[1] + 4 * e2
        patch(i, a, I(PLACE[f"E{e2}"]), P2.at(a, 4), "I", f"element table slot {e2} (dormant value element of rows 267 / 268; camera step "
              "C-N1) -> the new picker element")
    # -- picker lists A / B / C of element 1536
    for i_list, i_cnt, i_ptr, k, extra, key in ((("v27", 490), ("v27", 491), ("v27", 492), 1, [(pm, 598), (398, 602)], "LISTA"),
                                                (("v27", 495), ("v27", 496), ("v27", 497), 2, [(pm, 596), (398, 603)], "LISTB"),
                                                (("v27", 164), ("v27", 165), ("v27", 166), 3, [(pm, 597)], "LISTC")):
        cnt, ptr = P2.u16(rec_field(E1536, k, 12)), P2.u32(rec_field(E1536, k, 20))
        new(i_list, PLACE[key], P2.at(ptr, 4 * cnt) + flat(extra), "V", f"picker list {'ABC'[k - 1]}: stock {cnt} + {extra}")
        patch(i_cnt, rec_field(E1536, k, 12), H(cnt + len(extra)), H(cnt), "V", f"picker list {'ABC'[k - 1]} count")
        patch(i_ptr, rec_field(E1536, k, 20), I(PLACE[key]), I(ptr), "V", f"picker list {'ABC'[k - 1]} pointer")
    # -- help text 360 in place (E-P1 op 170, text 350)
    o170 = p.op1(("v27", 170))
    t2 = p.text_record(P2, 1, p.text(350))
    n1, n2 = struct.unpack_from("<H", P1.blocks[1], p.text_record(P1, 0, 350))[0], struct.unpack_from("<H", P2.blocks[1], t2)[0]
    if n2 != n1 or P2.blocks[1][t2:t2 + o170.n] != o170.stock:
        raise Refused("text 360's record is not the E-P1 text 350's")
    out.append(Port(("v27", 170), 1, t2, o170.new, "V", "English text 360 (E-P1 350, same record bytes in stock), in place"))
    # -- film looks 8-13 in the stock PICTURE MODE lists of the Live Control (no E-P1 op: the E-P1 built its own cell)
    art = [(c1 + 1, p.image(g)) for c1, g in [(7, 1348), (8, 1349), (9, 1350), (10, 1351), (11, 1352), (12, 1353)]]
    txt = [(c1 + 1, p.gui(g)) for c1, g in [(7, 117), (8, 114), (9, 116), (10, 118), (11, 119), (12, 115)]]
    col_r, strip_r, text_r = rec_field(4791, 1, 0), (rec_field(2770, 2, 0), rec_field(2770, 4, 0)), rec_field(2983, 0, 0)
    col_n, col_p = P2.u16(col_r + 14), P2.u32(col_r + 20)
    st_n, st_p = P2.u16(strip_r[0] + 14), P2.u32(strip_r[0] + 20)
    tx_n, tx_p = P2.u16(text_r + 14), P2.u32(text_r + 20)
    if (col_n, st_n, tx_n) != (7, 8, 8) or P2.u32(strip_r[1] + 20) != st_p or P2.u16(strip_r[1] + 14) != st_n:
        raise Refused(f"PICTURE MODE lists: counts {col_n} {st_n} {tx_n}")
    if pairs(P2, st_p, 1) != [(51, 22)] or pairs(P2, tx_p, 1) != [(51, 0)] or [c0 for c0, _ in pairs(P2, col_p, 7)] != [7, 0, 1, 2, 5, 3, 6]:
        raise Refused("PICTURE MODE lists: not the stock shape")
    for name, a1, note, data, ptr_at, cnt_at, n_old in (
            ("col", 0x6F332600, "column cell 4791 list", P2.at(col_p, 28) + flat(art), [col_r + 20], [col_r + 14], col_n),
            ("strip", 0x6F332604, "strip 2770 list", P2.at(st_p, 32) + flat(art), [], [], st_n),
            ("text", 0x6F332608, "value texts 2983 list", P2.at(tx_p, 32) + flat(txt), [text_r + 20], [text_r + 14], tx_n)):
        a2 = PLACE[name.upper()]
        new(ep2_only(f"fn-{name}", a1, f"#133: film looks 8-13 appended to the stock PICTURE MODE {note}"), a2, data, "V",
            f"{note}: stock + codes 8-13")
        for k, (pa, ca) in enumerate(zip(ptr_at, cnt_at)):
            patch(ep2_only(f"fn-{name}-ptr{k}", a1 + 16 + k, f"#133: {note} pointer"), pa, I(a2), P2.at(pa, 4), "V", f"{note} pointer")
            patch(ep2_only(f"fn-{name}-cnt{k}", a1 + 32 + k, f"#133: {note} count"), ca, H(n_old + 6), H(n_old), "V", f"{note} count +6")
    # the strip has more than 7 entries now: the frame and the arrows record of stock's long strips, as the E-P1 2.7 strip 593 has
    new(ep2_only("fn-stripel", 0x6F33260C, "#133: Live Control PICTURE MODE strip 2770 for more than 7 entries"), PLACE["STRIPEL"],
        long_strip(PLACE["STRIP"], st_n + 6), "V", "strip 2770: stock records, frame and arrows of stock strip 2784 (White Balance), 13 entries")
    slot = p.ELEM_TABLE[1] + 4 * 2770
    patch(ep2_only("fn-stripel-slot", 0x6F332660, "#133: element table slot 2770"), slot, I(PLACE["STRIPEL"]), I(p.ETAB2[2770]), "V",
          "element table slot 2770 -> the long strip")
    # -- E-P1 ops with no E-P2 op
    for i, why in ((("v27", 141), "name list B with 174 only: E-P1 2.7 points list B at op 495's copy, so 141 is dead there too"),
                   (("v27", 163), "list A with 596 only: superseded by op 490 on the E-P1"),
                   (("v27", 143), "element 4645 count: the E-P2 list 4779 already holds 175"),
                   (("v27", 144), "element 4648 count: the E-P2 list 4782 already holds 175"),
                   (("v27", 153), "column table copy: the E-P2 table 0x6F48F6DA already maps 175 -> 4791"),
                   (("v27", 157), "4645 list copy: not needed (stock 4779)"), (("v27", 158), "4648 list copy: not needed (stock 4782)"),
                   (("v27", 159), "element 593 strip: the E-P2 uses stock 2770"), (("v27", 160), "element 4003 cell: the E-P2 uses stock 4791")):
        out.append(drop(i, why))
    return out
