"""The shared C build layer's builder: sources + a recipe -> a build spec, proved against stock.

    python3 -I sdk/build.py sdk/specs/<recipe>.toml <absolute scratch dir> [--write-spec] [--pin]

The recipe names the camera body (`body = "e068"`): its tables are sdk/bodies/<code>/ (sdk/body.py). `base` is the build
the ops go over; without it they go over the body's stock file.

Generates the thunks / link script (gen_fw.py, gen_ld.py), compiles and links with the pinned toolchain, turns the ELF
into ops (tools/elf_ops.py), puts them over the base spec (the ops the recipe replaces are dropped), optionally merges
other specs (tools/merge_specs.py), and checks: toolchain / flags / stock table equal sdk/VERSIONS, every hook site and
named op has its stock bytes, every new byte is in a declared region and over 0xFF in stock, nothing in keep_out, the
hook's replayed bytes are the stock ones, the base build leaves the regions alone, a region that is only in RAM with an op
(`needs`) has that op, and make.apply + make.verify accept the result. Writes only inside the scratch dir;
--write-spec writes builds/<name>.json (--pin: with the sha256 of the build). Any violation: message, exit 1, nothing
written. A recipe is documented in sdk/README.md.
"""
import hashlib, json, re, struct, subprocess, sys, tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
import body as bodies
import elf_ops, gen_fw, gen_ld, make, merge_specs
from oe import unpack

ALIASES = {0x0F, 0x2F, 0x4F, 0x6F, 0x8F, 0xAF, 0xCF, 0xEF}     # top byte of an address in the 0x?F alias family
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


def check_env(ver: dict, code: str, table: dict, scratch: Path) -> None:
    if not scratch.is_absolute():
        raise Refuse(f"the scratch directory must be an absolute path, not {scratch}")
    got = {"gcc": sh(f"{TC}gcc", "--version").splitlines()[0], "binutils": sh(f"{TC}as", "--version").splitlines()[0]}
    for k, v in got.items():
        if v != ver[k]:
            raise Refuse(f"{k} is {v!r}, sdk/VERSIONS pins {ver[k]!r}")
    pin = ver["api_table"].get(code)
    if gen_fw.table_hash(table) != pin:
        raise Refuse(f"{code} fw_api.toml hash {gen_fw.table_hash(table)} is not the one in sdk/VERSIONS ({pin})")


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
        a, n = lay["base"] + int(op["offset"], 16), len(op["new"]) // 2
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


def refs(code: bytes, lo: int, hi: int, base: int) -> list[str]:
    """Every 32-bit word (any byte offset, any 0x?F alias) or dd/dc rel32 that points into [lo, hi)."""
    out = []
    for m in ALIAS_TOP.finditer(code):
        i = m.start()
        w = struct.unpack_from("<I", code, i)[0]
        if lo & 0x0FFFFFFF <= w & 0x0FFFFFFF < hi & 0x0FFFFFFF:
            out.append((i, f"word {w:#x} at {base + i:#x}"))
    for m in CALL_LEAD.finditer(code, 0, len(code) - 4):
        i = m.start()
        if lo <= (base + i + struct.unpack_from("<i", code, i + 1)[0]) & 0xFFFFFFFF < hi:
            out.append((i, f"rel32 {code[i]:#x} at {base + i:#x}"))
    return [t for _, t in sorted(out)]


def check_base(spec: dict, base: dict, stock: bytes, lay: dict, sc: bytes) -> bytes:
    """The base build leaves the declared code/data regions alone; returns the base's block 0."""
    v25, _ = make.apply(stock, base["ops"])
    v25c = unpack(v25)[0][0].code
    for name, r in lay["region"].items():
        if r["kind"] == "hook":
            continue
        a = (r["origin"] & 0x0FFFFFFF | 0x60000000) - lay["base"]
        b = a + r["length"]
        if sc[a:b] != b"\xff" * (b - a) or v25c[a:b] != b"\xff" * (b - a):
            raise Refuse(f"region {name} is not 0xFF in stock and in the base build")
    return v25c


