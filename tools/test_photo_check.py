import io
import os
import struct
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import photo_check as pc

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None


def tiff(make=b"OLYMPUS IMAGING CORP.", model=b"E-P1", dt=b"2026:12:01 10:00:00",
         magic=b"IIRO", e="<", strip=None):
    """Minimal TIFF: IFD0 {Make, Model, ExifIFD ptr[, StripOffsets, StripByteCounts]}, Exif IFD {DateTimeOriginal}."""
    def asc(tag, val, off):
        val += b"\0"
        return struct.pack(e + "HHI", tag, 2, len(val)) + struct.pack(e + "I", off)
    n0 = 3 if strip is None else 5
    ifd0 = 8
    ifd1 = ifd0 + 2 + 12 * n0 + 4
    data0 = ifd1 + 2 + 12 + 4
    mk = data0
    mo = mk + len(make) + 1
    d = mo + len(model) + 1
    body = struct.pack(e + "H", n0)
    body += asc(0x10F, make, mk) + asc(0x110, model, mo)
    body += struct.pack(e + "HHII", 0x8769, 4, 1, ifd1)
    if strip is not None:
        body += struct.pack(e + "HHII", 0x111, 4, 1, strip[0]) + struct.pack(e + "HHII", 0x117, 4, 1, strip[1])
    body += struct.pack(e + "I", 0)
    body += struct.pack(e + "H", 1) + asc(0x9003, dt, d) + struct.pack(e + "I", 0)
    body += make + b"\0" + model + b"\0" + dt + b"\0"
    return magic + struct.pack(e + "I", 8) + body


def orf(size=10_000_000, **kw):
    """ORF whose RAW strip runs from the end of the header to exactly `size`."""
    n = len(tiff(strip=(0, 0), **kw))
    t = tiff(strip=(n, size - n), **kw)
    return t + b"\1" * (size - len(t))


def jpg(size=(400, 300), make="OLYMPUS IMAGING CORP.", model="E-P1", dt="2026:12:01 10:00:00"):
    im = Image.new("RGB", size, (10, 200, 30))
    ex = Image.Exif()
    ex[0x10F], ex[0x110] = make, model
    ex.get_ifd(0x8769)[0x9003] = dt
    b = io.BytesIO()
    im.save(b, "JPEG", exif=ex)
    return b.getvalue()


def lvl(res, level):
    return [m for lv, m in res if lv == level]


