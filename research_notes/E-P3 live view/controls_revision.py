"""Changes for the next E085 controls trial. Keep BODY 1.G reproducible."""
from hashlib import sha256

from build_v27 import build_fn
from row_popup import LABELS, NAMES, label_data
from build_overlay import E085, TICK, check_ranges, link

ROWS = ("Battery %", "Focus meter", "Film name", "Peaking", "Peaking level", "Zebra")


def revise(ops):
    edits = {(o["block"], int(o["offset"], 16)): o for o in ops}
    buttons = edits[0, 0x6EA6CA00 - E085]
    overlay = edits[0, TICK - E085]
    names = edits[0, LABELS - E085]
    speed = edits[1, 0x58FE28]
    if names["new"] != label_data(NAMES).hex():
        raise ValueError("unexpected overlay labels")
    if speed["new"] != "MIN SHUTTER".encode("utf-16le").ljust(36, b"\0").hex():
        raise ValueError("unexpected shutter label")
    if sha256(bytes.fromhex(buttons["new"])).hexdigest() != "82e8c7319a961c36d5fcf778fa5e14a1f445ee77a5c2d1531ece9dd7e4e43102":
        raise ValueError("unexpected Fn callback")
    if sha256(bytes.fromhex(overlay["new"])).hexdigest() != "4355a7b29532bea9fcd40b590f5c42e438eb744801825cea80e6b32d6f2b6a69":
        raise ValueError("unexpected marks overlay")
    actions = build_fn.assemble(refresh=True, direct=True, live=True)
    if sha256(actions).hexdigest() != "6bf063c7ea8d2182c190104969e694ca25a831f9aceb1723fcf8f9c7fd362dd1":
        raise ValueError("unexpected cold-start code")
    marks = link(marks=True, live=True)
    if sha256(marks).hexdigest() != "6b05f6e1fd1e666f9945c26a84cdcebfc17fc887d7665a86360b567c9410733e":
        raise ValueError("unexpected live overlay")
    buttons.update(new=actions.hex(), note="Fn shortcuts with active program before the first dial sample")
    overlay.update(new=marks.hex(), expect_sha256=sha256(b"\xff" * len(marks)).hexdigest(),
                   note="Allow live HSSC for shooting aids and preserve AF priority")
    names["new"] = label_data(ROWS + NAMES[6:]).hex()
    speed.update(new="Min shutter".encode("utf-16le").ljust(36, b"\0").hex(), note="English 136: Min shutter")
    check_ranges(ops)