def check_refs(spec: dict, v25c: bytes, lay: dict) -> None:
    n = 0
    for name, r in lay["region"].items():
        if r["kind"] == "code":
            n += len(refs(v25c, r["origin"], r["origin"] + r["length"], lay["base"]))
    want = spec.get("expect", {}).get("refs")
    print(f"references into the code regions in the base build: {n}" + (f" (recipe expects {want})" if want is not None else ""))
    if want is not None and n != want:
        raise Refuse(f"{n} references into the free run from the base build, the recipe expects {want}: look at them")


def check_sites(lay: dict, sc: bytes) -> None:
    """Every hook region and named op of the layout that states its stock bytes has them in stock block 0."""
    sites = [(f"hook region {n}", r["origin"], r["stock"], r["length"]) for n, r in lay["region"].items() if "stock" in r]
    sites += [(f"op {n}", o["addr"], o["stock"], len(o["new"]) // 2) for n, o in lay.get("op", {}).items()]
    for what, addr, stock, n in sites:
        want, at = bytes.fromhex(stock), addr - lay["base"]
        if len(want) != n or sc[at:at + n] != want:
            raise Refuse(f"{what}: stock block 0 does not have {stock} at {addr:#x}")


def check_hook(lay: dict, new: list[dict]) -> None:
    """The image fills the start-up and live-view regions of the layout, and .text re-issues the bytes the live-view hook replaces."""
    want = [n for n in ("startup", "lvhook") if n in lay["region"]]
    if not {f".{n}" for n in want} | {".text"} <= {o["note"].split()[0] for o in new}:
        raise Refuse("the image has no start-up stub, live-view hook or .text")
    text = bytes.fromhex(next(o["new"] for o in new if o["note"].startswith(".text")))
    if "lvhook" in want and bytes.fromhex(lay["region"]["lvhook"]["stock"]) not in text:
        raise Refuse("the replayed hook bytes are missing from .text")


def body_ops(spec: dict, lay: dict) -> list[dict]:
    """The layout's named ops the recipe asks for (`ops = [...]`), as build-spec ops."""
    out = []
    for n in spec.get("ops", []):
        if n not in lay.get("op", {}):
            raise Refuse(f"op {n} is not in this body's layout.toml")
        o = lay["op"][n]
        out.append({"block": 0, "offset": hex(o["addr"] - lay["base"]), "expect": o["stock"], "new": o["new"], "note": f"{n}: {o['src']}"})
    return out


def check_needs(lay: dict, new: list[dict], ops: list[dict]) -> None:
    """A region that is only in RAM with a named op (`needs`) may only be linked into when the whole build has that op."""
    have = {(o["block"], int(o["offset"], 16), o.get("new", "").lower()) for o in ops}
    for o in new:
        _, r = region_of(lay, lay["base"] + int(o["offset"], 16), len(o["new"]) // 2)
        need = r and r.get("needs")
        if need and (0, lay["op"][need]["addr"] - lay["base"], lay["op"][need]["new"]) not in have:
            raise Refuse(f"{o['note']} is only in RAM with op {need}, which neither the recipe nor its base has")


def assemble(spec: dict, base: dict, new: list[dict]) -> list[dict]:
    gone = spec.get("replaced", [])
    old = [o for o in base["ops"] if o["block"] == 0 and int(o["offset"], 16) in gone]
    if len(old) != len(gone):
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


def with_digit(spec: dict, digit: int | None = None) -> dict:
    """The recipe with its `digit` (or the caller's) as SDK_DIGIT: the FIRMWARE minor digit the start-up canary computes (#179).
    Without one nothing is defined and the canary's own default, 6, holds."""
    if "SDK_DIGIT" in spec.get("define", {}):
        raise Refuse("SDK_DIGIT is not a [define]: use the recipe's top-level `digit`")
    digit = spec.get("digit") if digit is None else digit
    if digit is None:
        return spec
    if type(digit) is not int or not 0 <= digit <= 9:
        raise Refuse(f"digit {digit!r}: the FIRMWARE screen has one character for it, 0 to 9")
    return {**spec, "digit": digit, "define": {**spec.get("define", {}), "SDK_DIGIT": digit}}


def generate(spec: dict, b: bodies.Body, lay: dict, table: dict, gen: Path, harness: bool = False) -> None:
    gen.mkdir(parents=True, exist_ok=True)
    for name, text in {**gen_fw.outputs(table), **bodies.outputs(b, table, lay)}.items():
        (gen / name).write_text(text)
    (gen / "sdk.ld").write_text(gen_ld.render(lay, spec.get("link", {}), harness))
    (gen / "layout_gen.h").write_text(gen_ld.render_header(lay))


def body_of(spec: dict) -> bodies.Body:
    if "body" not in spec:
        raise Refuse(f"the recipe names no body: add body = one of {', '.join(bodies.bodies())}")
    try:
        return bodies.load(spec["body"])
    except bodies.BodyError as e:
        raise Refuse(str(e))


def base_of(spec: dict, b: bodies.Body) -> dict:
    """The base build spec; without one, the body's stock file and no ops."""
    if "base" not in spec:
        return {"stock": b.stock, "stock_sha256": b.stock_sha256, "ops": []}
    base = json.loads((ROOT / spec["base"]).read_text())
    if (base["stock"], base["stock_sha256"]) != (b.stock, b.stock_sha256):
        raise Refuse(f"{spec['base']} is over {base['stock']}, not the stock file of body {b.code}")
    return base


def check_expect(want: dict, sha: str, n: int) -> None:
    if "sha256" in want and want["sha256"] != sha:
        raise Refuse(f"the build is {sha}, the recipe expects {want['sha256']}")
    if "ops" in want and want["ops"] != n:
        raise Refuse(f"{n} ops, the recipe expects {want['ops']}")


def image(spec: dict, b: bodies.Body, lay: dict, table: dict, scratch: Path) -> Path:
    """Generate, compile and link: the ELF."""
    ver = tomllib.loads((HERE / "VERSIONS").read_text())
    check_env(ver, b.code, table, scratch)
    gen, obj = scratch / "gen", scratch / "obj"
    for d in (gen, obj):
        d.mkdir(parents=True, exist_ok=True)
    generate(spec, b, lay, table, gen)
    objs = [compile_unit(i, k, p, spec, ver, gen, obj) for i, (k, p) in enumerate(unit_files(spec, gen))]
    return link(objs, gen, scratch)


def build(recipe: Path, scratch: Path, write: str | None = None, digit: int | None = None) -> dict:
    spec = with_digit(tomllib.loads(recipe.read_text()), digit)
    b = body_of(spec)
    table = b.table()
    gen_fw.validate(table, b)
    lay = gen_ld.select(b.layout(), spec.get("link", {}))
    elf = image(spec, b, lay, table, scratch)
    base = base_of(spec, b)
    stock = (ROOT / "firmware" / b.stock).read_bytes()
    if hashlib.sha256(stock).hexdigest() != b.stock_sha256:
        raise Refuse(f"firmware/{b.stock} is not the stock file of body {b.code}")
    sc = unpack(stock)[0][0].code
    drift = gen_fw.check_stock(table, sc, b.base)
    if drift:
        raise Refuse(f"{b.code} fw_api.toml no longer matches stock block 0:\n  " + "\n  ".join(drift))
    check_sites(lay, sc)
    check_probe(table, spec.get("diagnostic", False), used_rows(elf))
    new = elf_ops.to_ops(elf.read_bytes(), sc, b.base)
    check_ops(new, lay)
    check_refs(spec, check_base(spec, base, stock, lay, sc), lay)
    check_hook(lay, new)
    ops = merged(spec, base, assemble(spec, base, body_ops(spec, lay) + new))
    check_needs(lay, new, ops)
    sha = prove(stock, ops)
    check_expect(spec.get("expect", {}), sha, len(ops))
    (scratch / f"{spec['name']}.json").write_text(spec_json(spec, base, ops, None))
    if write:
        (ROOT / "builds" / f"{spec['name']}.json").write_text(spec_json(spec, base, ops, sha if write == "pin" else None))
    return {"sha256": sha, "ops": len(ops), "new": [(o["note"], len(o["new"]) // 2) for o in new],
            "stack": stack_report(scratch / "obj"), "api_table": gen_fw.table_hash(table)}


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
