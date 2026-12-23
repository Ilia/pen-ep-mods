"""fw_api.toml -> the C-callable view of the stock firmware: prototypes, thunks, linker symbols, simulator fakes.

    python3 -I sdk/gen_fw.py OUTDIR [--body CODE] [--check]

Reads sdk/bodies/<CODE>/fw_api.toml (e068 without --body). Writes OUTDIR/fw_gen.h, fw_thunks.S, fw_syms.ld, fake_gen.S,
fw_tab.h, fake_host.c. `--check` also scans the body's stock block 0 (firmware/, the file body.toml names) for every `call`
to every row: one (regs, frame) at all callers, the caller count, the first 10 bytes. See sdk/README.md. A call to a stock function stores the return address at (0,sp) without
moving sp, so a thunk first opens a free word (`add -4,sp`), then makes the stock call with the row's own register
list and frame, closes the word and returns (research_notes/E-P1 2.6 stage 0/src/fw.S).
"""
import hashlib, json, re, struct, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import body as bodies

REGS = {"d2": 0x80, "d3": 0x40, "a2": 0x20, "a3": 0x10}     # bits of the `call` register-list byte
STOCK_REGS = ("d0", "d1", "a0", "a1")                       # argument / scratch registers of a stock function
RETS = ("void", "int", "ptr")
STATUSES = ("camera", "spec", "probe")
FAKE_STRIDE = 8                                             # words per row in the fake log (count, d0, d1, a0, a1, ...)
FAKE_SLOTS = 16                                             # scripted (argument, result) pairs per row


class TableError(Exception):
    pass


def table_hash(table: dict) -> str:
    return hashlib.sha256(json.dumps(table, sort_keys=True).encode()).hexdigest()


def check_func(f: dict) -> None:
    n = f.get("name", "?")
    for k in ("name", "addr", "regs", "frame", "callers", "sig", "status"):
        if k not in f:
            raise TableError(f"{n}: missing {k}")
    if f["status"] not in STATUSES:
        raise TableError(f"{n}: status {f['status']!r}")
    if f.get("ret", "void") not in RETS:
        raise TableError(f"{n}: ret {f['ret']!r}")
    if any(r not in REGS for r in f["regs"]) or len(set(f["regs"])) != len(f["regs"]):
        raise TableError(f"{n}: bad register list {f['regs']}")
    if f["frame"] % 4 or f["frame"] < 4 * len(f["regs"]):
        raise TableError(f"{n}: frame {f['frame']} is not a multiple of 4 that holds the registers")
    if len(bytes.fromhex(f["sig"])) != 10:
        raise TableError(f"{n}: sig must be 10 bytes")
    if f.get("thunk", True):
        check_thunk(f)


def check_thunk(f: dict) -> None:
    n, args = f["name"], f.get("args", [])
    if len(args) > 2:
        raise TableError(f"{n}: more than two C arguments need a block thunk (thunk = false until then)")
    dests = [a["to"] for a in args] + list(f.get("set", {}))
    if any(d not in STOCK_REGS for d in dests) or len(set(dests)) != len(dests):
        raise TableError(f"{n}: stock registers must be one of {STOCK_REGS} and used once: {dests}")
    if len(args) == 2 and args[0]["to"] == "d1":           # the move would overwrite C argument 1 before it is read
        raise TableError(f"{n}: {args[0]['n']} -> d1 overwrites a later argument")
    if f.get("leaf") and (f["regs"] or f["frame"]):
        raise TableError(f"{n}: a leaf function has no register list and no frame")


def validate(t: dict, b: bodies.Body) -> None:
    funcs = t.get("func", [])
    for f in funcs:
        check_func(f)
    for key in ("name", "addr"):
        vals = [x[key] for x in funcs + t.get("sym", []) + t.get("data", []) if key in x]
        if len(vals) != len(set(vals)):
            raise TableError(f"duplicate {key}")
    for s in t.get("sym", []) + t.get("data", []) + funcs:
        if not any(lo <= s["addr"] < hi for lo, hi in (b.block, b.ram)):
            raise TableError(f"{s['name']}: address {s['addr']:#x} is outside block 0 / RAM")


