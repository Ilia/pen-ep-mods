"""E-P2 counterparts of the shared C layer's stock table (sdk/fw_api.toml funcs, syms, data) and of the hook regions of
sdk/layout.toml (#127, for #136 and the other E-P2 2.7 builds).

    python3 -I "research_notes/E-P2 port/sdk_map.py"          prints the table (markdown) and writes sdk_map.json

Every E-P1 function is located by up to four methods, each recorded:
  pair    the #127 instruction pair map (build/xmap-e068-e070.i32) at the entry,
  run     the loosened masked run of the first instructions occurs exactly once on the E-P2 (port_ep2.find2),
  twin    E-P1 and E-P2 code from the two entries are the same instructions over the probe length (port_ep2.twin),
  callers the paired E-P1 call sites call the candidate on the E-P2 (majority of the paired callers).
A function is V when two methods agree and twin holds; I when one method gives it; U otherwise. The E-P2 call forms
(register list, frame) and the caller count are read from the E-P2 image, so a thunk can be generated per body.
Data cells: the E-P2 operand at the same place of the twinned code that uses the E-P1 cell (twin pairs), or the #127
reference vote. Read-only on both stock files."""
from __future__ import annotations

import json, re, struct, sys, tomllib
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import port_ep2 as p  # noqa: E402

CALL_RX = re.compile(rb"[\xcd\xdd]")


def call_index(body: p.Body) -> dict[int, list[int]]:
    """target -> [call sites] of every cd (rel16) / dd (rel32) call in block 0 (one pass)."""
    c, b, out = body.b0, body.base, {}
    for m in CALL_RX.finditer(c, 0, len(c) - 5):
        o = m.start()
        rel = struct.unpack_from("<h" if c[o] == 0xCD else "<i", c, o + 1)[0]
        out.setdefault(b + o + rel, []).append(b + o)
    return out


_IDX: dict[str, dict[int, list[int]]] = {}


REGBITS = ((0x80, "d2"), (0x40, "d3"), (0x20, "a2"), (0x10, "a3"), (0x08, "other"), (0x04, "exreg1"),
           (0x02, "exreg0"), (0x01, "exother"))


def decode_call(body: p.Body, c: int) -> tuple[int, str, int] | None:
    """(target, register list as objdump prints it, frame) of a cd / dd call at c, else None. Decoded from the bytes
    (cd rel16 regs frame / dd rel32 regs frame), as objdump does, without running it per site."""
    o = c - body.base
    b = body.b0
    if b[o] == 0xCD:
        rel, regs, frame = struct.unpack_from("<hBB", b, o + 1)
    elif b[o] == 0xDD:
        rel, regs, frame = struct.unpack_from("<iBB", b, o + 1)
    else:
        return None
    return c + rel, "[" + ",".join(n for bit, n in REGBITS if regs & bit) + "]", frame


def callers(body: p.Body, target: int) -> list[int]:
    """Call sites (cd / dd) landing on target. Data that decodes as a call can be counted; the counts are compared with
    the E-P1 numbers of fw_api.toml, which come from the #84 scan."""
    if body.name not in _IDX:
        _IDX[body.name] = call_index(body)
    return list(_IDX[body.name].get(target, []))


def forms(body: p.Body, target: int) -> Counter:
    """(register list, frame) -> count over the body's calls to target."""
    out: Counter = Counter()
    for c in callers(body, target):
        d = decode_call(body, c)
        out[(d[1], d[2])] += 1
    return out


def by_callers(a1: int) -> tuple[int | None, int, int]:
    """(E-P2 target most paired E-P1 callers call, its votes, paired callers)."""
    votes: Counter = Counter()
    n = 0
    for c in callers(p.P1, a1):
        c2 = p.PAIRS.code(c)
        d = decode_call(p.P2, c2) if c2 is not None else None
        if d is None:
            continue
        n += 1
        votes[d[0]] += 1
    if not votes:
        return None, 0, n
    (t, k), = votes.most_common(1)
    return t, k, n


def probe_len(a1: int, want: int = 24) -> int:
    """Length of whole instructions from a1 covering at least `want` bytes (stops after a ret/rets/retf/jmp)."""
    n = 0
    for ad, b, t in p.P1.dis(a1, want + 16):
        n = ad + len(b) - a1
        if n >= want or t.split()[0] in ("ret", "rets", "retf", "rti", "jmp"):
            break
    return n