class TiffTests(unittest.TestCase):
    def test_reads_tags_le_and_be(self):
        t = pc.tiff_tags(tiff())
        self.assertEqual(t, {0x10F: "OLYMPUS IMAGING CORP.", 0x110: "E-P1", 0x9003: "2026:12:01 10:00:00"})
        be = pc.tiff_tags(tiff(magic=b"MMOR", e=">"))
        self.assertEqual(be[0x110], "E-P1")

    def test_inline_short_value(self):
        d = b"II*\0" + struct.pack("<IH", 8, 1) + struct.pack("<HHI", 0x110, 2, 3) + b"AB\0\0" + b"\0\0\0\0"
        self.assertEqual(pc.tiff_tags(d), {0x110: "AB"})

    def test_plain_tiff_magic_and_rs(self):
        self.assertEqual(pc.tiff_tags(tiff(magic=b"II*\0"))[0x110], "E-P1")
        self.assertEqual(pc.tiff_tags(tiff(magic=b"IIRS"))[0x110], "E-P1")

    def test_bad_magic_rejected(self):
        with self.assertRaisesRegex(ValueError, "magic"):
            pc.tiff_tags(b"II\x01\x02" + tiff()[4:])
        with self.assertRaisesRegex(ValueError, "byte-order"):
            pc.tiff_tags(b"XXRO" + tiff()[4:])

    def test_cut_directory_rejected(self):
        with self.assertRaisesRegex(ValueError, "past end"):
            pc.tiff_tags(tiff()[:30])

    def test_value_past_end_rejected(self):
        with self.assertRaisesRegex(ValueError, "past end"):
            pc.tiff_tags(tiff()[:-25])

    def test_base_offset(self):
        self.assertEqual(pc.tiff_tags(b"xyz" + tiff(), 3)[0x110], "E-P1")

    def test_exact_messages(self):
        def err(d, base=0):
            with self.assertRaises(ValueError) as c:
                pc.tiff_tags(d, base)
            return str(c.exception)
        self.assertEqual(err(b"XXRO" + tiff()[4:]), "bad byte-order mark")
        self.assertEqual(err(b"II\x01\x02" + tiff()[4:]), "bad TIFF magic")
        self.assertEqual(err(tiff()[:12]), "TIFF directory runs past end of data")
        self.assertEqual(err(tiff()[:-25]), "tag value past end of file")

    def test_four_byte_value_is_inline(self):
        d = b"II*\0" + struct.pack("<IH", 8, 1) + struct.pack("<HHI", 0x110, 2, 4) + b"ABC\0" + b"\0\0\0\0"
        self.assertEqual(pc.tiff_tags(d), {0x110: "ABC"})

    def test_short_and_long_values_both_byte_orders(self):
        for e in "<>":
            d = (b"II*\0" if e == "<" else b"MM\0*") + struct.pack(e + "IH", 8, 3)
            d += struct.pack(e + "HHIH", 0x111, 3, 1, 0x8234) + b"\0\0"
            d += struct.pack(e + "HHII", 0x117, 4, 1, 0x92345678)
            d += struct.pack(e + "HHIHH", 0x112, 3, 2, 1, 2)  # count 2: not a single value, ignored
            self.assertEqual(pc.tiff_tags(d + b"\0" * 4), {0x111: 0x8234, 0x117: 0x92345678}, e)

    def test_high_bit_offsets_and_counts_are_corruption(self):
        # unsigned fields: a corrupt 0xFFFFFFxx offset must not wrap round to the end of the data
        pad = b"\0" * 64
        cases = [b"II*\0" + struct.pack("<I", 0xFFFFFFF0) + pad,  # IFD0 offset
                 b"II*\0" + struct.pack("<IH", 8, 0x8000) + pad,  # entry count
                 b"II*\0" + struct.pack("<IHHHII", 8, 1, 0x8769, 4, 1, 0xFFFFFFF0) + pad,  # Exif pointer
                 b"II*\0" + struct.pack("<IHHHII", 8, 1, 0x110, 2, 5, 0xFFFFFFF0) + pad]  # ASCII value
        for d in cases:
            with self.subTest(d[:16]), self.assertRaisesRegex(ValueError, "past end"):
                pc.tiff_tags(d)

    def test_non_ascii_bytes_replaced_not_fatal(self):
        self.assertEqual(pc.tiff_tags(tiff(make=b"OLYM\xffPUS"))[0x10F], "OLYM\ufffdPUS")

    def test_no_exif_ifd(self):
        # IFD0 with a single ascii tag, no exif pointer
        v = b"E-P1\0"
        d = b"II*\0" + struct.pack("<IH", 8, 1) + struct.pack("<HHII", 0x110, 2, 5, 26) + b"\0\0\0\0" + v
        self.assertEqual(pc.tiff_tags(d), {0x110: "E-P1"})


