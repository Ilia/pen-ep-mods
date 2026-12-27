"""E108 BODY 1.L: exercise aspects, films, Drive and file descriptions together."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
SOURCES = {
    "aspects": "122f873f319c4f00b16573ef061ee7df1b0dd418b3446bb5f6faecf7dc11c159",
    "drive": "4ec3669b9351b36ccbefbe146a5287a30e5f6b60692f4970458449d6dc751c7a",
    "description": "be3934302c6ccd9e27406274e54b78522f57c0f47c79dc058903ee8e1341f23f",
}


def source(directory, name):
    raw = (directory / f"e-p5-v27-{name}.json").read_bytes()
    if sha256(raw).hexdigest() != SOURCES[name]:
        raise ValueError(f"unreviewed E108 {name} spec")
    return json.loads(raw)


def check_ranges(ops):
    destinations, sources = set(), set()
    for op in ops:
        block, pos = op["block"], int(op["offset"], 16)
        for part in op.get("parts", [{"hex": op.get("new")}]):
            if "copy" in part:
                length = part["length"]
                src = int(part["copy"], 16)
                sources.update((part.get("source_block", block), src + i) for i in range(length))
            else:
                length = len(bytes.fromhex(part["hex"]))
            span = {(block, pos + i) for i in range(length)}
            if span & destinations:
                raise ValueError("overlapping E108 destinations")
            destinations.update(span)
            pos += length
    if sources & destinations:
        raise ValueError("modified E108 copy source")


def spec(directory):
    result = source(directory, "aspects")
    # The reviewed specs all begin with the BODY string and its format
    # pointer. Keep that pair once, with a distinct integration marker.
    for name in ("drive", "description"):
        result["ops"].extend(source(directory, name)["ops"][2:])
    check_ranges(result["ops"])
    result["ops"][0].update(new="1.L\0".encode("utf-16le").hex(), note="BODY 1.L")
    result.update(name="e-p5-v27-stills",
                  description="#181: E-P5 BODY 1.L, aspects + films + Drive + recorded names. Emulator only.")
    return result


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(spec(ROOT / "builds"), indent=2) + "\n")
