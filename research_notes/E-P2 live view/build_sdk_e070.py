"""E-P2 (E070 fw 1.3) 2.7, the SDK half (#129 #130 #136 #177): the compositor with the film name, focus meter and battery percentage, the
peaking / zebra marks body and the menu rows, every new feature behind its own row, OFF until the user turns it on.

    python3 -I "research_notes/E-P2 live view/build_sdk_e070.py" <ABSOLUTE scratch dir> [--base=SPEC.json] [--name=NAME] [--digit=N] [--write]

1. sdk/build.py compiles sdk/specs/e070-ov.toml (a copy in the scratch dir, adapted to the base):
   - over stock (no --base): the layout's named ops startcall, body_digit and body_major give the start-up call and the FIRMWARE digits;
   - over a base (the patch half, builds/e-p2-v27-classic.json): the ops the base already has are not asked for again; the base's own
     start-up stub (0x6F1B1A00) and, if it has one, its film-only live-view hook (area_filmhook: 0x6F559FF4 and its return 0x6F1B1F20) are
     replaced, as the E-P1 recipe replaces fnar's; with the look loader in the base (0x6F1B300C) the chain calls it as SD_BODY (#127 0.7).
2. The marks body: research_notes/E-P1 screen aids/src/sa.S with E070 and HOLES, at 0x6F354600 (#129 section 5).
3. The menu rows: rows_e070.py (#136 6.1), with BATTERY % OFF / ON / RAW (diag.c).
Checks: everything sdk/build.py checks, the body op's place, and make.apply + make.verify over the whole result (rows_e070.build).
Writes <scratch>/<NAME>.json; --write also writes builds/<NAME>.json, never with a sha256 (a pin means camera-tested).
"""
import json, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "tools/make.py").exists())
for d in (str(HERE), str(ROOT / "tools"), str(ROOT / "sdk"), str(ROOT / "research_notes/E-P1 overlay toggles")):
    sys.path.insert(0, d)
import build as sdk_build, elf_ops, rows_e070          # noqa: E402
from oe import unpack                                  # noqa: E402

B = rows_e070.B
RECIPE = ROOT / "sdk/specs/e070-ov.toml"
STARTUP, LVHOOK, FILM_TAIL, SD_BODY = 0x6F1B1A00, 0x6F559FF4, 0x6F1B1F20, 0x6F1B300C
MARKS = (0x6F354600, 0x800)                            # the marks body's claim (#136 2.8); its state bytes 0xAF354E10-0xAF354E1F
NAME = "e-p2-v27-sdk"
DESCRIPTION = ("E-P2 1.3, the SDK half of E-P2 2.7 (#129 #130 #136 #177, owner's plan A 2026-12-25), over {base}: the E-P1 2.7 overlays on the "
               "E-P2. Focus peaking with colour and PEAKING LVL, exposure zebra, the film name, the focus meter and the battery percentage, each "
               "with its own menu row, all OFF until turned on: PEAKING, PEAKING LVL, ZEBRA, FOCUS METER in Custom Menu A; FILM NAME, BATTERY % "
               "(OFF / ON / RAW) last in Custom Menu D; SLOW LIMIT moved to Custom Menu E as MIN SHUTTER. The battery percentage takes the place of "
               "the stock battery icon, whose two drawing paths are hooked (0x6F48F824, 0x6F3A825C) and which stays outside BATTERY % ON and in the "
               "warning band. BATTERY % RAW shows the readings of the dropped probe (battery A/D, outputs, guard bytes) instead. The picture-only "
               "INFO style hides all of it, Live Control the widgets. BODY 2.{digit}. Not camera-tested. "
               "docs/specs/issue-136-e-p2-sdk-port.md, research_notes/E-P2 live view/build_sdk_e070.py.")


class Refuse(Exception):
    """The base or a part does not fit: nothing is written."""


def ops_at(ops: list[dict], addr: int) -> list[dict]:
    """The base's block-0 ops that start at `addr`."""
    return [o for o in ops if o["block"] == 0 and int(o["offset"], 16) == addr - B]


