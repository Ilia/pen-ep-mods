import test from 'node:test';
import assert from 'node:assert/strict';
import { STOCK } from '../check_e085_lv.mjs';
import { aspects, boot, capture, checkNative, keyEvent, plane, press } from './session.mjs';

test('stock order includes portrait 3:4, not XPN; added codes must be distinct', () => {
  const native = [[1, 4032, 3024], [3, 4032, 2272], [2, 4032, 2688], [4, 3024, 3024], [9, 2272, 3024]];
  checkNative(native);
  checkNative([...native, [5, 3776, 3024]]);
  assert.throws(() => checkNative(native.slice(0, 4)), /native aspect/);
  assert.throws(() => checkNative([...native.slice(0, 4), [9, 4032, 1488]]), /native aspect/);
  assert.throws(() => checkNative([...native, [9, 4032, 1488]]), /duplicate aspect/);
});

test('press and release post distinct UI_IN events with a full 16-bit key', () => {
  const pads = new Map(), seen = [];
  const e = { wr: (at, code) => pads.set(at, Buffer.from(code)), post: (at) => seen.push(at) };
  keyEvent(e, 'INFO', false);
  keyEvent(e, 'INFO', true);
  assert.equal(pads.size, 2);
  assert.deepEqual(seen.map((at) => pads.get(at).readUInt32LE(2)), [0x02001205, 0x02011205]);
  for (const at of seen) {
    const b = pads.get(at);
    assert.equal(at + 8 + b.readInt32LE(9), 0x6e7108f9);
    assert.deepEqual([...b.subarray(13)], [0xf0, 20, 0xf0, 0xfc]);
  }
  assert.throws(() => keyEvent(e, 'constructor', false), /Unknown key/);
});

test('the runner refuses stopped emulation and denied device reads', () => {
  const e = { labMs: () => 0, post() {}, wr() {}, at: (_, f) => f(), run: () => ({ why: 'fault' }), denied: [] };
  assert.throws(() => press({ e }, 'OK'), /fault/);
  e.run = () => ({ why: 'labtime' });
  e.denied.push(1);
  assert.throws(() => press({ e }, 'OK'), /refused/);
});

test('plane drops stride padding and reads the last visible pixel', () => {
  const data = Buffer.alloc(896 * 480);
  data[720] = 42;
  data[896] = 3;
  data[479 * 896 + 719] = 9;
  const store = new Map();
  assert.throws(() => plane({ store }), /no 8-bit/);
  store.set(0x9a90004c, 0xae457a00);
  const pixels = plane({ store, rd: (a, n) => {
    assert.equal(a, 0x6e457a00);
    assert.equal(n, data.length);
    return data;
  } });
  assert.equal(pixels.length, 720 * 480);
  assert.equal(pixels[720], 3);
  assert.equal(pixels.at(-1), 9);
});

test('stock E085: real size calls, MENU opens, cursor moves and MENU returns', { skip: !process.env.E085_LV_INTEGRATION }, async () => {
  const lab = await boot(STOCK);
  assert.ok(lab.fw.stock);
  const list = aspects(lab);
  checkNative(list);
  assert.equal(list.length, 5);
  const live = capture(lab);
  assert.equal(live.guiSuper, 2);
  press(lab, 'MENU');
  const menu = capture(lab);
  assert.equal(menu.guiSuper, 3);
  assert.notEqual(menu.screen, live.screen);
  press(lab, 'DOWN');
  assert.notEqual(capture(lab).screen, menu.screen);
  press(lab, 'MENU');
  const back = capture(lab);
  assert.equal(back.guiSuper, 2);
  assert.equal(back.aspect, live.aspect);
});
