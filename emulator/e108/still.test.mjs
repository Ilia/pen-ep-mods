import assert from 'node:assert/strict';
import test from 'node:test';
import { attachStill } from './still.mjs';

function fixture() {
  const cpu = { R: new Uint32Array(16), C: 4, UNDEF: 12 };
  const words = new Map(), timers = [], posts = [], memory = new Map(), pads = new Map();
  words.set(0x60547188, 0x7e26f89d);
  const hooks = new Map([[0x7e2f89d2, { fn: arg => ['primary', arg] }]]);
  const e = {
    hooks, block: addr => assert.equal(addr, 0x99400000),
    hook: (pc, name, fn) => hooks.set(pc, { fn }),
    rd: (pc, n) => memory.get(pc).subarray(0, n),
    r8: a => words.get(a), r16: a => words.get(a), r32: a => words.get(a),
    w16: (a, value) => memory.set(a, value),
    w32: (a, value) => words.set(a, value),
    sdCmd(record, host) {
      assert.deepEqual([record, host], [1000, 99]);
      assert.equal(words.get(1048), words.get(1008) === 0x7e29c6e3 ? 0 : 0x7e27f61a);
      words.set(1048, 0x80000000);
      return 0x1404;
    },
    wr(pc, bytes) {
      assert.ok(pc >= 0x11c00 && pc < 0x11cb0 && pc % 16 === 0, 'outside aligned still pads');
      pads.set(pc, Buffer.from(bytes));
    },
    labMs: () => 70, at: (t, fn) => timers.push([t, fn]),
    post: (...args) => posts.push(args),
  };
  attachStill({ e, cpu });
  function send(primary, callback, mask, p = 1000, cmd = 7) {
    cpu.R[4] = p;
    words.set(p, cmd);
    words.set(p + 16, 0x60546c30);
    words.set(0x60546c80, 1);
    words.set(0x60546c81, 8);
    words.set(p + 40, primary);
    words.set(p + 44, callback);
    words.set(p + 48, mask);
    assert.deepEqual(hooks.get(0x7e2f89d2).fn(p), ['primary', p]);
  }
  function interrupt(time, bit, callback) {
    const [when, fn] = timers.shift();
    assert.equal(when, time);
    fn();
    const [pc, packet] = posts.shift();
    const bytes = pads.get(pc);
    assert.deepEqual([packet, bytes.length, bytes[0], bytes[1], bytes[6]], [1000, 11, 0xfc, 0xcd, 0xdc]);
    assert.deepEqual([bytes.readUInt32LE(2), pc + 6 + bytes.readInt32LE(7)], [bit, callback]);
  }
  return { e, cpu, hooks, words, timers, posts, memory, send, interrupt };
}

test('E108: recycled block requests get a fresh second response without masking SD errors', () => {
  const { e, words } = fixture();
  for (const callback of [0x7e29c6e3, 0x7e29c7ea]) {
    words.set(1008, callback);
    words.set(1044, 0x900);
    words.set(1048, 0x7e27f61a);
    assert.equal(e.sdCmd(1000, 99), 0x1404);
    assert.deepEqual([words.get(1044), words.get(1048)], [0x900, 0x80000000]);
  }
});

test('E108: only the two verified exponent extracts may ignore undefined carry', () => {
  const { cpu, hooks, memory } = fixture();
  assert.deepEqual([...hooks.keys()], [0x7e2f89d2, 0x7e1c5b41, 0x7e1c5b49]);
  for (const pc of [0x7e1c5b41, 0x7e1c5b49]) {
    const code = Buffer.from('f283f8c718ff', 'hex');
    memory.set(pc, code);
    cpu.R.fill(255);
    const { fn } = hooks.get(pc);
    for (let j = 0; j < 5; j++) {
      code[j] ^= 1;
      assert.throws(fn, /expected rol/);
      assert.equal(cpu.R[cpu.UNDEF], 255);
      code[j] ^= 1;
    }
    fn();
    fn();
    assert.deepEqual([...cpu.R], Array.from({ length: 16 }, (_, i) => i === 12 ? 251 : 255));
  }
});

