"""BODY 1.J: single-row Picture Mode transition and LCD bus readback."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controls_revision
from build_overlay import E085, HERE, PREFIX, ROOT, TICK, apply, check_ranges, link, unpack, verify
from build_v27 import checked, strip

SELECTOR = 0x6EA6CD00
SITE = 0x6F0703EF
PIN = "464bbe790afae09b84916eeb2963107163f8d9a4413c6d44fbf4de3f1b080ac0"


def transition():
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        raw = Path(tmp) / "selector.bin"
        run([PREFIX + "gcc", "-nostdlib",
             f"-Wl,--no-relax,-Ttext={SELECTOR:#x},--defsym,pending=0x6ea6cbb1,"
             f"--defsym,AVAILABLE=0x6eb87f8a,--defsym,resume={SITE + 6:#x},--oformat=binary,-e,selector",
             HERE / "selector.S", "-o", raw], check=True)
        return raw.read_bytes()


def revise(main, ops):
    edits = {int(o["offset"], 16) + E085: o for o in ops if not o["block"]}
    buttons = bytes.fromhex(edits[0x6EA6CA00]["new"])
    if sha256(buttons).hexdigest() != "6bf063c7ea8d2182c190104969e694ca25a831f9aceb1723fcf8f9c7fd362dd1":
        raise ValueError("unexpected Fn pending byte or dispatch")
    if bytes.fromhex(edits[TICK]["new"]) != link(marks=True, live=True):
        raise ValueError("expected the 1.H overlay")
    marks = link(marks=True, live=True, bus=True)
    code = transition()
    if sha256(code).hexdigest() != "30d32fb099d239362c17ee7fb59de5591c3066c7cc678b8327626388cda10c83":
        raise ValueError("unexpected selector transition")
    if sha256(marks).hexdigest() != "fa1bb66e4cd81ba95ed56b90eb1e7720598a40e9f2d51348f503da7befa5fb45":
        raise ValueError("unexpected LCD overlay")
    ops[ops.index(edits[TICK])] = checked(main, TICK, b"\xff" * len(marks), marks,
                                          "Match LCD bus and CPU addresses for live video and private planes")
    ops.extend([
        checked(main, SELECTOR, b"\xff" * len(code), code, "Fn Picture Mode uses the flash transition"),
        checked(main, SITE, bytes.fromhex("f8b8263ef1e1"), strip.jmp32(SITE, SELECTOR) + b"\xcb",
                "Select the background for event 0x1006"),
    ])
    check_ranges(ops)


def build():
    spec = controls_revision.build()
    stock = (ROOT / "firmware" / spec["stock"]).read_bytes()
    ops = spec["ops"]
    revise(unpack(stock)[0][0].code, ops)
    ops[8].update(new="%X.J\0".encode("utf-16le").hex(), note="Display BODY 1.J in Setup > Firmware")
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    if sha256(image).hexdigest() != PIN:
        raise ValueError("BODY 1.J differs from the display trial")
    spec.update(name="e-p3-v27-controls-display", sha256=PIN,
                description="#201: E-P3 Group 2, BODY 1.J. Flash selector background for Picture Mode "
                            "and LCD address handling for shooting aids. No LUT reader.")
    return spec


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