def locate(a1: int, want: int = 24) -> dict:
    """Every method's answer for the E-P1 function / code address a1, and the grade."""
    n = probe_len(a1, want)
    pair = p.PAIRS.code(a1)
    try:
        hits = p.find2(a1, n)
    except Exception:            # noqa: BLE001 (a decode error reads as no hit)
        hits = []
    run = hits[0] if len(hits) == 1 else None
    cal, votes, paired = by_callers(a1)
    if votes * 2 <= paired:
        cal = None
    cands = Counter(x for x in (pair, run, cal) if x is not None)
    res = {"e_p1": a1, "probe": n, "pair": pair, "run": run, "run_hits": len(hits), "callers": cal,
           "caller_votes": f"{votes}/{paired}"}
    if not cands:
        res.update(e_p2=None, conf="U", methods=[])
        return res
    (a2, k), = cands.most_common(1)
    methods = [m for m, v in (("pair", pair), ("run", run), ("callers", cal)) if v == a2]
    try:
        p.twin(a1, a2, n)
        methods.append("twin")
    except p.Refused as e:
        res["twin_refused"] = str(e)
    conf = "V" if len(methods) >= 2 and "twin" in methods else ("I" if methods else "U")
    if len(cands) > 1 and k < 2:
        conf = "U"
    res.update(e_p2=a2, conf=conf, methods=methods)
    return res


def sig10(body: p.Body, a: int) -> str:
    return body.at(a, 10).hex()


def map_func(f: dict) -> dict:
    a1 = f["addr"]
    r = locate(a1, 32)
    a2 = r["e_p2"]
    fm1 = forms(p.P1, a1)
    r.update(name=f["name"], regs_frame_e_p1=[f"{k[0]},{k[1]}" for k in fm1], callers_e_p1=sum(fm1.values()))
    if a2 is not None:
        fm2 = forms(p.P2, a2)
        r.update(sig_e_p2=sig10(p.P2, a2), regs_frame_e_p2=[f"{k[0]},{k[1]} x{v}" for k, v in fm2.most_common()],
                 callers_e_p2=sum(fm2.values()))
    return r


def operand_pair(code1: int, n: int, code2: int, cell1: int) -> int | None:
    """The E-P2 operand that twin() pairs with the E-P1 cell inside the twinned code."""
    try:
        _, pairs = p.twin(code1, code2, n)
    except p.Refused:
        return None
    got = {x2 for x1, x2 in pairs if x1 == cell1}
    return got.pop() if len(got) == 1 else None


def refs_to(body: p.Body, v: int) -> list[int]:
    """Instruction starts (within 3 bytes before the word) whose operand bytes hold v."""
    pat, out, c = struct.pack("<I", v), [], body.b0
    i = c.find(pat)
    while i >= 0:
        for back in (2, 1, 3, 4):
            a = body.base + i - back
            ins = body.dis(a, back + 4)
            if ins and ins[0][0] == a and len(ins[0][1]) >= back + 4:
                out.append(a)
                break
        i = c.find(pat, i + 1)
    return out


def map_cell(cell1: int, max_refs: int = 40) -> dict:
    """E-P2 counterpart of an E-P1 RAM cell: for each E-P1 instruction holding the address, locate its code (pair map +
    twin over 12 bytes from it) and read the paired operand. Agreeing answers vote."""
    votes: Counter = Counter()
    refs = refs_to(p.P1, cell1)
    for a in refs[:max_refs]:
        a2 = p.PAIRS.code(a)
        if a2 is None:
            continue
        n = probe_len(a, 12)
        v = operand_pair(a, n, a2, cell1)
        if v is not None:
            votes[v] += 1
    if not votes:
        return {"e_p1": cell1, "e_p2": None, "conf": "U", "votes": "0/%d" % len(refs)}
    (v, k), = votes.most_common(1)
    conf = "V" if k >= 2 and k * 2 > sum(votes.values()) else "I"
    return {"e_p1": cell1, "e_p2": v, "conf": conf, "votes": f"{k}/{sum(votes.values())} twinned of {len(refs)} refs",
            "other": {hex(x): y for x, y in votes.items() if x != v}}


