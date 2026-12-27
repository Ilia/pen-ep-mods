import assert from 'node:assert/strict';
import test from 'node:test';
import { setWatchpoints } from '../../third_party/om-emu/emu/src/core/mem.mjs';
import { start, checkLive } from './live.mjs';
import { press } from './menu.mjs';

const file = process.env.E108_PICKER_IMAGE;
const addresses = [0x6042bb98, 0x6042bb9a, 0x6042bb9c, 0x6042bba4, 0x6042bba6, 0x6042bba8, 0x6042bbaa];
const bank = [0x7e124000, 0xbe124000];

function check({ e, fw }, fn, magnify) {
  assert.deepEqual(addresses.map(p => e.r16(p)), [fn, 44, magnify, 2255, 2075, 85, 16],
    'Fn, Movie, Magnify and four unrelated assignments');
  const expected = fw.rom.subarray(0x22fe0, 0x26fe0);
  assert.ok(!expected.every(v => v === 255), 'missing picker bank');
  for (const p of bank) assert.ok(Buffer.from(e.rd(p, 0x4000)).equals(expected), 'changed picker bank');
}

function boot(flashState, fast = true) {
  const lab = start({ file, flashState, fast });
  checkLive(lab, fast);
  return lab;
}

// The English lookup is shared with menu help. Check the selected value
// after OK as well, so a label visible only in help cannot pass.
function navigate(lab, path, label) {
  const labels = new Set();
  const ranges = bank.map(lo => ({ lo, hi: lo + 0x4000, kind: 2, id: 0 }));
  for (const lo of [0xbff44784, 0x7ff44784]) ranges.push({ lo, hi: lo + 0x4000, kind: 1, id: 1 });
  setWatchpoints(ranges, { log({ id, pc, value }) {
    assert.notEqual(id, 0, 'guest wrote to picker bank');
    if (pc === 0x7ea238f3) labels.add(Buffer.from(lab.e.rd(value, 96)).toString('utf16le').split('\0')[0]);
  } });
  try {
    let hash;
    for (const key of path.split(' ')) {
      labels.clear();
      hash = press(lab, key);
    }
    if (label) assert.ok(labels.has(label), `expected ${label}, got ${[...labels].join('|')}`);
    return hash;
  } finally {
    setWatchpoints([], null);
  }
}

function assign(fn, magnify) {
  const lab = boot();
  check(lab, 15132, 2268);
  navigate(lab, 'MENU UP RIGHT DOWN RIGHT DOWN OK MENU MENU UP UP RIGHT DOWN RIGHT RIGHT RIGHT');
  const picture = navigate(lab, Array(10).fill('DOWN').join(' '), 'Picture Mode');
  const aspect = navigate(lab, 'DOWN', 'Image Aspect');
  assert.notEqual(picture, aspect);
  assert.equal(navigate(lab, 'DOWN UP', 'Image Aspect'), aspect, 'wrap back to Image Aspect');
  assert.equal(navigate(lab, 'UP', 'Picture Mode'), picture);
  navigate(lab, 'MENU');
  check(lab, 15132, 2268);
  navigate(lab, 'RIGHT');
  navigate(lab, Array(fn === 111 ? 10 : 11).fill('DOWN').join(' '), fn === 111 ? 'Picture Mode' : 'Image Aspect');
  navigate(lab, 'OK');
  check(lab, fn, 2268);
  navigate(lab, 'DOWN RIGHT');
  navigate(lab, Array(magnify === 111 ? 8 : 9).fill('DOWN').join(' '), magnify === 111 ? 'Picture Mode' : 'Image Aspect');
  navigate(lab, 'OK');
  check(lab, fn, magnify);
  navigate(lab, 'MENU MENU MENU MENU');
  check(lab, fn, magnify);
  const writer = boot(lab.e.flashStateDoc());
  check(writer, fn, magnify);
  const { flash } = writer.e.flashStateDoc();
  assert.ok(flash.length);
  for (const fast of [true, false]) check(boot({ flash: structuredClone(flash) }, fast), fn, magnify);
}

if (file) {
  test('E108: Fn Picture Mode and Magnify Image Aspect persist independently', () => assign(111, 271));
  test('E108: Fn Image Aspect and Magnify Picture Mode persist independently', () => assign(271, 111));
}
