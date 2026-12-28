import assert from 'node:assert/strict';
import test from 'node:test';
import { attachRawEngine } from './raw-engine.mjs';

function device(options) {
  const store = new Map(), events = [], lines = [], driven = [];
  const base = 0x9a000000;
  let dev;
  attachRawEngine({
    store, labMs: () => 14, at(t, f) { assert.equal(t, 19); events.push(f); },
    block(a, _, d) { assert.equal(a, base); dev = d; },
    m: { devices: { intc: {
      drive(id) { driven.push(id); },
      setLine(id, high) { assert.equal(id, 100); lines.push(high); },
    } } },
    deny(...args) { throw new Error(args.join(':')); },
  }, options);
  assert.deepEqual(driven, [100]);
  const read = (offset, width = 4) => dev.read(base + offset, width, false);
  function write(offset, v, width = 4) {
    if (dev.write(base + offset, v, width) !== true) store.set(base + offset, v);
  }
  assert.deepEqual([read(4), read(8), read(0x140)], [0, 0, 0]);
  for (const offset of [0x44, 0x80, 0x84, 0x8c, 0x90, 0x94, 0xc8, 0xcc, 0xd0, 0xd4, 0xd8, 0xdc, 0xe0, 0x100]) {
    write(offset, 0);
  }
  for (const [offset, v] of [[0, 2], [8, 508], [0xc0, 0], [0xc4, 7], [0x88, 0xe800e8],
    [0x104, 3472 * 65536 + 4640], [0x108, 3472], [0, 0]]) write(offset, v);
  return { read, write, events, lines, store };
}

test('E108 RAW: IRQ 100 reflects the mask, completion, acknowledgement and reset', () => {
  const { read, write, events, lines, store } = device();
  assert.equal(read(0xc0), undefined);
  write(8, 8);
  write(0x48, 1);
  assert.throws(() => write(0x48, 1), /overlapping/);
  assert.deepEqual([read(4), read(8), read(0x140)], [0, 8, 0]);
  events.shift()();
  assert.deepEqual([read(4), read(0x140), read(0x16c), lines.at(-1)], [4, 4640 * 3472, 0, false]);
  assert.throws(() => write(0x48, 1), /overlapping/);
  write(8, 508);
  assert.equal(lines.at(-1), true);
  write(4, 8);
  assert.equal(lines.at(-1), true);
  write(4, 2047);
  assert.deepEqual([read(4), read(0x140), lines.at(-1)], [0, 4640 * 3472, false]);
  assert.ok(!store.has(0x9a000004));
  write(0x48, 1);
  write(0, 2);
  write(0, 0);
  write(0x48, 1);
  events.shift()();
  assert.deepEqual([read(4), read(0x140), lines.at(-1)], [0, 0, false]);
  events.shift()();
  assert.equal(lines.at(-1), true);
  write(0, 14);
  assert.deepEqual([read(4), read(0x140), lines.at(-1)], [0, 0, false]);
});

test('E108 RAW: encoder error is a separate interrupt cause with no strip length', () => {
  const { read, write, events, lines } = device({ encodeError: true });
  write(0x48, 1);
  events.shift()();
  assert.deepEqual([read(4), read(0x140), lines.at(-1)], [8, 0, true]);
  write(4, 4);
  assert.equal(lines.at(-1), true);
  write(4, 8);
  assert.equal(lines.at(-1), false);
});

test('E108 RAW: reject invalid MMIO, decode, unsupported setup and empty strips', () => {
  const { read, write, events } = device();
  assert.throws(() => read(4, 2), /r:2583691268:2:0:false/);
  assert.throws(() => read(0x144), /r:2583691588:4:0:false/);
  assert.throws(() => write(8, 12, 2), /w:2583691272:2:12:false/);
  assert.throws(() => write(0x140, 2), /w:2583691584:4:2:false/);
  for (const [offset, bad, ok, why] of [[0, 2, 0, /reset/], [0xc0, 1, 0, /decode/],
    [0xc4, 10, 7, /12-bit/], [0x88, 232, 0xe800e8, /pitch/],
    [0x104, 3472 << 16, (3472 << 16) + 4640, /strip/], [0x108, 3471, 3472, /strip/]]) {
    write(offset, bad);
    assert.throws(() => write(0x48, 1), why);
    write(offset, ok);
  }
  write(0x48, 2);
  // The guest uses unsigned integer division, including a partial group.
  write(0x104, (3472 << 16) + 4639);
  assert.throws(() => write(0x48, 1), /pitch/);
  write(0x104, 4640);
  write(0x108, 0);
  assert.throws(() => write(0x48, 1), /strip/);
  assert.equal(events.length, 0);
});
