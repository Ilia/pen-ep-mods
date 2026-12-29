"""E-P1 2.7 stage P (issue #117): build the lens-ring probes, e-p1-v27-ringprobe (reads only), e-p1-v27-ringprobe2 (adds the
stock ring-on / ring-off lens command in A / S with S-AF, and draws the readout in MF with PEAKING set) and e-p1-v27-ringprobe3
(ringprobe2 with another mf_flg byte per mode, the A -> S fix and a readout of the lens record).

    python3 -I build_ring.py <scratch-dir> [out-spec] [variant from VARIANTS]      (default: ringprobe -> builds/<name>.json)

Probes 27–29 wrap the pinned E-P1 2.7 beta 1 compositor (see beta_ops).
Earlier probes use the op list of builds/e-p1-v26-s0.json (e-p1-v25 plus stage 0, camera-passed; not modified) with its one text op
(stage 0's C code, 843 B at 0x6F334200) and the start-up stub (one call displacement) replaced by the relink of the same s0.c / fw.S with this folder's entry.S, plus two new
ops: the probe's code (src/ring.c, 0x6F33D000...) and its zeroed state (0xAF33D7C0). Stage 0's live-view hook
and data ops and the FIRMWARE digit op, and the start-up stub but for the moved call displacement, are checked to stay byte for byte the same, so FIRMWARE shows BODY 2.6 as in s0.
Every check is a hard failure: the new bytes are inside spec #117's claim and 0xFF in stock, v25 and every other spec, the
claim is not referenced by v25, stage 0's own range is not outgrown, make.py apply + verify accept the list.
Nothing is written in builds/ or build/ except the spec you name.
"""
import hashlib, json, subprocess, sys
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "tools/make.py").exists())      # (mutmut runs a copy of this file)
HOME = ROOT / "research_notes/E-P1 lens ring"
S0 = ROOT / "research_notes/E-P1 2.6 stage 0"
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(S0))
import elf_ops, make, merge_specs
import build_s0
from oe import unpack

