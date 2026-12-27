import assert from 'node:assert/strict';
import test from 'node:test';
import { attachRawEngine } from './raw-engine.mjs';

function device(options) {
  const events = [], lines = [], store = new Map();
  let dev, driven;
  const intc = {
    drive: n => { driven = n; },
    setLine(n, on) { assert.equal(n, 100); lines.push(on); },
  };
  attachRawEngine({
    m: { devices: { intc } }, store, labMs: () => 17,
    block(base, name, d) { assert.equal(base, 0x9a000000); dev = d; },
    at(t, fn) { assert.equal(t, 22); events.push(fn); },
    deny(...args) { throw Error(args.join(':')); },
  }, options);
  assert.equal(driven, 100);
  function write(offset, value, width = 4) {
    const a = 0x9a000000 + offset;
    if (!dev.write(a, value, width)) store.set(a, value);
  }
  const read = (offset, width = 4) => dev.read(0x9a000000 + offset, width, false);
  assert.deepEqual([read(4), read(8), read(0x140)], [0, 0, 0], 'uninitialised RAW hardware');
  for (const [a, v] of [[0, 2], [8, 508], [0xc0, 0], [0x104, 0x0be00ff0], [0x108, 3040], [0, 0]]) write(a, v);
  return { read, write, events, lines, store };
}

test('E085 RAW: masked completion, pending IRQ, acknowledge and reset', () => {
  const { read, write, events, lines, store } = device();
  assert.equal(read(0xc0), undefined);
  assert.equal(store.get(0x9a0000c0), 0);
  for (const a of [0x44, 0x84, 0x88, 0x8c, 0x90, 0x94, 0xc4, 0xc8, 0xcc,
    0xd0, 0xd4, 0xd8, 0xdc, 0xe0, 0x100]) write(a, 0);
  write(8, 8);
  write(0x48, 1);
  assert.throws(() => write(0x48, 1), /overlapping/);
  assert.deepEqual([read(4), read(8), read(0x140)], [0, 8, 0]);
  events.shift()();
  assert.throws(() => write(0x48, 1), /overlapping/);
  assert.deepEqual([read(4), read(0x140), read(0x16c), lines.at(-1)], [4, 12403200, 0, false]);
  write(8, 508);
  assert.equal(lines.at(-1), true);
  write(4, 8);
  assert.equal(lines.at(-1), true);
  write(4, 2047);
  assert.deepEqual([read(4), lines.at(-1), read(0x140)], [0, false, 12403200]);
  assert.ok(!store.has(0x9a000004));
  write(0, 14);
  assert.equal(read(0x140), 0);
  write(0, 0);
  write(0x48, 1);
  write(0, 2);
  events.shift()();
  assert.deepEqual([read(4), read(0x140), lines.at(-1)], [0, 0, false]);
  write(0, 0);
  write(0x48, 1);
  events.shift()();
  assert.equal(lines.at(-1), true);
  write(0, 2);
  assert.deepEqual([read(4), read(0x140), lines.at(-1)], [0, 0, false]);

  const bad = device({ encodeError: true });
  bad.write(0x48, 1);
  bad.events.shift()();
  assert.deepEqual([bad.read(4), bad.read(0x140), bad.lines.at(-1)], [8, 0, true]);
  bad.write(4, 4);
  assert.equal(bad.lines.at(-1), true);
  bad.write(4, 8);
  assert.equal(bad.lines.at(-1), false);
});

test('E085 RAW: reject other registers, access widths and unsupported jobs', () => {
  const { read, write, events } = device();
  assert.throws(() => read(4, 2), /r:2583691268:2:0:false/);
  assert.throws(() => read(0x144), /r:2583691588:4:0:false/);
  assert.throws(() => write(8, 12, 2), /w:2583691272:2:12:false/);
  assert.throws(() => write(0x140, 2), /w:2583691584:4:2:false/);
  for (const [a, bad, ok, why] of [[0, 2, 0, /reset/], [0xc0, 1, 0, /direction/],
    [0x104, 0x0be00ff1, 0x0be00ff0, /window/], [0x108, 3039, 3040, /height/]]) {
    write(a, bad);
    assert.throws(() => write(0x48, 1), why);
    write(a, ok);
  }
  write(0x48, 2);
  assert.equal(events.length, 0);
});