def adapt(text: str, base: Path | None, ops: list[dict]) -> str:
    """sdk/specs/e070-ov.toml for this base: base, replaced, the named ops it still needs, SD_BODY."""
    lay = sdk_build.bodies.load("e070").layout()
    names, replaced = [], []
    for n in ("startcall", "body_digit", "body_major"):
        o = lay["op"][n]
        have = ops_at(ops, o["addr"])
        if not have:
            names.append(n)
        elif have[0]["new"].lower() != o["new"]:
            raise Refuse(f"the base writes {have[0]['new']} at {o['addr']:#x}, op {n} wants {o['new']}")
    for at in (STARTUP, LVHOOK):
        replaced += [int(o["offset"], 16) for o in ops_at(ops, at)]
    hook = ops_at(ops, LVHOOK)
    if hook:                                              # area_filmhook: its loader trampoline's return goes too
        replaced += [int(o["offset"], 16) for o in ops_at(ops, FILM_TAIL)]
    film = any(o["block"] == 0 and int(o["offset"], 16) <= SD_BODY - B < int(o["offset"], 16) + len(o.get("new", "")) // 2 for o in ops)
    if hook and not film:
        raise Refuse("the base hooks live view at 0x6F559FF4 but has no look loader at 0x6F1B300C")
    if not re.search(r'^ops = \["startcall", "body_digit", "body_major"\]$', text, re.M) or "[link.sym]\n" not in text:
        raise Refuse(f"{RECIPE.name} is not the recipe this builder adapts")
    text = re.sub(r"^ops = .*$", "ops = [" + ", ".join(f'"{n}"' for n in names) + "]", text, count=1, flags=re.M)
    if base is not None:
        text = text.replace("\nops = ", f'\nbase = "{base}"\nreplaced = [{", ".join(hex(r) for r in replaced)}]\nops = ', 1)
    if film:
        text = text.replace("[link.sym]\n", f"[link.sym]\nSD_BODY = {SD_BODY:#x}\n", 1)
    return text


def marks_body(out: Path, stock0: bytes) -> dict:
    """sa.S for the E-P2 (E070, HOLES), linked by sa_e070.ld, as one op over the 0xFF run at 0x6F354600."""
    src, tb = ROOT / "research_notes/E-P1 screen aids/src", ROOT / "build/toolchain/bin/mn10300-elf-"
    subprocess.run([f"{tb}as", "--defsym", "E070=1", "--defsym", "HOLES=1", src / "sa.S", "-o", out / "sa_e070.o"], check=True)
    subprocess.run([f"{tb}ld", "-T", src / "sa_e070.ld", "-o", out / "sa_e070.elf", out / "sa_e070.o"], check=True)
    new = elf_ops.to_ops((out / "sa_e070.elf").read_bytes(), stock0, B)
    if len(new) != 1 or int(new[0]["offset"], 16) != MARKS[0] - B or len(new[0]["new"]) // 2 > MARKS[1] or set(new[0]["expect"]) != {"f"}:
        raise Refuse("the marks body must be one op over 0xFF at 0x6F354600, at most 0x800 bytes")
    return dict(new[0], note="#129 #130: sa_body for the E-P2 (sa.S, E070, HOLES): peaking 4, zebra 6, the widgets' cells and the crop edges left out")


def build(out: Path, base: Path | None = None, name: str = NAME, digit: int = 6) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    base_ops = json.loads(base.read_text())["ops"] if base else []
    recipe = out / "e070-ov.toml"
    recipe.write_text(adapt(RECIPE.read_text(), base, base_ops))
    rep = sdk_build.build(recipe, out, digit=digit)
    ov = json.loads((out / "e-p2-v27-ovbase.json").read_text())
    stock = (ROOT / "firmware" / rows_e070.STOCK).read_bytes()
    ops = ov["ops"] + [marks_body(out, unpack(stock)[0][0].code)]
    img, ops, sha = rows_e070.build(out, ops)
    spec = {"name": name, "description": DESCRIPTION.format(base=base.name if base else "stock", digit=digit), "stock": rows_e070.STOCK,
            "stock_sha256": rows_e070.STOCK_SHA, "ops": ops}
    (out / f"{name}.json").write_text(json.dumps(spec, indent=1) + "\n")
    return {"spec": spec, "sha256": sha, "ops": len(ops), "sdk": rep, "arena": img.arena}


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    opt = {a.split("=")[0]: a.split("=", 1)[1] for a in argv if a.startswith("--") and "=" in a}
    if not args:
        print(__doc__)
        return 2
    try:
        r = build(Path(args[0]), Path(opt["--base"]).resolve() if "--base" in opt else None, opt.get("--name", NAME), int(opt.get("--digit", "6")))
    except (Refuse, sdk_build.Refuse) as e:
        print(f"refusing: {e}")
        return 1
    text = json.dumps(r["spec"], indent=1) + "\n"
    if "--write" in argv:
        (ROOT / "builds" / f"{r['spec']['name']}.json").write_text(text)
    print(f"{r['spec']['name']}: {r['ops']} ops, .text {dict(r['sdk']['new']).get(next(n for n, _ in r['sdk']['new'] if n.startswith('.text')))} B, "
          f"arena used to {r['arena']:#x}, sha256 {r['sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
