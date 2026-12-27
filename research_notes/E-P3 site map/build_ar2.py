"""Build the E085 nine-choice Live Control and shooting display over BODY 1.F."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent / "E-P3 button functions"), str(ROOT / "tools")]
import build_fn
import strip
from fetch import BODIES
from make import apply, verify


def combine(base):
    if sha256(base).hexdigest() != "6b936cc0d85ed97bb8a1bf75d8b25eb02328f6986304252dea95fa8701f1a777":
        raise ValueError("expected the reviewed BODY 1.F spec")
    ops = json.loads(base)["ops"]
    ops[8].update(new="%X.W\0".encode("utf-16le").hex(), note="BODY 1.W in the extended reset copy")
    actions = build_fn.assemble(refresh=True)
    if sha256(actions).hexdigest() != "15a796e485d73444fe8b93d764f59175577cd3cd9255d2ffd270ace3fa45b29d":
        raise ValueError("unexpected Fn display code")
    ops[-2] = build_fn.picker.replacement(0x6EA6CA00, None, actions, "Fn actions with shooting icon refresh")
    strip.extend(ops, strip.assemble())
    build_fn.check_ranges(ops)
    return ops


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    ops = combine((ROOT / "builds/e-p3-v27-fn1.json").read_bytes())
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    return dict(name="e-p3-v27-ar2", stock=name, stock_sha256=digest,
                description="#145 E-P3 2.7 development build, BODY 1.W. Nine Live Control and shooting icons "
                            "over #144 BODY 1.F. Emulator only: extended reset unverified on camera.",
                ops=ops)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
