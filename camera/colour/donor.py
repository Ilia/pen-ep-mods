"""Inspect one private, single-strip ORF. A layout report is not codec approval."""

from hashlib import sha256
from io import BytesIO
from struct import unpack_from

import rawpy


def _directory(data):
    if len(data) < 8 or data[:4] != b"IIRO":
        raise ValueError("expected little-endian IIRO")
    first, = unpack_from("<I", data, 4)
    if first < 8 or first + 2 > len(data):
        raise ValueError("bad directory offset")
    count, = unpack_from("<H", data, first)
    end = first + 2 + count * 12
    if end + 4 > len(data) or unpack_from("<I", data, end)[0]:
        raise ValueError("incomplete or chained directory")
    tags = {}
    for pos in range(first + 2, end, 12):
        tag, kind, n, value = unpack_from("<HHII", data, pos)
        if tag in tags:
            raise ValueError("duplicate tag")
        tags[tag] = kind, n, value, pos
    return first, end + 4, tags


def _layout(data, model):
    first, end, tags = _directory(data)

    def scalar(tag, kind=4):
        if tag not in tags or tags[tag][:2] != (kind, 1):
            raise ValueError("missing or unsupported scalar", tag)
        return tags[tag][2]

    start, size = scalar(273), scalar(279)
    if start < end or size <= 7 or start + size != len(data):
        raise ValueError("invalid final strip")

    def text(tag):
        if tag not in tags:
            raise ValueError("missing camera tag", tag)
        kind, n, pos, _ = tags[tag]
        if kind != 2 or n <= 4 or pos < end or pos + n > start or data[pos+n-1]:
            raise ValueError("invalid camera tag", tag)
        return data[pos:pos+n-1].decode("ascii").rstrip(" ")

    if text(271) not in ("OLYMPUS IMAGING CORP.", "OLYMPUS CORPORATION") or not model or text(272) != model:
        raise ValueError("unexpected camera")
    height = scalar(257)
    if scalar(278) != height or scalar(277, 3) != 1:
        raise ValueError("expected one mosaic strip")
    return dict(ifd=first, offsetEntry=tags[273][3], countEntry=tags[279][3],
                start=start, length=size, width=scalar(256), height=height,
                compression=scalar(259, 3), bits=scalar(258, 3))


def inspect_donor(data, model):
    """Return stored TIFF declarations and independently decoded mosaic facts."""
    layout = _layout(data, model)
    with rawpy.imread(BytesIO(data)) as raw:
        if raw.raw_image.shape != (layout["height"], layout["width"]):
            raise ValueError("sensor dimensions disagree")
        pattern = raw.raw_pattern
        if pattern is None or pattern.shape != (2, 2):
            raise ValueError("not a Bayer mosaic")
        phase = "".join(chr(raw.color_desc[i]) for i in pattern.flat)
        if phase not in ("RGGB", "BGGR", "GRBG", "GBRG"):
            raise ValueError("unknown Bayer phase")
        s = raw.sizes
        black = [raw.black_level_per_channel[i] for i in pattern.flat]
        if not 0 <= min(black) <= max(black) < raw.white_level <= 4095 or raw.raw_image.max() > 4095:
            raise ValueError("unsupported sensor levels")
        return dict(sha256=sha256(data).hexdigest(), model=model, layout=layout,
                    libraw=rawpy.libraw_version, phase=phase, black=black, white=raw.white_level,
                    visible=[s.left_margin, s.top_margin, s.width, s.height],
                    crop=[s.crop_left_margin, s.crop_top_margin, s.crop_width, s.crop_height])
