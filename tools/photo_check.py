"""RAW/JPEG integrity check for Olympus PEN E-P1 captures (ST-06).

Usage:
    cd tools && uv run --no-project --python cpython-3.12-macos-aarch64-none \
        --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"

Walks DIR recursively and checks every .ORF / .JPG pair:
  ORF  header magic + TIFF structure, size in the sane E-P1 range (a build once
       truncated bursts to exactly 1,449,472 bytes), file reaches the end of the
       RAW strip (StripOffsets+StripByteCounts), full decode with rawpy/LibRaw
       (whole sensor readable, ~4032x3024, last rows not blank), Make/Model.
  JPG  SOI/marker walk/EOI (stdlib), full Pillow load (not the EXIF thumbnail),
       decoded size == SOF size, aspect one of the known 4032-wide crops
       (unknown aspect = warning), Make OLYMPUS / Model E-P1.
  Pair each JPG needs its ORF and vice versa (warning); capture times must match.

Output: one line per problem, then a summary. Exit 1 on any ERROR (warnings do
not fail). Without rawpy/Pillow the stdlib checks still run and the missing
decoder is reported as a warning.
"""
import struct
import sys
from datetime import datetime
from pathlib import Path

TRUNCATED_SIZE = 1_449_472
ORF_MIN, ORF_MAX = 8_000_000, 20_000_000
JPG_MIN = 100_000
SENSOR_W, SENSOR_H = 4032, 3024
RAW_W = range(4032, 4101)  # E-P1 ORF raw_image measured 4100x3084 (image + border), 2026-12-07
RAW_H = range(3024, 3085)
ASPECTS = {"4:3": 4 / 3, "16:9": 16 / 9, "3:2": 3 / 2, "1:1": 1.0,
           "65:24": 65 / 24, "21:9": 21 / 9, "5:4": 5 / 4, "2:1": 2.0}
ASPECT_TOL = 0.01
TIME_TOL_S = 2
ORF_MAGICS = {0x4F52, 0x5352}  # "RO" (E-P1) / "RS"
TAG_MAKE, TAG_MODEL, TAG_DATETIME, TAG_EXIF, TAG_ORIGINAL = 0x10F, 0x110, 0x132, 0x8769, 0x9003
TAG_STRIP_OFF, TAG_STRIP_LEN = 0x111, 0x117


def tiff_tags(data, base=0):
    """ASCII and single SHORT/LONG tags of IFD0 + Exif IFD of a TIFF/ORF block. Raises ValueError if malformed."""
    order = data[base:base + 2]
    if order not in (b"II", b"MM"):
        raise ValueError("bad byte-order mark")
    e = "<" if order == b"II" else ">"
    try:
        magic, ifd = struct.unpack_from(e + "HI", data, base + 2)
        if magic != 42 and magic not in ORF_MAGICS:
            raise ValueError("bad TIFF magic")
        tags = {}
        exif = None
        for ifd_off in (ifd, None):
            if ifd_off is None:
                if exif is None:
                    break
                ifd_off = exif
            n = struct.unpack_from(e + "H", data, base + ifd_off)[0]
            for i in range(n):
                tag, typ, cnt, val = struct.unpack_from(e + "HHI4s", data, base + ifd_off + 2 + 12 * i)
                if tag == TAG_EXIF:
                    exif = struct.unpack(e + "I", val)[0]
                elif typ in (3, 4) and cnt == 1:
                    tags[tag] = struct.unpack_from(e + ("H" if typ == 3 else "I"), val)[0]
                elif typ == 2:
                    raw = val[:cnt] if cnt <= 4 else data[base + struct.unpack(e + "I", val)[0]:][:cnt]
                    tags[tag] = raw.split(b"\0")[0].decode("ascii", "replace").strip()
                    if len(raw) < cnt:
                        raise ValueError("tag value past end of file")
        return tags
    except struct.error:
        raise ValueError("TIFF directory runs past end of data") from None


