"""E-P1 #89 menu contract: the three builds (docs/specs/issue-89-menu-contract.md section 6), on builds/e-p1-v26-sa-both2.json (never modified).

    python3 -I "research_notes/E-P1 menu contract/build_menu.py" <scratch-dir> [--write]

Writes <scratch>/e-p1-v26-{menu0,menu1,menu}.json (full op lists = the base ops, rewritten where a #89 write lands in one, + new ops) after
checking each with tools/make.py apply + verify and re-reading the result. --write also writes the pinned specs to builds/ (sha256 after stock_sha256).
  menu0  stage 0: element table relocated (5,120 slots), seg A copy end raised, element 4708 canary
  menu1  + stage 1: op-52 and item tables relocated, demo row (PEAKING LVL moved A -> F, new element 4780)
  menu   + stage 2: #76 SLOW LIMIT moved F -> E, label MIN SHUTTER
Features are declarative: features/*.json (stage, clone / move / text), applied through menu.py.
"""
import hashlib, json, re, struct, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import menu
from menu import ROOT
sys.path.insert(0, str(ROOT / "tools"))
import make
from oe import unpack

BASE_SPEC = "e-p1-v26-sa-both2"
STOCK = "OLY_E_068_1402_0000_0000.BIN"
BUILDS = {"e-p1-v26-menu0": 0, "e-p1-v26-menu1": 1, "e-p1-v26-menu": 2}
DESCRIPTIONS = {
    0: "E-P1 2.7 #89 stage 0 on sa-both2: the element pointer table moves to 0x6F4C9000 (5,120 slots), the seg A copy end is raised to 0x6F4D0000, and the "
       "PEAKING row is element 4708 (an exact clone). Nothing changes on screen unless the new table fails. research_notes/E-P1 menu contract/.",
    1: "E-P1 2.7 #89 stage 1 on menu0: the op-52 and item tables move to the seg A tail, and the PEAKING LVL row moves from Custom A to the end of Custom F "
       "with a new row element (4780). No new setting. research_notes/E-P1 menu contract/.",
    2: "E-P1 2.7 #89 stage 2 on menu1: #76 SLOW LIMIT moves from Custom F to the end of Custom E (11 rows), label MIN SHUTTER. research_notes/E-P1 menu contract/.",
}


def features() -> list[dict]:
    return sorted((json.loads(p.read_text()) for p in (HERE / "features").glob("*.json")), key=lambda f: (f["stage"], f["name"]))


def readme_rows(text: str | None = None) -> list[tuple[str, list[tuple[int, int]]]]:
    """(row text, [(lo, hi)]) of the 'Claimed free space' table of docs/specs/README.md (hi exclusive, 0xAF aliased to 0x6F)."""
    text = (ROOT / "docs/specs/README.md").read_text() if text is None else text
    rows = []
    for line in text[text.index("## Claimed free space"):].splitlines():
        if line.startswith("|") and "0x" in line:
            rs = [(int(m[1], 16) & 0x0FFFFFFF | 0x60000000, (int(m[2], 16) & 0x0FFFFFFF | 0x60000000) + 1)
                  for m in re.finditer(r"0x([0-9A-Fa-f]{8})-0x([0-9A-Fa-f]{8})", line)]
            rows.append((line, rs))
    return rows


def check_claims(rows=None) -> None:
    """T8: nobody but #89 (and its probe, a test build inside the claim) has a range that overlaps 0x6F4C9000-0x6F4CFFFF."""
    for line, rs in (readme_rows() if rows is None else rows):
        if "#89" in line:
            continue
        for lo, hi in rs:
            assert hi <= menu.CLAIM[0] or lo >= menu.CLAIM[1], f"claimed range 0x{lo:08X}-0x{hi - 1:08X} overlaps the #89 claim: {line[:100]}"


def apply_feature(img: menu.Image, f: dict) -> None:
    for c in f.get("clone", []):
        menu.clone_element(img, f["owner"], c["src"], c["dst"])
        menu.set_pair(img, c["pair"], c["dst"])
    for m in f.get("move", []):
        menu.move_item(img, m["item"], m["from"], m["to"])
    for t in f.get("text", []):
        menu.rename_text(img, t["id"], t["text"])


def image(base_ops: list[dict], stock: bytes) -> menu.Image:
    patched, _ = make.apply(stock, base_ops)
    pb, sb = unpack(patched)[0], unpack(stock)[0]
    return menu.Image(pb[0].code, pb[1].code, sb[0].code, sb[1].code)


def build_one(base: dict, stock: bytes, stage: int) -> tuple[menu.Image, list[dict]]:
    img = image(base["ops"], stock)
    menu.relocate_elements(img)
    menu.raise_seg_a_end(img)
    fs = features()
    for f in (f for f in fs if f["stage"] == 0):
        apply_feature(img, f)
    if stage >= 1:
        menu.relocate_tables(img)
    for s in range(1, stage + 1):
        for f in (f for f in fs if f["stage"] == s):
            apply_feature(img, f)
    return img, menu.merge_ops(base["ops"], img)


def main(out: Path, write: bool) -> dict:
    """Build the three specs into `out` (and builds/ with `write`); returns {name: (Image, ops, sha256)}."""
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    base = json.loads((ROOT / f"builds/{BASE_SPEC}.json").read_text())
    stock = (ROOT / "firmware" / STOCK).read_bytes()
    assert hashlib.sha256(stock).hexdigest() == base["stock_sha256"]
    check_claims()
    for name, stage in BUILDS.items():
        img, ops = build_one(base, stock, stage)
        patched, edits = make.apply(stock, ops)
        bad = make.verify(stock, patched, edits)
        assert not bad, bad
        pb = unpack(patched)[0]
        assert bytes(pb[0].code) == bytes(img.c[0]) and bytes(pb[1].code) == bytes(img.c[1]), "the ops do not reproduce the edited image"
        spec = {"name": name, "description": DESCRIPTIONS[stage], "stock": base["stock"], "stock_sha256": base["stock_sha256"], "ops": ops}
        digest = hashlib.sha256(patched).hexdigest()
        (out / f"{name}.json").write_text(json.dumps(spec, indent=1) + "\n")
        if write:
            pinned = {**{k: spec[k] for k in ("name", "description", "stock", "stock_sha256")}, "sha256": digest, "ops": ops}
            (ROOT / f"builds/{name}.json").write_text(json.dumps(pinned, indent=1) + "\n")
        res[name] = (img, ops, digest)
        print(f"{name}: {len(ops)} ops ({len(base['ops'])} base, {sum('#89' in o['note'] for o in ops[:len(base['ops'])])} rewritten, "
              f"{len(ops) - len(base['ops'])} new), sites {sorted(img.sites)}, sha256 {digest}")
    return res


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(Path(a[0]), "--write" in sys.argv)