class OrfTests(unittest.TestCase):
    def test_good(self):
        tags, out = pc.check_orf_file(orf(), "a.ORF")
        self.assertEqual(out, [])
        self.assertEqual(tags[0x110], "E-P1")

    def test_truncated_known_size(self):
        _, out = pc.check_orf_file(orf(pc.TRUNCATED_SIZE), "a.ORF")
        self.assertEqual(len(out), 1)
        self.assertIn("1449472", out[0][1])
        self.assertIn("truncated-burst", out[0][1])
        self.assertEqual(out[0][0], "error")

    def test_size_range_bounds(self):
        for n, bad in [(pc.ORF_MIN - 1, True), (pc.ORF_MIN, False), (pc.ORF_MAX, False), (pc.ORF_MAX + 1, True)]:
            _, out = pc.check_orf_file(orf(n), "a.ORF")
            self.assertEqual(bool(out), bad, n)
            if bad:
                self.assertIn("outside", out[0][1])

    def test_bad_magic(self):
        _, out = pc.check_orf_file(b"\xff\xd8" + orf()[2:], "a.ORF")
        self.assertIn("not an ORF", out[0][1])
        _, out = pc.check_orf_file(b"II*\0" + orf()[4:], "a.ORF")
        self.assertIn("not an ORF", out[0][1])

    def test_all_four_header_magics(self):
        for m, e in [(b"IIRO", "<"), (b"MMOR", ">"), (b"IIRS", "<"), (b"MMSR", ">")]:
            _, out = pc.check_orf_file(orf(magic=m, e=e), "a.ORF")
            self.assertEqual(out, [], m)

    def test_exact_messages(self):
        _, out = pc.check_orf_file(orf(size=pc.ORF_MIN - 1), "a.ORF")
        self.assertEqual(out, [("error", "a.ORF: size 7999999 bytes outside the normal 8000000-20000000 range (truncated?)")])
        _, out = pc.check_orf_file(b"II*\0" + orf()[4:], "a.ORF")
        self.assertEqual(out, [("error", "a.ORF: not an ORF (bad header magic b'II*\\x00')")])
        _, out = pc.check_orf_file(b"IIRO" + struct.pack("<I", 0xFFFFFF) + b"\0" * 9_999_000, "a.ORF")
        self.assertEqual(out, [("error", "a.ORF: bad TIFF structure: TIFF directory runs past end of data")])
        _, out = pc.check_orf_file(orf(make=b"Canon"), "a.ORF")
        self.assertEqual(out, [("error", "a.ORF: EXIF Make is 'Canon', expected OLYMPUS")])
        _, out = pc.check_orf_file(orf(model=b"E-M1"), "a.ORF")
        self.assertEqual(out, [("error", "a.ORF: EXIF Model is 'E-M1', expected E-P1")])

    def test_be_magic_ok(self):
        _, out = pc.check_orf_file(orf(magic=b"MMOR", e=">"), "a.ORF")
        self.assertEqual(out, [])

    def test_bad_tiff_structure(self):
        d = b"IIRO" + struct.pack("<I", 0xFFFFFF) + b"\0" * 9_999_000
        _, out = pc.check_orf_file(d, "a.ORF")
        self.assertIn("bad TIFF structure", out[0][1])

    def test_wrong_camera(self):
        _, out = pc.check_orf_file(orf(make=b"Canon", model=b"X"), "a.ORF")
        self.assertEqual(len(out), 2)
        self.assertIn("Make", out[0][1])
        self.assertIn("Model", out[1][1])

    def test_cut_inside_raw_strip(self):
        # LibRaw decodes a cut ORF without complaint, so the strip end is the real truncation check
        d = orf(12_000_000)
        self.assertEqual(pc.check_orf_file(d, "a.ORF")[1], [])
        _, out = pc.check_orf_file(d[:-1], "a.ORF")
        self.assertEqual(out, [("error", "a.ORF: RAW data should end at byte 12000000 but file is 11999999 bytes (truncated)")])

    def test_half_strip_pointer_warns(self):
        d = b"IIRO" + struct.pack("<IHHHII", 8, 1, 0x111, 4, 1, 8) + b"\0" * 4
        out = pc.check_orf_file(d + b"\1" * (10_000_000 - len(d)), "a.ORF")[1]
        self.assertIn(("warn", "a.ORF: no single-strip RAW data pointer, end-of-data check skipped"), out)

    def test_missing_strip_pointer_warns(self):
        t = tiff()
        _, out = pc.check_orf_file(t + b"\1" * (10_000_000 - len(t)), "a.ORF")
        self.assertEqual(out, [("warn", "a.ORF: no single-strip RAW data pointer, end-of-data check skipped")])

    def test_make_case_insensitive(self):
        _, out = pc.check_orf_file(orf(make=b"olympus"), "a.ORF")
        self.assertEqual(out, [])


def fake_rawpy(w, h, last_rows_blank=False, fail=None, calls=None):
    class Arr:
        shape = (h, w)

        def __getitem__(self, s):
            if calls is not None:
                calls.append(("slice", s))
            return types.SimpleNamespace(any=lambda: not last_rows_blank)

    class Raw:
        raw_image = Arr()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    m = types.ModuleType("rawpy")

    def imread(p):
        if calls is not None:
            calls.append(("imread", p))
        if fail:
            raise RuntimeError(fail)
        return Raw()

    m.imread = imread
    return m