def jpeg_structure(data):
    """(width, height, exif_tags, problems) from SOI/markers/EOI without decoding."""
    problems, size, tags = [], None, {}
    if data[:2] != b"\xff\xd8":
        return None, None, tags, ["missing JPEG start marker (not a JPEG?)"]
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            problems.append(f"bad marker byte at offset {pos}")
            break
        m = data[pos + 1]
        if m == 0xFF:
            pos += 1
            continue
        if m == 0x01 or 0xD0 <= m <= 0xD7:
            pos += 2
            continue
        (ln,) = struct.unpack_from(">H", data, pos + 2)
        seg = data[pos + 4:pos + 2 + ln]
        if m == 0xE1 and seg[:6] == b"Exif\0\0" and not tags:
            try:
                tags = tiff_tags(data, pos + 10)
            except ValueError as ex:
                problems.append(f"EXIF unreadable: {ex}")
        if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            if len(seg) < 5:
                problems.append("frame header (SOF) cut short: file is truncated or corrupt")
                break
            h, w = struct.unpack_from(">HH", seg, 1)
            size = (w, h)
        if m == 0xDA:
            break
        pos += 2 + ln
    else:
        problems.append("ran out of data before the image scan: file is truncated")
    if size is None:
        problems.append("no frame header (SOF): file is truncated or corrupt")
    if not problems and data.rstrip(b"\0")[-2:] != b"\xff\xd9":
        problems.append("missing JPEG end marker: file is truncated")
    return (*(size or (None, None)), tags, problems)


def aspect_name(w, h):
    r = max(w, h) / min(w, h)
    return next((n for n, a in ASPECTS.items() if abs(r - a) / a <= ASPECT_TOL), None)


def parse_time(tags):
    s = tags.get(TAG_ORIGINAL) or tags.get(TAG_DATETIME)
    try:
        return datetime.strptime(s, "%Y:%m:%d %H:%M:%S")
    except (TypeError, ValueError):
        return None


def check_make_model(tags, label):
    out = []
    if "OLYMPUS" not in tags.get(TAG_MAKE, "").upper():
        out.append(("error", f"{label}: EXIF Make is {tags.get(TAG_MAKE)!r}, expected OLYMPUS"))
    if "E-P1" not in tags.get(TAG_MODEL, ""):
        out.append(("error", f"{label}: EXIF Model is {tags.get(TAG_MODEL)!r}, expected E-P1"))
    return out


def check_orf_file(data, name):
    """Stdlib ORF checks. Returns (tags, [(level, msg)])."""
    n, out, tags = len(data), [], {}
    if n == TRUNCATED_SIZE:
        out.append(("error", f"{name}: {n} bytes is exactly the known truncated-burst size (RAW cut short)"))
    elif not ORF_MIN <= n <= ORF_MAX:
        out.append(("error", f"{name}: size {n} bytes outside the normal {ORF_MIN}-{ORF_MAX} range (truncated?)"))
    if data[:2] not in (b"II", b"MM") or data[2:4] not in (b"RO", b"OR", b"RS", b"SR"):
        return tags, out + [("error", f"{name}: not an ORF (bad header magic {data[:4]!r})")]
    try:
        tags = tiff_tags(data)
    except ValueError as ex:
        return tags, out + [("error", f"{name}: bad TIFF structure: {ex}")]
    # LibRaw decodes a cut ORF without error (garbage fills the missing rows), so check the declared strip end.
    # ponytail: single-strip ORFs only (E-P1 writes one strip); a multi-strip file just gets a warning.
    if TAG_STRIP_OFF in tags and TAG_STRIP_LEN in tags:
        end = tags[TAG_STRIP_OFF] + tags[TAG_STRIP_LEN]
        if end > n:
            out.append(("error", f"{name}: RAW data should end at byte {end} but file is {n} bytes (truncated)"))
    else:
        out.append(("warn", f"{name}: no single-strip RAW data pointer, end-of-data check skipped"))
    return tags, out + check_make_model(tags, name)