def thunks(t: dict) -> list[dict]:
    return [f for f in t["func"] if f.get("thunk", True)]


def const_line(reg: str, v: int) -> str:
    if v == 0:
        return f"clr\t{reg}" if reg[0] == "d" else f"mov\t0,{reg}"
    return f"mov\t{v:#x},{reg}"


def thunk_text(f: dict) -> str:
    """The thunk of one row: moves of C arguments, then constants (d1, then a0 ...), the stock call, the return."""
    name, regs = f["name"], ",".join(f["regs"])
    body = ["add\t-4,sp"]
    for i, a in enumerate(f.get("args", [])):
        if a["to"] != ("d0", "d1")[i]:
            body.append(f"mov\t{('d0', 'd1')[i]},{a['to']}")
    body += [const_line(r, v) for r, v in sorted(f.get("set", {}).items(), key=lambda kv: STOCK_REGS.index(kv[0]))]
    body.append(f"call\tFWA_{name},[{regs}],{f['frame']}")
    body.append("add\t4,sp")
    if f.get("ret") == "ptr":
        body.append("mov\td0,a0")
    body.append("rets")
    lines = [f"/* {name}: {f['src']} */", f'\t.section .text.{name},"ax",@progbits', f"\t.global\t_{name}", f"_{name}:"]
    return "\n".join(lines + ["\t" + b for b in body]) + "\n"


def proto(f: dict) -> str:
    ret = {"void": "void", "int": "unsigned", "ptr": "volatile unsigned char *"}[f.get("ret", "void")]
    args = ", ".join(f"unsigned {a['n']}" for a in f.get("args", [])) or "void"
    return f"{ret} {f['name']}({args});"


def render_header(t: dict) -> str:
    out = ["/* generated by sdk/gen_fw.py from the body's fw_api.toml: do not edit */", "#ifndef FW_GEN_H", "#define FW_GEN_H", ""]
    out += [f"/* {f['src']} ({f['status']}) */\n{proto(f)}" for f in thunks(t)]
    out += ["", "/* stock data cells: addresses, read and written with RB / RW (fw.h) */"]
    out += [f"#define {d['name']} {d['addr']:#x}u   /* {d['width']} B: {d['src']} */" for d in t.get("data", [])]
    out += ["", "/* row of each thunk in the simulator / host fake log (tests only) */",
            "enum { " + ", ".join(f"FK_{f['name']}" for f in thunks(t)) + ", FW_ROWS };", "#endif", ""]
    return "\n".join(out)


def render_syms(t: dict) -> str:
    out = ["/* generated by sdk/gen_fw.py: stock addresses the thunks and hooks call */"]
    out += [f"FWA_{f['name']} = {f['addr']:#x};" for f in thunks(t)]
    out += [f"{s['name']} = {s['addr']:#x};" for s in t.get("sym", [])]
    return "\n".join(out) + "\n"


def render_thunks(t: dict) -> str:
    return "/* generated by sdk/gen_fw.py: do not edit */\n" + "\n".join(thunk_text(f) for f in thunks(t))


def expectations(f: dict) -> list[str]:
    """Per stock register d0, d1, a0, a1: the C argument that must arrive (A = C d0, B = C d1), a constant, or untouched ('-')."""
    exp = {r: "-" for r in STOCK_REGS}
    for i, a in enumerate(f.get("args", [])):
        exp[a["to"]] = "AB"[i]
    for r, v in f.get("set", {}).items():
        exp[r] = str(v)
    return [exp[r] for r in STOCK_REGS]


def render_tab(t: dict) -> str:
    """Rows for the generic ABI check (sim and host): function, expected stock registers, result kind, leaf."""
    out = ["/* generated by sdk/gen_fw.py: one row per thunk for the generic ABI check */",
           "#define FWT_ANY 0xFFFFFFF0u", "#define FWT_A   0xFFFFFFF1u", "#define FWT_B   0xFFFFFFF2u",
           "static const struct fwt { const char *name; void *fn; unsigned exp[4]; unsigned char ptr, leaf; } fwt[] = {"]
    conv = {"-": "FWT_ANY", "A": "FWT_A", "B": "FWT_B"}
    for f in thunks(t):
        exp = ", ".join(conv[e] if e in conv else f"{int(e):#x}u" for e in expectations(f))
        out.append(f'\t{{"{f["name"]}", (void *){f["name"]}, {{{exp}}}, {int(f.get("ret") == "ptr")}, {int(bool(f.get("leaf")))}}},')
    return "\n".join(out + ["};", ""])