test('E108: still IRQs use the original request and refresh only eight bins at event 0x80', () => {
  const { send, timers, posts, interrupt, memory, words } = fixture();
  const prep = () => send(0x7e26f5f6, 0x7e26f5d3, 0x440000);
  const shot = () => send(0x7e26f795, 0x7e26f7a3, 0x214480c4);
  prep();
  assert.throws(prep, /overlapping/);
  interrupt(71, 0x400000, 0x7e26f5d3);
  assert.throws(prep, /overlapping/);
  interrupt(73, 0x40000, 0x7e26f5d3);
  shot();
  interrupt(71, 0x20000000, 0x7e26f7a3);
  assert.equal(memory.size, 0);
  interrupt(73, 0x80, 0x7e26f7a3);
  assert.deepEqual([...memory], Array.from({ length: 8 }, (_, i) => [0x60546c90 + 2 * i, i ? 0 : 4096]));
  memory.clear();
  send(0x7e26fa8c, 0x7e26f7a3, 0x1400000, 1128);
  for (const [i, bit] of [0x400000, 0x40000, 0x40, 4, 0x1000000, 0x8000, 0x8000].entries()) {
    if (i === 6) words.set(0x60547188, 0x7e26f88f);
    interrupt(75 + 2 * i, bit, 0x7e26f7a3);
  }
  send(0x7e26fad7, 0x7e26f7a3, 0x214480c4);
  send(0x7e26f795, 0x7e26f7a3, 0x214480c4, 1000, 8);
  assert.deepEqual([timers, posts, memory.size], [[], [], 0]);
  prep();
  assert.equal(timers.length, 2);
});

test('E108: a single-stage exposure only sends the final 0x8000 after primary completion', () => {
  const { send, words, timers, interrupt } = fixture();
  const shot = () => send(0x7e26f795, 0x7e26f7a3, 0x214480c4);
  words.set(0x60547188, 0);
  assert.throws(shot, /unknown exposure phase/);
  words.set(0x60547188, 0x7e26f88f);
  shot();
  for (const [i, bit] of [0x20000000, 0x80, 0x400000, 0x40000, 0x40, 4, 0x1000000].entries()) {
    interrupt(71 + 2 * i, bit, 0x7e26f7a3);
  }
  interrupt(87, 0x8000, 0x7e26f7a3);
  assert.deepEqual(timers, []);
  words.set(0x60547188, 0x7e26f89d);
  shot();
  words.set(0x60547188, 0);
  for (const [, fire] of timers.slice(-2)) assert.throws(fire, /unexpected exposure callback/);
});

test('E108: refuse wrong masks, changed callbacks, recycled packets and bad statistics pointers', () => {
  for (const [primary, callback, mask] of [[0x7e26f5f6, 0x7e26f5d3, 0x440000], [0x7e26f795, 0x7e26f7a3, 0x214480c4]]) {
    for (const offset of [0, 40, 44, 48]) {
      const { send, timers, words, posts } = fixture();
      assert.throws(() => send(primary, callback + 1, mask), /unexpected still packet/);
      assert.throws(() => send(primary, callback, mask ^ 4), /unexpected still packet/);
      send(primary, callback, mask);
      words.set(1000 + offset, 0);
      assert.throws(timers.shift()[1], /unexpected still packet/);
      assert.deepEqual(posts, []);
    }
  }
  for (const [address, reason] of [[1016, /statistics buffer/], [0x60546c80, /enabled bins/], [0x60546c81, /enabled bins/]]) {
    const { send, timers, words, memory } = fixture();
    send(0x7e26f795, 0x7e26f7a3, 0x214480c4);
    words.set(address, 0);
    assert.throws(timers[1][1], reason);
    assert.equal(memory.size, 0);
  }
});
