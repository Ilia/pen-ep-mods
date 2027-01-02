"""Rebuild the pinned E126 trials, including every copied menu record."""
import json
from pathlib import Path
from struct import unpack_from
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epl8_crops import candidate, STOCK
import epl8_crop_display as display
import epl8_crop_panel as panel
import epl8_crop_review as review
import epl8_crop_badge as badge
import epl8_crop_fn as crop_fn
import epl8_fn_direct as direct
import epl8_sd_probe as probe
import epl8_sd_bank as bank
import epl8_exif as exif
from make import apply, verify
from oe import unpack


class CropTrials(unittest.TestCase):
    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_art14_live(self):
        trial = bank.candidate((Path('firmware') / STOCK).read_bytes(), bank.PARENT.read_bytes(), 'live')
        self.assertEqual(trial, json.loads(Path('builds/e-pl8-v27-crops-sd-14-4.json').read_bytes()))
        previous = json.loads(Path('builds/e-pl8-v27-crops-sd-14-3.json').read_bytes())
        self.assertEqual([new['offset'] for old, new in zip(previous['ops'], trial['ops'], strict=True)
                          if old != new], ['0x3a400', '0x4a620e', '0x469e77', '0x4742bf', '0x475d48', '0x475e7d'])

    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_art14_single(self):
        trial = bank.candidate((Path('firmware') / STOCK).read_bytes(), bank.PARENT.read_bytes(), 'single')
        self.assertEqual(trial, json.loads(Path('builds/e-pl8-v27-crops-sd-14-3.json').read_bytes()))
        previous = json.loads(Path('builds/e-pl8-v27-crops-sd-14-2.json').read_bytes())
        ops = {op['offset']: op for op in trial['ops'] if op['block'] == 0}
        for op in previous['ops']:
            if op['block'] == 0 and op['offset'] == '0x3a400':
                self.assertTrue(ops[op['offset']]['new'].startswith(op['new']))
            else:
                self.assertIn(op, trial['ops'])

    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_art14_passes(self):
        trial = bank.candidate((Path('firmware') / STOCK).read_bytes(), bank.PARENT.read_bytes(), 'passes')
        self.assertEqual(trial, json.loads(Path('builds/e-pl8-v27-crops-sd-14-2.json').read_bytes()))
        previous = json.loads(Path('builds/e-pl8-v27-crops-sd-14.json').read_bytes())
        changed = [new['offset'] for old, new in zip(previous['ops'], trial['ops'], strict=True)
                   if old != new]
        self.assertEqual(changed, ['0x3a400'])

    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_art14(self):
        trial = bank.candidate((Path('firmware') / STOCK).read_bytes(), bank.PARENT.read_bytes(), True)
        self.assertEqual(trial, json.loads(Path('builds/e-pl8-v27-crops-sd-14.json').read_bytes()))
        parent = json.loads(bank.PARENT.read_bytes())
        self.assertEqual([op for op in trial['ops'] if op['block']],
                         [op for op in parent['ops'] if op['block']])

    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_sd_bank(self):
        stock = (Path('firmware') / STOCK).read_bytes()
        parent = bank.PARENT.read_bytes()
        for body, source in [(b'', parent), (stock, parent + b' ')]:
            with self.assertRaisesRegex(ValueError, 'pinned ORF revision'):
                bank.candidate(body, source)
        trial = bank.candidate(stock, parent)
        self.assertEqual(trial, json.loads(Path('builds/e-pl8-v27-crops-sd-bank-4.json').read_bytes()))
        # This camera comparison isolates the phase byte from every other edit.
        previous = json.loads(Path('builds/e-pl8-v27-crops-sd-bank-3.json').read_bytes())
        loader = next(op for op in previous['ops'] if op['offset'] == '0x3a400')
        data = bytearray.fromhex(loader['new'])
        self.assertEqual(data[0x69:0x6b], b'\x80\x02')
        data[0x6a] = 3
        loader['new'] = data.hex()
        self.assertEqual(trial['ops'], previous['ops'])
        for old, new in zip(json.loads(parent)['ops'], trial['ops']):
            if old['block'] or 'parts' in old:
                self.assertEqual(new, old)
        # An omitted redirect must be detected before a new digest is pinned.
        with patch.object(bank, 'overlay'):
            with self.assertRaisesRegex(ValueError, 'differs from guest replay'):
                bank.candidate(stock, parent)

    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_orf_description(self):
        stock = (Path('firmware') / STOCK).read_bytes()
        parent = Path('builds/e-pl8-v27-crops-exif.json').read_bytes()
        for body, source in [(b'', parent), (stock, parent + b' ')]:
            with self.assertRaisesRegex(ValueError, 'built-in EXIF'):
                exif.orf_candidate(body, source)
        with patch.object(exif, 'link', return_value=b'\0'):
            with self.assertRaisesRegex(ValueError, 'did not reproduce'):
                exif.orf_candidate(stock, parent)
        trial = exif.orf_candidate(stock, parent)
        self.assertEqual(trial, json.loads(Path('builds/e-pl8-v27-crops-exif-2.json').read_bytes()))
        self.assertEqual(trial['ops'][:-1], json.loads(parent)['ops'][:-1])
        self.assertEqual(trial['ops'][-1]['offset'], '0x3d600')

    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_sd_probe(self):
        stock = (Path('firmware') / STOCK).read_bytes()
        parent = probe.PARENT.read_bytes()
        for body, source in [(b'', parent), (stock, parent + b' ')]:
            with self.assertRaisesRegex(ValueError, 'pinned badge'):
                probe.candidate(body, source)
        trial = probe.candidate(stock, parent)
        self.assertEqual(trial, json.loads(Path('builds/e-pl8-v27-crops-sd-probe.json').read_bytes()))
        self.assertEqual(trial['ops'][:-2], json.loads(parent)['ops'])
        self.assertEqual([(op['block'], op['offset']) for op in trial['ops'][-2:]],
                         [(0, '0xe0bdc9'), (0, '0x3a400')])

    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_direct_badge(self):
        stock = (Path('firmware') / STOCK).read_bytes()
        parent = badge.PARENT.read_bytes()
        for body, source in [(b'', parent), (stock, parent + b' ')]:
            with self.assertRaisesRegex(ValueError, 'stock-Fn film'):
                badge.candidate(body, source)
        trial = badge.candidate(stock, parent)
        self.assertEqual(trial, json.loads(Path('builds/e-pl8-v27-crops-film-2.json').read_bytes()))
        self.assertEqual(trial['ops'][:-5], json.loads(parent)['ops'])
        main = unpack(apply(stock, trial['ops'])[0])[0][0].code
        count, table = unpack_from('<II', main, 0xcc2ca0)
        icons, end = unpack_from('<II', main, 0xc5fb7c)
        self.assertEqual((count, main[0xc5fb79], end-icons), (9, 9, 144))
        rows = dict(unpack_from('<II', main, table-0x7d971020+16*i) for i in range(count))
        self.assertEqual(sorted(rows.values()), list(range(1,10)))
        actual = [unpack_from('<I', main, icons-0x7d971020+16*(rows[i]-1)+12)[0]
                  for i in (1,3,2,4,9,5,6,8,7)]
        self.assertEqual(actual, [0x1dd,0x1dc,0x1de,0x94d,0x1df,0xf02,0xf03,0xf04,0xf05])

    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_direct_fn(self):
        stock = (Path('firmware') / STOCK).read_bytes()
        parent = direct.PARENT.read_bytes()
        for body, source in [(b'', parent), (stock, parent + b' ')]:
            with self.assertRaisesRegex(ValueError, 'pinned crop'):
                direct.candidate(body, source)
        for n, m in [(58, 116), (60, 116), (59, 0), (59, 225)]:
            with patch.object(direct, 'assemble', return_value=(bytes(n), bytes(m))):
                with self.assertRaisesRegex(ValueError, 'Fn space'):
                    direct.candidate(stock, parent)
        trial = direct.candidate(stock, parent)
        self.assertEqual(trial, json.loads(Path('builds/e-pl8-v27-crops-fn-2.json').read_text()))
        original = json.loads(parent)['ops']
        changes = [(a, b) for a, b in zip(original, trial['ops']) if a != b]
        self.assertEqual(len(changes), 1)
        old, new = changes[0]
        self.assertEqual(old['offset'], '0x37cec0')
        for span in [slice(0, 0x60), slice(0x98, None)]:
            self.assertEqual(bytes.fromhex(old['new'])[span], bytes.fromhex(new['new'])[span])
        self.assertEqual([op['offset'] for op in trial['ops'][len(original):]], ['0xe9cf00', '0x9da5e5'])

    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_fn_trial(self):
        inputs = [(Path('firmware') / STOCK).read_bytes(), crop_fn.CROPS.read_bytes(), crop_fn.FN.read_bytes()]
        for i in range(3):
            changed = inputs.copy()
            changed[i] += b' '
            with self.assertRaisesRegex(ValueError, 'display-4'):
                crop_fn.candidate(*changed)
        trial = crop_fn.candidate(*inputs)
        self.assertEqual(trial, json.loads(Path('builds/e-pl8-v27-crops-fn.json').read_text()))
        self.assertEqual(trial['ops'][:-18], json.loads(inputs[1])['ops'])
        self.assertEqual(trial['ops'][-18:], json.loads(inputs[2])['ops'])

    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_review_trial(self):
        stock = (Path('firmware') / STOCK).read_bytes()
        parent = review.PARENT.read_bytes()
        for body, source in [(b'', parent), (stock, parent + b' ')]:
            with self.assertRaisesRegex(ValueError, 'display-3'):
                review.candidate(body, source)
        trial = review.candidate(stock, parent)
        self.assertEqual(trial, json.loads(Path('builds/e-pl8-v27-crops-display-4.json').read_text()))
        self.assertEqual(trial['ops'][:-2], json.loads(parent)['ops'])
        self.assertEqual([(o['block'], int(o['offset'],16), len(bytes.fromhex(o['new'])))
                          for o in trial['ops'][-2:]], [(0,0x73fa75,15), (0,0x73fb48,15)])

    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_panel_trial(self):
        stock = (Path('firmware') / STOCK).read_bytes()
        parent = panel.PARENT.read_bytes()
        for body, source in [(b'', parent), (stock, parent + b' ')]:
            with self.assertRaisesRegex(ValueError, 'display-2'):
                panel.candidate(body, source)
        with patch.object(panel, 'panel_data', return_value=(bytes(0xf41), bytes(16))):
            with self.assertRaisesRegex(ValueError, 'panel space'):
                panel.candidate(stock, parent)
        trial = panel.candidate(stock, parent)
        self.assertEqual(trial, json.loads(Path('builds/e-pl8-v27-crops-display-3.json').read_text()))
        main = unpack(apply(stock, trial['ops'])[0])[0][0].code
        for slot, y, height in [(6,80,320), (7,122,236), (8,103,274)]:
            self.assertEqual(unpack_from('<8H', main, 0x5e1bfc+16*slot),
                             (0,y,640,height,0,y,639,y+height-1))
        # Mimic the grid's lookup and subtraction of two, including portrait.
        table = unpack_from('<I', main, 0x9b7c25)[0] - 0x7d971020
        codes = dict(unpack_from('<II', main, table+8*i) for i in range(main[0x9b7c2a]))
        icons = unpack_from('<I', main, 0xc29b84)[0] - 0x7d971020
        ids = [unpack_from('<I', main, icons+16*i+12)[0] for i in range(main[0xc29b81])]
        self.assertEqual([ids[codes[i]-2] for i in range(1,10)],
                         [0x8e8,0x8e9,0x8e7,0xa19,0xf0a,0xf0b,0xf0d,0xf0c,0x8ea])

    def test_wrong_body(self):
        with self.assertRaisesRegex(ValueError, 'E-PL8 stock'):
            candidate(b'', [5])
        with self.assertRaisesRegex(ValueError, 'E-PL8 stock'):
            display.candidate(b'', {})

    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_display_trial(self):
        stock = (Path('firmware') / STOCK).read_bytes()
        base = json.loads(Path('builds/e-pl8-v27-crops.json').read_text())
        with self.assertRaisesRegex(ValueError, 'pinned combined crops'):
            display.candidate(stock, {**base, 'sha256': ''})
        with self.assertRaisesRegex(ValueError, 'pinned combined crops'):
            display.candidate(stock, {**base, 'ops': [], 'sha256': display.DIGEST})
        with patch.object(display, 'display_ops'), self.assertRaisesRegex(ValueError, 'lab edits'):
            display.candidate(stock, base)
        trial = display.candidate(stock, base)
        self.assertEqual(trial, json.loads(Path('builds/e-pl8-v27-crops-display.json').read_text()))
        old = unpack(apply(stock, base['ops'])[0])[0]
        blocks = unpack(apply(stock, trial['ops'])[0])[0]
        main = blocks[0].code
        for slot, height, top in [(6,160,40), (7,118,61), (8,138,51)]:
            self.assertEqual(unpack_from('<5H', main, 0x5ec3c4+10*slot), (slot,320,height,0,top))
        # Only the two display tables, three rectangles and their consumers may change.
        restored = bytearray(main)
        for start, end in [(0xe8000,0xee232), (0x5ec400,0x5ec41e), (0x961a7d,0x961aa1),
                           (0x9c8195,0x9c81a4), (0xc1a145,0xc1a150),
                           (0xd200ac,0xd200dc), (0xd20764,0xd20794)]:
            restored[start:end] = old[0].code[start:end]
        self.assertTrue(restored == old[0].code)
        self.assertTrue(blocks[1].code[:0x7f0] + blocks[1].code[0x7f4:] ==
                        old[1].code[:0x7f0] + old[1].code[0x7f4:])
        self.assertTrue(blocks[2].code == old[2].code)

    @unittest.skipUnless((Path('firmware') / STOCK).exists(), 'requires E126 stock')
    def test_restart_trial(self):
        stock = (Path('firmware') / STOCK).read_bytes()
        first = json.loads(Path('builds/e-pl8-v27-crops-display.json').read_text())
        with self.assertRaisesRegex(ValueError, 'first display trial'):
            display.restart_candidate(stock, {**first, 'sha256': ''})
        second = display.restart_candidate(stock, first)
        self.assertEqual(second, json.loads(Path('builds/e-pl8-v27-crops-display-2.json').read_text()))
        self.assertEqual(first['ops'], second['ops'][:-3])
        main = unpack(apply(stock, second['ops'])[0])[0][0].code
        for site in [0x9c81c6, 0x9c81d1]:
            table = unpack_from('<I', main, site)[0] - 0x7d971020
            self.assertEqual([unpack_from('<I', main, table+8*i)[0] for i in range(main[0x9c81cd])],
                             [2,9,4,3,5,6,8,7])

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
