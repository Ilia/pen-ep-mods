"""The added Live Control digits must match the adjacent E085 stock cells."""
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aspect_badges as badges
import build_vignette_font as trial
from test_strip import ROOT, decode


class Badges(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.resources = (ROOT / "build/OLY_E_085_1600_0000_0000/b1.bin").read_bytes()
        cls.spec = (ROOT / "builds/e-p3-v27.json").read_bytes()

    def test_combined_directory(self):
        ops = json.loads(self.spec)["ops"]
        badges.install(self.resources, ops)
        before = json.loads(self.spec)["ops"]
        self.assertEqual([i for i, pair in enumerate(zip(before, ops, strict=True)) if pair[0] != pair[1]], [392, 395])
        self.assertEqual(ops[395] | {"new": before[395]["new"]}, before[395])
        self.assertEqual(int(ops[392]["offset"], 16) + 0x6E601420, 0x6EA6E000)
        data = bytes.fromhex(ops[392]["parts"][0]["hex"])
        self.assertEqual(ops[392]["expect_sha256"], sha256(b"\xff" * len(data)).hexdigest())
        self.assertEqual(sha256(data).hexdigest(), "212e1887d69b6d141bd43222d127c6a6ad8a7b42b8aeb0595c5a4f4deb4050a1")
        pos, cells = 0, []
        for i, addr in enumerate(unpack_from("<12I", bytes.fromhex(ops[395]["new"]))):
            self.assertEqual(addr, 0x6EA6E000 + pos)
            typ, w, h, depth, flags, length, ptr, tail = unpack_from("<4H4I", data, pos)
            self.assertEqual((typ, depth, flags, ptr, tail), (14, 8, 0, addr + 24, 0))
            self.assertEqual((w, h), (64, 48) if i in (1, 3, 5, 7) else (50, 38))
            dw, dh, pixels = decode(data, pos + 24, length)
            self.assertEqual((dw, dh), (w, h))
            cells.append([pixels[j:j + w] for j in range(0, len(pixels), w)])
            pos += 24 + length
        self.assertEqual(pos, len(data))
        for i in range(4):
            for row, mask in zip(cells[i * 2], cells[i + 8], strict=True):
                self.assertEqual(mask, bytes(0 if p >= 16 else p for p in row))
        for i, first, top, end, centre in [(0, 477, 11, 28, 25), (1, 472, 14, 35, 32)]:
            for slot, donor in enumerate([4, 2, 0, 3]):
                stock = badges.bitmap(self.resources, first + donor)
                result = cells[slot * 2 + i]
                self.assertEqual(result[:top] + result[end:], stock[:top] + stock[end:])
                # The two-digit numerator in 16:9 moves the colon right.
                colon = (27, 35)[i] if slot == 2 else centre - 2
                for src, dst in zip(stock[top:end], result[top:end], strict=True):
                    if slot in (0, 2):  # 5:4 and 21:9 keep the complete stock suffix.
                        self.assertEqual(dst[colon:], src[colon:])
                    else:
                        self.assertEqual(dst[centre - 2:centre + 2], src[centre - 2:centre + 2])
                    self.assertEqual(dst[:5] + dst[-5:], src[:5] + src[-5:])

    def test_reject_wrong_source_directory_and_overflow(self):
        ops = json.loads(self.spec)["ops"]
        with self.assertRaisesRegex(ValueError, "language block"):
            badges.install(self.resources[:-1], ops)
        with patch.object(badges, "LIMIT", 0x6EA70307):
            with self.assertRaisesRegex(ValueError, "overlap"):
                badges.install(self.resources, ops)
        ops[395]["new"] = ""
        with self.assertRaisesRegex(ValueError, "directory"):
            badges.install(self.resources, ops)

    def test_1v_only_changes_the_eight_bitmaps_and_their_pointers(self):
        builds = ROOT / "builds"
        parent = json.loads((builds / "e-p3-v27-vignette.json").read_bytes())["ops"]
        result = trial.build()
        self.assertEqual(result, json.loads((builds / "e-p3-v27-vignette-font.json").read_bytes()))
        ops = result["ops"]
        self.assertEqual([i for i, (a, b) in enumerate(zip(parent, ops, strict=True)) if a != b], [392, 395])
        self.assertEqual(ops[395] | {"new": parent[395]["new"]}, parent[395])
        self.assertEqual(ops[395]["new"], "00e0a66e2ce2a66ea8e6a66ebce8a66e98eca66e1cefa66eb0f3a66e84f6a66e")
        self.assertEqual(ops[392]["offset"], "0x46cbe0")
        data = bytes.fromhex(ops[392]["parts"][0]["hex"])
        self.assertEqual(sha256(data).hexdigest(), "cdabf7bcb93963ea6774fa12cbd01ac50b8f1993ec780e80a53248d96a2fe3f2")
        with self.assertRaisesRegex(ValueError, "directory"):
            badges.install(self.resources, parent)

    def test_1v_refuses_bad_inputs_and_pack(self):
        with patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(ValueError, "stock E085"):
                trial.build()
        with patch.object(trial, "source", return_value=[]):
            with self.assertRaisesRegex(ValueError, "directory"):
                trial.build()
        with patch.object(trial, "apply", return_value=(b"", {})), patch.object(trial, "verify", return_value=["pack"]):
            with self.assertRaisesRegex(ValueError, "pack"):
                trial.build()
        with patch.object(trial, "apply", return_value=(b"", {})), patch.object(trial, "verify", return_value=[]):
            with self.assertRaisesRegex(ValueError, "did not reproduce"):
                trial.build()


if __name__ == "__main__":
    unittest.main()
