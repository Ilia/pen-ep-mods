import assert from 'node:assert/strict';
import test from 'node:test';
import { attachFaces, attachImage } from './image.mjs';

function fixture() {
  const raised = new Map();
  const timers = [];
  const intc = {
    drive: id => raised.set(id, false),
    setLine(id, high) {
      assert.ok(raised.has(id));
      raised.set(id, high);
    },
  };
  const e = { m: { devices: { intc } }, store: new Map(), blocks: new Map([[0x9c0, {}]]),
    at: (time, fn) => timers.push([time, fn]), labMs: () => 101.5 };
  const counts = attachImage(e);
  assert.deepEqual([...raised.keys()], [105, 107]);
  const dev = e.blocks.get(0x9c0).dev;
  const get = offset => dev.read(0x9c000000 + offset) ?? e.store.get(0x9c000000 + offset);
  const put = (offset, value, width = 4) => {
    const a = 0x9c000000 + offset;
    if (!dev.write(a, value, width)) e.store.set(a, value);
  };
  function finish() {
    assert.ok(timers.length);
    const [when, fn] = timers.shift();
    assert.equal(when, 102.5);
    fn();
  }
  const state = () => [get(0x48), get(0x4424), raised.get(107), counts.started, counts.finished];
  return { put, get, state, finish, raised, store: e.store };
}

test('E108: the recording pipeline needs JPEG setup and signals the enabled image output', () => {
  const { put, get, state, finish, raised, store } = fixture();
  const start = () => put(0x40, 0x41000200);
  assert.throws(start, /encoder/);
  store.set(0x99404000, 203);
  store.set(0x99404004, 16);
  assert.throws(start, /encoder/);
  store.set(0x99404004, 17);
  store.set(0x99404000, 202);
  assert.throws(start, /encoder/);
  store.set(0x99404000, 203);
  put(0x4020, 0x1a40003);
  put(0x50, 0x1000200);
  assert.throws(() => put(0x40, 0x41000201), /unsupported/);
  start();
  assert.throws(start, /overlapping/);
  assert.equal(raised.get(105), false);
  finish();
  assert.deepEqual(state(), [0x1000000, 0, false, 1, 1]);
  assert.equal(raised.get(105), true);
  assert.equal(get(0x4024), 1);
  put(0x48, 0x1000000);
  assert.equal(raised.get(105), false);
  put(0x4024, 1);
  put(0x50, 0x1040000);
  put(0x40, 0x1000240);
  finish();
  assert.equal(raised.get(105), true);
  assert.deepEqual(state(), [0x1000000, 0, false, 2, 2]);
  put(0x40, 0x41000200);
  assert.throws(() => put(0x40, 0x1000000), /overlapping/);
  finish();
});

test('E108: MENU and MOV have independent IMG masks, status and interrupts', () => {
  const { put, get, state, finish, raised } = fixture();
  const menu = 0x1000000, mov = 0x4000000;
  put(0x50, menu);
  put(0x70, mov);
  put(0x4020, 1);
  put(0x40, menu);
  assert.throws(() => put(0x40, menu), /overlapping/);
  put(0x4420, 1);
  put(0x40, mov);
  assert.throws(() => put(0x40, menu), /overlapping/);
  assert.equal(get(0x4024), 0);
  finish();
  assert.equal(get(0x4024), 1);
  assert.deepEqual(state(), [menu, 0, false, 2, 1]);
  assert.equal(raised.get(105), true);
  assert.throws(() => put(0x40, mov), /overlapping/);
  finish();
  assert.deepEqual(state(), [menu | mov, 1, true, 2, 2]);
  put(0x48, menu);
  put(0x4024, 1);
  assert.equal(raised.get(105), false);
  assert.equal(get(0x4024), 0);
  assert.deepEqual(state(), [mov, 1, true, 2, 2]);
});

test('E108: IMG completion is delayed, masked, and acknowledged by writing one', () => {
  const { put, get, state, finish } = fixture();
  const paint = 0x4000000;
  put(0x4420, 0x201);
  put(0x70, paint);
  put(0x40, paint);
  assert.deepEqual(state(), [0, 0, false, 1, 0]);
  assert.throws(() => put(0x40, paint), /overlapping/);
  finish();
  assert.deepEqual(state(), [paint, 1, true, 1, 1]);
  put(0x48, 0x8000000);
  put(0x4424, 2);
  assert.deepEqual(state(), [paint, 1, true, 1, 1]);
  put(0x70, 1);
  assert.equal(get(0x70), 1);
  assert.deepEqual(state(), [paint, 1, false, 1, 1]);
  put(0x70, paint);
  assert.deepEqual(state(), [paint, 1, true, 1, 1]);
  put(0x48, paint);
  assert.deepEqual(state(), [0, 1, false, 1, 1]);
  put(0x4424, 1);
  assert.deepEqual(state(), [0, 0, false, 1, 1]);
  put(0x4420, 2);
  put(0x40, paint);
  finish();
  assert.deepEqual(state(), [0, 1, false, 2, 2]);
});

test('E108: other IMG registers and invalid jobs cannot complete paint', () => {
  const { put, get, state } = fixture();
  put(0x44, 0x4000000);
  assert.equal(get(0x44), 0x4000000);
  put(0x40, 0);
  assert.throws(() => put(0x40, 0x4000000, 2), /unsupported/);
  assert.throws(() => put(0x40, 0x4000001), /unsupported/);
  assert.deepEqual(state(), [0, 0, false, 0, 0]);
});

test('E108: face IRQ follows enable, completion and acknowledgement, and reset cancels a job', () => {
  let raised = false, dev;
  const timers = [];
  const intc = {
    drive: id => assert.equal(id, 110),
    setLine(id, high) {
      assert.equal(id, 110);
      raised = high;
    },
  };
  attachFaces({
    m: { devices: { intc } }, labMs: () => 51,
    block(base, name, device) {
      assert.equal(base, 0x99600000);
      dev = device;
    },
    at(time, fn) {
      assert.equal(time, 52);
      timers.push(fn);
    },
  });
  const state = () => [raised, dev.read(0x99600008), timers.length];
  dev.write(0x99600010, 1);
  dev.write(0x99600004, 0);
  assert.deepEqual(state(), [false, 0, 0]);
  dev.write(0x99600004, 1);
  assert.deepEqual(state(), [false, 0, 1]);
  timers.shift()();
  assert.deepEqual(state(), [false, 1, 0]);
  dev.write(0x9960000c, 2);
  assert.deepEqual(state(), [false, 1, 0]);
  dev.write(0x9960000c, 1);
  assert.deepEqual(state(), [true, 1, 0]);
  dev.write(0x99600008, 2);
  assert.deepEqual(state(), [true, 1, 0]);
  dev.write(0x99600008, 3);
  assert.deepEqual(state(), [false, 0, 0]);
  dev.write(0x99600004, 1);
  dev.write(0x99600000, 1);
  timers.shift()();
  assert.deepEqual(state(), [false, 0, 0]);
  dev.write(0x99600004, 1);
  timers.shift()();
  assert.deepEqual(state(), [true, 1, 0]);
  assert.equal(dev.read(0x99604004), 0);
  assert.equal(dev.read(0x99604008), undefined);
  dev.write(0x99600000, 1);
  assert.deepEqual(state(), [false, 0, 0]);
});
