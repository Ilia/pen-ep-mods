import assert from 'node:assert/strict';
import test from 'node:test';
import { display } from './screen.mjs';

test('TFT doubles img3, ignores row padding and hides disabled layers with stale addresses', () => {
  const data = Buffer.alloc(448 * 240);
  data[0] = 1;
  data[360] = 1;
  data[239 * 448 + 359] = 2;
  const store = new Map([[0x9a900030, 8], [0x9a900040, 0xad87bf00],
    [0x9a900380, 0x808000], [0x9a900384, 0x8080fe], [0x9a900388, 0x6bff1d]]);
  const e = { store, rd(a, n) {
    assert.equal(a, 0x6d87bf00);
    assert.equal(n, data.length);
    return data;
  } };
  const { rgb, stats } = display(e);
  assert.equal(stats.img3, 8);
  for (const i of [0, 1, 720, 721]) assert.deepEqual([...rgb.slice(3 * i, 3 * i + 3)], [254, 254, 254]);
  assert.deepEqual([...rgb.slice(-6)], [0, 0, 254, 0, 0, 254]);
  assert.deepEqual([...rgb.slice(6, 9)], [40, 40, 40]);
  store.set(0x9a900030, 0x20);
  assert.ok(display({ store, videoRom: 1 }).rgb.every(value => value === 176));
});

test('OSD covers img3 in commit order, preserving partial shade and both nibble positions', () => {
  const data = [Buffer.alloc(448 * 240), Buffer.alloc(448 * 480), Buffer.alloc(448 * 480)];
  data[0][0] = 1;
  data[1][0] = 0x12;
  data[2][0] = 0x10;
  const store = new Map([[0x9a900030, 15], [0x9a900040, 0], [0x9a900044, 1], [0x9a900048, 2],
    [0x9a900384, 0x8080fe], [0x9a900304, 0x0f808096], [0x9a900308, 0x0f808032],
    [0x9a900344, 0x05808000], [0x9a900600, 0x0f6bff1d]]);
  const pixels = Buffer.alloc(720 * 480, 255);
  pixels[720] = 128;
  const { rgb, stats } = display({ store, rd: a => data[a & 3] }, pixels);
  assert.deepEqual(stats, { img3: 4, p4a: 2, p4b: 1, p8: 1 });
  assert.deepEqual([...rgb.slice(0, 6)], [50, 50, 50, 100, 100, 100]);
  assert.deepEqual([...rgb.slice(720 * 3, 722 * 3)], [0, 0, 254, 254, 254, 254]);
});
