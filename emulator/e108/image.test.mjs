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
    block(base, name, dev) {
      assert.equal(base, 0x9e000000);
      assert.ok(name);
      this.blocks.set(base >>> 20, { dev });
    },
    at: (time, fn) => timers.push([time, fn]), labMs: () => 101.5 };
  const counts = attachImage(e);
  assert.deepEqual([...raised.keys()], [105, 107]);
  function window(base) {
    const { dev } = e.blocks.get(base >>> 20);
    return {
      get: offset => dev.read(base + offset, 4) ?? e.store.get(base + offset),
      put(offset, value, width = 4) {
        if (!dev.write(base + offset, value, width)) e.store.set(base + offset, value);
      },
    };
  }
  const { get, put } = window(0x9c000000);
  function finish() {
    assert.ok(timers.length);
    const [when, fn] = timers.shift();
    assert.equal(when, 102.5);
    fn();
  }
  const state = () => [get(0x48), get(0x4424), raised.get(107), counts.started, counts.finished];
  return { put, get, state, finish, raised, store: e.store, second: () => window(0x9e000000) };
}

test('E108: core 1 peaking and core 0 MOV acknowledge their own outputs on IRQ 107', () => {
  const first = fixture(), second = first.second();
  const mov = 0x04000000;
  for (const bank of [first, second]) {
    bank.put(0x70, mov);
    bank.put(0x4420, 0x1a40003);
    bank.put(0x40, mov);
    assert.throws(() => bank.put(0x40, mov), /overlapping/);
  }
  assert.deepEqual(first.state(), [0, 0, false, 2, 0]);
  first.finish();
  assert.deepEqual(first.state(), [mov, 1, true, 2, 1]);
  assert.deepEqual([second.get(0x48), second.get(0x4424)], [0, 0]);
  first.finish();
  assert.equal(second.get(0x40), undefined, 'start is a strobe, not stored configuration');
  second.put(0x70, 0);
  assert.equal(first.raised.get(107), true);
  second.put(0x70, mov);
  first.put(0x48, mov);
  first.put(0x4424, 1);
  assert.deepEqual(first.state(), [0, 0, true, 2, 2]);
  assert.equal(first.raised.get(105), false, 'core 1 cannot assert the menu IRQ');
  assert.deepEqual([second.get(0x48), second.get(0x4424)], [mov, 1]);
  second.put(0x70, 1);
  assert.equal(first.raised.get(107), false);
  second.put(0x70, mov);
  assert.equal(first.raised.get(107), true);
  second.put(0x48, mov);
  assert.equal(first.raised.get(107), false);
  assert.equal(second.get(0x4424), 1);
  second.put(0x4424, 1);
  assert.equal(second.get(0x4424), 0);
});

test('E108: peaking uses a separate mask, and core 1 cannot start a recording or menu job', () => {
  const first = fixture(), second = first.second();
  first.store.set(0x99404000, 203);
  first.store.set(0x99404004, 17);
  for (const command of [0x01000000, 0x41000200, 0x01000240, 0x04000001]) {
    assert.throws(() => second.put(0x40, command), /unsupported/);
  }
  assert.throws(() => second.put(0x40, 0x04000000, 2), /unsupported/);
  second.put(4, 0x167c0000);
  assert.equal(second.get(4), 0x167c0000);
  assert.equal(first.get(4), undefined);
  first.put(0x4420, 1);
  second.put(0x70, 0x04000000);
  second.put(0x40, 0x04000000);
  first.finish();
  assert.deepEqual(first.state(), [0, 0, false, 1, 1]);
  assert.deepEqual([second.get(0x48), second.get(0x4424)], [0, 1]);
});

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
  let raised = false, driven = false, dev;
  const timers = [];
  const intc = {
    drive(id) {
      assert.equal(id, 110);
      driven = true;
    },
    setLine(id, high) {
      assert.equal(id, 110);
      raised = high;
    },
  };
  attachFaces({
    m: { devices: { intc } }, labMs: () => 51,
    block(base, name, device) {
      assert.equal(base, 0x99600000);
      assert.ok(driven && name);
      dev = device;
    },
    at(time, fn) {
      assert.equal(time, 52);
      timers.push(fn);
    },
  });
  const state = () => [raised, dev.read(0x99600008), timers.length];
  assert.deepEqual(state(), [false, 0, 0]);
  dev.write(0x99600010, 1);
  dev.write(0x99600004, 0);
  assert.deepEqual(state(), [false, 0, 0]);
  dev.write(0x99600004, 1);
  assert.deepEqual(state(), [false, 0, 1]);
  timers.shift()();
  assert.deepEqual(state(), [false, 1, 0]);
  dev.write(0x99600010, 1);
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
