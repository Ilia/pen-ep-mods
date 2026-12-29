"""Replay E-P5 stills, optionally with both shortcuts. Not the full 2.7 gate."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
NODE = ROOT / "build/node/bin/node"
STOCK = ROOT / "firmware/OLY_E_108_1800_0000_0000.BIN"
STOCK_SHA256 = "cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd"
IMAGES = "FILM TONE SOFT BLEND PREVIEW DRIVE ASPECT DESCRIPTION STILLS".split()
BUTTON_IMAGES = ["PICKER", "ACTIONS", "SELECTOR"]

# Node counts a file with no matching tests as a pass. Require each
# intended replay by name, including the unmodified firmware controls.
GROUPS = {
    "update": ("boot", [
        "held OK checks every block before writing and restores all four from the card",
        "stock installs the candidate, rollback restores stock and damage prevents writes",
    ]),
    "routines": ("full-frame films tones soft-focus blend film-cadence film-drive film-preview", [
        "stock Soft Focus weights for single and composite inputs",
        "only single ART 2 live and still inputs use PRO-MIST weights",
        "stock MOV interval and skip decisions across ART effects",
        "film tables preserve MOV intervals and skip decisions",
        "native Drive availability and maps for all 55 rules and fallback",
        "both sequential speeds map to single only for film looks",
        "stock preview interval, optional effect and rounding",
        "reduce only the three default film preview intervals",
        "native colour controls agree with the stock shot record",
        "six E-P1 curves, stock neighbours and native colour controls",
        "both full-frame writers retain stock crops and honour the override",
        "both full-frame writers centre all nine packed crops",
        "stock Soft Focus switches, pass-four dispatch and complementary weights",
        "film tables preserve the native Soft Focus path",
        "native RGB pointers and samples for 256 modes, eight columns and bypass",
        "only four film modes use the new Natural RGB route",
    ]),
    "panels": ("film-display film-panels aspects", [
        "stock DISPLAY cadence on Natural and ART 1–8",
        "six smooth film previews and stock Natural, ART 7 and ART 8",
        "six English film names in Live Control and the Picture Mode list",
        "MENU, shooting and Live Control show the selected ratio across flash-only restart",
    ]),
    "crops": ("shutter", [
        "only a complete live pair queued at this VSync can defer a MOV wake",
        "MakerNote directory includes its final pointer and requires a unique tag",
        "six stock shots without a menu visit preserve earlier files and resume live view",
        "five native aspects and wrap match live origins, review areas and saved EXIF",
        "nine packed choices and wrap preserve earlier files, live view and MakerNotes",
        "Live Control commits 5:4 to the file and MENU cancellation preserves it",
    ]),
    "shots": ("description film-shot", [
        "stock Natural and ART 1–8 keep the default description",
        "only six recorded films get JPEG descriptions",
        "stock ART 2 preview, still blend and recording",
        "fast PRO-MIST before and after a native exposure",
        "Drive 1 then film, stock selection and one restricted exposure",
        "Drive 11 then film, stock selection and one restricted exposure",
        "film then Drive, stock selection and one restricted exposure",
    ]),
    "raw": ("recording raw-result raw-capture", [
        "paired recording needs both writers and an uninterrupted review pause",
        "RAW encoder accepts exact capacity, rejects overflow and gives error priority",
        "RAW buffers require disjoint DRAM and the corresponding hardware setup",
        "encoder error 35344 still produces a capacity-sized ORF, rejected as a successful shot",
        "Natural RAW and eight ART pairs preserve stock descriptions and earlier files",
        "RAW and JPEG agree on six film names and preserve both neighbours",
    ]),
    "banks": ("banks", [
        "reject a truncated MODE or oversized EEROM snapshot before copying it",
        "stock restores ART 5 and portrait framing from flash alone",
        "restored ART 5 and 65:24 precede the first shot on both paths",
    ]),
}

BUTTONS = ("fn-picker fn-dispatch fn-row fn-default fn-assign fn-selector", [
    "stock button rules and labels exclude both shortcuts",
    "two new button choices preserve the Movie picker and forced assignments",
    "native direct actions include Aspect but omit Picture Mode",
    "only idle P/A/S/M Fn and Magnify open the two direct actions",
    "stock direct GUI mode 10 always selects Image Aspect",
    "direct GUI chooses the assigned row only for Fn and Magnify",
    "stock Fn, Magnify and OK open three distinct panels",
    "unchanged button assignments retain their stock panels",
    "Fn Picture Mode and Magnify Image Aspect persist independently",
    "Fn Image Aspect and Magnify Picture Mode persist independently",
    "Fn reopens Picture Mode after flash restore, Aspect and ART 2 capture",
    "Magnify reopens Picture Mode after flash restore, Aspect and ART 2 capture",
])


def verify(report, names):
    n = len(names)
    passed = re.findall(r"^ok ([0-9]+) - (.+)$", report, re.M)
    summary = re.findall(r"^(?:1\.\.|# (?:tests|suites|pass|fail|cancelled|skipped|todo) |not ok |Bail out!).*$",
                         report, re.M)
    expected = [f"1..{n}", f"# tests {n}", "# suites 0", f"# pass {n}",
                "# fail 0", "# cancelled 0", "# skipped 0", "# todo 0"]
    if (not n or len(set(names)) != n or summary != expected
            or [i for i, _ in passed] != list(map(str, range(1, n + 1)))
            or sorted(name for _, name in passed) != sorted(names)):
        raise ValueError("incomplete E108 TAP report or unexpected replay")


def packed_env(image):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("E108_", "E085_", "E126_", "E101_"))
           and k not in {"NODE_OPTIONS", "OM_EMU_MODEL"}}
    env.update({f"E108_{name}_IMAGE": str(image) for name in IMAGES})
    return env


def replay(image, *, shortcuts=False):
    if sha256(STOCK.read_bytes()).hexdigest() != STOCK_SHA256:
        raise ValueError("unexpected E108 stock image")
    digest = sha256(image.read_bytes()).hexdigest()
    env = packed_env(image)
    groups = GROUPS.copy()
    if shortcuts:
        env.update({f"E108_{name}_IMAGE": str(image) for name in BUTTON_IMAGES})
        groups["buttons"] = BUTTONS
    for group, (files, titles) in groups.items():
        names = [f"E108: {title}" for title in titles]
        pattern = "|".join(map(re.escape, names))
        command = [NODE, "--test", "--test-concurrency=1", "--test-reporter=tap", f"--test-name-pattern=^({pattern})$",
                   *(ROOT / f"emulator/e108/{file}.test.mjs" for file in files.split())]
        result = subprocess.run(command, cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE, timeout=1800)
        print(result.stdout, end="", flush=True)
        result.check_returncode()
        verify(result.stdout, names)
        if sha256(image.read_bytes()).hexdigest() != digest:
            raise ValueError(f"E108 image changed during {group}")
    print(f"E108 {'stills and shortcuts' if shortcuts else 'stills'} replays passed: {digest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--shortcuts", action="store_true", help="also require Fn and Magnify replays")
    args = parser.parse_args()
    replay(args.image.resolve(strict=True), shortcuts=args.shortcuts)