BASE = build_s0.BASE
NAME = "e-p1-v27-ringprobe"
# The probes use the same places (the #117 claim); each replaces the others: they are alternatives, never flashed together.
VARIANTS = {
    "ringprobe26": dict(name=NAME + "26", ring="ring26.c", ld="ring26.ld", s0c=HOME / "src/s0mf.c", asm=("ringcmd", "receive", "av", "table"), pin=True, extra=(".rxhook",)),
    "ringprobe25": dict(name=NAME + "25", ring="ring25.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability",), pin=True, extra=(".caphook",)),
    "ringprobe24": dict(name=NAME + "24", ring="ring24.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer", "receive", "av", "table"), pin=True, extra=(".caphook", ".timerhook", ".rxhook")),
    "ringprobe23": dict(name=NAME + "23", ring="ring23.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer", "receive", "av", "table"), pin=True, extra=(".caphook", ".timerhook", ".rxhook")),
    "ringprobe22": dict(name=NAME + "22", ring="ring22.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer", "receive", "av", "table"), pin=True, extra=(".caphook", ".timerhook", ".rxhook")),
    "ringprobe21": dict(name=NAME + "21", ring="ring21.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer", "receive", "av", "table"), pin=True, extra=(".caphook", ".timerhook", ".rxhook")),
    "ringprobe20": dict(name=NAME + "20", ring="ring20.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer", "receive", "av", "table"), pin=True, extra=(".caphook", ".timerhook", ".rxhook")),
    "ringprobe19": dict(name=NAME + "19", ring="ring19.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer", "receive", "av", "table"), pin=True, extra=(".caphook", ".timerhook", ".rxhook")),
    "ringprobe18": dict(name=NAME + "18", ring="ring18.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer", "receive", "av", "table"), pin=True, extra=(".caphook", ".timerhook", ".rxhook")),
    "ringprobe17": dict(name=NAME + "17", ring="ring17.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer", "receive", "av", "table"), pin=True, extra=(".caphook", ".timerhook", ".rxhook")),
    "ringprobe16": dict(name=NAME + "16", ring="ring16.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer", "receive", "av", "table"), pin=True, extra=(".caphook", ".timerhook", ".rxhook")),
    "ringprobe15": dict(name=NAME + "15", ring="ring15.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer", "receive", "av"), pin=True, extra=(".caphook", ".timerhook", ".rxhook")),
    "ringprobe14": dict(name=NAME + "14", ring="ring14.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer", "avtable", "av"), pin=True, extra=(".caphook", ".timerhook", ".avhook")),
    "ringprobe13": dict(name=NAME + "13", ring="ring13.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer"), pin=True, extra=(".caphook", ".timerhook")),
    "ringprobe12": dict(name=NAME + "12", ring="ring12.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer"), pin=True, extra=(".caphook", ".timerhook")),
    "ringprobe11": dict(name=NAME + "11", ring="ring11.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability",), pin=True, extra=(".caphook",)),
    "ringprobe10": dict(name=NAME + "10", ring="ring10.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer"), pin=True, extra=(".caphook", ".timerhook")),
    "ringprobe9": dict(name=NAME + "9", ring="ring9.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability", "timer"), pin=True, extra=(".caphook", ".timerhook")),
    "ringprobe8": dict(name=NAME + "8", ring="ring8.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability",), pin=True, extra=(".caphook",)),
    "ringprobe7": dict(name=NAME + "7", ring="ring7.c", ld="ring7.ld", s0c=HOME / "src/s0mf.c", asm=("capability",), pin=True, extra=(".caphook",)),
    "ringprobe6": dict(name=NAME + "6", ring="ring6.c", ld="ring6.ld", s0c=HOME / "src/s0mf.c", asm=("observe",), pin=True, extra=(".infohook", ".pollhook")),
    "ringprobe27": dict(name=NAME + "27", ring="ring27.c", ld="ring27.ld", asm=("observe",), pin=True, extra=(".infohook", ".pollhook")),
    "ringprobe28": dict(name=NAME + "28", ring="ring27.c", ld="ring27.ld", asm=("observe",), pin=True, extra=(".infohook", ".pollhook")),
    "ringprobe29": dict(name=NAME + "29", ring="ring29.c", ld="ring27.ld", asm=("observe",), pin=True, extra=(".infohook", ".pollhook")),
    "ringprobe": dict(name=NAME, ring="ring.c", ld="ring.ld", s0c=S0 / "src/s0.c", asm=(), pin=False),
    "ringprobe2": dict(name=NAME + "2", ring="ring2.c", ld="ring2.ld", s0c=HOME / "src/s0mf.c", asm=("ringcmd",), pin=True),
    "ringprobe3": dict(name=NAME + "3", ring="ring3.c", ld="ring3.ld", s0c=HOME / "src/s0mf.c", asm=("ringcmd",), pin=True),
    "ringprobe5": dict(name=NAME + "5b", ring="ring5.c", ld="ring5.ld", s0c=HOME / "src/s0mf.c", asm=("askcmd",), pin=True, extra=(".askhook",)),
}
FAMILY = {NAME, NAME + "2", NAME + "3", NAME + "5b", "e-p1-v27-probe1", *(NAME + str(n) for n in range(5, 26)), NAME + "27", NAME + "28", NAME + "29"}
OBSERVE = {".infohook": (0x6F1D8AED, "72f1ecf86414"), ".pollhook": (0x6F1D8B66, "72f1ecf844109000ca0e"),
           ".caphook": (0x6F1D8985, "8001f0732cc200"), ".timerhook": (0x6F1D895F, "2cc100ca1c"),
           ".avhook": (0x6F4B3BE4, "63003c6f"), ".rxhook": (0x6F34AA96, "cd3f008008")}
