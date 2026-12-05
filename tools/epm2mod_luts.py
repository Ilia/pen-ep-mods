"""E-P1 look files (docs/look-files.md) from EPM2Mod's film fits.

    python3 -I tools/epm2mod_luts.py OUT_DIR [ART1=portra-400 ART2=portra-160 ...]

Writes OUT_DIR/ART<n>.LUT for each slot. Film ids are those of third_party/EPM2Mod/data/films/catalogue.json.
An approximation: the fits are made for the E-PM2's processing. Kept: the three tone curves, averaged, applied to a
linear curve (the fit maps the camera's default value to the film's, 0..1023), and the overall saturation, as one
colour-wheel value on all six axes (the E-P1 axis gain is 1 + s/128). Black-and-white films get saturation -128.
Left out: the fits' per-axis S/H, matrix and chroma curves (their basis does not map one-to-one to the E-P1).
"""
import json, re, struct, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILMS = ROOT / "third_party/EPM2Mod/data/films"
DEFAULT = {1: "portra-400", 2: "portra-160", 3: "velvia", 4: "kodachrome", 5: "tri-x", 6: "vision3-500t"}
NAMES = {"vision3-500t": "VISION3 500T", "vision3-250d": "VISION3 250D", "vision3-200t": "VISION3 200T", "vision3-50d": "VISION3 50D"}


def npy(z: zipfile.ZipFile, member: str) -> list[float]:
    """The values of a float64 .npy member, read with the standard library."""
    d = z.read(member)
    n = struct.unpack_from("<H", d, 8)[0]
    head = d[10:10 + n].decode()
    if d[:6] != b"\x93NUMPY" or "'descr': '<f8'" not in head:
        raise SystemExit(f"refusing: {member} is not a little-endian float64 array")
    body = d[10 + n:]
    return list(struct.unpack(f"<{len(body) // 8}d", body))


def curve(g: list[float]) -> list[int]:
    """256 tone values 0..1023, never falling: the mean of the fit's three curves at x = i * 1023 / 255."""
    if len(g) != 3072:
        raise SystemExit("refusing: a fit needs three 1,024-point curves")
    mean = [(g[i] + g[1024 + i] + g[2048 + i]) / 3 for i in range(1024)]
    out, top = [], 0
    for i in range(256):
        x = i * 1023 / 255
        k = min(int(x), 1022)
        v = mean[k] + (mean[k + 1] - mean[k]) * (x - k)
        top = max(top, min(1023, max(0, round(v))))
        out.append(top)
    return out


def saturation(sat: float, mono: bool) -> int:
    return -128 if mono else max(-128, min(127, round(128 * (sat - 1))))


def look(tone: list[int], sat: int, name: str) -> bytes:
    """A look file with a tone curve, a uniform colour wheel and a menu name (flags 1 | 32)."""
    nm = name.encode("ascii", "replace")
    if not name.isascii() or not 1 <= len(nm) <= 15 or any(not 0x20 <= c <= 0x7E for c in nm):
        raise SystemExit(f"refusing: name {name!r} must be 1-15 printable ASCII characters")
    b = b"LUT1" + struct.pack("<HH", 0, 1 | 32) + bytes(8) + struct.pack("<256H", *tone)
    b += struct.pack("<12h", *([sat] * 6 + [0] * 6)) + bytes(18 + 4 + 128) + bytes(4)
    return b + nm + bytes(16 - len(nm))


def film_look(film: dict) -> bytes:
    with zipfile.ZipFile(ROOT / "third_party/EPM2Mod" / film["fit"]) as z:
        g, sat = npy(z, "G.npy"), npy(z, "sat.npy")[0]
    name = NAMES.get(film["id"], film["name"]).upper()
    return look(curve(g), saturation(sat, "black and white" in film["kind"].lower()), name)


def main(argv: list[str]) -> None:
    if not argv:
        raise SystemExit(__doc__)
    out = Path(argv[0])
    slots = dict(DEFAULT)
    for a in argv[1:]:
        m = re.fullmatch(r"ART([1-6])=([a-z0-9-]+)", a)
        if not m:
            raise SystemExit(f"refusing: {a!r} is not ART<1-6>=<film id>")
        slots[int(m[1])] = m[2]
    films = {f["id"]: f for f in json.loads((FILMS / "catalogue.json").read_text())["films"]}
    out.mkdir(parents=True, exist_ok=True)
    for slot, fid in sorted(slots.items()):
        if fid not in films:
            raise SystemExit(f"refusing: unknown film {fid!r}")
        b = film_look(films[fid])
        (out / f"ART{slot}.LUT").write_bytes(b)
        print(f"ART{slot}.LUT  {films[fid]['film']}  ({b[706:722].rstrip(bytes(1)).decode()}, saturation {struct.unpack_from('<h', b, 528)[0]})")


if __name__ == "__main__":
    main(sys.argv[1:])