def fake_asm(i: int, f: dict) -> str:
    """The stand-in for one stock function: logs d0 d1 a0 a1 at entry and counts, clobbers what its caller saved,
    returns the scripted value in d0 (for a row with an argument: the value scripted for that d0, else the row's default)
    and leaves the stock way."""
    log, ret, tab = f"FK_LOG+{i * FAKE_STRIDE * 4}", f"FK_RET+{i * 4}", f"FK_TAB+{i * FAKE_SLOTS * 8}"
    lines = [f"\t.global\tFWA_{f['name']}", f"FWA_{f['name']}:",
             f"\tmov\td0,({log}+4)", f"\tmov\td1,({log}+8)", "\tmov\ta0,d1", f"\tmov\td1,({log}+12)", "\tmov\ta1,d1",
             f"\tmov\td1,({log}+16)", f"\tmov\t({log}),d1", "\tinc\td1", f"\tmov\td1,({log})"]
    lines += [f"\tmov\tJUNK,{r}" for r in f["regs"]]
    if f.get("args"):       # scripted by the first argument: pairs (~arg, value), the row default when none matches
        lines += [f"\tmov\t{tab},a0", f"\tmov\t{FAKE_SLOTS},a1", f".Lk{i}:", "\tmov\t(a0),d1", "\tnot\td1", "\tcmp\td0,d1",
                  f"\tbeq\t.Lh{i}", "\tadd\t8,a0", "\tadd\t-1,a1", f"\tbne\t.Lk{i}", f"\tmov\t({ret}),d0", f"\tbra\t.Le{i}",
                  f".Lh{i}:", "\tmov\t(4,a0),d0", f".Le{i}:"]
    else:
        lines.append(f"\tmov\t({ret}),d0")
    lines.append("\tretf\t[],0" if f.get("leaf") else f"\tret\t[{','.join(f['regs'])}],{f['frame']}")
    return "\n".join(lines) + "\n"


def render_fake_asm(t: dict) -> str:
    head = ["/* generated by sdk/gen_fw.py: fakes of the stock functions for the simulator. Log: FK_LOG + row * 32",
            "   = count, d0, d1, a0, a1 at entry. Default result of row n: word n of FK_RET; a row with arguments also looks",
            f"   its first argument up in FK_TAB + row * {FAKE_SLOTS * 8}: {FAKE_SLOTS} pairs (~arg, value). */",
            "\t.set\tFK_LOG, 0x60310000", "\t.set\tFK_RET, 0x60318000", "\t.set\tFK_TAB, 0x60319000", "\t.set\tJUNK, 0x0BADF00D",
            "\t.text"]
    return "\n".join(head) + "\n" + "".join(fake_asm(i, f) for i, f in enumerate(thunks(t)))


def render_fake_host(t: dict) -> str:
    n = max(1, len(thunks(t)))
    out = ["/* generated by sdk/gen_fw.py: host fakes (same log and script layout as fake_gen.S) for the gcov build */",
           '#include "fw.h"', f"unsigned fk_log[{FAKE_STRIDE * n}], fk_ret[{n}], fk_tab[{n * FAKE_SLOTS * 2}];", "",
           "static unsigned scripted(unsigned row, unsigned arg)", "{", "\tunsigned k;", "",
           f"\tfor (k = 0; k < {FAKE_SLOTS}; k++)", f"\t\tif (~fk_tab[row * {FAKE_SLOTS * 2} + 2 * k] == arg)",
           f"\t\t\treturn fk_tab[row * {FAKE_SLOTS * 2} + 2 * k + 1];", "\treturn fk_ret[row];", "}", ""]
    for i, f in enumerate(thunks(t)):
        a = f.get("args", [])
        regs = {"d0": "0", "d1": "0", "a0": "0", "a1": "0"}
        for ar in a:
            regs[ar["to"]] = ar["n"]
        for r, v in f.get("set", {}).items():
            regs[r] = f"{v:#x}u"
        ret = f.get("ret")
        res = f"scripted({i}, {a[0]['n']})" if a else f"fk_ret[{i}]"
        body = [f"\tfk_log[{i * FAKE_STRIDE}]++;"] + [f"\tfk_log[{i * FAKE_STRIDE + 1 + j}] = {regs[r]};" for j, r in enumerate(STOCK_REGS)]
        if ret == "int":
            body.append(f"\treturn {res};")
        elif ret == "ptr":
            body.append(f"\treturn (volatile unsigned char *)(unsigned long){res};")
        else:
            body.append(f"\t(void){res};" if a else "\t;")
        out.append(f"{proto(f)[:-1]}\n{{\n" + "\n".join(body) + "\n}\n")
    return "\n".join(out)