ENTRY_GROWTH = 16                                   # entry.S has two calls more than stage 0's: the code behind it, the canary too, moves by this
CLAIM = (0x6F33D000, 0x6F33DC00)          # spec #117: code + state + (stage B menu data, unused here)
S0_RANGE = (0x6F334200, 0x6F33A000)        # stage 0's own run
KEPT = (".lvhook", ".data")                # ops that must equal stage 0's byte for byte (.startup too, but for one displacement)
NEW = (".ring", ".ringdata")               # ops that are new
HOOK = (0x6F1D8B91, 0x6F1D8BA9)            # ringprobe5: 24 bytes of stock code, the lens task's reply dispatcher stubs for modes 0x50 / 0x51 (dead in stock: README 14.2)
S0_SPEC = "builds/e-p1-v26-s0.json"
BETA_SPEC = "builds/e-p1-v27-beta1.json"
BETA_SHA = "077f4fb76c294f6d5c7253949c814b5660d8842c16b425cb24a26d150c5da157"
DIGIT_OFFSET = "0x1dc646"                  # FIRMWARE major digit op (v15 / v25); the minor digit comes from the start-up stub
CFLAGS = build_s0.CFLAGS


def sh(*a):
    subprocess.run([str(x) for x in a], check=True)


def link(scratch: Path, variant: str = "ringprobe") -> Path:
    v = VARIANTS[variant]
    scratch.mkdir(parents=True, exist_ok=True)
    b = ROOT / "build/toolchain/bin/mn10300-elf-"
    flags = ("-DCONTACT",) if variant == "ringprobe28" else ()
    sh(f"{b}gcc", *CFLAGS, *flags, f"-I{S0 / 'src'}", "-c", HOME / "src" / v["ring"], "-o", scratch / "ring.o")
    core = ()
    if "s0c" in v:
        sh(f"{b}gcc", *CFLAGS, f"-I{S0 / 'src'}", "-c", v["s0c"], "-o", scratch / "s0.o")
        sh(f"{b}as", S0 / "src/fw.S", "-o", scratch / "fw.o")
        sh(f"{b}as", HOME / "src/entry.S", "-o", scratch / "entry.o")
        core = ("entry", "fw", "s0")
    for n in v["asm"]:
        legacy = ("--defsym", "LEGACY=1") if variant in ("ringprobe6", "ringprobe27") else ()
        sh(f"{b}as", *legacy, HOME / f"src/{n}.S", "-o", scratch / f"{n}.o")
    sh(f"{b}ld", "-T", HOME / "src" / v["ld"], "--gc-sections", f"-Map={scratch / 'ring.map'}", "-o", scratch / "ring.elf",
       *(scratch / f"{n}.o" for n in (*core, "ring", *v["asm"])))
    return scratch / "ring.elf"


def span(op: dict) -> tuple[int, int]:
    """(first address, one past the last) of a block 0 op, as a 0x6F.. runtime address"""
    _, a, b = merge_specs.span(op)
    return BASE + a, BASE + b


