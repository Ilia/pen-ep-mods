import assert from 'node:assert/strict';
import test from 'node:test';
import { attachFrames } from './frames.mjs';

function fixture() {
  const hooks = new Map(), pads = new Map(), words = new Map(), timers = [], posts = [];
  const cpu = { R: new Uint32Array(16), MDR: 11, SP: 8 };
  const e = {
    hooks, m: { devices: { intc: { drive() {} } } }, blocks: new Map([[0x9c0, {}]]),
    block() {}, wr: (at, bytes) => pads.set(at, Buffer.from(bytes)),
    hook: (pc, name, fn) => hooks.set(pc, { fn }),
    post: (...args) => posts.push(args),
    labMs: () => 100, at: (when, fn) => timers.push([when, fn]),
    r8: a => words.get(a), r16: a => words.get(a), r32: a => words.get(a),
    ret: status => ['done', status],
  };
  e.hook(0x7e2f89d2, 'mechanism', arg => ['normal', arg]);
  const stats = attachFrames({ e, cpu });
  function send(packet, command, primary, secondary, mask, caller = 0) {
    cpu.R[4] = packet;
    cpu.R[cpu.MDR] = caller;
    words.set(packet, command);
    words.set(packet + 40, primary);
    words.set(packet + 44, secondary);
    words.set(packet + 48, mask);
    return hooks.get(0x7e2f89d2).fn(packet);
  }
  function next() {
    assert.deepEqual(timers.map(([when]) => when), [116, 116.45]);
    for (const [, fire] of timers.splice(0)) fire();
  }
  function events() {
    return posts.splice(0).map(([pc, packet]) => {
      const bytes = pads.get(pc);
      assert.ok(bytes, 'missing event pad');
      assert.deepEqual([bytes.length, bytes[0], bytes[1], bytes[6]], [11, 0xfc, 0xcd, 0xdc]);
      return [packet, pc + 6 + bytes.readInt32LE(7), bytes.readUInt32LE(2)];
    });
  }
  return { e, cpu, stats, words, timers, posts, send, next, events, pads };
}

test('E108: a pending lens sync calls the native sequencer completion once', () => {
  const { e, cpu, words, timers, posts, pads } = fixture();
  const sync = e.hooks.get(0x7e37ab3c).fn;
  const call = pads.get(0x11b00);
  assert.deepEqual([...call.subarray(0, 4)], [0xf8, 0xfe, 0xfc, 0xdd]);
  assert.equal(0x11b03 + call.readInt32LE(4), 0x7e1fae88);
  assert.deepEqual([...call.subarray(8)], [0xa0, 20, 0xf8, 0xfe, 4, 0xf0, 0xfc]);
  words.set(0x60533ac8, 0x7e37ab3c);
  words.set(0x60533ade, 1);
  assert.throws(sync, /caller/);
  cpu.R[cpu.MDR] = 0x7e1fadf5;
  words.set(0x60533ade, 0);
  assert.throws(sync, /no matching/);
  words.set(0x60533ade, 1);
  sync();
  words.set(0x60533ac8, 0x7e267111);
  assert.throws(timers.pop()[1], /no matching/);
  assert.throws(sync, /no matching/);
  words.set(0x60533ac8, 0x7e37ab3c);
  for (const caller of [0x7e1fadf5, 0x7e1fae85]) {
    cpu.R[cpu.MDR] = caller;
    sync();
    assert.deepEqual(timers.map(([when]) => when), [101]);
    assert.deepEqual(posts, []);
    timers.pop()[1]();
    assert.deepEqual(posts.splice(0), [[0x11b00]]);
  }
});

test('E108: only the live packet receives frame interrupts and stop ends delivery', () => {
  const { e, stats, send, events } = fixture();
  const submit = (cb, mask, cmd = 7) => send(1000, cmd, cb, 0x7e266958, mask);
  assert.deepEqual(send(900, 7, 0x7e373522, 0x7e3735ad, 0), ['normal', 900]);
  submit(0, 0, 8);
  e.onFrame();
  assert.deepEqual(events(), []);
  assert.throws(() => submit(0, 0x0809a0c0), assert.AssertionError);
  assert.throws(() => submit(0x7e266949, 0x080920c0), assert.AssertionError);
  assert.deepEqual(submit(0x7e266949, 0x0809a0c0), ['normal', 1000]);
  assert.throws(() => submit(0x7e266949, 0x0809a0c0), /overlapping/);
  for (let i = 0; i < 2; i++) {
    e.onFrame();
    assert.deepEqual(events(), [[1000, 0x7e266958, 0x2000], [1000, 0x7e266958, 0x8000]]);
  }
  e.hooks.get(0x7e266935).fn();
  e.onFrame();
  assert.deepEqual(events(), []);
  assert.deepEqual([stats.starts, stats.frames, stats.stops], [1, 2, 1]);
});

test('E108: focus updates use the original packet until the guest acknowledges stop', () => {
  const { e, cpu, send, words, next, posts, events, timers } = fixture();
  const start = (cb, mask) => send(2000, 7, cb, 0x7e2b397e, mask);
  const update = (caller = 0x7e2b2e04) => send(3000, 8, 0, 0, 0, caller);
  const pair = [[2000, 0x7e2b397e, 0x400], [2000, 0x7e2b397e, 0x800]];
  cpu.R[cpu.SP] = 4000;
  for (const pc of [0x7e2b2c44, 0x7e2b2c5d, 0x7e2b2c77]) {
    words.set(4032, pc);
    assert.deepEqual(update(), ['normal', 3000]);
  }
  words.set(4032, 0x7e2b3bea);
  assert.throws(() => update(), /without a request/);
  assert.throws(() => start(0, 0xc00), assert.AssertionError);
  assert.throws(() => start(0x7e2b3e30, 0x400), assert.AssertionError);
  assert.deepEqual(start(0x7e2b3e30, 0xc00), ['done', 0]);
  assert.throws(() => start(0x7e2b3e30, 0xc00), /overlapping/);
  assert.deepEqual(posts, []);
  next();
  assert.deepEqual(events(), pair);
  words.set(0x60580c44, 2);
  update(0x7e371882);
  words.set(4032, 0x7e2b2c44);
  update();
  words.set(4032, 0x7e2b3bea);
  assert.equal(timers.length, 0);
  assert.deepEqual(update(), ['normal', 3000]);
  next();
  assert.deepEqual(events(), pair);
  words.set(0x60580c44, 1);
  update();
  assert.deepEqual([timers, posts], [[], []]);
  const stop = e.hooks.get(0x7e2b3c6e).fn;
  cpu.R[3] = 3000;
  assert.throws(stop, assert.AssertionError);
  cpu.R[3] = 2000;
  stop();
  assert.deepEqual(posts, [[0x7e2b3e30, 2000]]);
  assert.throws(() => update(), /without a request/);
});
