"""Merge build specs that are all full op lists over one base spec into one new, unpinned spec.

    python3 -I tools/merge_specs.py --base builds/e-p1-v25.json --name e-p1-v26-rc1 --description TEXT \
        [--take builds/e-p1-v26-s0.json] builds/e-p1-v26-rc1.json SPEC SPEC ...

Three-way merge against the base: an op that is verbatim in the base is unchanged; every other op of a spec is its
change. Changes that are identical (ignoring `note`, hex case) are kept once. Refuses (exit 1, lists them) when:
  - two different changes touch overlapping bytes, unless --take SPEC names one of them and its op covers the other
    (the other is dropped);
  - a spec leaves out a base op without replacing it, or changes bytes of a base op it also carries.
A base op that a spec leaves out (replacing it with its own change) is superseded; the other specs only carry it
unchanged. Nothing else is touched;
the input specs are only read. The result has no "sha256" (not pinned); its description lists each part with the
sha256 of what it builds.
"""
import argparse, hashlib, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import make
from oe import ROOT


def canon(op: dict) -> str:
    """Identity of an op: everything but `note`, with the offsets as numbers and the hex in lower case."""
    o = {k: v for k, v in op.items() if k != "note"}
    o["offset"] = int(o["offset"], 16)
    for f in ("expect", "new"):
        if f in o:
            o[f] = o[f].lower()
    if "parts" in o:
        o["parts"] = [{**p, "copy": int(p["copy"], 16)} if "copy" in p else {"hex": p["hex"].lower()} for p in o["parts"]]
    return json.dumps(o, sort_keys=True)


def span(op: dict) -> tuple[int, int, int]:
    """(block, first byte, one past the last) that the op writes."""
    n = len(op["new"]) // 2 if "new" in op else sum(p["length"] if "copy" in p else len(p["hex"]) // 2 for p in op["parts"])
    off = int(op["offset"], 16)
    return op["block"], off, off + n


def touch(a: dict, b: dict) -> bool:
    (ka, sa, ea), (kb, sb, eb) = span(a), span(b)
    return ka == kb and sa < eb and sb < ea


def covers(a: dict, b: dict) -> bool:
    (ka, sa, ea), (kb, sb, eb) = span(a), span(b)
    return ka == kb and sa <= sb and eb <= ea


def where(op: dict) -> str:
    k, s, e = span(op)
    return f"block {k} {s:#x}-{e - 1:#x}"


def merge(base: list[dict], specs: dict[str, list[dict]], take: str | None = None) -> tuple[list[dict], dict]:
    """(ops, report). report: dups (changes seen in more than one spec), superseded (base ops replaced), dropped (changes
    dropped for `take`), conflicts (strings; the merge is only good when empty)."""
    base_keys = {canon(o): o for o in base}
    changes: dict[str, dict] = {}                 # canon -> op, first seen
    owners: dict[str, list[str]] = {}
    for name, ops in specs.items():
        for o in ops:
            if canon(o) not in base_keys:
                changes.setdefault(canon(o), o)
                owners.setdefault(canon(o), []).append(name)
    conflicts, dropped = [], []
    omitted: dict[str, list[str]] = {}            # base op -> specs that leave it out (they replace it)
    for name, ops in specs.items():
        have = {canon(o) for o in ops}
        mine = [o for o in ops if canon(o) not in base_keys]
        for k, b in base_keys.items():
            hit = any(touch(c, b) for c in mine)
            if k not in have:
                omitted.setdefault(k, []).append(name)
                if not hit:
                    conflicts.append(f"{name} drops base op {where(b)} without replacing it")
            elif hit:
                conflicts.append(f"{name} changes bytes of base op {where(b)} that it also carries")
    # two different changes on the same bytes
    keys = list(changes)
    gone: set[str] = set()
    for i, ka in enumerate(keys):
        for kb in keys[i + 1:]:
            a, b = changes[ka], changes[kb]
            if not touch(a, b):
                continue
            for win, lose in ((ka, kb), (kb, ka)):
                if take in owners[win] and take not in owners[lose] and covers(changes[win], changes[lose]):
                    gone.add(lose)
                    dropped.append(f"{where(changes[lose])} ({'+'.join(owners[lose])}) -> {take}'s {where(changes[win])}")
                    break
            else:
                conflicts.append(f"{where(a)} ({'+'.join(owners[ka])}) and {where(b)} ({'+'.join(owners[kb])}) overlap with different bytes")
    superseded = [f"{where(b)} replaced by {'+'.join(omitted[k])}" for k, b in base_keys.items() if k in omitted]
    out = [b for k, b in base_keys.items() if k not in omitted]
    kept = [changes[k] for k in keys if k not in gone]
    dups = [f"{where(changes[k])} in {' + '.join(v)}" for k, v in owners.items() if len(v) > 1]
    return out + kept, {"dups": dups, "superseded": superseded, "dropped": dropped, "conflicts": conflicts}


def built_sha(spec: dict) -> str:
    stock = (ROOT / "firmware" / spec["stock"]).read_bytes()
    return hashlib.sha256(make.apply(stock, spec["ops"])[0]).hexdigest()


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--description", required=True)
    ap.add_argument("--take", help="spec whose op wins where it covers another spec's change")
    ap.add_argument("out")
    ap.add_argument("specs", nargs="+")
    a = ap.parse_args(argv)
    base = json.loads(Path(a.base).read_text())
    loaded = {s["name"]: s for s in (json.loads(Path(p).read_text()) for p in a.specs)}
    if len(loaded) != len(a.specs):
        raise SystemExit("refusing: two specs with the same name")
    for s in loaded.values():
        if (s["stock"], s["stock_sha256"]) != (base["stock"], base["stock_sha256"]):
            raise SystemExit(f"refusing: {s['name']} is not over the base's stock file")
    take = json.loads(Path(a.take).read_text())["name"] if a.take else None
    if take is not None and take not in loaded:
        raise SystemExit("refusing: --take names a spec that is not being merged")
    ops, rep = merge(base["ops"], {n: s["ops"] for n, s in loaded.items()}, take)
    for k in ("dups", "superseded", "dropped"):
        print(f"{k} ({len(rep[k])}):", *rep[k], sep="\n  ")
    if rep["conflicts"]:
        print(f"CONFLICTS ({len(rep['conflicts'])}):", *rep["conflicts"], sep="\n  ")
        return 1
    parts = ", ".join(f"{n} {s.get('sha256') or built_sha(s)}{'' if s.get('sha256') else ' (unpinned)'}" for n, s in loaded.items())
    spec = {"name": a.name, "description": f"{a.description} Parts (sha256 of each part's own build): {parts}.",
            "stock": base["stock"], "stock_sha256": base["stock_sha256"], "ops": ops}
    Path(a.out).write_text(json.dumps(spec, indent=1) + "\n")
    print(f"{a.out}: {len(ops)} ops")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
