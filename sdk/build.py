"""The shared C build layer's builder: sources + a recipe -> a build spec, proved against stock.

    python3 -I sdk/build.py sdk/specs/<recipe>.toml <absolute scratch dir> [--write-spec] [--pin]

Generates the thunks / link script (gen_fw.py, gen_ld.py), compiles and links with the pinned toolchain, turns the ELF
into ops (tools/elf_ops.py), puts them over the base spec (the ops the recipe replaces are dropped), optionally merges
other specs (tools/merge_specs.py), and checks: toolchain / flags / stock table equal sdk/VERSIONS, every new byte is in
a declared region and over 0xFF in stock, nothing in keep_out, the hook's replayed bytes are the stock ones, the base
build leaves the regions alone, and make.apply + make.verify accept the result. Writes only inside the scratch dir;
--write-spec writes builds/<name>.json (--pin: with the sha256 of the build). Any violation: message, exit 1, nothing
written. A recipe is documented in sdk/README.md.
"""
import hashlib, json, re, struct, subprocess, sys, tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
import elf_ops, gen_fw, gen_ld, make, merge_specs
from oe import unpack

BASE = 0x6F191420
ALIASES = {0x0F, 0x2F, 0x4F, 0x6F, 0x8F, 0xAF, 0xCF, 0xEF}     # top byte of an address in the 0x?F alias family
STOCK = "OLY_E_068_1402_0000_0000.BIN"
TC = ROOT / "build/toolchain/bin/mn10300-elf-"


class Refuse(Exception):
    """A rule of the layer is broken: the build stops and writes nothing."""


def sh(*args, cwd=None) -> str:
    try:
        r = subprocess.run([str(a) for a in args], capture_output=True, text=True, cwd=cwd)
    except OSError as e:
        raise Refuse(f"cannot run {args[0]}: {e}")
    if r.returncode:
        raise Refuse(f"{Path(str(args[0])).name} failed:\n{r.stdout}{r.stderr}")
    return r.stdout


def check_env(ver: dict, table: dict, scratch: Path) -> None:
    if not scratch.is_absolute():
        raise Refuse(f"the scratch directory must be an absolute path, not {scratch}")
    got = {"gcc": sh(f"{TC}gcc", "--version").splitlines()[0], "binutils": sh(f"{TC}as", "--version").splitlines()[0]}
    for k, v in got.items():
        if v != ver[k]:
            raise Refuse(f"{k} is {v!r}, sdk/VERSIONS pins {ver[k]!r}")
    if gen_fw.table_hash(table) != ver["api_table"]:
        raise Refuse(f"fw_api.toml hash {gen_fw.table_hash(table)} is not the one in sdk/VERSIONS ({ver['api_table']})")


def unit_files(spec: dict, gen: Path) -> list[tuple[str, Path]]:
    out = []
    for u in spec["unit"]:
        out.append(("thunks", gen / "fw_thunks.S") if u["kind"] == "thunks" else (u["kind"], HERE / u["file"]))
    for _, p in out:
        if not p.exists():
            raise Refuse(f"missing source {p}")
    return out


def compile_unit(i: int, kind: str, src: Path, spec: dict, ver: dict, gen: Path, obj: Path) -> Path:
    o = obj / f"{i:02d}_{src.stem}.o"
    inc = ["-I", HERE / "include", "-I", gen, "-I", src.parent]
    if kind == "c":
        defs = [f"-D{k}={v}" for k, v in spec.get("define", {}).items()]
        sh(f"{TC}gcc", *ver["cflags"].split(), *defs, *inc, "-c", src, "-o", o)
        if not o.with_suffix(".su").exists():
            raise Refuse(f"gcc left no stack-usage file for {src.name}")
    else:
        sh(f"{TC}as", *inc, src, "-o", o)
    return o


def link(objs: list[Path], gen: Path, scratch: Path) -> Path:
    elf = scratch / "sdk.elf"
    elf.unlink(missing_ok=True)
    sh(f"{TC}ld", "-L", gen, "-T", gen / "sdk.ld", "--gc-sections", f"-Map={scratch / 'sdk.map'}", "-o", elf, *objs)
    if not elf.exists():
        raise Refuse("the link produced no ELF")
    return elf


def stack_report(obj: Path) -> dict[str, int]:
    """Bytes of stack per C function, from the .su files gcc wrote (-fstack-usage)."""
    out = {}
    for su in sorted(obj.glob("*.su")):
        for line in su.read_text().splitlines():
            m = re.match(r".*:(\w+)\t(\d+)\t", line)
            if m:
                out[m[1]] = int(m[2])
    return out


def used_rows(elf: Path) -> set[str]:
    """Names of the generated thunks that are linked into the image (after --gc-sections)."""
    return set(re.findall(r"\b[Tt] _(fw_\w+)$", sh(f"{TC}nm", elf), re.M))