class DecodeOrfTests(unittest.TestCase):
    def run_with(self, mod):
        with mock.patch.dict(sys.modules, {"rawpy": mod}):
            return pc.decode_orf("x.orf", "x.ORF")

    def test_good(self):
        self.assertEqual(self.run_with(fake_rawpy(4032, 3024)), [])
        self.assertEqual(self.run_with(fake_rawpy(4100, 3084)), [])     # measured on a real E-P1 ORF
        self.assertEqual(self.run_with(fake_rawpy(4100, 3050)), [])

    def test_dimension_bounds(self):
        for w, h in [(4031, 3024), (4101, 3024), (4032, 3023), (4032, 3085), (2000, 1000)]:
            out = self.run_with(fake_rawpy(w, h))
            self.assertEqual(len(out), 1, (w, h))
            self.assertIn(f"{w}x{h}", out[0][1])

    def test_decoder_gets_str_path_and_checks_last_8_rows(self):
        calls = []
        with mock.patch.dict(sys.modules, {"rawpy": fake_rawpy(4032, 3024, calls=calls)}):
            pc.decode_orf(Path("x.orf"), "x.ORF")
        self.assertEqual(calls, [("imread", "x.orf"), ("slice", slice(-8, None))])

    def test_dimension_error_text(self):
        out = self.run_with(fake_rawpy(2000, 1000))
        self.assertEqual(out, [("error", "x.ORF: sensor data is 2000x1000, expected about 4032x3024")])

    def test_blank(self):
        out = self.run_with(fake_rawpy(4032, 3024, last_rows_blank=True))
        self.assertEqual(out[0][0], "error")
        self.assertIn("blank", out[0][1])

    def test_decode_failure(self):
        out = self.run_with(fake_rawpy(1, 1, fail="boom"))
        self.assertEqual(out[0][0], "error")
        self.assertIn("boom", out[0][1])
        self.assertIn("x.ORF", out[0][1])

    def test_missing_rawpy_warns(self):
        with mock.patch.dict(sys.modules, {"rawpy": None}):
            out = pc.decode_orf("x.orf", "x.ORF")
        self.assertEqual(out[0][0], "warn")
        self.assertIn("rawpy", out[0][1])


