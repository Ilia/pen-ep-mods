// Reverse the Live Control list so the first candidate exposure is XPN.
// The stock control wraps from 4:3 to portrait instead.
import assert from 'node:assert/strict';
import test from 'node:test';
import { STOCK } from '../../emulator/check_e085_lv.mjs';
import { boot, capture, press } from '../../emulator/e085/session.mjs';
import { attachRawEngine } from '../../emulator/e085/raw-engine.mjs';
import { checkRawFiles, rawShot } from '../../emulator/e085/raw-capture.mjs';
import { buildFat16 } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';

// Large JPEG width, height and virtual-card size. The model does not
// encode real pixels. These sizes are specific to the no-lens input.
const native = [[1, 4032, 3024, 3090432], [3, 4032, 2272, 2328320],
  [2, 4032, 2688, 2724608], [4, 3024, 3024, 2328320], [9, 2272, 3024, 1749056]];
const extra = [[5, 3776, 3024, 2876992], [6, 4032, 2016, 2053952],
  [8, 4032, 1728, 1779584], [7, 4032, 1488, 1535680]];

async function replay(image, choices, name) {
  const { img } = buildFat16({ entries: [{ name: 'DCIM', dir: { entries: [] } }] }, { sizeMiB: 192 });
  const lab = await boot(image, { card: img });
  attachRawEngine(lab.e);
  const keys = sequence => { for (const key of sequence.split(' ')) press(lab, key); };
  keys('OK DOWN DOWN DOWN LEFT LEFT OK');
  keys('OK UP UP UP UP RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT OK');
  const previous = new Map();
  for (const [i, aspect] of choices.toReversed().entries()) {
    keys(i ? 'OK LEFT OK' : 'OK DOWN DOWN DOWN LEFT OK');
    const shooting = () => {
      const s = capture(lab);
      assert.deepEqual([s.guiSuper, s.guiState, s.picture, s.aspect], [2, 3, 104, aspect[0]]);
    };
    shooting();
    const shot = { mode: 104, variant: 1, effect: 6, strength: 1280, name, aspect };
    const records = rawShot(lab, shot);
    shooting();
    checkRawFiles(img, previous, i + 1, records, shot);
  }
  assert.equal(previous.size, 2 * choices.length);
}

test('E085 RAW: stock ART 5 saves five native crops and their JPEGs', () => replay(STOCK, native));
const candidate = process.env.E085_EXIF_IMAGE;
if (candidate) test('E085 RAW: TRI-X 400 saves nine centred crops and their JPEGs',
  () => replay(candidate, [...native, ...extra], 'TRI-X 400'));