def check_probe(table: dict, diagnostic: bool, used: set[str]) -> None:
    """A row marked `probe` (a call not yet seen working on the camera) may only be in a recipe that says it is diagnostic."""
    bad = sorted(f["name"] for f in table["func"] if f["status"] == "probe" and f["name"] in used)
    if bad and not diagnostic:
        raise Refuse(f"probe rows {bad} are linked into a build that is not marked diagnostic")


def region_of(lay: dict, a: int, n: int):
    for name, r in lay["region"].items():
        lo, hi = gen_ld.span(r)
        if lo <= a & 0x0FFFFFFF and (a & 0x0FFFFFFF) + n <= hi:
            return name, r
    return None, None


def check_ops(ops: list[dict], lay: dict) -> None:
    """Every new byte lies in a declared region, over 0xFF in stock (hooks: the whole region is one op's), outside keep_out."""
    for op in ops:
        a, n = BASE + int(op["offset"], 16), len(op["new"]) // 2
        name, r = region_of(lay, a, n)
        if r is None:
            raise Refuse(f"{op['note']} is outside every declared region")
        if r["kind"] == "hook":
            if a != r["origin"]:
                raise Refuse(f"{op['note']} is not the start of hook region {name}")
            continue
        if any(a & 0x0FFFFFFF < (k[1] & 0x0FFFFFFF) and (k[0] & 0x0FFFFFFF) < (a & 0x0FFFFFFF) + n for k in lay.get("keep_out", [])):
            raise Refuse(f"{op['note']} touches a keep_out range")
        if op["expect"] != "ff" * n:
            raise Refuse(f"{op['note']}: stock is not 0xFF there")


ALIAS_TOP = re.compile(rb"(?=(?s:.{3})[" + b"".join(b"\\x%02x" % a for a in sorted(ALIASES)) + rb"])")
CALL_LEAD = re.compile(rb"[\xdc\xdd]")


def refs(code: bytes, lo: int, hi: int) -> list[str]:
    """Every 32-bit word (any byte offset, any 0x?F alias) or dd/dc rel32 that points into [lo, hi)."""
    out = []
    for m in ALIAS_TOP.finditer(code):
        i = m.start()
        w = struct.unpack_from("<I", code, i)[0]
        if lo & 0x0FFFFFFF <= w & 0x0FFFFFFF < hi & 0x0FFFFFFF:
            out.append((i, f"word {w:#x} at {BASE + i:#x}"))
    for m in CALL_LEAD.finditer(code, 0, len(code) - 4):
        i = m.start()
        if lo <= (BASE + i + struct.unpack_from("<i", code, i + 1)[0]) & 0xFFFFFFFF < hi:
            out.append((i, f"rel32 {code[i]:#x} at {BASE + i:#x}"))
    return [t for _, t in sorted(out)]


def check_base(spec: dict, base: dict, stock: bytes, lay: dict, sc: bytes) -> bytes:
    """The base build leaves the declared code/data regions alone; returns the base's block 0."""
    v25, _ = make.apply(stock, base["ops"])
    v25c = unpack(v25)[0][0].code
    for name, r in lay["region"].items():
        if r["kind"] == "hook":
            continue
        a, b = (r["origin"] & 0x0FFFFFFF | 0x60000000) - BASE, (r["origin"] & 0x0FFFFFFF | 0x60000000) - BASE + r["length"]
        if sc[a:b] != b"\xff" * (b - a) or v25c[a:b] != b"\xff" * (b - a):
            raise Refuse(f"region {name} is not 0xFF in stock and in the base build")
    return v25c


def check_refs(spec: dict, v25c: bytes, lay: dict) -> None:
    n = 0
    for name, r in lay["region"].items():
        if r["kind"] == "code":
            n += len(refs(v25c, r["origin"], r["origin"] + r["length"]))
    want = spec.get("expect", {}).get("refs")
    print(f"references into the code regions in the base build: {n}" + (f" (recipe expects {want})" if want is not None else ""))
    if want is not None and n != want:
        raise Refuse(f"{n} references into the free run from the base build, the recipe expects {want}: look at them")


def check_hook(spec: dict, sc: bytes, new: list[dict]) -> None:
    if not {".startup", ".lvhook", ".text"} <= {o["note"].split()[0] for o in new}:
        raise Refuse("the image has no start-up stub, live-view hook or .text")
    hk = spec["hook"]
    replay, site = bytes.fromhex(hk["replay"]), hk["site"]
    if sc[site:site + len(replay)] != replay:
        raise Refuse("the bytes at the hook site are not the replayed bytes")
    if replay not in bytes.fromhex(next(o["new"] for o in new if o["note"].startswith(".text"))):
        raise Refuse("the replayed hook bytes are missing from .text")


def assemble(spec: dict, base: dict, new: list[dict]) -> list[dict]:
    old = [o for o in base["ops"] if o["block"] == 0 and int(o["offset"], 16) in spec["replaced"]]
    if len(old) != len(spec["replaced"]):
        raise Refuse("the base build no longer has the ops this recipe replaces")
    return [o for o in base["ops"] if o not in old] + new