def decode_orf(path, name):
    try:
        import rawpy
    except ImportError:
        return [("warn", f"{name}: rawpy not installed, full RAW decode skipped")]
    try:
        with rawpy.imread(str(path)) as raw:
            img = raw.raw_image
            h, w = img.shape
            blank = not img[-8:].any()
    except Exception as ex:
        return [("error", f"{name}: RAW does not decode ({ex})")]
    out = []
    if w not in RAW_W or h not in RAW_H:
        out.append(("error", f"{name}: sensor data is {w}x{h}, expected about {SENSOR_W}x{SENSOR_H}"))
    if blank:
        out.append(("error", f"{name}: last sensor rows are blank (truncated RAW)"))
    return out


def check_jpg_file(data, name):
    """Stdlib JPEG checks. Returns (size, tags, [(level, msg)])."""
    w, h, tags, problems = jpeg_structure(data)
    out = [("error", f"{name}: {p}") for p in problems]
    if len(data) < JPG_MIN:
        out.append(("error", f"{name}: only {len(data)} bytes, too small for a full-size JPEG"))
    if w and h:
        if max(w, h) > SENSOR_W or min(w, h) > SENSOR_H:
            out.append(("error", f"{name}: {w}x{h} is larger than the {SENSOR_W}x{SENSOR_H} sensor frame"))
        elif aspect_name(w, h) is None:
            out.append(("warn", f"{name}: {w}x{h} is not a known aspect ratio"))
    if not problems:
        out += check_make_model(tags, name)
    return (w, h), tags, out


def decode_jpg(path, name, size):
    try:
        from PIL import Image
    except ImportError:
        return [("warn", f"{name}: Pillow not installed, full JPEG decode skipped")]
    try:
        with Image.open(path) as im:
            im.load()
            got = im.size
    except Exception as ex:
        return [("error", f"{name}: JPEG does not fully decode ({ex})")]
    if got != size:
        return [("error", f"{name}: decoded size {got} differs from header size {size}")]
    return []


def check_times(jt, ot, name):
    if jt and ot and abs((jt - ot).total_seconds()) > TIME_TOL_S:
        return [("error", f"{name}: JPEG captured {jt} but RAW captured {ot}")]
    return []


def find_files(root):
    found = {}
    for p in sorted(Path(root).rglob("*")):
        ext = p.suffix.lower()
        if p.is_file() and not p.name.startswith(".") and ext in (".orf", ".jpg"):
            found.setdefault((p.parent, p.stem.upper()), {})[ext] = p
    return found


def check_dir(root):
    """Returns (pairs_ok, [(level, msg)])."""
    out, ok = [], 0
    for (_, stem), files in find_files(root).items():
        orf, jpg = files.get(".orf"), files.get(".jpg")
        res, jt, ot = [], None, None
        if orf is None:
            res.append(("warn", f"{jpg.name}: no matching ORF"))
        else:
            tags, r = check_orf_file(orf.read_bytes(), orf.name)
            ot = parse_time(tags)
            res += r + decode_orf(orf, orf.name)
        if jpg is None:
            res.append(("warn", f"{orf.name}: no matching JPG"))
        else:
            size, tags, r = check_jpg_file(jpg.read_bytes(), jpg.name)
            jt = parse_time(tags)
            res += r + decode_jpg(jpg, jpg.name, size)
        res += check_times(jt, ot, stem)
        out += res
        ok += orf is not None and jpg is not None and not res
    return ok, out


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    if not Path(argv[1]).is_dir():
        print(f"error: {argv[1]} is not a folder")
        return 2
    ok, problems = check_dir(argv[1])
    for level, msg in problems:
        print(f"{level.upper()}: {msg}")
    e = sum(lv == "error" for lv, _ in problems)
    w = len(problems) - e
    print(f"{ok} pairs OK, {e} errors, {w} warnings")
    return 1 if e else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
