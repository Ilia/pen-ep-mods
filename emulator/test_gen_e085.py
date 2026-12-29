"""Keep the E085 peripheral changes reproducible from the E101 sources."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_e085 as gen


class Generator(unittest.TestCase):
    def test_boot_source(self):
        raw = (gen.SRC / "e101.mjs").read_text()
        generated = gen.port(gen.main_header(raw), gen.table(), set())
        self.assertEqual(generated, (gen.OUT / "e085.mjs").read_text().split("\n", 1)[1])
        for invalid in ("", raw + raw):
            with self.assertRaisesRegex(ValueError, "first-stage load site"):
                gen.main_header(invalid)

    def test_device_source(self):
        raw = (gen.SRC / "e101dev.mjs").read_text()
        generated = gen.port(gen.bit_search(raw), gen.table(), set())
        self.assertEqual(generated, (gen.OUT / "e085dev.mjs").read_text().split("\n", 1)[1])
        for invalid in ("", raw + raw, raw.replace("o === 0x104", "o === 0x108")):
            with self.assertRaisesRegex(ValueError, "leading-bit register"):
                gen.bit_search(invalid)


if __name__ == "__main__":
    unittest.main()