@unittest.skipIf(Image is None, "Pillow not installed")
class JpegTests(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(pc, "JPG_MIN", 0)
        p.start()
        self.addCleanup(p.stop)

    def test_good(self):
        size, tags, out = pc.check_jpg_file(jpg(), "a.JPG")
        self.assertEqual((size, out), ((400, 300), []))
        self.assertEqual(tags[0x110], "E-P1")

    def test_too_small_threshold(self):
        with mock.patch.object(pc, "JPG_MIN", len(jpg())):
            self.assertEqual(pc.check_jpg_file(jpg(), "a.JPG")[2], [])
        with mock.patch.object(pc, "JPG_MIN", len(jpg()) + 1):
            out = pc.check_jpg_file(jpg(), "a.JPG")[2]
        self.assertIn("too small", out[0][1])

    def test_truncated_in_scan(self):
        d = jpg()
        _, _, out = pc.check_jpg_file(d[:-50], "a.JPG")
        self.assertTrue(any("end marker" in m for _, m in out))

    def test_truncated_in_headers(self):
        _, _, out = pc.check_jpg_file(jpg()[:20], "a.JPG")
        self.assertTrue(out and out[0][0] == "error")
        self.assertIn("truncated", out[0][1])

    def test_no_sof(self):
        d = jpg()
        i = d.index(b"\xff\xc0")
        d = d[:i] + b"\xff\xfe\x00\x02" + b"\xff\xfe\x00\x02" + d[i + 4:]
        # replace SOF with comments: no frame header ahead of SOS
        d = d[:i] + b"\xff\xfe\x00\x02" + d[i + 4:]
        self.assertNotIn(b"\xff\xc0", d[:d.index(b"\xff\xda")])
        _, _, out = pc.check_jpg_file(d, "a.JPG")
        self.assertTrue(any("frame header" in m for _, m in out))

    def test_sof_cut_short_is_reported_not_crash(self):
        for d in (b"\xff\xd8\xff\xc0\x00\x11\x08", b"\xff\xd8\xff\xc0\x00\x02\xff\xda\x00\x02",
                  b"\xff\xd8\xff\xc0\x00\x06\x08\x01\x2c\x01\x90\xff\xda\x00\x02"):  # 4-byte payload: must not read past it
            self.assertEqual(pc.jpeg_structure(d)[3][0], "frame header (SOF) cut short: file is truncated or corrupt")

    def test_minimal_five_byte_sof_is_enough(self):
        d = self.synth(self.seg(0xC0, b"\x08" + struct.pack(">HH", 300, 400)))
        self.assertEqual(pc.jpeg_structure(d)[:2], (400, 300))
        self.assertEqual(pc.jpeg_structure(d)[3], [])

    def test_not_jpeg(self):
        _, _, out = pc.check_jpg_file(b"GIF89a" + b"\0" * 100, "a.JPG")
        self.assertIn("start marker", out[0][1])

    def test_bad_marker_byte(self):
        d = jpg()
        _, _, out = pc.check_jpg_file(d[:2] + b"\x00\x00\x00\x00" + d[2:], "a.JPG")
        self.assertIn("bad marker byte at offset 2", out[0][1])

    def test_fill_and_standalone_markers_skipped(self):
        d = jpg()
        d2 = d[:2] + b"\xff\xff\xff\xd0\xff\x01" + d[2:]
        self.assertEqual(pc.check_jpg_file(d2, "a.JPG")[2], [])

    def test_trailing_zero_padding_ok(self):
        self.assertEqual(pc.check_jpg_file(jpg() + b"\0\0\0", "a.JPG")[2], [])

    def seg(self, m, payload):
        return b"\xff" + bytes([m]) + struct.pack(">H", len(payload) + 2) + payload

    def sof(self, m, w, h):
        return self.seg(m, b"\x08" + struct.pack(">HH", h, w) + b"\x01\x01\x11\x00")

    def synth(self, *segs, tail=b"\xff\xd9"):
        return b"\xff\xd8" + b"".join(segs) + self.seg(0xDA, b"\x00") + b"\x00" * 4 + tail

    def test_synthetic_sof_variants(self):
        r = lambda d: pc.jpeg_structure(d)[:2]
        self.assertEqual(r(self.synth(self.sof(0xC0, 40000, 100))), (40000, 100))
        self.assertEqual(r(self.synth(self.sof(0xCF, 400, 300))), (400, 300))
        self.assertEqual(r(self.synth(self.sof(0xC2, 400, 300), self.seg(0xC8, b"\x08\x00\x01\x00\x02"))), (400, 300))
        self.assertEqual(r(self.synth(self.sof(0xC2, 400, 300), self.seg(0xCC, b"\x08\x00\x01\x00\x02"))), (400, 300))
        self.assertEqual(r(self.synth(self.sof(0xC0, 400, 300), self.seg(0xC4, b"\x08\x00\x01\x00\x02"))), (400, 300))

    def test_a_frame_with_a_zero_dimension_is_not_judged_by_aspect(self):
        # height 0 in SOF is legal JPEG (defined later by DNL): no size or aspect verdict without both dimensions
        for w, h in ((400, 0), (0, 300)):
            out = pc.check_jpg_file(self.synth(self.sof(0xC0, w, h)), "a.JPG")[2]
            self.assertFalse([m for _, m in out if "aspect" in m or "sensor" in m], out)

    def test_large_segment_length_over_32k(self):
        d = self.synth(self.seg(0xFE, b"x" * 40000), self.sof(0xC0, 400, 300))
        self.assertEqual(pc.jpeg_structure(d)[:2], (400, 300))
        self.assertEqual(pc.jpeg_structure(d)[3], [])

    def test_exact_problem_messages(self):
        self.assertEqual(pc.jpeg_structure(b"GIF89a")[3], ["missing JPEG start marker (not a JPEG?)"])
        self.assertEqual(pc.jpeg_structure(b"\xff\xd8\xff\xda\x00\x02")[3],
                         ["no frame header (SOF): file is truncated or corrupt"])
        d = self.synth(self.sof(0xC0, 400, 300))
        self.assertEqual(pc.jpeg_structure(d[:-2])[3], ["missing JPEG end marker: file is truncated"])
        self.assertEqual(pc.jpeg_structure(d[:12])[3][0],
                         "ran out of data before the image scan: file is truncated")
        self.assertEqual(pc.jpeg_structure(b"\xff\xd8\xff\xfe\x00\x02\xff\xfe\x00\x02")[3][0],
                         "ran out of data before the image scan: file is truncated")

    def test_end_marker_must_follow_zero_padding_only(self):
        d = self.synth(self.sof(0xC0, 400, 300))
        self.assertEqual(pc.jpeg_structure(d + b"\0\0")[3], [])
        self.assertEqual(pc.jpeg_structure(d + b"XX")[3], ["missing JPEG end marker: file is truncated"])

    def test_single_fill_byte_and_restart_markers(self):
        d = jpg()
        for ins in (b"\xff\xff\xd0", b"\xff\xd7", b"\xff\xd0"):
            self.assertEqual(pc.jpeg_structure(d[:2] + ins + d[2:])[3], [], ins)

    def test_soi_inside_stream_is_not_standalone(self):
        d = jpg()
        self.assertNotEqual(pc.jpeg_structure(d[:2] + b"\xff\xd8" + d[2:])[3], [])

    def test_non_exif_app1_skipped_then_exif_read(self):
        d = jpg()
        xmp = self.seg(0xE1, b"http://ns.adobe.com/xap/1.0/\0<x/>")
        w, h, tags, problems = pc.jpeg_structure(d[:2] + xmp + d[2:])
        self.assertEqual((problems, tags.get(0x110)), ([], "E-P1"))

    def test_second_exif_ignored(self):
        d = jpg()
        i = d.index(b"\xff\xe1")
        n = struct.unpack(">H", d[i + 2:i + 4])[0]
        app1 = d[i:i + 2 + n]
        self.assertEqual(pc.jpeg_structure(d[:2] + app1 + d[2:])[3], [])

    def test_unreadable_exif_reported(self):
        d = jpg()
        bad = self.seg(0xE1, b"Exif\0\0" + b"XXXXXXXX")
        self.assertEqual(pc.jpeg_structure(d[:2] + bad + d[2:])[3], ["EXIF unreadable: bad byte-order mark"])

    def test_aspects(self):
        for sz in [(4032, 3024), (4032, 2272), (4032, 2688), (3024, 3024), (4032, 1491),
                   (4032, 1728), (3780, 3024), (3024, 4032)]:
            self.assertIsNotNone(pc.aspect_name(*sz), sz)
        self.assertIsNone(pc.aspect_name(4000, 1000))
        self.assertEqual(pc.aspect_name(400, 300), "4:3")
        self.assertEqual([pc.aspect_name(4032, 2016), pc.aspect_name(640, 320), pc.aspect_name(4032, 1728)], ["2:1", "2:1", "21:9"])
        self.assertIsNone(pc.aspect_name(4032, 1900))            # between 2:1 and 21:9: neither (1 % tolerance)

    def test_aspect_tolerance_inclusive(self):
        with mock.patch.object(pc, "ASPECTS", {"sq": 1.0}), mock.patch.object(pc, "ASPECT_TOL", 0.5):
            self.assertEqual(pc.aspect_name(300, 200), "sq")

    def test_aspect_tolerance_edges(self):
        self.assertIsNotNone(pc.aspect_name(10000, int(10000 / (4 / 3) * 1.0099)))
        self.assertIsNone(pc.aspect_name(10000, int(10000 / (4 / 3) * 1.02)))

    def test_unknown_aspect_warns_not_errors(self):
        _, _, out = pc.check_jpg_file(jpg((400, 100)), "a.JPG")
        self.assertEqual([lv for lv, _ in out], ["warn"])
        self.assertIn("400x100", out[0][1])

    def test_oversize_errors(self):
        for sz in [(4033, 3025), (3025, 4033), (5000, 3750), (4100, 3000), (3000, 4100)]:
            with self.subTest(sz):
                _, _, out = pc.check_jpg_file(jpg(sz), "a.JPG")
                self.assertTrue(lvl(out, "error"))
        # portrait of 3024x4032 is a legitimate rotated frame
        self.assertEqual(lvl(pc.check_jpg_file(jpg((3024, 4032)), "a.JPG")[2], "error"), [])

    def test_exact_messages(self):
        _, _, out = pc.check_jpg_file(jpg(make="Canon", model="R5"), "a.JPG")
        self.assertEqual(out, [("error", "a.JPG: EXIF Make is 'Canon', expected OLYMPUS"),
                               ("error", "a.JPG: EXIF Model is 'R5', expected E-P1")])
        with mock.patch.object(pc, "JPG_MIN", 10**9):
            out = pc.check_jpg_file(jpg(), "a.JPG")[2]
        self.assertEqual(out[0][0], "error")
        self.assertRegex(out[0][1], r"^a\.JPG: only \d+ bytes, too small for a full-size JPEG$")
        _, _, out = pc.check_jpg_file(jpg((400, 100)), "a.JPG")
        self.assertEqual(out, [("warn", "a.JPG: 400x100 is not a known aspect ratio")])
        _, _, out = pc.check_jpg_file(jpg((5000, 3750)), "a.JPG")
        self.assertEqual(out, [("error", "a.JPG: 5000x3750 is larger than the 4032x3024 sensor frame")])

    def test_truncated_jpg_skips_exif_checks(self):
        _, _, out = pc.check_jpg_file(jpg()[:20], "a.JPG")
        self.assertFalse(any("Make" in m for _, m in out))

    def test_full_decode_ok_and_truncated(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.jpg"
            p.write_bytes(jpg())
            self.assertEqual(pc.decode_jpg(p, "a.JPG", (400, 300)), [])
            out = pc.decode_jpg(p, "a.JPG", (401, 300))
            self.assertEqual(out, [("error", "a.JPG: decoded size (400, 300) differs from header size (401, 300)")])
            p.write_bytes(jpg((200, 200))[:-400])
            out = pc.decode_jpg(p, "a.JPG", (200, 200))
            self.assertEqual(out[0][0], "error")
            self.assertIn("a.JPG", out[0][1])

    def test_missing_pillow_warns(self):
        with mock.patch.dict(sys.modules, {"PIL": None}):
            out = pc.decode_jpg("x", "a.JPG", (1, 1))
        self.assertEqual(out[0][0], "warn")
        self.assertIn("Pillow", out[0][1])


class TimeTests(unittest.TestCase):
    def test_parse_prefers_original(self):
        t = pc.parse_time({0x132: "2026:01:01 00:00:00", 0x9003: "2026:12:01 10:00:00"})
        self.assertEqual(t.month, 12)
        self.assertEqual(pc.parse_time({0x132: "2026:01:01 00:00:00"}).month, 1)

    def test_parse_bad(self):
        self.assertIsNone(pc.parse_time({}))
        self.assertIsNone(pc.parse_time({0x9003: "garbage"}))

    def test_check_times(self):
        a = pc.parse_time({0x9003: "2026:12:01 10:00:00"})
        b = pc.parse_time({0x9003: "2026:12:01 10:00:02"})
        c = pc.parse_time({0x9003: "2026:12:01 10:00:03"})
        self.assertEqual(pc.check_times(a, b, "P"), [])
        self.assertEqual(pc.check_times(b, a, "P"), [])
        out = pc.check_times(a, c, "P")
        self.assertEqual(out[0][0], "error")
        self.assertIn("P:", out[0][1])
        self.assertEqual(pc.check_times(None, c, "P"), [])
        self.assertEqual(pc.check_times(a, None, "P"), [])


@unittest.skipIf(Image is None, "Pillow not installed")
class DirTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for p in (mock.patch.object(pc, "JPG_MIN", 0), mock.patch.object(pc, "decode_orf", lambda *a: [])):
            p.start()
            self.addCleanup(p.stop)

    def put(self, name, data, sub="100OLYMP"):
        d = self.root / sub
        d.mkdir(exist_ok=True)
        (d / name).write_bytes(data)

    def pair(self, stem="P1000001", sub="100OLYMP", **kw):
        self.put(stem + ".ORF", orf(**kw), sub)
        self.put(stem + ".JPG", jpg(), sub)

    def test_all_ok_recursive_and_case(self):
        self.pair("P1000001")
        self.pair("P1000002")
        self.put("p1000003.orf", orf())
        self.put("p1000003.jpg", jpg())
        self.put("notes.txt", b"x")
        self.put("._P1000001.ORF", b"junk")
        ok, out = pc.check_dir(self.root)
        self.assertEqual((ok, out), (3, []))

    def test_decoders_receive_path_and_name(self):
        self.pair("P1000001")
        calls = []
        with mock.patch.object(pc, "decode_orf", lambda path, name: calls.append(("orf", path.name, name)) or []), \
                mock.patch.object(pc, "decode_jpg", lambda path, name, size: calls.append(("jpg", path.name, name, size)) or []):
            pc.check_dir(self.root)
        self.assertEqual(sorted(calls), [("jpg", "P1000001.JPG", "P1000001.JPG", (400, 300)),
                                         ("orf", "P1000001.ORF", "P1000001.ORF")])

    def test_truncated_second_raw(self):
        self.pair("P1000001")
        self.pair("P1000002", size=pc.TRUNCATED_SIZE)
        ok, out = pc.check_dir(self.root)
        self.assertEqual(ok, 1)
        self.assertEqual(len(out), 1)
        self.assertIn("P1000002.ORF", out[0][1])

    def test_unpaired_warn(self):
        self.put("P1000001.JPG", jpg())
        self.put("P1000002.ORF", orf())
        ok, out = pc.check_dir(self.root)
        self.assertEqual(ok, 0)
        self.assertEqual(sorted(out), [("warn", "P1000001.JPG: no matching ORF"),
                                       ("warn", "P1000002.ORF: no matching JPG")])

    def test_same_stem_other_folder_not_paired(self):
        self.put("P1000001.JPG", jpg(), "100OLYMP")
        self.put("P1000001.ORF", orf(), "101OLYMP")
        ok, out = pc.check_dir(self.root)
        self.assertEqual((ok, len(out)), (0, 2))

    def test_time_mismatch(self):
        self.put("P1000001.ORF", orf())
        self.put("P1000001.JPG", jpg(dt="2026:12:01 11:00:00"))
        ok, out = pc.check_dir(self.root)
        self.assertEqual(ok, 0)
        self.assertEqual(len(out), 1)
        self.assertIn("P1000001:", out[0][1])

    def test_unknown_aspect_pair_not_ok(self):
        self.put("P1000001.ORF", orf())
        self.put("P1000001.JPG", jpg((400, 100)))
        ok, out = pc.check_dir(self.root)
        self.assertEqual((ok, [lv for lv, _ in out]), (0, ["warn"]))

    def test_corrupt_jpeg_full_decode(self):
        b = io.BytesIO()
        Image.frombytes("RGB", (200, 200), os.urandom(120000)).save(b, "JPEG")
        d = b.getvalue()
        d = d[:len(d) // 2] + d[-2:]  # structurally closed but scan data chopped
        self.put("P1000001.ORF", orf())
        self.put("P1000001.JPG", d)
        ok, out = pc.check_dir(self.root)
        self.assertEqual(ok, 0)
        self.assertTrue(lvl(out, "error"))
        self.assertTrue(all(m.startswith("P1000001.JPG: ") for m in lvl(out, "error")))


@unittest.skipIf(Image is None, "Pillow not installed")
class MainTests(unittest.TestCase):
    def run_main(self, argv):
        buf = io.StringIO()
        with mock.patch("sys.stdout", buf):
            rc = pc.main(argv)
        return rc, buf.getvalue()

    def test_usage_and_not_dir(self):
        rc, out = self.run_main(["x"])
        self.assertEqual(rc, 2)
        self.assertIn("Usage", out)
        rc, out = self.run_main(["x", "/nonexistent-dir-xyz"])
        self.assertEqual(rc, 2)
        self.assertIn("not a folder", out)

    def test_exit_codes_and_summary(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pc, "JPG_MIN", 0), \
                mock.patch.object(pc, "decode_orf", lambda *a: []):
            Path(d, "A.ORF").write_bytes(orf())
            Path(d, "A.JPG").write_bytes(jpg())
            rc, out = self.run_main(["x", d])
            self.assertEqual((rc, out), (0, "1 pairs OK, 0 errors, 0 warnings\n"))
            Path(d, "B.JPG").write_bytes(jpg())
            rc, out = self.run_main(["x", d])
            self.assertEqual(rc, 0)
            self.assertEqual(out, "WARN: B.JPG: no matching ORF\n1 pairs OK, 0 errors, 1 warnings\n")
            Path(d, "B.ORF").write_bytes(orf(size=pc.TRUNCATED_SIZE))
            rc, out = self.run_main(["x", d])
            self.assertEqual(rc, 1)
            self.assertTrue(out.startswith("ERROR: B.ORF"))
            self.assertTrue(out.endswith("1 pairs OK, 1 errors, 0 warnings\n"))


if __name__ == "__main__":
    unittest.main()
