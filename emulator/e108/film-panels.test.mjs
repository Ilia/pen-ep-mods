// The Picture Mode list draws six icon-prefixed labels together. Live
// Control uses a separate plain label for the highlighted ART slot.
import assert from 'node:assert/strict';
import test from 'node:test';
import { stock } from './boot.mjs';
import { start, checkLive } from './live.mjs';
import { press } from './menu.mjs';
import { setWatchpoints } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const image = process.env.E108_FILM_IMAGE;
const directory = 0xbff44784;
const plain = [67, 68, 66, 65, 64, 69];
const icons = [597, 598, 599, 600, 601, 602];
const original = ['Pop Art', 'Soft Focus', 'Pale&Light Color', 'Light Tone', 'Grainy Film', 'Pin Hole'];
const films = ['LEICA M', 'PRO-MIST', 'ORANGE & TEAL', 'EVERYTHING', 'TRI-X 400', 'CINE 800'];
const stockPanels = [
  '3500f9837f7c40b9024dd161b6e207551a187e3e2ac384f39f41c0083f0c4c43',
  '747ef267f0a537fdfb4e5918f303f0c7499654efa654c126431f0d809d5d8d4d',
  'be0508ec24b3e5d2788b3b9b0d71dea6cbaf63d2f4594ba47680f4bd1a8c0a0f',
  'd0dd6f011b16cb80b2eaaffa2c428a72fcb52282ff46f6e277d23d377f1c8f99',
  '54f5dda46170f3fcd9e7f34ee9d46e224b5e79a9049c43070c969a16ba6c4cfd',
  'ce07f0a5bc57e0045d1051fcb494e11e010e34a0d916f881428d12948382053f',
  'a3e5e2c66b7ba233b3c5cde13fb9193b6c1834d52d2cd1fbd9f2c88c809e8727',
];
const panels = [
  'f0848b2a1b56e0b08a68f0c512e633da26524dc305b8c98fec893b8c4ea5603e',
  '69a38ad80c06b67bca8d02cea617180c7fe27c5b69610b4c6e2306045497d6da',
  'a813229693e4269a4b0ff6560e026765fd5ce07b436ee2dbf3efc88c47b9ee2b',
  '55c56ad3e6a9403375bb68b83ed8809be137b1a29415545bcd117a13b6a22554',
  '3081727ba31ccb9dee3ba8fbc2a069c8cb48a0452415354eb728f7808720c54b',
  '296dffbed50bd5a47fa328c9b6f07142cd1c00e3f89948131692da67a33e1bf8',
  '4003f28050e73caebe68e6bd86dff4b5ce13a4203b99c2279b6022524f513867',
];

function checkLabels(e, names) {
  const codes = ['03F', '041', '042', '043', '044', '045'];
  for (const [i, name] of names.entries()) {
    for (const [id, prefix] of [[plain[i], ''], [icons[i], `@A${codes[i]}@`]]) {
      const expected = Buffer.from(prefix + name + '\0', 'utf16le');
      const pointer = e.r32(directory + id * 4);
      assert.deepEqual(Buffer.from(e.rd(pointer, expected.length)), expected, `English ID ${id}`);
    }
  }
}

function english(file, path) {
  const lab = start({ file });
  checkLive(lab, true);
  const keys = `MENU UP RIGHT DOWN RIGHT DOWN OK MENU ${path}`;
  for (const key of keys.split(' ')) press(lab, key);
  checkLabels(lab.e, file === stock ? original : films);
  return lab;
}

function render(lab, key, expected) {
  const seen = new Set();
  const ranges = [...plain, ...icons].flatMap(id =>
    [directory, directory - 0x40000000].map(base => {
      const lo = base + 4 * id;
      return { lo, hi: lo + 4, kind: 1, id };
    }));
  setWatchpoints(ranges, { log({ id, pc }) {
    assert.equal(pc, 0x7ea238f3, 'English lookup');
    seen.add(id);
  } });
  try {
    const hash = press(lab, key);
    assert.deepEqual([...seen], expected, 'Picture Mode label IDs');
    return hash;
  } finally {
    setWatchpoints([], null);
  }
}

function replay(file) {
  const live = english(file, 'OK UP RIGHT RIGHT RIGHT RIGHT');
  const hashes = plain.map(id => render(live, 'RIGHT', [id]));
  const list = english(file, 'MENU RIGHT DOWN DOWN RIGHT DOWN DOWN DOWN DOWN');
  hashes.push(render(list, 'DOWN', icons));
  return hashes;
}

if (image) test('E108: six English film names in Live Control and the Picture Mode list', () => {
  assert.deepEqual(replay(stock), stockPanels);
  assert.deepEqual(replay(image), panels);
});
