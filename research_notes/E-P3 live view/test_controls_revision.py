"""Camera regressions against the pinned E085 Group 2 image."""
import json
from hashlib import sha256
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_controls import ROOT
from controls_revision import build, build_fn, revise


class Revision(unittest.TestCase):
    def setUp(self):
        self.ops = json.loads((ROOT / "builds/e-p3-v27-controls.json").read_bytes())["ops"]

    def test_rebuild_live_trial(self):
        result = build()
        self.assertEqual(result, json.loads((ROOT / "builds/e-p3-v27-controls-live.json").read_bytes()))
        self.assertEqual(result["name"], "e-p3-v27-controls-live")
        self.assertIn("#201", result["description"])
        ops = result["ops"]
        self.assertEqual(len(ops), len(self.ops))
        self.assertEqual([i for i, old in enumerate(self.ops) if ops[i] != old], [8, 390, 515, 566, 578])
        self.assertEqual(bytes.fromhex(ops[8]["new"]).decode("utf-16le"), "%X.H\0")

    def test_refuses_bad_repack(self):
        with patch("build_controls.build", return_value={"ops": self.ops, "stock": "test"}), \
                patch.object(Path, "read_bytes", return_value=b"stock"), \
                patch("controls_revision.revise"), \
                patch("build_controls.apply", return_value=(b"trial", {})), \
                patch("build_controls.verify", return_value=["bad checksum"]) as verify:
            with self.assertRaisesRegex(ValueError, "bad checksum"):
                build()
            verify.return_value = []
            with self.assertRaisesRegex(ValueError, "differs from the live controls trial"):
                build()

    def test_menu_labels(self):
        before = bytes.fromhex(self.ops[566]["new"])
        revise(self.ops)
        data = {(o["block"], int(o["offset"], 16)): bytes.fromhex(o["new"])
                for o in self.ops if "new" in o}
        names = data[0, 0x4749E0]
        self.assertEqual(names[384:], before[384:])
        self.assertEqual([names[i:i+64].decode("utf-16le").rstrip("\0") for i in range(0, 384, 64)],
                         ["Battery %", "Focus meter", "Film name", "Peaking", "Peaking level", "Zebra"])
        self.assertEqual(data[1, 0x58FE28], "Min shutter".encode("utf-16le").ljust(36, b"\0"))
        self.assertEqual(self.ops[578]["note"], "English 136: Min shutter")

    def test_only_buttons_overlay_and_labels_change(self):
        edits = [o.copy() for o in self.ops]
        revise(edits)
        self.assertEqual([i for i, pair in enumerate(zip(self.ops, edits)) if pair[0] != pair[1]], [390, 515, 566, 578])
        self.assertEqual(edits[515]["expect_sha256"], sha256(b"\xff" * 3020).hexdigest())
        self.assertEqual(edits[515]["note"], "Allow live HSSC for shooting aids and preserve AF priority")
        self.assertEqual(bytes.fromhex(edits[515]["new"])[0x1e2:0x1eb], bytes.fromhex("fcaa0ded5a60f8eefb"))
        action = bytes.fromhex(edits[390]["new"])
        self.assertEqual(len(action), 510)
        self.assertEqual(action[0xc4:0xd3].hex(), "a000c90d8024dd0e17dfffc01028fe")
        self.assertEqual(edits[390]["note"], "Fn shortcuts with active program before the first dial sample")
        self.assertEqual(action[0x170:], bytes.fromhex(self.ops[390]["new"])[0x170:])

    def test_wrong_inputs(self):
        for index, why in [(566, "overlay labels"), (578, "shutter label"), (390, "Fn callback"), (515, "marks overlay")]:
            with self.subTest(index=index):
                edits = [o.copy() for o in self.ops]
                edits[index]["new"] = edits[index]["new"][:-2]
                before = [o.copy() for o in edits]
                with self.assertRaisesRegex(ValueError, why):
                    revise(edits)
                self.assertEqual(edits, before)
        with patch.object(build_fn, "assemble", return_value=b""):
            with self.assertRaisesRegex(ValueError, "cold-start code"):
                revise(self.ops)
        with patch("controls_revision.link", return_value=b""):
            with self.assertRaisesRegex(ValueError, "live overlay"):
                revise(self.ops)
        self.ops.append(dict(block=0, offset=hex(0x46BBE0 + 3019), new="00"))
        with self.assertRaisesRegex(ValueError, "overlap"):
            revise(self.ops)


if __name__ == "__main__":
    unittest.main()
