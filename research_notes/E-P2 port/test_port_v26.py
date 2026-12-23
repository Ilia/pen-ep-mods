"""Host checks for the E-P2 porter (the parts written so far: core + area_base). Run: python3 -I -m unittest test_port_v26"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import port_v26 as p  # noqa: E402


class Ids(unittest.TestCase):
    def test_text_ids_follow_the_strings(self):
        for t1, t2 in ((58, 59), (63, 64), (418, 432), (451, 465), (665, 683)):
            self.assertEqual(p.text(t1), t2)
            self.assertEqual(p.TEXTS1[t1], p.TEXTS2[t2])

    def test_record_less_text_is_refused(self):
        with self.assertRaises(p.Unmapped):
            p.text(105)

    def test_setting_by_prm_tag(self):
        self.assertEqual(p.setting(429), 431)
        self.assertEqual(p.setting(264), 266)

    def test_gui_is_text_plus_58(self):
        self.assertEqual(p.gui(58 + 56), 59 + 58)
        with self.assertRaises(p.Unmapped):
            p.gui(10)

    def test_text_ram_table(self):
        self.assertEqual(p.TEXT_RAM, (0xAFE8F234, 0xAFEBF29C))


class Registry(unittest.TestCase):
    def test_conflicting_answers_refused(self):
        p.addr(0x6F000010, 0x6F000020, "V", "test")
        p.addr(0x6F000010, 0x6F000020, "V", "test again")
        with self.assertRaises(p.Refused):
            p.addr(0x6F000010, 0x6F000030, "V", "other")

    def test_unknown_address_is_unmapped(self):
        with self.assertRaises(p.Unmapped):
            p.T(0x6F000123)

    def test_alias_and_placement(self):
        p.setup_placement()
        self.assertEqual(p.T(0x6F33A080), 0x6F33DD80)
        self.assertEqual(p.T(0xAF33A080), 0xAF33DD80)
        self.assertEqual(p.T(0x6F1B1A00), 0x6F1B1A00)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p.setup_placement()
        import area_base
        cls.ports = {x.i: x for x in area_base.ports()}

    def test_every_base_op_once(self):
        self.assertEqual(sorted(self.ports), [0, 1, 2, 3, 140, 141, 155, 156, 428, 429])

    def test_startup_stub_targets(self):
        new = self.ports[2].new
        self.assertIn((0xAF395BD9).to_bytes(4, "little"), new)                 # '6' goes to the E-P2 minor digit
        call = 0x6F1B1A00 + 8 + int.from_bytes(new[9:13], "little", signed=True)
        self.assertEqual(call, 0x6F54DB08)                                    # replays the E-P2 start-up call

    def test_exif_stub_reads_e_p2_ctx_offset(self):
        self.assertIn((28416).to_bytes(2, "little"), self.ports[429].new[:8])
        self.assertNotIn((28216).to_bytes(2, "little"), self.ports[429].new[:8])

    def test_ops_apply_to_e_p2_stock(self):
        ops = [p.emit(x) for x in self.ports.values()]
        stock = (p.ROOT / "firmware" / p.STOCK2).read_bytes()
        patched, edits = p.make.apply(stock, ops)
        self.assertEqual(p.make.verify(stock, patched, edits), [])


if __name__ == "__main__":
    unittest.main()