def overlaps(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def kind(op: dict) -> str:
    return op["note"].split(" ")[0]


def startup_shifted(new: str, old: str, delta: int) -> bool:
    """the start-up stub is stage 0's with the displacement of its first `call _s0_canary` (dd + rel32) moved by `delta`"""
    rel = lambda h: int.from_bytes(bytes.fromhex(h[2:10]), "little", signed=True)
    return new[:2] == old[:2] == "dd" and new[10:] == old[10:] and rel(new) - rel(old) == delta


def merge_ops(s0: dict, new: list[dict], shift: int = ENTRY_GROWTH, extra: tuple = ()) -> list[dict]:
    """s0's list with its text op replaced, its other three C ops proved unchanged, and the probe's ops added (`extra`: sections of stock code the probe also patches)"""
    by = {kind(o): o for o in new}
    assert sorted(by) == sorted((".text", ".startup") + KEPT + NEW + tuple(extra)), f"unexpected sections {sorted(by)}"
    ours = {kind(o): o for o in s0["ops"] if o["note"].startswith(".") and kind(o) in (".text", ".startup") + KEPT}
    assert sorted(ours) == sorted((".text", ".startup") + KEPT), "stage 0's ops changed shape"
    for k in KEPT:
        assert {f: by[k][f] for f in ("offset", "expect", "new")} == {f: ours[k][f] for f in ("offset", "expect", "new")}, \
            f"{k} differs from stage 0's"
    assert by[".text"]["offset"] == ours[".text"]["offset"], "stage 0's text moved"
    place = lambda o: (o["offset"], o["expect"])
    assert place(by[".startup"]) == place(ours[".startup"]), "the start-up stub is not at stage 0's place"
    assert startup_shifted(by[".startup"]["new"], ours[".startup"]["new"], shift), "the start-up stub differs from stage 0's"
    swap = {id(ours[".text"]): by[".text"], id(ours[".startup"]): by[".startup"]}
    ops = [swap.get(id(o), o) for o in s0["ops"]]
    return ops + [by[k] for k in NEW + tuple(extra)]


def beta_ops(beta: dict, new: list[dict]) -> list[dict]:
    """Redirect only the compositor call displacement. Keep its frame and return site."""
    assert sorted(map(kind, new)) == [".infohook", ".pollhook", ".ring", ".ringdata"]
    text, = (o for o in beta["ops"] if kind(o) == ".text")
    assert span(text)[0] == 0x6F334200
    code = bytearray.fromhex(text["new"])
    assert code[14:21] == bytes.fromhex("dde40600000000")
    code[15:19] = (CLAIM[0] - 0x6F33420E).to_bytes(4, "little")
    return [o | {"new": code.hex()} if o is text else o for o in beta["ops"]] + new


def check_places(ops: list[dict], others: dict[str, list[dict]]) -> None:
    """the probe's bytes: inside the claim, 0xFF in stock; nobody else writes there; stage 0 stays in its run"""
    for o in ops:
        if kind(o) in NEW:
            s = span(o)
            assert CLAIM[0] <= s[0] and s[1] <= CLAIM[1], f"{kind(o)} leaves the #117 claim"
            assert o["expect"] == "ff" * (len(o["new"]) // 2), f"{kind(o)}: stock is not 0xFF"
        elif kind(o) == ".askhook":
            assert span(o) == HOOK, "the reply-dispatcher hook is not at 0x6F1D8B91-0x6F1D8BA8"
        elif kind(o) in OBSERVE:
            addr, original = OBSERVE[kind(o)]
            assert span(o) == (addr, addr + len(original) // 2) and o["expect"] == original
    if any(kind(o) == ".askhook" for o in ops):
        assert not any(kind(o) != ".askhook" and overlaps(span(o), HOOK) for o in ops), "another op of this build writes the hook's stock code"
        for name, other in others.items():
            assert Path(name).stem in FAMILY or not any(merge_specs.span(o)[0] == 0 and overlaps(span(o), HOOK) for o in other), f"{name} writes the hook's stock code"
    text = next(o for o in ops if kind(o) == ".text")
    assert S0_RANGE[0] <= span(text)[0] and span(text)[1] <= S0_RANGE[1], "stage 0's text outgrew its run"
    for name, other in others.items():
        for o in other:
            assert Path(name).stem in FAMILY or merge_specs.span(o)[0] != 0 or not overlaps(span(o), CLAIM), f"{name} writes in the #117 claim"


def check_unreferenced(code: bytes) -> None:
    """nothing in this code (v25, block 0) points into the #117 claim: a word with any 0x?F alias, or a dd / dc rel32"""
    assert not build_s0.refs(code, CLAIM[0], CLAIM[1], range(0)), "v25 references the #117 claim"


def check_digit(ops: list[dict], s0: dict) -> None:
    """the FIRMWARE major-digit op is stage 0's, untouched"""
    digit = next(o for o in ops if o["offset"].lower() == DIGIT_OFFSET)
    assert digit in s0["ops"], "the FIRMWARE digit op is not stage 0's"


DESCRIPTIONS = {
    "ringprobe26": "E-P1 #117 ringprobe26 on v26-s0. Any native lens, A plain S-AF. Stock MF ring-on; focus movement selects stock aperture steps. FOCUS MOVES with the ring, half-press refocuses. BODY 2.6. sha256 {sha}",
    "ringprobe25": "E-P1 #117 ringprobe25 on v26-s0. Any native lens, A plain S-AF. Read-only C1 02 capability and C1 00 0600 private status. No enable, focus or ring command. BODY 2.6. sha256 {sha}",
    "ringprobe24": "E-P1 #117 ringprobe24 on v26-s0. Original 17mm f/1.8 v1.1, P to A plain S-AF. Continuous clean windows; half-press and release after live view returns. BODY 2.6. sha256 {sha}",
    "ringprobe23": "E-P1 #117 ringprobe23 on v26-s0. Original 17mm f/1.8 v1.1, P to A plain S-AF. Recheck after shutter release and 16 stable A passes. BODY 2.6. sha256 {sha}",
    "ringprobe22": "E-P1 #117 ringprobe22 on v26-s0. Original 17mm f/1.8 v1.1, P to A plain S-AF. Show stop gate and focus. Manual P to A restart after confirmed cleanup. BODY 2.6. sha256 {sha}",
    "ringprobe21": "E-P1 #117 ringprobe21 on v26-s0. Original 17mm f/1.8 v1.1, P to A plain S-AF. Four checked windows with per-burst protection and no cumulative step cutoff. BODY 2.6. sha256 {sha}",
    "ringprobe20": "E-P1 #117 ringprobe20 on v26-s0. Original 17mm f/1.8 v1.1, P to A plain S-AF. Allow 1536 LV passes per 1024-read window for confirmation and renewal. BODY 2.6. sha256 {sha}",
    "ringprobe19": "E-P1 #117 ringprobe19 on v26-s0. Original 17mm f/1.8 v1.1, P to A plain S-AF. Resume live signed turns across short gaps and four clean windows. BODY 2.6. sha256 {sha}",
    "ringprobe18": "E-P1 #117 ringprobe18 on v26-s0. Original 17mm f/1.8 v1.1, P to A plain S-AF. Live item-4 steps on fresh signed motion in one bounded subscription. BODY 2.6. sha256 {sha}",
    "ringprobe17": "E-P1 #117 ringprobe17 on v26-s0. Original 17mm f/1.8 v1.1, P to A plain S-AF. Up to eight windows per boot, fresh capability checks, one guarded step per clean window after clear and 32 quiet replies. BODY 2.6. sha256 {sha}",
    "ringprobe16": "E-P1 #117 ringprobe16 on v26-s0. Original 17mm f/1.8 v1.1, P to A plain S-AF. One guarded step at the observed UI caller with default shooting table, after clear and 32 quiet replies. BODY 2.6. sha256 {sha}",
    "ringprobe15": "E-P1 #117 ringprobe15 on v26-s0. Original 17mm f/1.8 v1.1, P to A plain S-AF. One guarded aperture step at shooting UI receive after clear and 32 quiet replies. BODY 2.6. sha256 {sha}",
    "ringprobe14": "E-P1 #117 ringprobe14 on v26-s0. Original 17mm f/1.8 v1.1, P to A plain S-AF. One UI aperture step after sustained signed motion, clear and 32 quiet replies. BODY 2.6. sha256 {sha}",
    "ringprobe13": "E-P1 #117 ringprobe13 on v26-s0. Original 17mm f/1.8 v1.1, P to A plain S-AF. Probe 12 with payload-only set/clear sums 12/02. Up to 128 active and 32 post-clear reads. BODY 2.6. sha256 {sha}",
    "ringprobe12": "E-P1 #117 ringprobe12 on v26-s0. Original 17mm f/1.8 v1.1, P to A plain S-AF: require both private pages, request masked encoder reporting for up to 128 timer reads, clear and check up to 32 more. BODY 2.6. sha256 {sha}",
    "ringprobe11": "E-P1 #117 ringprobe11 on v26-s0. Original 17mm f/1.8 v1.1 only, A plain S-AF: read private capability and ring metadata once, no control or timer changes. BODY 2.6. sha256 {sha}",
    "ringprobe10": "E-P1 #117 ringprobe10 on v26-s0. Original 17mm f/1.8 only, A plain S-AF: check capability, set encoder reporting bit, substitute up to 128 timer reads, clear bit. BODY 2.6. sha256 {sha}",
    "ringprobe9": "E-P1 #117 ringprobe9 on v26-s0. A plain S-AF or stock MF, verify 17mm capability then substitute up to 128 timer polls with private status. BODY 2.6. sha256 {sha}",
    "ringprobe8": "E-P1 #117 ringprobe8 on v26-s0. A plain S-AF: verify 17mm private capability then sample up to 64 C1 00 00 06 replies per boot. No retry or ring-on. BODY 2.6. sha256 {sha}",
    "ringprobe7": "E-P1 #117 ringprobe7 on v26-s0. A plain S-AF: one tagged primary-link C1 02 00 00 private capability inquiry per boot. No retry, private poll or ring-on. BODY 2.6. sha256 {sha}",
    "ringprobe6": "E-P1 #117 read-only ringprobe6 on v26-s0. Observe stock 40/45 replies, no additional requests. BODY 2.6. sha256 {sha}",
    "ringprobe27": "E-P1 #117 ringprobe27 on E-P1 2.7 beta 1. BATTERY % alone: compare stock replies at rest, CW, CCW and AF. No lens commands added. English. BODY 2.6. sha256 {sha}",
    "ringprobe28": "E-P1 #117 ringprobe28 on E-P1 2.7 beta 1. Protected observer frames, short turns and half-press AF control. No added lens commands. BATTERY % alone, English. BODY 2.6. sha256 {sha}",
    "ringprobe29": "E-P1 #117 ringprobe29 on E-P1 2.7 beta 1. Start in A with near S-AF and release. Show failed check and phase. Passive, no added lens commands. BATTERY % alone, English. BODY 2.6. sha256 {sha}",
    "ringprobe": ("E-P1 1.4, 2.7 stage P of issue #117: the lens-ring probe on v25 + stage 0 (e-p1-v26-s0). Reads only, writes nothing "
                  "to the camera. Live view shows 12 lines of hex on the overlay plane: mode / focus mode, TakeFcs bytes, the lens "
                  "count 0x601E75C6 and its neighbours, the ring gate, the AF / release cells, and counters of changes. FIRMWARE shows "
                  "BODY 2.6 (the stage 0 canary, unchanged). research_notes/E-P1 lens ring/. sha256 of the build: {sha}"),
    "ringprobe2": ("E-P1 1.4, 2.7 stage P2 of issue #117 (fallback D1): e-p1-v27-ringprobe plus the stock ring-on lens command. In A or S "
                   "with S-AF (not +MF) in live view it sends 0x6F23D886({256, get(0x8481)}) once per state entry (TakeFcs +6 set first, "
                   "as take_focus_manual does) and {257} when the state is left for P / M with S-AF; MF, S-AF+MF and C-AF stay stock's. "
                   "Same 12-line readout (GT line 5; ON / OFF / ER counters, TakeFcs +5 / +6), now also drawn in MF with PEAKING set. "
                   "FIRMWARE shows BODY 2.6. Probe, not a release; camera-untested. research_notes/E-P1 lens ring/. sha256 of the build: {sha}"),
    "ringprobe3": ("E-P1 1.4, 2.7 stage P3 of issue #117 (R1, probe P-a): e-p1-v27-ringprobe2 with another mf_flg byte (packet byte 22) in the "
                   "ring-on command, chosen by mode: A sends get(0x8481)+2, S sends 0x80, M sends 0xFF, P sends no ring-on (ring off); S-AF only, MF, "
                   "S-AF+MF and C-AF stay stock's. A change of mode sends ring-off, then ring-on with the new byte; TakeFcs +6 is set after the ring-on "
                   "returns; the command goes out on the 12th pass of a settled state. 15-line readout: ringprobe2's with SV (the byte sent) for JS, "
                   "the lens ID 0x601E9B52, byte 0x601E75C4 and the lens record words +8 .. +28. FIRMWARE shows BODY 2.6. Probe, not a release; "
                   "camera-untested. research_notes/E-P1 lens ring/ section 9. sha256 of the build: {sha}"),
    "ringprobe5": ("E-P1 1.4, 2.7 stage P5 of issue #117 (E-P5 ring counter, section 14): NO ring-on (this build never sends the stock ring-on / ring-off lens command). "
                   "Only a lens that advertises private functions the way the E-P5 checks it (lens ID >= 0x110A, info bytes 00 00), with lens link flag 0 up, is asked (ringprobe5 waited for flag 1, which is 0 on the owner's camera, and sent nothing; this is 5b): once per "
                   "power-on, in live view with AF idle after 12 settled passes, it queues the E-P5's private-status ask (type 5, mode 0x50) through the lens queue and "
                   "shows the raw reply words and the received length; only if word 1 bit 0 was received set it polls mode 0x51 every ~2 s, until a poll fails, and shows "
                   "the ring count from the reply tail. 24 bytes of the lens task's reply dispatcher (0x6F1D8B91, dead in stock) are replaced by a call that copies the "
                   "reply words. 12-row readout with the gate cells. FIRMWARE shows BODY 2.6. Probe, not a release; camera-untested. "
                   "research_notes/E-P1 lens ring/ section 14. sha256 of the build: {sha}"),
}


def spec_text(s0: dict, ops: list[dict], sha: str, variant: str = "ringprobe") -> dict:
    v = VARIANTS[variant]
    spec = {"name": v["name"], "description": DESCRIPTIONS[variant].replace("{sha}", sha), "stock": s0["stock"], "stock_sha256": s0["stock_sha256"]}
    if v["pin"]:
        spec["sha256"] = sha
    return spec | {"ops": ops}


def main(scratch: Path, out: Path, variant: str = "ringprobe") -> str:
    v = VARIANTS[variant]
    beta = variant in ("ringprobe27", "ringprobe28", "ringprobe29")
    base = json.loads((ROOT / (BETA_SPEC if beta else S0_SPEC)).read_text())
    stock = (ROOT / "firmware" / base["stock"]).read_bytes()
    assert hashlib.sha256(stock).hexdigest() == base["stock_sha256"]
    sc = unpack(stock)[0][0].code
    new = elf_ops.to_ops(link(scratch, variant).read_bytes(), sc)
    ops = beta_ops(base, new) if beta else merge_ops(base, new, extra=v.get("extra", ()))
    others = {p.name: json.loads(p.read_text())["ops"] for p in sorted((ROOT / "builds").glob("*.json")) if p.stem != v["name"]}
    check_places(ops, others)
    check_digit(ops, base)
    reference = base if beta else json.loads((ROOT / "builds/e-p1-v25.json").read_text())
    original = make.apply(stock, reference["ops"])[0]
    if beta:
        assert hashlib.sha256(original).hexdigest() == BETA_SHA
    check_unreferenced(unpack(original)[0][0].code)
    patched, edits = make.apply(stock, ops)
    assert make.verify(stock, patched, edits) == []
    sha = hashlib.sha256(patched).hexdigest()
    out.write_text(json.dumps(spec_text(base, ops, sha, variant), indent=1) + "\n")
    label = "(2.7 beta 1)" if beta else "(stage 0) - 0"
    print(f"ops: {len(base['ops'])} {label} + {len(ops) - len(base['ops'])} new = {len(ops)}; {len(edits)} stock bytes changed; sha256 {sha}")
    return sha


if __name__ == "__main__":
    name = sys.argv[3] if len(sys.argv) > 3 else "ringprobe"
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / f"builds/{VARIANTS[name]['name']}.json", name)
