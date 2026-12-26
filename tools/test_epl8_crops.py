"""Rebuild the pinned E126 trials, including every copied menu record."""
import json
from pathlib import Path
from struct import unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epl8_crops import candidate, STOCK
from make import apply, verify
from oe import unpack


class CropTrials(unittest.TestCase):
    def test_wrong_body(self):
        with self.assertRaisesRegex(ValueError, 'E-PL8 stock'):
            candidate(b'', [5])

    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_trials(self):
        stock = (Path('firmware') / STOCK).read_bytes()
        for ids, name in [([5], '54'), ([6], '21'), ([8], '219'), ([7], 'xpn'),
                          ([5, 6, 8, 7], 'crops')]:
            with self.subTest(name=name):
                spec = candidate(stock, ids)
                self.assertEqual(spec, json.loads(Path(f'builds/e-pl8-v27-{name}.json').read_text()))
                image, edits = apply(stock, spec['ops'])
                self.assertEqual(verify(stock, image, edits), [])
                self.check_menu(unpack(image)[0][0].code, ids)

    def check_menu(self, main, ids):
        def pointer(offset):
            return unpack_from('<I', main, offset)[0] - 0x7d971020

        def text(record):
            start = pointer(record + 8)
            return main[start:main.index(b'\0', start)].decode('ascii')

        selector = pointer(0x33c0f4)
        choices = [1, 3, 2, 4, 9, *ids]
        self.assertEqual(list(main[selector:selector+main[0x33c0fc]]), choices)
        self.assertEqual(main[0xce5772], len(choices))
        self.assertEqual(main[0xcc71ea], len(choices))
        count = len(choices)
        self.assertEqual(main[0xcc4832], count)
        self.assertEqual(main[0xcbd4a0], count)
        self.assertEqual(unpack_from(f'<{count}H', main, pointer(0xa16cfb)), tuple(choices))
        for index, col in enumerate([0, 13, 11, 8, 7, 6, 5, 3]):
            start = pointer(0xa16cec) + index * main[0xa16d21]
            self.assertEqual(unpack_from('<H', main, start)[0], col)
            for i, slot in enumerate(ids, 5):
                for axis, table in enumerate((0x5e1650, 0x5e17dc)):
                    field = start + 2*i + (main[0xa16d0c] if axis else 2)
                    expected = table + 44*(slot-1) + 2*col
                    self.assertEqual(main[field:field+2], main[expected:expected+2])
        for i, slot in enumerate(ids, 5):
            for addr in [0xcc4834, 0xcc4838, 0xcbd498, 0xcbd49c]:
                record = pointer(addr) + 12*i
                self.assertEqual(unpack_from('<II', main, record), (slot, 5))
                self.assertEqual(text(record), {5:'5:4', 6:'2:1', 7:'XPN', 8:'21:9'}[slot])
            for addr in [0xcc71ec, 0xce5788]:
                record = pointer(addr) + 12*i
                self.assertEqual(unpack_from('<II', main, record), (slot, 5))
                self.assertEqual(text(record), {5:'5:4', 6:'2:1', 7:'65:24', 8:'21:9'}[slot])
            self.assertEqual(text(pointer(0xce578c) + 12*i), '4608x3456')
            for col, addr in zip([0, 13, 11, 3, 8, 7, 6, 5], [0xce5790, *range(0xce573c, 0xce5770, 8)]):
                offset = (slot-1)*44 + col*2
                w, h = (unpack_from('<H', main, a+offset)[0] for a in [0x5e1650, 0x5e17dc])
                self.assertEqual(text(pointer(addr) + 12*i), f'{w}x{h}')


if __name__ == '__main__':
    unittest.main()