def outputs(t: dict) -> dict[str, str]:
    return {"fw_gen.h": render_header(t), "fw_thunks.S": render_thunks(t), "fw_syms.ld": render_syms(t),
            "fake_gen.S": render_fake_asm(t), "fw_tab.h": render_tab(t), "fake_host.c": render_fake_host(t)}


# ---- --check: stock block 0 against the table -------------------------------------------------------------------

CALL_LEAD = re.compile(rb"[\xcd\xdd]")


def call_sites(code: bytes, base: int):
    """(target, regs byte, frame, address) of every `call d16,[regs],n` (cd) and `call d32,[regs],n` (dd) in block 0."""
    for m in CALL_LEAD.finditer(code, 0, len(code) - 4):
        i = m.start()
        a = base + i
        if code[i] == 0xDD and i + 7 > len(code):
            continue
        if code[i] == 0xCD:
            yield (a + struct.unpack_from("<h", code, i + 1)[0]) & 0xFFFFFFFF, code[i + 3], code[i + 4], a
        else:
            yield (a + struct.unpack_from("<i", code, i + 1)[0]) & 0xFFFFFFFF, code[i + 5], code[i + 6], a


def mask(regs: list[str]) -> int:
    return sum(REGS[r] for r in regs)


def check_stock(t: dict, code: bytes, base: int) -> list[str]:
    """Differences between the table and stock block 0; empty = the table is what the bytes say."""
    want = {f["addr"]: f for f in t["func"]}
    seen: dict[int, list[tuple[int, int]]] = {a: [] for a in want}
    for target, m, frame, _ in call_sites(code, base):
        if target in seen:
            seen[target].append((m, frame))
    bad = []
    for a, f in want.items():
        n = f["name"]
        if code[a - base:a - base + 10].hex() != f["sig"]:
            bad.append(f"{n}: the 10 bytes at {a:#x} are not sig")
        sites = seen[a]
        if len(sites) != f["callers"]:
            bad.append(f"{n}: {len(sites)} callers, table says {f['callers']}")
        if any(s != (mask(f["regs"]), f["frame"]) for s in sites):
            bad.append(f"{n}: callers disagree with regs/frame: {sorted(set(sites))}")
    return bad


def body_arg(argv: list[str]) -> tuple[list[str], bodies.Body]:
    """argv without `--body CODE`, and that body (e068 when it is not given)."""
    if "--body" not in argv:
        return argv, bodies.load("e068")
    i = argv.index("--body")
    return argv[:i] + argv[i + 2:], bodies.load((argv + [""])[i + 1])


def main(argv: list[str]) -> int:
    argv, b = body_arg(argv)
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    t = b.table()
    validate(t, b)
    if "--check" in argv:
        sys.path.insert(0, str(HERE.parent / "tools"))
        import oe
        stock = (HERE.parent / "firmware" / b.stock).read_bytes()
        bad = check_stock(t, oe.unpack(stock)[0][0].code, b.base)
        if bad:
            print(*bad, sep="\n")
            return 1
        print(f"{b.code} fw_api.toml: {len(t['func'])} rows match stock block 0")
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    for name, text in outputs(t).items():
        (out / name).write_text(text)
    print(f"{len(thunks(t))} thunks, table hash {table_hash(t)[:16]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