# Rows the automatic methods cannot settle, answered from other evidence (name -> (E-P2, conf, evidence)). Applied only
# where the automatic answer is not V; a curated answer that contradicts a V answer is refused.
CURATED = {
    "fw_plane_clear": (0x6F5594CB, "V", "#127 s5.2 and the fovea-port README: the overlay plane draw, one caller each, "
                                         "call form [d2,d3,a2,a3] with frame 28 on the E-P2 (68 on the E-P1): the body "
                                         "differs from its 2nd instruction, so a thunk must be written per body"),
    "fw_plane_show": (0x6F54E2EF, "I", "#127 s5.2 (V shape): 3 callers on both bodies, same form [d2,d3,a2],16; the "
                                        "body differs from its 2nd instruction (`mov d0,d3` vs `clr d3`): arguments U"),
    "fw_task_create": (None, "U", "kernel range 0x6F1BA000-0x6F1BC000 is unpaired and the E-P1 entry bytes occur "
                                  "nowhere on the E-P2; no 2.7 build calls it (fw_api: not for C use)"),
    "SD_BODY": (0x6F1B300C, "V", "v25 new code, placed at its E-P1 address on the E-P2 (pocket A, #127 s6.3; "
                                 "port_ep2 setup_placement)"),
    "PEAK_BODY": (0x6F1B1F35, "V", "v25 new code, placed at its E-P1 address (pocket A identical, port_v26)"),
    "LV_BACK": (0x6F559FFD, "V", "live-view hook 0x6F559FF4 + 9 (#127 s4: two methods)"),
    "UPDATE_CHECK_NEXT": (0x6F54DB08, "V", "the call the E-P2 start-up site 0x6F1BB2FB makes (area_base; the stub "
                                           "replays the E-P2 target)"),
    "MOV_TIMEOUT": (0x60470930, "V", "#127 s4: the cell the E-P2 hook's replayed `mov (0x60470930),d0` reads (twin of "
                                     "the hook bytes) and one more twinned reference"),
    "TAKEFCS_LV": (0x603F85EA, "I", "#127 s5.4: TakeFcs struct 0x603F85E0 (V) + 10 (E-P1 +9): one method"),
    "TAKEFCS_MF": (0x603F85E1, "I", "#127 s5.4: TakeFcs struct + 1, one method"),
    "FACE_OWNER": (0x6046D1C5, "V", "#127 s5.6: unique init pattern E-P1 0x6F56B6CF / E-P2 0x6F54C0BD"),
}


def curate(r: dict) -> dict:
    c = CURATED.get(r["name"])
    if c is None or r["conf"] == "V":
        if c is not None and c[0] != r["e_p2"]:
            raise p.Refused(f"{r['name']}: curated {c[0]} contradicts V {r['e_p2']:#x}")
        return r
    r.update(e_p2=c[0], conf=c[1], methods=["curated"], evidence=c[2])
    if c[0] is not None and "callers_e_p1" in r:
        fm2 = forms(p.P2, c[0])
        r.update(regs_frame_e_p2=[f"{k[0]},{k[1]} x{v}" for k, v in fm2.most_common()], callers_e_p2=sum(fm2.values()))
    return r


def main(argv: list[str]) -> int:
    api = tomllib.loads((p.ROOT / "sdk" / "bodies" / "e068" / "fw_api.toml").read_text())
    out = {"func": [curate(map_func(f)) for f in api["func"]], "sym": [], "data": []}
    for s in api["sym"]:
        r = locate(s["addr"], 12)
        r["name"] = s["name"]
        out["sym"].append(curate(r))
    for d in api["data"]:
        r = map_cell(d["addr"])
        r["name"] = d["name"]
        out["data"].append(curate(r))
    (HERE / "sdk_map.json").write_text(json.dumps(out, indent=1, default=hex) + "\n")
    h = lambda v: "-" if v is None else f"0x{v:08X}"  # noqa: E731
    print("| name | E-P1 | E-P2 | conf | methods | E-P2 call forms | callers E-P1/E-P2 |")
    print("|---|---|---|---|---|---|---|")
    for r in out["func"]:
        print(f"| {r['name']} | {h(r['e_p1'])} | {h(r['e_p2'])} | {r['conf']} | {'+'.join(r['methods'])} | "
              f"{'; '.join(r.get('regs_frame_e_p2', []))} | {r['callers_e_p1']}/{r.get('callers_e_p2', '-')} |")
    for r in out["sym"]:
        print(f"| {r['name']} (sym) | {h(r['e_p1'])} | {h(r['e_p2'])} | {r['conf']} | {'+'.join(r['methods'])} | | |")
    for r in out["data"]:
        print(f"| {r['name']} (data) | {h(r['e_p1'])} | {h(r['e_p2'])} | {r['conf']} | {r['votes']} | | |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
