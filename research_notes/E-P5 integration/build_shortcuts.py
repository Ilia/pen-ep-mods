"""E108 1.Q: run both button assignments against the reviewed stills image."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_stills import ROOT, check_ranges

PARENTS = {
    "stills": "57c96863d24605a04dcc23c5d0dfdc5f8fff22929bc12d3853a7378d3db9024d",
    "selector": "89326ff3cea62426841fe865f32d15e1a943a4a65a6150405c69d52d093a4836",
}


def source(directory, name):
    raw = (directory / f"e-p5-v27-{name}.json").read_bytes()
    if sha256(raw).hexdigest() != PARENTS[name]:
        raise ValueError(f"unreviewed E108 {name} spec")
    return json.loads(raw)


def spec(directory):
    result = source(directory, "stills")
    # Both verified inputs begin with the same BODY string destination
    # and the same format pointer. Take that pair only from 1.L.
    ops = result["ops"]
    ops.extend(source(directory, "selector")["ops"][2:])
    check_ranges(ops)
    ops[0].update(new="1.Q\0".encode("utf-16le").hex(), note="BODY 1.Q")
    result.update(name="e-p5-v27-shortcuts",
                  description="#181: E-P5 BODY 1.Q, stills with Fn and Magnify selectors. Emulator only.")
    return result


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(spec(ROOT / "builds"), indent=2) + "\n")