def merged(spec: dict, base: dict, ops: list[dict]) -> list[dict]:
    if "merge" not in spec:
        return ops
    others = {}
    for p in spec["merge"]["specs"]:
        s = json.loads((ROOT / p).read_text())
        if (s["stock"], s["stock_sha256"]) != (base["stock"], base["stock_sha256"]):
            raise Refuse(f"{p} is not over the base's stock file")
        others[s["name"]] = s["ops"]
    out, rep = merge_specs.merge(base["ops"], {spec["name"]: ops, **others}, spec["name"])
    if rep["conflicts"]:
        raise Refuse("merge conflicts:\n  " + "\n  ".join(rep["conflicts"]))
    print(f"merged with {', '.join(others)}: {len(rep['dropped'])} change(s) dropped for this recipe, {len(rep['dups'])} shared")
    return out


def prove(stock: bytes, ops: list[dict]) -> str:
    patched, edits = make.apply(stock, ops)
    bad = make.verify(stock, patched, edits)
    if bad:
        raise Refuse("verify:\n  " + "\n  ".join(bad))
    return hashlib.sha256(patched).hexdigest()


def spec_json(spec: dict, base: dict, ops: list[dict], sha: str | None) -> str:
    out = {"name": spec["name"], "description": spec["description"], "stock": base["stock"], "stock_sha256": base["stock_sha256"]}
    if sha:
        out["sha256"] = sha
    out["ops"] = ops
    return json.dumps(out, indent=1) + "\n"


def generate(spec: dict, lay: dict, table: dict, gen: Path, harness: bool = False) -> None:
    gen.mkdir(parents=True, exist_ok=True)
    for name, text in gen_fw.outputs(table).items():
        (gen / name).write_text(text)
    (gen / "sdk.ld").write_text(gen_ld.render(lay, spec.get("link", {}), harness))
    (gen / "layout_gen.h").write_text(gen_ld.render_header(lay))


def build(recipe: Path, scratch: Path, write: str | None = None) -> dict:
    spec = tomllib.loads(recipe.read_text())
    ver = tomllib.loads((HERE / "VERSIONS").read_text())
    table = gen_fw.load(HERE / "fw_api.toml")
    gen_fw.validate(table)
    check_env(ver, table, scratch)
    lay = gen_ld.load()
    gen, obj = scratch / "gen", scratch / "obj"
    for d in (gen, obj):
        d.mkdir(parents=True, exist_ok=True)
    generate(spec, lay, table, gen)
    objs = [compile_unit(i, k, p, spec, ver, gen, obj) for i, (k, p) in enumerate(unit_files(spec, gen))]
    elf = link(objs, gen, scratch)
    base = json.loads((ROOT / spec["base"]).read_text())
    stock = (ROOT / "firmware" / base["stock"]).read_bytes()
    if hashlib.sha256(stock).hexdigest() != base["stock_sha256"]:
        raise Refuse("the stock file is not the one the base spec names")
    sc = unpack(stock)[0][0].code
    drift = gen_fw.check_stock(table, sc)
    if drift:
        raise Refuse("fw_api.toml no longer matches stock block 0:\n  " + "\n  ".join(drift))
    check_probe(table, spec.get("diagnostic", False), used_rows(elf))
    new = elf_ops.to_ops(elf.read_bytes(), sc)
    check_ops(new, lay)
    v25c = check_base(spec, base, stock, lay, sc)
    check_refs(spec, v25c, lay)
    check_hook(spec, sc, new)
    ops = merged(spec, base, assemble(spec, base, new))
    sha = prove(stock, ops)
    report = {"sha256": sha, "ops": len(ops), "new": [(o["note"], len(o["new"]) // 2) for o in new],
              "stack": stack_report(obj), "api_table": gen_fw.table_hash(table)}
    want = spec.get("expect", {})
    if "sha256" in want and want["sha256"] != sha:
        raise Refuse(f"the build is {sha}, the recipe expects {want['sha256']}")
    if "ops" in want and want["ops"] != len(ops):
        raise Refuse(f"{len(ops)} ops, the recipe expects {want['ops']}")
    (scratch / f"{spec['name']}.json").write_text(spec_json(spec, base, ops, None))
    if write:
        (ROOT / "builds" / f"{spec['name']}.json").write_text(spec_json(spec, base, ops, sha if write == "pin" else None))
    return report


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 2:
        print(__doc__)
        return 2
    try:
        rep = build(Path(args[0]), Path(args[1]), "pin" if "--pin" in argv else "plain" if "--write-spec" in argv else None)
    except Refuse as e:
        print(f"refusing: {e}")
        return 1
    print(f"ops {rep['ops']}, API table {rep['api_table'][:16]}")
    for note, n in rep["new"]:
        print(f"  new: {note}")
    print("deepest C function frames:", dict(sorted(rep["stack"].items(), key=lambda kv: -kv[1])[:4]))
    print("sha256", rep["sha256"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
