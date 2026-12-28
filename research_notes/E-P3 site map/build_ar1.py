"""Combine the E-P3 stabiliser port with the nine-choice Image Aspect menu."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools")]
import aspect_ops
from e3map import body, block1
from fetch import BODIES
from make import apply, verify


def guarded(op):
    """Keep the decoded camera data out of long stock guards."""
    item = {k: v for k, v in op.items() if k not in ("address", "part")}
    if len(item["expect"]) > 32:
        item["expect_sha256"] = hashlib.sha256(bytes.fromhex(item.pop("expect"))).hexdigest()
    return item


def combine(base, aspects):
    # Replace the standalone build's two display edits. Reading the BODY
    # format now depends on the extra pages having been loaded at reset.
    if hashlib.sha256(json.dumps(base["ops"], sort_keys=True).encode()).hexdigest() != \
            "9fce1d88cf97bc9abe894e6d12c7ff482eab8ff4c88416e1170b6991f8aa1599":
        raise ValueError("expected the reviewed stabiliser operations")
    ops = base["ops"][2:] + [
        dict(block=0, offset="0x4ea", expect="fccd74c9a66e", new="fccd0000a86e",
             note="Extend the segment 1 reset copy to 0x6EA80000"),
        dict(block=0, offset="0x47dbe0", expect="ff" * 10, new="%X.A\0".encode("utf-16le").hex(),
             note="BODY 1.A marker in the extended reset copy"),
        dict(block=0, offset="0xa56f06", expect="0888186f", new="00f0a76e",
             note="Read the BODY format at 0x6EA7F000"),
    ]
    if len(aspects) != 333:
        raise ValueError("incomplete aspect operation list")
    ops.extend(map(guarded, aspects))
    # Include bytes that happen to keep their stock value. The edit map
    # from make.apply only contains actual changes.
    used = set()
    for op in ops:
        offset = int(op["offset"], 16)
        for i in range(len(bytes.fromhex(op["new"]))):
            key = op["block"], offset + i
            if key in used:
                raise ValueError(f"overlap in block {key[0]} at {key[1]:#x}")
            used.add(key)
    return ops


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if hashlib.sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    base = json.loads((ROOT / "builds/e-p3-v27-ibis.json").read_text())
    # Tables can depend on bytes outside the replacement ranges. Stock
    # guards on the individual operations cannot detect stale source rows.
    main, texts = body("e085"), block1()
    if hashlib.sha256(main.b0).hexdigest() != "cbb40cf70deebd5371cc11e52a011efe4738ab245f18634e4cface57070343de":
        raise ValueError("expected decoded stock E085 block 0")
    if hashlib.sha256(texts).hexdigest() != "2accfc18a91a719216947f74263e14bc7be2d979dca598fbff0e9f4da1159543":
        raise ValueError("expected decoded stock E085 block 1")
    ops = combine(base, aspect_ops.build(main).ops + aspect_ops.texts(texts))
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    return dict(name="e-p3-v27-ar1", stock=name, stock_sha256=digest,
                description="#145 E-P3 2.7 development build, BODY 1.A. Nine Image Aspect choices and "
                            "#139 setting-controlled stabiliser. Emulator only: the extended reset copy "
                            "needs camera verification. Live Control still uses stock aliases.", ops=ops)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
