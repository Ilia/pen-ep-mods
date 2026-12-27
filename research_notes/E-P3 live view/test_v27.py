"""Guard the complete E085 candidate against lost or conflicting feature edits."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_v27 as candidate


class Combined(unittest.TestCase):
    def test_rebuild(self):
        builds = candidate.ROOT / "builds"
        result = candidate.build()
        self.assertEqual(result, json.loads((builds / "e-p3-v27.json").read_bytes()))
        base = json.loads((builds / "e-p3-v27-sa.json").read_bytes())["ops"]
        ops = result["ops"]
        # The three moved tables replace existing operations. Appending a
        # second edit over one of them would be an overlap.
        self.assertEqual([i for i, old in enumerate(base) if old != ops[i]],
                         [8, 268, 270, 274, 276, 280, 282, 390, 392, 395, 405, 410, 417, 562, 563, 564])
        before = {int(o["offset"], 16): o for o in base if o["block"] == 0}
        after = {int(o["offset"], 16): o for o in ops if o["block"] == 0}
        for at, height in [(0x47CCA0, 236), (0x47CCAC, 274), (0x47CCC4, 236),
                           (0x47CCD0, 274), (0x47CCE8, 236), (0x47CCF4, 274)]:
            original = bytes.fromhex(before[at]["new"])
            self.assertEqual(bytes.fromhex(after[at]["new"]),
                             original[:4] + height.to_bytes(2, "little") + original[6:])
        self.assertEqual(bytes.fromhex(ops[8]["new"]).decode("utf-16le"), "2.7\0\0")
        extra = ops[len(base):]
        self.assertEqual([(o["block"], int(o["offset"], 16)) for o in extra], [
            (1, 0x58FE28), (1, 0x592F2E), (0, 0x2794E0), (0, 0x187219),
            (0, 0x18723D), (0, 0x886F68), (0, 0x8873FD),
            (0, 0x279529), (0, 0x2CC41B), (0, 0x2CC662),
            (0, 0xA6E00B), (0, 0xBB89CC),
            (0, 0x46B7E0), (0, 0x187313), (0, 0x279400),
        ])
        self.assertEqual(bytes.fromhex(extra[14]["new"]), b"OLYMPUS DIGITAL CAMERA         \0")
        self.assertEqual(len(bytes.fromhex(after[0x2792E0]["new"])), 122)
        stubs = bytes.fromhex(extra[2]["new"] + extra[7]["new"])
        self.assertEqual(sha256(stubs).hexdigest(),
                         "d1ed268108922086aded3871d78e13af55693b327627d4948187f093594001ca")
        self.assertEqual([op["new"] for op in extra[8:12]],
                         ["dd0ed1faff8008", "ddc7cefaff8008cbcb", "dc95d79fffcb", "70cba66e"])
        self.assertEqual(bytes.fromhex(extra[12]["new"]), candidate.frame_mode())
        self.assertEqual((extra[13]["expect"], extra[13]["new"]), ("a000c81d72", "dccd442e00"))
        self.assertEqual(bytes.fromhex(ops[392]["parts"][0]["hex"])[:4496],
                         bytes.fromhex(base[392]["parts"][0]["hex"]))
        self.assertEqual(ops[395]["new"][:64], base[395]["new"])
        self.assertEqual(ops[405]["parts"][:5], base[405]["parts"][:5])
        for index, row in enumerate(ops[405]["parts"][5:]):
            self.assertEqual(row["hex"][:-4], base[405]["parts"][5 + index]["hex"][:-4])
            self.assertEqual(int.from_bytes(bytes.fromhex(row["hex"][-4:]), "little"), 2202 + index)

    def test_guard_inputs_and_output(self):
        with patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(ValueError, "EXIF description guard"):
                candidate.description(b"", [])
        main = bytearray(b"\xff" * (0x46B7E0 + 135))
        main[0x187313:0x187318] = bytes.fromhex("a000c81d72")
        for offset, site in [(0x46B7E0 + 134, "0x6ea6cc00"), (0x187317, "0x6e788733")]:
            main[offset] ^= 1
            with self.assertRaisesRegex(ValueError, site):
                candidate.frame_ops(main)
            main[offset] ^= 1
        with patch.object(candidate, "frame_mode", return_value=b""):
            with self.assertRaisesRegex(ValueError, "frame task"):
                candidate.frame_ops(b"")
        for module, reason in [(candidate.build_fn, "Picture Mode"), (candidate.strip, "Super Control Panel")]:
            with patch.object(module, "assemble", return_value=b""):
                with self.assertRaisesRegex(ValueError, reason):
                    candidate.controls([])
        with patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(ValueError, "stock E085"):
                candidate.build()
            with self.assertRaisesRegex(ValueError, "unexpected source"):
                candidate.combine(b"", b"")
        with patch.object(candidate.face_display, "display_ops", return_value=[dict(block=0, offset="0x47dbe0", new="00")]):
            with self.assertRaisesRegex(ValueError, "overlap"):
                candidate.build()
        with patch.object(candidate, "apply", return_value=(b"", {})), \
                patch.object(candidate, "verify", return_value=["pack"]):
            with self.assertRaisesRegex(ValueError, "pack"):
                candidate.build()


if __name__ == "__main__":
    unittest.main()
