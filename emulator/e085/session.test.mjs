import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildFat16, listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { STOCK } from '../check_e085_lv.mjs';
import { attachFrames, jmpBytes } from './frames.mjs';
import { A, BASE, CALL, CELLS, callAt, openLab, replayFor, runStart, shootingDisplay, startupChecks, stopAtIdle } from './lv.mjs';
import { checkBurstFiles, checkPhoto } from './photo.mjs';
import { checkLcdReview, checkRelease, checkReview, observeReview, reviewTrace } from './recview.mjs';
import { copyEnd, extension, resetCopy } from './reset-copy.mjs';
import { checkAspectHooks, checkExtendedBody } from './aspect-hooks.mjs';
import { checkAspectStrip, checkShootingIcon, checkWindow } from './strip.mjs';
import { aspects, boot, capture, checkGeometry, checkNative, dialSample, display, keyEvent, KEYS, plane, press,
  selectEnglish } from './session.mjs';

const machine = () => ({ cores: { state: () => ({ parked: null }), problem: () => null } });

test('stock order includes portrait 3:4, not XPN; added codes must be distinct', () => {
  const native = [[1, 4032, 3024], [3, 4032, 2272], [2, 4032, 2688], [4, 3024, 3024], [9, 2272, 3024]];
  checkNative(native);
  const extra = [[5, 3776, 3024], [6, 4032, 2016], [8, 4032, 1728], [7, 4032, 1488]];
  checkNative([...native, ...extra]);
  assert.throws(() => checkNative([...native, ...extra.slice(0, 3)]), /added aspect/);
  assert.throws(() => checkNative([...native, ...extra.toReversed()]), /added aspect/);
  assert.throws(() => checkNative([...native, ...extra.slice(0, 3), [7, 4032, 1496]]), /added aspect/);
  for (const invalid of [[5, 0, 0], [6, 4032, 1488], [8, 4032, 2016], [7, 4032, 1728], [10, 1, 2]]) {
    assert.throws(() => checkNative([...native, invalid]), /added aspect/);
  }
  assert.throws(() => checkNative(native.slice(0, 4)), /native aspect/);
  assert.throws(() => checkNative([...native.slice(0, 4), [9, 4032, 1488]]), /native aspect/);
  assert.throws(() => checkNative([...native, [9, 4032, 1488]]), /duplicate aspect/);
});

test('UI_IN samples retain the caller stack and both edges until the deferred calls run', () => {
  const memory = Buffer.alloc(0x12000), frames = [];
  const e = { wr: (at, code) => memory.set(code, at), w16: (at, v) => memory.writeUInt16LE(v & 0xffff, at),
    r8: (at) => { assert.equal(at, 0x60551a00); return 0x16; },
    post: (at, data, length) => frames.push({ at, data, length }) };
  assert.equal(KEYS.PLAY, 0x87);
  assert.equal(KEYS.ERASE, 0x84);
  for (const [key, group, mask, size] of [['INFO', 6, 1, 2], ['MENU', 6, 2, 2], ['ERASE', 6, 4, 2],
    ['PLAY', 6, 8, 2], ['CUSTOM', 6, 32, 2], ['DOWN', 6, 512, 2], ['OK', 7, 1, 1]]) {
    keyEvent(e, key, false);
    keyEvent(e, key, true);
    for (const value of group === 7 ? [22, 23] : [mask, 0]) {
      const { at, data, length } = frames.shift();
      assert.equal(length, size);
      assert.equal(memory.readUInt16LE(data), value);
      assert.deepEqual([...memory.subarray(at, at + 6)], [0xf8, 0xfe, 0xfc, 0x85, group, 0xdd]);
      assert.equal(at + 5 + memory.readInt32LE(at + 6), 0x6e710ba8);
      assert.deepEqual([...memory.subarray(at + 10, at + 21)], [0, 4, 0xfc, 0xac, 0x1a, 0x7c, 0x69, 0x6e, 0x85, 1, 0xdd]);
      assert.equal(at + 20 + memory.readInt32LE(at + 21), 0x6e62105f);
      assert.deepEqual([...memory.subarray(at + 25, at + 32)], [0xc0, 12, 0xf8, 0xfe, 4, 0xf0, 0xfc]);
    }
  }
  assert.throws(() => keyEvent(e, 'constructor', false), /Unknown key/);
  for (const [mode, mask] of [['P', 1], ['A', 128], ['S', 64], ['M', 32],
    ['MOVIE', 16], ['SCN', 8], ['ART', 4], ['IAUTO', 2]]) {
    dialSample(e, mode);
    const { at, data, length } = frames.shift();
    assert.deepEqual([at, memory[at + 4], memory.readUInt16LE(data), length], [0x11880, 5, mask, 1]);
  }
  assert.deepEqual(frames, []);
  assert.throws(() => dialSample(e, 'constructor'), /Unknown dial/);
});

test('CUSTOM2 follows both GIO edges independently of the flash and shutter', () => {
  const pins = new Map([[0x05000011, 1], [0xa0, 1], [0x0500000b, 1]]);
  const edges = [];
  const e = { pins, post(pc, record) { edges.push([pc, record, ...pins.values()]); } };
  assert.equal(KEYS.CUSTOM, 11);
  assert.equal(KEYS.CUSTOM2, 0x120a);
  keyEvent(e, 'CUSTOM2', false);
  keyEvent(e, 'CUSTOM2', true);
  assert.deepEqual(edges, [[0x6e712043, 0x6e9103c0, 1, 1, 0], [0x6e712043, 0x6e9103cc, 1, 1, 1]]);
});

test('shutter closes half first and opens it last without changing other switches', () => {
  const cpu = { R: [0] }, changes = [], scheduled = [];
  let time, dropRelease = false;
  const e = {
    m: machine(), ports: 0x1f, pins: new Map([[0xa0, 1]]), denied: [], errLog: [],
    labMs: () => time, at: (ms, action) => scheduled.push([ms, action]),
    setPorts(value) { this.ports = value; changes.push([time, value]); },
    post(pc, arg) { changes.push([time, this.ports, this.pins.get(0xa0), pc, arg]); },
    hook(pc, _, observe) { this.observe = observe; },
    unhook() { delete this.observe; },
    run({ maxLabMs }) {
      const end = time + maxLabMs;
      for (const [ms, action] of scheduled.splice(0)) {
        assert.ok(ms < end);
        time = ms;
        action();
      }
      const events = changes.length === 2 ? [0x02000100, 0x02010100] : [0x02000100, 0x02000101, 0x02010101, 0x02010100];
      if (dropRelease) events.splice(2, 1);
      for (cpu.R[0] of events) this.observe();
      time = end;
      return { why: 'labtime' };
    },
  };
  assert.equal(KEYS.SHUTTER, 0x101);
  time = 11;
  press({ e, cpu }, 'HALF');
  assert.deepEqual(changes.splice(0), [[11, 29], [91, 31]]);
  assert.equal(time, 511);
  press({ e, cpu }, 'SHUTTER');
  assert.deepEqual(changes.splice(0), [[511, 29], [911, 29, 0, 0x6e711d1b, 0x6e910378],
    [1211, 29, 1, 0x6e711d1b, 0x6e910384], [1361, 31]]);
  assert.equal(time, 1861);
  for (const ms of [770, 1050]) {
    const start = time;
    press({ e, cpu }, 'SHUTTER', ms);
    assert.deepEqual(changes.splice(0).map(([t]) => t - start), [0, 400, 700, ms]);
  }
  dropRelease = true;
  assert.throws(() => press({ e, cpu }, 'SHUTTER'), /wrong key events/);
  assert.equal(e.observe, undefined);
});

test('replay watchdog counts CPU milliseconds across host suspension and keeps guest limits', t => {
  let user = 2000000, system = 500000, wall = 0;
  t.mock.method(process, 'cpuUsage', () => ({ user, system }));
  t.mock.method(performance, 'now', () => wall);
  const runs = [];
  const e = {
    hook() {}, unhook() {}, wr() {}, labMs: () => 0, errLog: [], at() {}, setPorts() {},
    run({ clock, maxMs, maxLabMs, maxInsns }) {
      runs.push([maxLabMs, maxInsns]);
      assert.equal(maxMs, 60000);
      const start = clock();
      wall += 120000;
      assert.equal(clock(), start);
      user += 59000000;
      system += 999000;
      assert.equal(clock() - start, maxMs - 1);
      system += 2000;
      assert.equal(clock() - start, maxMs + 1);
      return { why: 'maxMs' };
    },
  };
  const cpu = { R: new Int32Array(16), PC: 9, SP: 8, PSW: 10 };
  assert.throws(() => press({ e, cpu }, 'HALF'), /HALF: maxMs/);
  assert.equal(stopAtIdle({ e }), false);
  assert.equal(e.onIdle, null);
  assert.equal(callAt({ e, cpu }, A.info, CALL.info).why, 'maxMs');
  assert.deepEqual(runs, [[500, 125020000], [200, 50020000], [undefined, 2000000]]);
  e.run = ({ clock, maxLabMs, maxInsns, maxMs }) => {
    runs.push([maxLabMs, maxInsns, maxMs, clock()]);
    return { why: 'limit' };
  };
  assert.equal(replayFor(e, 16.68301).why, 'limit');
  assert.deepEqual(runs.at(-1), [16.68301, 4190753, 60000, 182503]);
});

test('CPU 1 faults invalidate completed frames, idle stops and service replies', () => {
  const cpu = { R: new Int32Array(16), PC: 9, SP: 8, PSW: 10 };
  const e = { m: machine(), denied: [], hook() {}, unhook() {}, wr() {}, run: () => ({ why: 'labtime' }) };
  e.m.cores.state = () => ({ parked: 'late fault' });
  assert.throws(() => replayFor(e, 500), /late fault/);
  e.run = () => ({ why: 'hook:idle' });
  assert.throws(() => stopAtIdle({ e }), /late fault/);
  assert.equal(e.onIdle, null);
  e.m.cores.problem = () => new Error('service failure');
  e.run = () => ({ why: 'hook:probe-done' });
  assert.throws(() => callAt({ e, cpu }, A.info, CALL.info), /service failure/);
  assert.deepEqual(cpu.R, new Int32Array(16));
});

test('a shutter restart must complete review and reject late firmware errors', () => {
  const cpu = { R: [0] };
  function shoot(fault) {
    const steps = [], frames = { starts: 1, requests: 1, replies: 1 };
    const e = {
      m: machine(), labMs: () => 0, at() {}, ports: 0x1e, setPorts() {}, denied: [], errLog: [],
      hook(pc, name, fn) { this.observe = fn; }, unhook() {},
      run({ maxLabMs }) {
        steps.push(maxLabMs);
        if (steps.length === 1) {
          frames.starts++;
          for (cpu.R[0] of [0x02000100, 0x02000101, 0x02010101, 0x02010100]) this.observe();
        } else if (fault === 'error') this.errLog.push('failed to resume');
        else if (fault === 'timeout') return { why: 'maxMs' };
        return { why: 'labtime' };
      },
    };
    press({ e, cpu, frames }, 'SHUTTER');
    return steps;
  }
  assert.deepEqual(shoot(), [1350, 6500]);
  assert.throws(() => shoot('error'), /firmware error/);
  assert.throws(() => shoot('timeout'), /maxMs/);
});

test('missing or wrong key edges, stopped emulation and denied reads fail even if the screen changes', () => {
  const cpu = { R: [0] }, events = [], samples = [];
  const e = { m: machine(), labMs: () => 17, post() {}, wr() {}, r8: () => 31, w16: (_, value) => samples.push(value),
    at: (ms, f) => { assert.equal(ms, 97); f(); }, denied: [], errLog: [],
    hook(pc, _, f) { assert.equal(pc, 0x6e7108f9); this.observe = f; },
    unhook(pc) { assert.equal(pc, 0x6e7108f9); delete this.observe; },
    run: () => ({ why: 'fault' }) };
  assert.throws(() => press({ e, cpu }, 'OK'), /fault/);
  assert.equal(e.observe, undefined);
  e.run = ({ maxLabMs }) => {
    assert.equal(maxLabMs, 500);
    for (cpu.R[0] of events) e.observe();
    return { why: 'labtime' };
  };
  assert.throws(() => press({ e, cpu }, 'INFO'), /wrong key/);
  events.push(0x02001205, 0x02011205);
  press({ e, cpu }, 'INFO');
  assert.deepEqual(samples, [30, 31, 1, 0, 1, 0]);
  assert.throws(() => press({ e, cpu }, 'MENU'), /wrong key/);
  e.denied.push(1);
  assert.throws(() => press({ e, cpu }, 'INFO'), /refused/);
  e.denied.pop();
  const run = e.run;
  e.run = options => { e.errLog.push('late failure'); return run(options); };
  assert.throws(() => press({ e, cpu }, 'INFO'), /firmware error/);
});

test('OK waits for Live Control to open and repaint on exit even without a stream restart', () => {
  const cpu = { R: [0] }, frames = { starts: 1, requests: 1, replies: 1 };
  function replay(before, after, key = 'OK', warning = 0, painted = 0, transition = [1, 5]) {
    const steps = [];
    const e = {
      m: machine(), labMs: () => 0, post() {}, wr() {}, w16() {}, at() {}, denied: [], errLog: [],
      store: new Map([[0x9a90004c, 0x60200000], [0x9a900030, 2], [0x9a900048, 0x60300000], [0x9a900344, 0x0f808000]]),
      rd(address, length) {
        const data = Buffer.alloc(length);
        if (address === 0x60300000 && steps.length <= painted) {
          for (let y = 0; y < 480; y++) data.fill(0x11, 448 * y, 448 * y + 320);
        }
        return data;
      },
      r8(addr) {
        const [group, state] = !steps.length ? before : steps.length <= warning ? transition : after;
        return addr === 0x607147a8 ? group : addr === 0x607147a9 ? state : 1;
      },
      hook(pc, name, fn) { this.observe = fn; }, unhook() {},
      run({ maxLabMs }) {
        if (!steps.length) {
          for (cpu.R[0] of [0x02000000 | KEYS[key], 0x02010000 | KEYS[key]]) this.observe();
        }
        steps.push(maxLabMs);
        return { why: 'labtime' };
      },
    };
    press({ e, cpu, frames }, key);
    return steps;
  }
  assert.deepEqual(replay([2, 3], [4, 9]), [500, 3500]);
  assert.deepEqual(replay([4, 2], [2, 3]), [500, 3500]);
  assert.deepEqual(replay([4, 2], [2, 3], 'OK', 3), [500, 3500, 500, 500]);
  assert.deepEqual(replay([4, 2], [2, 3], 'OK', 2, 3), [500, 3500, 500, 500]);
  assert.throws(() => replay([4, 2], [1, 5]), /warning did not clear/);
  assert.deepEqual(replay([3, 2], [3, 3]), [500]);
  assert.deepEqual(replay([4, 6], [2, 3]), [500]);
  assert.deepEqual(replay([4, 2], [4, 2], 'RIGHT'), [500]);
  assert.deepEqual(replay([2, 3], [4, 9], 'CUSTOM'), [500]);
  assert.deepEqual(replay([2, 3], [6, 5], 'PLAY', 4, 0, [1, 4]), Array(5).fill(500));
  assert.deepEqual(replay([2, 3], [6, 5], 'PLAY'), [500]);
  assert.deepEqual(replay([2, 3], [1, 5], 'PLAY'), [500]);
  assert.deepEqual(replay([2, 3], [3, 4], 'PLAY'), [500]);
  assert.deepEqual(replay([2, 3], [1, 4], 'MENU'), [500]);
  assert.throws(() => replay([2, 3], [1, 4], 'PLAY'), /switching services timed out/);
  frames.requests++;
  assert.throws(() => replay([4, 2], [2, 3]), /incomplete live-view restart/);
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

test('the high bit selects distinct colours, including the transparent clear index', () => {
  const store = new Map([[0x9a900400, 0x0f8080fe], [0x9a900600, 0x0f6bff1d], [0x9a9005fc, 0x05808064], [0x9a9007fc, 0x008080ff]]);
  store.set(0x9a900030, 1);
  const { rgb, stats } = display({ store }, Uint8Array.of(0, 128, 127, 255));
  assert.equal(stats.p8, 3);
  assert.deepEqual([...rgb.slice(0, 12)], [254, 254, 254, 0, 0, 254, 60, 60, 60, 40, 40, 40]);
});

test('deferred AF interrupts can arrive together before the stop acknowledgement', () => {
  const cpu = { R: new Uint32Array(32), SP: 8 };
  const hooks = new Map(), pending = [], posts = [];
  const ram = Buffer.alloc(1024);
  const e = {
    hooks, hook: (at, name, fn) => hooks.set(at, { fn }),
    m: { devices: { intc: { drive() {} } } }, block() {}, wr() {},
    r32: a => ram.readUInt32LE(a), r16: a => ram.readUInt16LE(a),
    at: (t, fn) => pending.push([t, fn]), labMs: () => 100,
    post: (...args) => posts.push(args), ret: () => {},
  };
  e.hook(0x6e818246, 'cam', () => assert.fail('AF command reached the default mechanism'));
  e.hook(0x6e85ccc6, 'queue', () => {});
  attachFrames(e, cpu);
  cpu.R[4] = 256;
  ram.writeUInt16LE(7, 256);
  ram.writeUInt32LE(0x6e7d4c58, 296);
  ram.writeUInt32LE(0x6e7d4840, 300);
  ram.writeUInt32LE(0xc00, 304);
  hooks.get(0x6e818246).fn();
  for (const [, fn] of pending.sort(([a], [b]) => a - b)) fn();
  assert.deepEqual(posts.splice(0), [[0x11920, 256], [0x11930, 256]]);
  // The guest preserved the original packet on its stack, not in a0.
  cpu.R[4] = 512;
  cpu.R[8] = 100;
  ram.writeUInt32LE(256, 112);
  hooks.get(0x6e7d4abe).fn();
  assert.deepEqual(posts, [[0x6e7d4c58, 256]]);
});

test('reused SD records drop stale block status but retain fresh responses and errors', () => {
  const hooks = new Map([[0x6e818246, {}], [0x6e85ccc6, {}]]);
  const ram = Buffer.alloc(256, 0xab), record = 32;
  const e = {
    hooks, hook() {}, block() {}, wr() {}, m: { devices: { intc: { drive() {} } } },
    r32: a => ram.readUInt32LE(a), w32: (a, value) => ram.writeUInt32LE(value, a),
    sdCmd(c, host) {
      assert.deepEqual([c, host], [record, 123]);
      const block = e.r32(c + 8) === 0x6e7bf223;
      assert.deepEqual([44, 48, 52].map(i => e.r32(c + i)), [0xabababab, block ? 0 : 0xabababab, 0xabababab]);
      e.w32(c + 48, 0x40000000);
      return 0x1404;
    },
  };
  attachFrames(e, {});
  for (const callback of [0x6e7bf405, 0x6e7bf223]) {
    e.w32(record + 8, callback);
    e.w32(record + 48, 0xabababab);
    assert.equal(e.sdCmd(record, 123), 0x1404);
    assert.equal(e.r32(record + 48), 0x40000000);
  }
});

test('still preparation follows the matching pause and take interrupts run only once', () => {
  const cpu = { R: new Uint32Array(32), SP: 8, UNDEF: 16, C: 4 };
  const ram = Buffer.alloc(0x12000), hooks = new Map(), timers = [], posts = [], blocks = [];
  let defaults = 0;
  const e = {
    hooks, hook: (at, name, fn) => hooks.set(at, { fn }),
    m: { devices: { intc: { drive() {} } } }, block: a => blocks.push(a),
    wr: (a, data) => ram.set(data, a), r32: a => ram.readUInt32LE(a), r16: a => ram.readUInt16LE(a),
    at: (t, fn) => timers.push([t, fn]), labMs: () => 100, ret: code => assert.equal(code, 0),
    post: (...args) => posts.push(args),
  };
  e.hook(0x6e818246, 'cam', () => { defaults++; });
  e.hook(0x6e85ccc6, 'queue', () => {});
  attachFrames(e, cpu);
  assert.ok(blocks.includes(0x99400000));
  for (const pc of [0x6e8f54b9, 0x6e8f54c1]) {
    assert.ok(hooks.has(pc), `missing exponent hook at ${pc.toString(16)}`);
    cpu.R[16] = 15;
    hooks.get(pc).fn();
    assert.equal(cpu.R[16], 11);
  }
  const packet = 256;
  function submit(command, primary, secondary, mask) {
    cpu.R[4] = packet;
    ram.writeUInt16LE(command, packet);
    ram.writeUInt32LE(primary, packet + 40);
    ram.writeUInt32LE(secondary, packet + 44);
    ram.writeUInt32LE(mask, packet + 48);
    hooks.get(0x6e818246).fn();
  }
  function interrupts(target, bits) {
    assert.deepEqual(timers.map(([t]) => t), bits.map((_, i) => 101 + i * 2));
    for (const [, fire] of timers.splice(0)) fire();
    assert.equal(posts.length, bits.length);
    for (const [i, [pad, arg]] of posts.splice(0).entries()) {
      assert.equal(arg, packet);
      assert.equal(e.r16(pad), 0xcdfc);
      assert.equal(e.r32(pad + 2), bits[i]);
      assert.equal(ram[pad + 6], 0xdc);
      assert.equal(pad + 6 + ram.readInt32LE(pad + 7), target);
    }
  }
  const ready = [7, 0x6e792dd7, 0x6e792db4, 0x440000];
  const take = [7, 0x6e792f12, 0x6e792f2e, 0x2144c080];
  const next = [7, 0x6e7931d0, 0x6e79317e, 0x440000];
  for (const args of [ready, take, next]) {
    for (const i of [0, 1, 2, 3]) {
      const altered = args.slice();
      altered[i] = i === 0 ? 8 : altered[i] + 1;
      submit(...altered);
    }
  }
  assert.equal(timers.length, 0);
  assert.equal(defaults, 12);
  submit(...next);
  interrupts(0x6e79317e, [0x400000, 0x40000]);
  assert.equal(defaults, 13);
  const send = (queue, cmd, id) => {
    cpu.R[0] = queue;
    ram.writeUInt32LE(100, 24);
    ram.writeUInt32LE(id, 104);
    ram.writeUInt32LE(cmd, 108);
    hooks.get(0x6e85ccc6).fn();
  };
  const reply = (id, status) => {
    cpu.R[7] = 200;
    ram.writeUInt32LE(id, 204);
    ram.writeUInt16LE(status, 200);
    hooks.get(0x6e85cd82).fn();
  };
  send(113, 0x1b, 41);
  submit(...ready);
  assert.throws(() => submit(...ready), /overlapping still/);
  interrupts(0x6e792db4, [0x400000, 0x40000]);
  reply(41, 0);
  send(113, 0x1b, 42);
  send(109, 0x1b, 43);
  send(113, 0x1c, 44);
  reply(43, 0);
  reply(44, 0);
  reply(42, 1);
  assert.equal(timers.length, 0);
  reply(42, 0);
  reply(42, 0);
  assert.deepEqual(timers.map(([t]) => Math.round(t * 1000)), [116683]);
  timers.shift()[1]();
  assert.deepEqual(posts.splice(0), [[0x6e792dd7, packet]]);
  submit(...take);
  interrupts(0x6e792f2e, [0x20000000, 0x80, 0x400000, 0x40000, 0x4000, 0x1000000, 0x8000]);
  submit(7, 0x6e7930da, 0x6e792f2e, 0x2144c080);
  assert.equal(timers.length, 0);
  assert.equal(defaults, 15);
  submit(0x86, 0x6e8787ed, 0, 0);
  submit(0x86, 0x6e8787ee, 0, 0);
  submit(7, 0x6e8787ed, 0, 0);
  assert.deepEqual(posts.splice(0), [[0x6e8787ed, packet]]);
  assert.equal(defaults, 17);
  submit(...ready);
  interrupts(0x6e792db4, [0x400000, 0x40000]);
});

test('AE refreshes only the active cells of the fifth DMA plane before completion', () => {
  const hooks = new Map(), ram = Buffer.alloc(1024), cpu = { R: new Uint32Array(32) };
  const packet = 256, descriptor = 412, base = 0xa020e2c0;
  const data = Buffer.alloc(0x4040, 0xff), expected = Buffer.from(data);
  for (let y = 0; y < 18; y++) expected.fill(0, 0x2400 + y * 128, 0x2448 + y * 128);
  const pending = [], posts = [];
  let defaults = 0;
  const e = {
    hooks, hook: (at, name, fn) => hooks.set(at, { fn }),
    m: { devices: { intc: { drive() {} } } }, block() {},
    wr(a, bytes) { if (a >= base) data.set(bytes, a - base); },
    r32: a => ram.readUInt32LE(a), r16: a => ram.readUInt16LE(a),
    labMs: () => 100, at: (t, fn) => pending.push([t, fn]), ret: status => assert.equal(status, 0),
    post: (...args) => posts.push([args, Buffer.from(data)]),
  };
  e.hook(0x6e818246, 'cam', () => { defaults++; });
  e.hook(0x6e85ccc6, 'queue', () => {});
  const stats = attachFrames(e, cpu);
  const submit = hooks.get(0x6e818246).fn;
  cpu.R[4] = packet;
  ram.writeUInt16LE(7, packet);
  ram.writeUInt32LE(0x6e8787c2, packet + 40);
  submit();
  ram.writeUInt32LE(0x6e8787c1, packet + 40);
  ram.writeUInt16LE(8, packet);
  submit();
  assert.equal(defaults, 2);
  ram.writeUInt16LE(7, packet);
  for (const ptr of [0, descriptor, descriptor]) {
    ram.writeUInt32LE(ptr, packet + 12);
    ram.writeUInt32LE(base, descriptor + 16);
    ram.writeUInt16LE(18, descriptor + 28);
    ram.writeUInt16LE(18, descriptor + 30);
    data.fill(255);
    submit();
    assert.equal(data[0x2400], 255);
    assert.deepEqual(pending.map(([t]) => t), [100 + 16.683]);
    pending.shift()[1]();
    assert.deepEqual(posts.splice(0), [[[0x6e8787c1, packet, 0], ptr ? expected : Buffer.alloc(data.length, 255)]]);
  }
  assert.equal(stats.commands, 4);
  assert.equal(defaults, 2, 'no duplicate mechanism completion');
  const settings = 640;
  stats.brightness = 0;
  submit();
  assert.throws(pending.shift()[1], /invalid AE request/);
  ram.writeUInt32LE(settings, packet + 4);
  for (const [light, tv, sv, av, value] of [
    [0, 5, 7, 2, 400], [1, 5, 7, 2, 800], [1, 6, 7, 2, 400],
    [1, 6, 8, 2, 800], [1, 6, 8, 3, 400], [0, -1, 1.5, 2, 566],
    [0, 5, 3, 2, 25], [2, 5, 10, 2, 8191],
  ]) {
    stats.brightness = light;
    for (const [i, v] of [tv, sv, av].entries()) ram.writeInt16LE(v * 256, settings + 2 + 2 * i);
    data.fill(255);
    submit();
    stats.brightness = -10; // An in-flight frame belongs to the previous scene.
    pending.shift()[1]();
    for (let y = 0; y < 18; y++) {
      for (let x = 0; x < 18; x++) expected.writeUInt32LE(value, 0x2400 + y * 128 + x * 4);
    }
    assert.deepEqual(posts.splice(0), [[[0x6e8787c1, packet, 0], expected]]);
  }
  for (const [offset, invalid, reason] of [[28, 17, /grid/], [30, 19, /grid/],
    [16, 0x9ffffffc, /DRAM/], [16, 0xafffd304, /DRAM/]]) {
    if (offset === 16) ram.writeUInt32LE(invalid, descriptor + offset);
    else ram.writeUInt16LE(invalid, descriptor + offset);
    submit();
    assert.throws(pending.shift()[1], reason);
    if (offset === 16) ram.writeUInt32LE(base, descriptor + offset);
    else ram.writeUInt16LE(18, descriptor + offset);
  }
  assert.deepEqual(posts, []);
});

test('a reused live packet gets a fresh validity bit before each frame callback', () => {
  const hooks = new Map(), ram = Buffer.alloc(0x12000), events = [];
  const cpu = { R: new Uint32Array(32) };
  const packet = 256;
  const e = {
    hooks, hook: (at, name, fn) => hooks.set(at, { fn }),
    m: { devices: { intc: { drive() {} } } }, block() {},
    wr: (a, data) => ram.set(data, a), r32: a => ram.readUInt32LE(a),
    r16: a => ram.readUInt16LE(a), w16: (a, v) => ram.writeUInt16LE(v, a),
    post(pad, arg) {
      const response = e.r32(arg + 28);
      events.push([e.r32(pad + 2), arg, ram.subarray(response + 256, response + 262).toString('hex')]);
    },
  };
  e.hook(0x6e818246, 'cam', () => {});
  e.hook(0x6e85ccc6, 'queue', () => {});
  attachFrames(e, cpu);
  cpu.R[4] = packet;
  e.w16(packet, 7);
  ram.writeUInt32LE(0x6e78bab9, packet + 44);
  ram.writeUInt32LE(0x9a0c0, packet + 48);
  for (const response of [1024, 2048]) {
    ram.writeUInt32LE(response, packet + 28);
    hooks.get(0x6e818246).fn();
    for (const [status, expected] of [[0x8000, '3c000000a55a'], [0xffff, '3c00ff7fa55a'], [0x1234, '3c003412a55a']]) {
      ram.write('3c000000a55a', response + 256, 'hex');
      e.w16(response + 258, status);
      e.onFrame();
      assert.deepEqual(events.splice(0), [[0x2000, packet, expected], [0x8000, packet, expected]]);
    }
    hooks.get(0x6e78ba9f).fn();
    e.w16(response + 258, 0x8000);
    e.onFrame();
    assert.equal(e.r16(response + 258), 0x8000);
    assert.deepEqual(events, []);
  }
});

test('the live-view reply must match the pending queue event and succeed exactly once', () => {
  const cpu = { R: new Uint32Array(32), SP: 8 };
  const ram = Buffer.alloc(1024), hooks = new Map(), sent = [];
  const e = {
    hooks, hook: (at, name, fn) => hooks.set(at, { fn }),
    m: { devices: { intc: { drive() {} } } }, block() {}, wr() {},
    r32: a => ram.readUInt32LE(a), r16: a => ram.readUInt16LE(a),
  };
  e.hook(0x6e818246, 'cam', () => {});
  e.hook(0x6e85ccc6, 'queue', () => sent.push(cpu.R[0]));
  const stats = attachFrames(e, cpu);
  const send = hooks.get(0x6e85ccc6).fn, reply = hooks.get(0x6e85cd82).fn;
  ram.writeUInt32LE(100, 24);
  ram.writeUInt32LE(0xf0000010, 104);
  ram.writeUInt32LE(0x19, 108);
  cpu.R[0] = 80;
  send();
  assert.equal(stats.requests, 0);
  cpu.R[0] = 113;
  send();
  assert.deepEqual(sent, [80, 113]);
  assert.equal(stats.requests, 1);
  cpu.R[7] = 200;
  ram.writeUInt32LE(0xf0000011, 204);
  reply();
  ram.writeUInt32LE(0xf0000010, 204);
  ram.writeUInt16LE(1, 200);
  assert.throws(reply, /live-view start event f0000010/);
  assert.equal(stats.replies, 0);
  ram.writeUInt16LE(0, 200);
  reply();
  assert.equal(stats.replies, 0, 'late success after failed reply');
  ram.writeUInt32LE(0xf0000012, 104);
  send();
  assert.throws(send, /overlapping live requests/);
  reply();
  assert.equal(stats.replies, 0, 'old event during new request');
  ram.writeUInt32LE(0xf0000012, 204);
  reply();
  reply();
  assert.deepEqual([stats.requests, stats.replies], [2, 1]);
});

const integration = { skip: process.env.E085_LV_INTEGRATION !== '1' };

test('stock E085: dial positions reach the native mode service and exposure setting', integration, async () => {
  const lab = await boot(STOCK);
  const { e, cpu } = lab;
  const events = [], errors = e.errLog.length;
  e.hook(0x6e7108f9, 'dial input', () => { events.push(cpu.R[0]); });
  try {
    for (const [mode, dial, exposure] of [['M', 4, 6], ['S', 3, 5], ['A', 2, 4], ['P', 1, 3],
      ['IAUTO', 10, 76], ['ART', 51, 70], ['SCN', 42, 9]]) {
      dialSample(e, mode);
      assert.equal(replayFor(e, 1900).why, 'labtime');
      assert.deepEqual(events.splice(0), [0x02021901]);
      const position = callAt(lab, 0x6e70fc08, [0xe0, 16]);
      const shooting = callAt(lab, A.info, CALL.info, { 0: 36 });
      assert.deepEqual([position.ok, position.d0, shooting.ok, shooting.d0], [true, dial, true, exposure], mode);
      const page = capture(lab);
      assert.deepEqual([page.guiSuper, page.guiState], [2, 29]);
      assert.deepEqual(e.errLog.slice(errors), []);
      assert.equal(e.denied.length, 0);
    }
  } finally { e.unhook(0x6e7108f9); }
});

test('stock E085: group 10 starts with both keys released and the flash down', integration, async () => {
  const { e } = await openLab(STOCK);
  for (const pin of [0x05000005, 0x0500000b, 0x05000011]) assert.equal(e.pins.get(pin), 1);
});

test('stock E085: CUSTOM and CUSTOM2 use independent button assignments', integration, async () => {
  const lab = await boot(STOCK);
  const { e, cpu } = lab;
  assert.equal(e.r8(0x605519c8) & 7, 7);
  const events = [], lookup = [];
  e.hook(0x6e85beeb, 'application key', () => {
    if (cpu.R[0] >>> 24 === 2) events.push(cpu.R[0]);
  });
  e.hook(0x6efbf7df, 'GUI setting', () => {
    if ([72, 73, 74].includes(cpu.R[0])) lookup.push(cpu.R[0]);
  });
  function key(name, code, id, assignment, state) {
    const result = callAt(lab, A.info, CALL.info, { 0: id });
    assert.deepEqual([result.ok, result.d0], [true, assignment]);
    events.length = lookup.length = 0;
    press(lab, name);
    assert.deepEqual(events, [0x02000000 | code, 0x02010000 | code]);
    assert.deepEqual([...new Set(lookup)], [id]);
    assert.equal(e.r8(0x605519c8) & 7, 7);
    const snap = capture(lab);
    assert.deepEqual([snap.guiSuper, snap.guiState], state);
  }
  key('CUSTOM2', 0x120a, 74, 2252, [2, 31]); // exposure compensation
  press(lab, 'HALF');
  key('CUSTOM', 11, 72, 15135, [4, 9]); // Live Guide
  press(lab, 'INFO');
  press(lab, 'HALF');
  // Reassign just CUSTOM2 through the guest. Replaying the same switch
  // should now open Live Guide instead of exposure compensation.
  const write = callAt(lab, 0x6e85e22a, [0xe0, 20], { 0: 74, 1: 15135 });
  assert.ok(write.ok, write.why);
  key('CUSTOM2', 0x120a, 74, 15135, [4, 9]);
  assert.equal(callAt(lab, A.info, CALL.info, { 0: 72 }).d0, 15135);
});

test('saved INFO views still require a shooting screen and an image buffer', () => {
  for (const restored of [false, true]) {
    for (const state of [3, 4, 9]) {
      assert.equal(shootingDisplay(2, state, 1234, restored), restored || state === 3);
      assert.equal(shootingDisplay(2, state, 0, restored), false);
      assert.equal(shootingDisplay(3, state, 1234, restored), false);
    }
    for (const [group, state] of [[1, 5], [2, 1], [2, 2], [4, 9]]) {
      assert.equal(shootingDisplay(group, state, 1234, restored), false);
    }
  }
});

// The playback service reduces a full-size still to its preview dimensions.
// At or below the width cap, round to 16x8 with ties upwards.
function checkPlaybackSizes(lab, list) {
  const { e } = lab, size = 0x30500;
  const caps = { 1: [2560, 1920], 2: [2544, 1696], 3: [2560, 1440], 4: [1920, 1920],
    5: [2400, 1920], 6: [2560, 1280], 7: [2560, 944], 8: [2560, 1096], 9: [1440, 1920] };
  for (const [id, width, height] of list) {
    const [limit] = caps[id];
    for (const [w, h, expected] of [[width, height, caps[id]], [limit + 1, 480, caps[id]],
      [limit, 480, [limit, 480]], [647, 483, [640, 480]], [648, 484, [656, 488]]]) {
      e.w16(size, w);
      e.w16(size + 2, h);
      const result = callAt(lab, 0x6eb55b54, [0xf0, 24], { 0: id, 4: size, 5: size + 2 });
      assert.ok(result.ok, result.why);
      assert.deepEqual([e.r16(size), e.r16(size + 2)], expected, `playback cap ${id} at ${w}x${h}`);
    }
  }
}

// Replay the research operations in the virtual flash. Only the reset head
// is resident at power-on. The camera must load the extra pages itself.
function installAspects({ e, fw }, path) {
  assert.ok(fw.stock);
  const ops = JSON.parse(readFileSync(path));
  assert.equal(ops.length, 333);
  for (const op of ops) {
    const block = fw.blocks[op.block], offset = Number(op.offset), data = Buffer.from(op.new, 'hex');
    assert.equal(Buffer.from(block.data.subarray(offset, offset + data.length)).toString('hex'), op.expect);
    block.data.set(data, offset);
    e.flash.write(block.block.load + 32 + offset, data);
  }
  assert.equal(e.r32(0x6e60190c), 0x6ea6c974);
  e.w32(0x6e60190c, 0x6ea80000);
}

// Distinct pages and correct text IDs do not detect a mistranslated label.
// Follow the English text directory in the candidate's resource block.
function checkAspectText(data) {
  const block = Buffer.from(data.buffer, data.byteOffset, data.byteLength);
  for (const [id, label] of [[291, '16:9'], [292, '4:3'], [293, '3:2'], [294, '6:6'], [295, '3:4'],
    [1052, '5:4'], [1053, '2:1'], [1054, '21:9'], [1055, '65:24']]) {
    const at = block.readUInt32LE(0x59cd54 + 4 * id) - 0xaff7d000 + 0x58f3e0;
    assert.ok(at >= 0 && at % 2 === 0 && at < block.length, `text pointer ${id}`);
    assert.equal(block.toString('utf16le', at, at + 2 * (label.length + 1)), label + '\0', `aspect text ${id}`);
  }
}

// Inspected on the English Image Aspect page, including all four sizes.
const englishPages = [
  'f556fd546a6bcd22ac68400f60f34b39fb80db38132c1786dda0ccd3a767fe54',
  '56d4f939665484202aa8ab7f532ebc3583ed14793e0ca7280341f5790d5a7c94',
  '689a816eca3ba96c1af4420ee087972bc380ef3634d111a21b8a2db5c311b103',
  '8e0be509d7ad8634fcc81b086ce3d54a664c45cc7756489b889e1d2511aaa3fb',
  '03d83c1f0ebd4ebcf95f6a9997067dccb0b3a9f1cf8a49cd9773b09f77d28a71',
  '1bb8c00d1c555aa15cc8e2662432ac27b466cf4098d98d6992b4a1439b688980',
  '204b1c99b0902e3e12753c10ddf0495ed54e1fc13907b6d33bae248893ebda36',
  'da3e8c3e49b8620f27c3026ef4c18754666dcaf12b53d3ca76830be1c604d622',
  'ca87df9c1c97a7f56e519bf36f7b586ce895ce361f265d1ffadc1396b5b86cd2',
];

// The GUI getter distinguishes its callers by return address. Run each
// original call at its actual PC, returning to the harness after that one
// instruction. Do not replace the getter or its virtual dispatch.
function checkAspectReaders(lab, code) {
  const { e, cpu } = lab;
  // Enter before the movie-mode checks, not at the inner still branch
  // (6e89f67b). The prologue initialises d2 for the default 4:3 case.
  const index = callAt(lab, 0x6e89f620, [0x80, 8]);
  assert.ok(index.ok, index.why);
  assert.equal(index.d0, code - 1, `live-view aspect index ${code}`);
  const out = 0x30510, done = 0x30520;
  e.wr(done, [0xdf, 0, 4]); // ret [],4 to callAt
  const alias = { 5: 1, 6: 3, 7: 3, 8: 3 }[code] ?? code;
  for (const [pc, expected] of [[0x6f0f19a0, code], [0x6f0e185e, code], [0x6f0c969d, alias]]) {
    const back = pc + 7;
    assert.ok(!e.hooks.has(back));
    e.w32(out, 0xffffffff);
    e.hook(back, 'after aspect getter', () => { cpu.R[cpu.PC] = done; });
    try {
      const r = callAt(lab, pc, [0, 4], { 0: 392, 4: out });
      assert.ok(r.ok, r.why);
      assert.equal(e.r32(out), expected, `aspect ${code} at ${pc.toString(16)}`);
    } finally { e.unhook(back); }
  }
}

function checkAspectSetter(lab) {
  // Check immediate readback through the parameter service. Persistence
  // across mode changes needs the GUI setter and a separate replay.
  for (const code of [5, 6, 7, 8, 1]) {
    const write = callAt(lab, 0x6e85e22a, [0xe0, 20], { 0: 392, 1: code });
    assert.ok(write.ok, write.why);
    const read = callAt(lab, A.getter, CALL.getter, { 0: 0x3081, 1: 0, 4: 0 });
    assert.ok(read.ok, read.why);
    assert.equal(read.d0, code, `info setter for aspect ${code}`);
  }
}

test('stock E085: Live Control aspect strip renders five native choices and wraps both ways', integration, async () => {
  const lab = await boot(STOCK);
  for (const key of ['OK', 'DOWN', 'DOWN']) press(lab, key);
  checkAspectStrip(lab, 1);
  for (const id of [3, 2, 4, 9, 1]) {
    press(lab, 'RIGHT');
    checkAspectStrip(lab, id);
  }
  press(lab, 'LEFT');
  checkAspectStrip(lab, 9);
  press(lab, 'OK');
  checkShootingIcon(lab, 9);
  // Take the same two routes to 4:3 as the extended replay.
  for (const key of ['MENU', 'RIGHT', 'UP', 'RIGHT', 'DOWN', 'OK', 'MENU']) press(lab, key);
  checkShootingIcon(lab, 1, true);
  for (const key of ['OK', 'OK']) press(lab, key);
  checkShootingIcon(lab, 1);
});

test('segment-1 reset rejects preloaded bytes and repeated reads even after recovery', () => {
  const ram = Buffer.alloc(79500), hooks = new Map();
  const e = {
    r32: a => a === 0x6e60190c ? 0x6ea80000 : 0,
    rd: (a, n) => { assert.deepEqual([a, n], [0x6ea6c974, 79500]); return ram; },
    hook: (a, _, fn) => hooks.set(a, fn), unhook: a => hooks.delete(a),
  };
  const read = () => hooks.get(0x6e60191b)();
  const snapshot = resetCopy(e, () => { ram[0] = 2; read(); ram[0] = 3; });
  assert.equal(snapshot[0], 2);
  assert.equal(hooks.size, 0);
  ram[0] = 0;
  ram[79499] = 1;
  assert.throws(() => resetCopy(e, read), /preloaded extension/);
  ram.fill(0);
  assert.throws(() => resetCopy(e, () => {}), /expected one/);
  assert.throws(() => resetCopy(e, () => { read(); ram.fill(255); read(); }), /expected one/);
  ram.fill(0);
  assert.throws(() => resetCopy(e, () => { throw new Error('boot fault'); }), /boot fault/);
  assert.equal(hooks.size, 0);
});

function menuStartup(expected, size) {
  // Five seconds with the lab's default AC classifier: five passive
  // samples of 512, with no battery history or percentage published.
  const state = 0x6ea75000 - extension, nodes = 0x6ea75b00 - extension;
  assert.ok(expected.subarray(state, state + size).equals(Buffer.alloc(size)), 'initial overlay state');
  assert.ok(expected.subarray(nodes, nodes + 48).equals(Buffer.alloc(48)), 'initial menu nodes');
  expected.writeUInt32LE(0x00050200, state + 12);
  expected.writeUInt16LE(5, state + 16);
  // Native link loop appends records in table order. Each private node
  // points to the first stock record hashing to that bucket.
  for (const [i, index] of [10, 71, 21, 65, 57, 60].entries()) {
    expected.writeUInt32LE(0x6ea710e4 + 20 * i, nodes + 8 * i);
    expected.writeUInt32LE(0x60610d74 + 8 * index, nodes + 8 * i + 4);
  }
}

function checkResetCopy(rom, copied, running) {
  const expected = Buffer.from(rom.subarray(extension - BASE, copyEnd - BASE));
  assert.ok(copied?.equals(expected), 'segment-1 reset copy');
  // The aspect replay starts with an empty card. The combined reader
  // keeps the paths read-only and selects the built-ins once.
  const marker = expected.toString('utf16le', 0x6ea7f000 - extension, 0x6ea7f00a - extension);
  if (marker === '%X.B\0') menuStartup(expected, 32);
  if (marker === '%X.D\0' || marker === '%X.Q\0') menuStartup(expected, 44);
  const marks = marker === '%X.Z\0';
  if (marker === '2.7\0\0') {
    const call = expected.toString('hex', 0x6ea6d003 - extension, 0x6ea6d00a - extension);
    menuStartup(expected, ['dd930200000000', 'ddc30200000000', 'ddd00100000000'].includes(call) ? 44 : 40);
    if (call === 'ddd00100000000') {
      const state = 0x6ea75030 - extension;
      assert.ok(expected.subarray(state, state + 12).equals(Buffer.alloc(12)), 'initial label state');
    }
  }
  if (marks || ['%X.G\0', '%X.H\0', '%X.J\0', '%X.K\0', '%X.N\0', '%X.R\0', '%X.U\0', '%X.X\0'].includes(marker)) menuStartup(expected, 40);
  if (marker === '2.7\0\0') {
    const state = 0x6ea71900 - extension;
    assert.deepEqual([0, 4, 8].map(i => expected.readUInt32LE(state + i)), [0xaea71a00, 0, 0], 'initial bank');
    expected.writeUInt32LE(0xaea71c00, state);
    expected.writeUInt32LE(1, state + 4);
    if (expected[0x6ea73816 - extension] === 0xdc) {
      const help = 0x6ea760e6 - extension;
      assert.equal(expected.readUInt32LE(state + 12), 0, 'initial reader completion');
      assert.equal(expected.toString('utf16le', help, help + 6), '000', 'initial SD status');
      expected.writeUInt32LE(1, state + 12);
      expected.write('212', help, 'utf16le'); // finished, ART10 absent, no accepted files
    }
  } else if (marks || ['%X.S\0', '%X.T\0', '%X.O\0', '%X.M\0', '%X.B\0'].includes(marker)) {
    const path = (marker === '%X.S\0' ? 0x6ea775b0 : 0x6ea775e8) - extension;
    assert.equal(expected.toString('latin1', path, path + 18), 'C:\\LOOKS\\ART1.LUT\0', 'initial look path');
    assert.equal(expected[0x6ea78810 - extension], 0, 'initial loader state');
    expected[path + 12] = 0x36;
    expected[0x6ea78810 - extension] = 1;
  }
  assert.ok(running.equals(expected), 'unexpected writes after segment-1 reset copy');
}

for (const [version, size, call, status] of [
  ['B', 32], ['Z', 40], ['G', 40], ['H', 40], ['J', 40], ['K', 40], ['N', 40], ['R', 40],
  ['U', 40], ['X', 40], ['D', 44], ['Q', 44], ['2.7', 40], ['2.7', 44, 'dd930200000000'], ['2.7', 44, 'ddc30200000000'],
  ['2.7', 44, 'ddd00100000000'],
  ['2.7', 44, 'ddd00100000000', true],
]) test(`menu reset permits only native row links, five AC samples and expected reader writes (${version}, ${size} bytes${call ? ', ' + call : ''}${status ? ', SD' : ''})`, () => {
  const rom = Buffer.alloc(copyEnd - BASE);
  if (call) rom.write(call, 0x6ea6d003 - BASE, 'hex');
  if (status) {
    rom[0x6ea73816 - BASE] = 0xdc;
    rom.write('000', 0x6ea760e6 - BASE, 'utf16le');
  }
  rom.write(version === '2.7' ? '2.7\0\0' : `%X.${version}\0`, 0x6ea7f000 - BASE, 'utf16le');
  rom.fill(255, 0x6ea75000 - BASE + size, 0x6ea75000 - BASE + 45);
  if (version === '2.7') rom.writeUInt32LE(0xaea71a00, 0x6ea71900 - BASE);
  else if (version === 'B' || version === 'Z') rom.write('C:\\LOOKS\\ART1.LUT\0', 0x6ea775e8 - BASE);
  const copied = Buffer.from(rom.subarray(extension - BASE)), running = Buffer.from(copied);
  if (version === '2.7') {
    running.writeUInt32LE(0xaea71c00, 0x6ea71900 - extension);
    running.writeUInt32LE(1, 0x6ea71904 - extension);
    if (status) {
      running.writeUInt32LE(1, 0x6ea7190c - extension);
      running.write('212', 0x6ea760e6 - extension, 'utf16le');
    }
  } else if (version === 'B' || version === 'Z') {
    running[0x6ea775f4 - extension] = 54;
    running[0x6ea78810 - extension] = 1;
  }
  running.write('000205000500', 0x6ea7500c - extension, 'hex');
  running.write('e410a76ec40d6160f810a76eac0f61600c11a76e1c0e61602011a76e7c0f61603411a76e3c0f61604811a76e540f6160',
    0x6ea75b00 - extension, 'hex');
  checkResetCopy(rom, copied, running);
  assert.throws(() => checkResetCopy(rom, running, running), /segment-1 reset copy/);
  const ranges = [[0x6ea75000, size, /initial overlay/], [0x6ea75b00, 48, /initial menu/]];
  if (call === 'ddd00100000000') ranges.push([0x6ea75030, 12, /initial label/]);
  if (version === '2.7') ranges.push([0x6ea71900, 12, /initial bank/]);
  if (status) ranges.push([0x6ea7190c, 4, /initial reader completion/], [0x6ea760e6, 6, /initial SD status/]);
  for (const [address, count, reason] of ranges) {
    for (let i = 0; i < count; i++) {
      const at = address + i;
      running[at - extension] ^= 1;
      assert.throws(() => checkResetCopy(rom, copied, running), /unexpected writes/);
      running[at - extension] ^= 1;
      rom[at - BASE] ^= 1;
      copied[at - extension] ^= 1;
      assert.throws(() => checkResetCopy(rom, copied, running), reason);
      rom[at - BASE] ^= 1;
      copied[at - extension] ^= 1;
    }
  }
});

test('reset copy precedes the six empty-card look attempts', () => {
  for (const [version, digit] of [['V', null], ['S', 0x6ea775bc], ['T', 0x6ea775f4], ['O', 0x6ea775f4], ['M', 0x6ea775f4]]) {
    const rom = Buffer.alloc(copyEnd - BASE);
    rom.write(`%X.${version}\0`, 0x6ea7f000 - BASE, 'utf16le');
    if (digit) rom.write('C:\\LOOKS\\ART1.LUT\0', digit - BASE - 12);
    const copied = Buffer.from(rom.subarray(extension - BASE)), running = Buffer.from(copied);
    if (digit) {
      running[digit - extension] = 0x36;
      running[0x6ea78810 - extension] = 1;
      assert.throws(() => checkResetCopy(rom, running, running), { message: 'segment-1 reset copy' });
      assert.throws(() => checkResetCopy(rom, copied, copied), /unexpected writes/);
      for (const [at, reason] of [[digit, /initial look path/], [0x6ea78810, /initial loader state/]]) {
        rom[at - BASE] ^= 128;
        copied[at - extension] ^= 128;
        assert.throws(() => checkResetCopy(rom, copied, running), reason);
        copied[at - extension] ^= 128;
        rom[at - BASE] ^= 128;
      }
    }
    checkResetCopy(rom, copied, running);
    for (const at of [0, 0x6ea78811 - extension, running.length - 1]) {
      running[at] ^= 1;
      assert.throws(() => checkResetCopy(rom, copied, running), /unexpected writes/);
      running[at] ^= 1;
    }
  }
});

async function bootAspects(aspectOps, aspectImage) {
  assert.ok(!(aspectOps && aspectImage), 'choose a complete image or research operations');
  const lab = await openLab(aspectImage || STOCK);
  const { e, fw } = lab;
  if (aspectOps) installAspects(lab, aspectOps);
  else assert.ok(!fw.stock, 'expected the nine-aspect candidate');
  checkAspectText(fw.blocks[1].data);
  const copied = resetCopy(e, () => {
    assert.deepEqual(startupChecks(runStart(lab)).filter(([, ok]) => !ok), []);
  });
  checkResetCopy(fw.rom, copied, Buffer.from(e.rd(extension, copyEnd - extension)));
  const extended = checkAspectHooks(e);
  if (aspectImage && extended) checkExtendedBody(e);
  else if (aspectImage) {
    assert.equal(e.r32(0x6f058326), 0x6ea7f000);
    const marker = e.r32(0x6f1e9284) === 0x6ea6ca00 ? '%X.F\0' : '%X.A\0';
    assert.equal(Buffer.from(e.rd(0x6ea7f000, 10)).toString('utf16le'), marker);
  }
  return { lab, extended };
}

test('review requires both native restarts and a MENU-ready shooting object', () => {
  const words = new Map([[0x6067cb98, 1000], [1060, 2000], [2000, 0x6f110918], [2076, 0x5100]]);
  const e = { r32: a => words.get(a) };
  const requests = [[27, 1], [28, 2], [27, 3], [28, 4]];
  const replies = [[1, 0], [5, 0], [2, 0], [3, 0], [4, 0]];
  checkReview(e, { requests, replies });
  const burst = { requests: requests.slice(0, 2), replies: replies.slice(0, 3) };
  checkReview(e, burst, 1);
  assert.throws(() => checkReview(e, burst, 2), /exposure and review/);
  assert.throws(() => checkReview(e, { requests, replies }, 1), /exposure and review/);
  assert.throws(() => checkReview(e, { ...burst, requests: [[28, 1], [27, 2]] }, 1), /exposure and review/);
  assert.throws(() => checkReview(e, { ...burst, replies: [[1, 0], [2, 1]] }, 1), /TAKE_FUNC 1c event 2/);
  assert.throws(() => checkReview(e, { requests: requests.with(3, [28, 2]), replies }), /reused review event/);
  assert.throws(() => checkReview(e, { requests, replies: replies.toReversed() }), /review reply order/);
  assert.throws(() => checkReview(e, { requests: requests.slice(0, 2), replies }), /exposure and review/);
  for (const bad of [[], [[2, 1]], [[2, 0], [2, 0]]]) {
    assert.throws(() => checkReview(e, { requests, replies: replies.toSpliced(2, 1, ...bad) }), /TAKE_FUNC 1c event 2/);
  }
  words.set(2076, 0x5101);
  assert.throws(() => checkReview(e, { requests, replies }), /not ready for MENU/);
  words.set(2000, 0);
  assert.throws(() => checkReview(e, { requests, replies }), /shooting object/);
});

// Follow the same bank and descriptor as the guest getter (6e6304da)
// without stopping at idle or running guest code between key samples.
function savedAspect(e) {
  const offset = (0x3081 >> 4) * 8 + 4;
  const override = e.r16(0x603ed17c) && e.r32(0x603f5180 + offset);
  const address = override || e.r32(0x603ed180 + offset);
  assert.ok(address, 'missing Image Aspect parameter');
  return e.r8(address);
}

test('passive Image Aspect read follows the active parameter bank', () => {
  const words = new Map([[0x603ee9c4, 0x60431001], [0x603f69c4, 0x60431002]]);
  const e = { r16: a => words.get(a), r32: a => words.get(a), r8: a => a === 0x60431001 ? 6 : 8 };
  assert.equal(savedAspect(e), 6);
  words.set(0x603ed17c, 1);
  assert.equal(savedAspect(e), 8);
  words.delete(0x603f69c4);
  assert.equal(savedAspect(e), 6);
  words.delete(0x603ee9c4);
  assert.throws(() => savedAspect(e), /missing Image Aspect/);
});

function checkAspectPhoto(lab, [code, width, height], shot, extended) {
  const { e } = lab;
  const trace = reviewTrace(lab);
  try {
    checkLcdReview(lab, code, () => press(lab, 'SHUTTER'));
  } finally { trace.stop(); }
  checkReview(e, trace);
  const after = capture(lab);
  assert.deepEqual([after.guiSuper, after.guiState, after.aspect], [2, 3, code], `review ${code}`);
  for (const p of [0x60601804, 0x6060199c]) assert.equal(e.r8(p + 406), 0, 'mechanism slot released');
  const photos = listFat(e.card.img).filter(f => f.path.startsWith('/DCIM/'));
  assert.equal(photos.length, shot, `shot for aspect ${code}`);
  const file = photos.find(f => f.path === `/DCIM/100OLYMP/P101000${shot}.JPG`);
  assert.ok(file);
  checkPhoto(file, width, height);
  assert.equal(savedAspect(e), after.aspect);
  if (extended) checkShootingIcon(lab, code, true, 3, after);
  // Check each transition so a lost MENU press fails before any directions
  // can change a shooting setting. Never retry a missed key.
  for (const [key, state] of [['MENU', 2], ['RIGHT', 3], ['UP', 3], ['RIGHT', 4]]) {
    press(lab, key);
    assert.deepEqual([e.r8(CELLS.guiSuper[0]), e.r8(CELLS.guiState[0]), savedAspect(e)],
      [3, state, code], `${key} after shot ${shot}`);
  }
}

const { E085_ASPECT_OPS: aspectOps, E085_ASPECT_IMAGE: aspectImage } = process.env;
if (aspectOps || aspectImage) test('nine E085 aspects: reset copy, JPEG classes, LCD, AF and both menu wraps', async () => {
  const { lab, extended } = await bootAspects(aspectOps, aspectImage);
  const { e } = lab;
  const list = aspects(lab);
  assert.equal(list.length, 9);
  checkGeometry(lab, list);
  checkPlaybackSizes(lab, list);
  const cap = e.r16(0x6eb55c12);
  try {
    // Damage only the 21:9 height immediate in the replacement branch.
    assert.equal(cap, 1096);
    e.w16(0x6eb55c12, 1104);
    assert.throws(() => checkPlaybackSizes(lab, list), /playback cap 8/);
  } finally { e.w16(0x6eb55c12, cap); }
  for (const [address, error] of [[0x6e9f2800 + 56, /AF 640 crop 7/], [0x6e9e1e78 + 74, /LCD 8/],
    [0x6e9e29ac + 8, /live ratio 5/], [0x6e9fb338 + 36 * 5 + 14, /JPEG height 6:7/]]) {
    const value = e.r16(address);
    try {
      e.w16(address, value + 1);
      assert.throws(() => checkGeometry(lab, list), error);
    } finally { e.w16(address, value); }
  }
  selectEnglish(lab);
  if (extended) checkWindow(lab);
  for (const key of ['MENU', 'RIGHT', 'UP', 'RIGHT']) press(lab, key);
  function page() {
    const snap = capture(lab);
    assert.deepEqual([snap.guiSuper, snap.guiState], [3, 4]);
    return createHash('sha256').update(display(e, snap.pixels).rgb).digest('hex');
  }
  for (let i = 0; i < 9; i++) {
    assert.equal(page(), englishPages[i], `English aspect page ${list[i][0]}`);
    press(lab, 'DOWN');
  }
  assert.equal(page(), englishPages[0]);
  for (const i of [8, 7, 6, 5, 4, 3, 2, 1, 0]) {
    press(lab, 'UP');
    assert.equal(page(), englishPages[i]);
    press(lab, 'OK');
    assert.equal(capture(lab).aspect, list[i][0]);
    press(lab, 'MENU');
    const live = capture(lab);
    assert.deepEqual([live.guiSuper, live.guiState, live.aspect], [2, 3, list[i][0]]);
    checkAspectReaders(lab, live.aspect);
    if (extended) checkShootingIcon(lab, live.aspect, true);
    if (i >= 5) {
      // Visiting the row without changing a setting must keep the real
      // code, even on the early builds that show a stock alias.
      press(lab, 'OK');
      // The first open starts on white balance. Subsequent opens must
      // remember Image Aspect; testing on the default row misses writes.
      if (i === 8 && !extended) for (const key of ['DOWN', 'DOWN']) press(lab, key);
      checkAspectStrip(lab, list[i][0], extended);
      press(lab, 'OK');
      const exit = capture(lab);
      assert.deepEqual([exit.guiSuper, exit.guiState, exit.aspect], [2, 3, list[i][0]]);
    }
    checkAspectPhoto(lab, list[i], 9 - i, extended);
    assert.equal(page(), englishPages[i]);
  }
  checkAspectSetter(lab);
});

function checkDamagedPhoto(file) {
  const bytes = Buffer.from(file.data());
  const tiff = bytes.subarray(12);
  const root = tiff.readUInt32LE(4);
  const n = tiff.readUInt16LE(root);
  const entries = Array.from({ length: n }, (_, i) => root + 2 + i * 12);
  const desc = entries.find(i => tiff.readUInt16LE(i) === 0x10e);
  const text = tiff.readUInt32LE(desc + 8);
  const broken = { size: file.size, data: () => bytes };
  function reject(offset, value, reason) {
    const old = tiff.readUInt32LE(offset);
    tiff.writeUInt32LE(value, offset);
    assert.throws(() => checkPhoto(broken, 4032, 3024), reason);
    tiff.writeUInt32LE(old, offset);
  }
  reject(4, 0xffffffff, /directory outside APP1/);
  reject(root, 0xffff, /truncated TIFF directory/);
  reject(entries.find(i => i !== desc), 0x2010e, /tag 10e/);
  reject(desc + 8, bytes.length - 64, /description outside APP1/);
  reject(text + 28, 0x41414141, /unterminated ImageDescription/);
  // Leave an intact decoy in the image payload.
  tiff.copy(bytes, bytes.length - 64, text, text + 32);
  reject(text, 0x41414141, /AAAA/);
}

const replayImage = process.env.E085_REPLAY_IMAGE || STOCK;

// Only command 7 packets for preparation, exposure, advance and release
// belong to this sequence. Other callbacks include the preview stream.
const prepare = 0x6e792dd7, take = 0x6e792f12, advance = 0x6e7931d0, release = 0x6e7930da;

function checkSequence(packets) {
  const exposures = packets.filter(fn => fn === take).length;
  assert.ok(exposures >= 2, 'no burst');
  const expected = [prepare, take];
  for (let i = 1; i < exposures; i++) expected.push(advance, take);
  expected.push(release);
  assert.deepEqual(packets, expected, 'sequential mechanism packets');
  return exposures;
}

test('a burst advances once per additional exposure and releases once', () => {
  const pair = [0x6e792dd7, 0x6e792f12, 0x6e7931d0, 0x6e792f12, 0x6e7930da];
  assert.equal(checkSequence(pair), 2);
  assert.equal(checkSequence(pair.toSpliced(2, 0, ...pair.slice(2, 4))), 3);
  assert.throws(() => checkSequence(pair.toSpliced(2, 2)), /no burst/);
  for (let i = 0; i < pair.length; i++) {
    assert.throws(() => checkSequence(pair.toSpliced(i, 1)), /no burst|mechanism packets/);
    assert.throws(() => checkSequence(pair.toSpliced(i, 0, pair[i])), /mechanism packets/);
  }
});

function burst(lab, previous, name, expected, halfUpMs) {
  const { e, cpu } = lab;
  const trace = reviewTrace(lab);
  const cam = e.hooks.get(0x6e818246), submit = cam.fn;
  const packets = [];
  cam.fn = (...args) => {
    const packet = cpu.R[4] >>> 0;
    if (e.r16(packet) === 7) {
      const fn = e.r32(packet + 40);
      if ([prepare, take, advance, release].includes(fn)) packets.push(fn);
    }
    return submit(...args);
  };
  let events;
  try {
    events = observeReview(e, () => press(lab, 'SHUTTER', halfUpMs));
  } finally {
    cam.fn = submit;
    trace.stop();
  }
  const exposures = checkSequence(packets);
  const pairs = checkRelease(events, expected);
  checkReview(e, trace, pairs);
  assert.deepEqual([e.r8(0x607147a8), e.r8(0x607147a9), e.r16(0x60575774)], [2, 3, 0], 'shooting and TAKE_MAIN idle');
  const files = listFat(e.card.img).filter(f => f.path.startsWith('/DCIM/'));
  return { hashes: checkBurstFiles(files, previous, exposures, name), pairs };
}

// Select expectations before shooting. Scrolling through PRO-MIST shifts
// the ART 4 burst. Holding HALF longer on ART 5 also shifts ART 6.
function burstCases(e, modified) {
  const mist = e.r32(0x6e9e36d4) === 0x6e8a194b;
  const triX = e.r32(0x6e9e36e8) === 0x6e8a194b;
  const cine = triX ? 1 : modified ? 'boundary' : 2;
  // First slot (zero-based), HALF up for each shot, then the two
  // expected pause/resume counts: 1 means released, 2 means held.
  const cases = [
    [0, 850, 770, 1, 1], [0, 850, 1050, 1, 2], [0, 850, 850, 1, mist ? 1 : 2],
    [2, 850, 770, 1, 1], [2, 850, 1050, 1, 2], [2, 850, 850, 1, mist ? 1 : 2],
    [4, 850, 770, triX ? 1 : 2, 1], [4, 850, 1050, triX ? 1 : 2, 2], [4, 850, 850, triX ? 1 : 2, cine],
  ];
  if (triX) cases.push([4, 770, 850, 1, 1], [4, 1050, 850, 2, 2]);
  return cases;
}

test('burst release controls distinguish the two preview timers and the ART 5 lead-in', () => {
  const cases = (addresses, modified = true) => burstCases({
    r32: at => addresses.includes(at) ? 0x6e8a194b : 0,
  }, modified);
  const paths = rows => rows.map(([, , , first, last]) => `${first}${last}`);
  assert.deepEqual(paths(cases([], false)), ['11', '12', '12', '11', '12', '12', '21', '22', '22']);
  assert.deepEqual(paths(cases([0x6e9e36d4])), ['11', '12', '11', '11', '12', '11', '21', '22', '2boundary']);
  const preview = cases([0x6e9e36d4, 0x6e9e36e8]);
  assert.deepEqual(paths(preview), ['11', '12', '11', '11', '12', '11', '11', '12', '11', '11', '22']);
  for (const slot of [0, 2, 4]) {
    const times = preview.filter(([start]) => start === slot).map(([, a, b]) => [a, b]);
    const expected = [[850, 770], [850, 1050], [850, 850]];
    if (slot === 4) expected.push([770, 850], [1050, 850]);
    assert.deepEqual(times, expected);
  }
});

const burstImage = process.env.E085_EXIF_IMAGE || process.env.E085_BURST_IMAGE;
if (burstImage || !integration.skip) test('E085: sequential capture saves each exposure in the six film slots', async () => {
  const names = ['LEICA M', 'PRO-MIST', 'ORANGE & TEAL', 'EVERYTHING', 'TRI-X 400', 'CINE 800'];
  let lab = await boot(burstImage || STOCK);
  const cases = burstCases(lab.e, Boolean(burstImage));
  for (const [start, firstUp, lastUp, firstPairs, lastPairs] of cases) {
    lab ??= await boot(burstImage || STOCK);
    selectEnglish(lab);
    let previous = [];
    for (let i = start; i < start + 2; i++) {
      press(lab, 'OK');
      if (i === start) {
        press(lab, 'DOWN');
        press(lab, 'RIGHT');
        press(lab, 'UP');
        press(lab, 'UP');
      }
      for (let j = 0; j < (i === start ? 5 + start : 1); j++) press(lab, 'RIGHT');
      press(lab, 'OK');
      const s = capture(lab);
      assert.deepEqual([s.guiSuper, s.guiState, s.picture], [2, 3, 100 + i]);
      const drive = callAt(lab, A.info, CALL.info, { 0: 50 });
      assert.deepEqual([drive.ok, drive.d0], [true, 1]);
      const up = i === start ? firstUp : lastUp;
      const { hashes, pairs } = burst(lab, previous, burstImage ? names[i] : 'OLYMPUS DIGITAL CAMERA',
        i === start ? firstPairs : lastPairs, up);
      if (start === 4 && lab.e.r32(0x6e9e36e8) === 0x6e8a194b) {
        assert.equal(hashes.length - previous.length, 4, `ART ${i + 1} exposures`);
      }
      console.log(`ART ${i + 1}: ${hashes.length - previous.length} exposures and matching files, HALF up ${up} ms, ${pairs} pause/resume pair(s)`);
      previous = hashes;
    }
    lab = null;
  }
});

if (process.env.E085_EXIF_STUB) test('E085: Live Control to on-card EXIF through the example hook', integration, async () => {
  const lab = await boot(STOCK);
  const { e } = lab;
  const code = readFileSync(process.env.E085_EXIF_STUB);
  assert.equal(code.length, 0x120);
  assert.equal(capture(lab).picture, 2);
  assert.equal(Buffer.from(e.rd(0x6e8d7b5d, 5)).toString('hex'), '430c2c4949');
  e.wr(0x6e87a700, code);
  e.wr(0x6e8d7b5d, jmpBytes(0x6e8d7b5d, 0x6e87a700));
  let count = 0;
  for (const [steps, picture, name] of [[7, 102, 'Velvia'], [1, 103, 'Tri-X'], [4, 107, 'Portra 400']]) {
    press(lab, 'OK');
    if (!count) press(lab, 'UP');
    for (let i = 0; i < steps; i++) press(lab, 'RIGHT');
    assert.equal(capture(lab).picture, picture);
    press(lab, 'OK');
    press(lab, 'SHUTTER');
    const files = listFat(e.card.img).filter(f => f.path.startsWith('/DCIM/'));
    assert.equal(files.length, ++count);
    const file = files.find(f => f.path === `/DCIM/100OLYMP/P101000${count}.JPG`);
    assert.ok(file);
    checkPhoto(file, 4032, 3024, name);
  }
});

test('E085: Live Control switches Picture Mode and reopens on the saved row', integration, async () => {
  const lab = await boot(replayImage);
  function panel(key, cursor, picture, hash) {
    press(lab, key);
    const snap = capture(lab);
    assert.deepEqual([snap.guiSuper, snap.guiState, snap.picture, snap.aspect], [4, 2, picture, 1]);
    const settings = [0x3162, 0x92b2, 0x9481].map(tag => {
      const result = callAt(lab, A.getter, CALL.getter, { 0: tag, 1: 0, 4: 0 });
      assert.ok(result.ok);
      return result.d0;
    });
    assert.deepEqual(settings, [cursor, cursor, picture]);
    assert.equal(createHash('sha256').update(display(lab.e, snap.pixels).rgb).digest('hex'), hash);
  }
  // BODY 1.10 greys the stabiliser icon. Only that archived MAIN gets
  // the alternate RGB references; an arbitrary candidate must match stock.
  const archived = lab.fw.sha256 === '018b78a87520976e677945108e909979b9b06955cdfe3eee88cc9a38671ab964';
  const [wb, natural, flat] = archived ? [
    'c97c02368f88625f620ad9b72a01b8bfcc4fd24a154f12d9506ed81c8d7af21c',
    '221c6117155cb727f3404825bf8e017849f47e9967732747db85a17b55dc0df9',
    '5ed663eea03591f9932464678b50f1da47fa76aad5f01f65a432e9616d8739ee',
  ] : [
    '37651748a1e96e200e4b1266482310f778e46083f83557dde9931a9e104f9560',
    'a250a4da536a66d52b03096ae1e22bde7d5ec5ce59bf482e230b236b01c68a98',
    '58821b690e675b38fd7aa1c746ef89a25a83b91ddd47c83939d24b58fe1b737d',
  ];
  panel('OK', 11, 2, wb);
  panel('UP', 169, 2, natural);
  panel('RIGHT', 169, 3, flat);
  press(lab, 'OK');
  const live = capture(lab);
  assert.deepEqual([live.guiSuper, live.guiState, live.picture], [2, 3, 3]);
  panel('OK', 169, 3, flat);
  panel('LEFT', 169, 2, natural);
  panel('RIGHT', 169, 3, flat);
  press(lab, 'OK');
  const exit = capture(lab);
  assert.deepEqual([exit.guiSuper, exit.guiState, exit.picture], [2, 3, 3]);
  // The GUI can already be back at 2/3 while the AVCHD warning still
  // covers the shooting screen on the 4-bit plane.
  assert.equal(display(lab.e, exit.pixels).stats.p4b, 7345);
  assert.equal(exit.screen, live.screen);
});

test('E085: half-press exits MENU and both shutter switches reach the application', integration, async () => {
  const lab = await boot(replayImage);
  const { e, cpu, frames } = lab;
  assert.equal(e.r8(0x60551a08), 0x1e);
  assert.equal(e.r8(0x605519c4), 1);
  assert.equal(e.r8(0x605519c8) & 4, 4);
  assert.equal(e.r16(0x60554fa6), 1);
  press(lab, 'MENU');
  assert.equal(capture(lab).guiSuper, 3);
  press(lab, 'HALF');
  const live = capture(lab);
  assert.deepEqual([live.guiSuper, live.guiState, frames.requests, frames.replies], [2, 3, 2, 2]);

  const events = [], status = [], replies = [], start = e.takeLog.length;
  const observer = e.hooks.get(0x6e85cd82), observeLive = observer.fn;
  observer.fn = () => {
    observeLive();
    const record = cpu.R[7] >>> 0;
    replies.push([e.r32(record + 4) >>> 0, e.r16(record)]);
  };
  e.hook(0x6e85bed5, 'application events', () => {
    const event = cpu.R[0] >>> 0;
    if (event >>> 24 === 2) events.push(event);
  });
  e.hook(0x6e720e33, 'lens trouble status', () => { status.push(cpu.R[0]); });
  const states = [], writes = e.card.writes;
  e.hook(0x6e7772df, 'TAKE_MAIN state', () => { states.push(e.r16(0x60575774)); });
  press(lab, 'SHUTTER');
  assert.deepEqual(events, [0x02000100, 0x02000101, 0x02010101, 0x02010100]);
  assert.ok(status.length && status.every(value => value === 0));
  assert.equal(e.r8(0x60551a08), 0x1e);
  assert.equal(e.r8(0x605519c4), 1);
  assert.equal(e.r8(0x60551932), 0);
  const commands = e.takeLog.slice(start).filter(line => line.includes('queue 109 '));
  assert.match(commands[0], /cmd 0 event/);
  assert.match(commands[1], /cmd b event/);
  assert.match(commands.at(-1), /cmd 7 event/);
  assert.ok(commands.every(line => !line.includes('FAKED')));
  assert.deepEqual(states.filter(id => id >= 12), [12, 13, 14, 15, 16, 17]);
  assert.equal(states.at(-1), 0);
  assert.equal(e.r32(0x605774ac), 0);
  for (const request of ['109 cmd b', '113 cmd 1b', '88 cmd 10', '113 cmd 1c', '109 cmd 7']) {
    const log = e.takeLog.slice(start).filter(line => line.includes(`queue ${request} event`));
    assert.ok(log.length > 0, request);
    for (const line of log) {
      assert.doesNotMatch(line, /FAKED/);
      const id = parseInt(line.match(/event ([\da-f]+)/)[1], 16);
      assert.deepEqual(replies.filter(([event]) => event === id), [[id, 0]], request);
    }
  }
  assert.ok(e.card.writes > writes);
  assert.equal(e.card.unknown.size, 0);
  assert.equal(e.store.get(0x99400000), 0x1038);
  const photos = listFat(e.card.img).filter(f => f.path.startsWith('/DCIM/'));
  assert.deepEqual(photos.map(f => f.path), ['/DCIM/100OLYMP/P1010001.JPG']);
  checkPhoto(photos[0], 4032, 3024);
  checkDamagedPhoto(photos[0]);
  for (const slot of [0x60601804, 0x6060199c]) assert.equal(e.r8(slot + 406), 0, 'mechanism slot released');
  assert.throws(() => checkPhoto(photos[0], 4032, 2272), /EXIF height/);
  assert.throws(() => checkPhoto(photos[0], 2272, 3024), /EXIF width/);
  assert.throws(() => checkPhoto(photos[0], 4032, 3024, 'Velvia'), /OLYMPUS DIGITAL CAMERA/);
  const after = capture(lab);
  assert.deepEqual([after.guiSuper, after.guiState, e.r32(0x60605e70)], [2, 3, 1000]);
  assert.ok(e.r32(0x6034cb10));
});

function playbackScreen(lab, group, state, hash) {
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState], [group, state]);
  assert.equal(createHash('sha256').update(display(lab.e, snap.pixels).rgb).digest('hex'), hash);
}

// The firmware wrote the metadata and allocated the file, but the lab has
// no JPEG encoder. Supply a scan from the host solely to exercise PLAY/INFO.
if (process.env.E085_CJPEG) test('stock E085: PLAY and INFO render the guest metadata with a supplied JPEG scan', integration, async () => {
  const { img, info } = buildFat16({ entries: [{ name: 'DCIM', dir: { entries: [] } }] }, { label: 'E085EMU' });
  const lab = await boot(STOCK, { card: img });
  press(lab, 'SHUTTER');
  const file = listFat(img).find(f => f.path === '/DCIM/100OLYMP/P1010001.JPG');
  checkPhoto(file, 4032, 3024);
  const original = Buffer.from(file.data());
  const end = 4 + original.readUInt16BE(4);
  const row = Buffer.alloc(4032 * 3);
  for (let x = 0; x < 4032; x++) row[x * 3 + Math.floor(x / 1344)] = 240;
  const input = Buffer.concat([Buffer.from('P6\n4032 3024\n255\n'), ...Array(3024).fill(row)]);
  const jpeg = execFileSync(process.env.E085_CJPEG, ['-quality', '90'], { input });
  assert.equal(jpeg.readUInt16BE(0), 0xffd8);
  assert.equal(jpeg.readUInt16BE(jpeg.length - 2), 0xffd9);
  const supplied = Buffer.concat([original.subarray(0, end), jpeg.subarray(2)]);
  assert.ok(supplied.length <= file.size);
  const offset = (info.dataStart + (file.cluster - 2) * info.spc) * 512;
  // Require a contiguous extent for this fixture and leave the FAT unchanged.
  assert.ok(original.equals(img.subarray(offset, offset + file.size)));
  img.set(supplied, offset);
  assert.ok(supplied.equals(file.data().subarray(0, supplied.length)));
  const reads = lab.e.card.reads;
  press(lab, 'PLAY');
  playbackScreen(lab, 6, 8, '888d9c1bf0a7e89b3e405f41ff796869e717ed23348ee72e42b680637a8d9b2f');
  assert.ok((lab.e.card.reads - reads) * 512 >= file.size);
  press(lab, 'INFO');
  playbackScreen(lab, 6, 11, '3c8d7f4dafe13ee91fb05e869e5e0e94481767eb958d2063cb1c04156b45e713');
});

test('stock E085: PLAY distinguishes an empty card from an unreadable JPEG; MENU cancels ERASE', integration, async () => {
  const { img, info } = buildFat16({ entries: [{ name: 'DCIM', dir: { entries: [] } }] }, { label: 'E085EMU' });
  const lab = await boot(STOCK, { card: img });
  const { e } = lab;
  const check = (group, state, hash) => playbackScreen(lab, group, state, hash);
  press(lab, 'PLAY');
  check(6, 5, 'e1e95f6df37008d22604802b0deab67f825df4feafbf225197fd88d3cf771a50');
  press(lab, 'HALF');
  assert.equal(capture(lab).guiSuper, 2);
  press(lab, 'SHUTTER');
  const file = () => listFat(e.card.img).find(f => f.path === '/DCIM/100OLYMP/P1010001.JPG');
  const first = file();
  checkPhoto(first, 4032, 3024);
  const before = Buffer.from(first.data());
  const reads = e.card.reads, writes = e.card.writes;
  e.card.log.length = 0;
  press(lab, 'PLAY');
  assert.ok(e.card.reads > reads);
  const offset = (info.dataStart + (first.cluster - 2) * info.spc) * 512;
  assert.ok(e.card.log.some(line => line.includes(`CMD18 arg ${offset.toString(16)} data 130 x 512 read`)));
  const unreadable = '5a16e96a86c48d1336265631ba5dbaa7ff67b0e9173f800dd064be06c92549d7';
  check(6, 5, unreadable);
  press(lab, 'INFO');
  check(6, 5, unreadable);
  press(lab, 'ERASE');
  check(3, 4, 'be185790fcc06193760714dc31dc13bc238a59e66500d3f9016ccffac263ceb6');
  press(lab, 'MENU');
  check(6, 5, unreadable);
  assert.equal(e.card.writes, writes);
  assert.ok(before.equals(file().data()));
  press(lab, 'HALF');
  const live = capture(lab);
  assert.deepEqual([live.guiSuper, live.guiState], [2, 3]);
  assert.equal(display(e, live.pixels).stats.p4b, 7345);
  assert.equal(e.card.unknown.size, 0);
  assert.ok(e.errLog.every(line => line.includes('0x2a001001')), e.errLog.join('\n'));
});

test('stock E085: an uncharged raised flash blocks capture before through-image pause', integration, async () => {
  const lab = await openLab(STOCK);
  const { e } = lab;
  e.pins.set(0x05000011, 0);
  assert.deepEqual(startupChecks(runStart(lab)).filter(([, ok]) => !ok), []);
  assert.equal(e.r8(0x605519c8) & 4, 0);
  const start = e.takeLog.length;
  e.hook(0x6eca5e24, 'CHARGE_STATE_NG', () => {});
  press(lab, 'SHUTTER');
  assert.ok(e.hooks.get(0x6eca5e24).count > 0);
  const commands = e.takeLog.slice(start).join('\n');
  assert.match(commands, /queue 109 cmd 0 event/);
  assert.doesNotMatch(commands, /queue 109 cmd b event|queue 113 cmd 1b event/);
  assert.ok(!listFat(e.card.img).some(f => f.path.startsWith('/DCIM/')));
});

test('stock E085: removing the card leaves the lens and shutter switches released', integration, async () => {
  const { e } = await boot(STOCK, { card: null });
  assert.equal(e.r32(0x6059c92c), 0);
  assert.equal(e.r8(0x60551a08), 0x1a);
  assert.equal(e.r8(0x605519c4), 1);
  assert.equal(e.pins.get(0xbe), 1);
  assert.equal(e.r16(0x60554fa6), 1);
});

test('stock E085: MENU, DOWN, OK and return on a writable card', integration, async () => {
  const { img } = buildFat16({ entries: [{ name: 'CHECK.TXT', data: Buffer.from('keep me') }, { name: 'DCIM', dir: { entries: [] } }] });
  const lab = await boot(STOCK, { card: img });
  const { e, frames } = lab;
  assert.ok(lab.fw.stock);
  assert.equal(e.takeFake.size, 0);
  assert.equal(frames.replies, 1);
  assert.ok(frames.frames >= 250 && frames.af >= 200);
  assert.ok(e.card.writes > 0);
  const files = new Map(listFat(img).map(file => [file.path, Buffer.from(file.data())]));
  assert.equal(files.get('/CHECK.TXT').toString(), 'keep me');
  const index = files.get('/PRIVATE/AVCHD/BDMV/INDEX.BDM');
  assert.equal(index.length, 504);
  assert.equal(index.toString('ascii', 0, 8), 'INDX0100');
  const list = aspects(lab);
  checkGeometry(lab, list);
  assert.equal(list.length, 5);
  checkPlaybackSizes(lab, list);
  for (const [address, error] of [[0x60353938 + 4 * 18, /size labels 9/], [0x6e9c8468 + 8, /crop 1/],
    [0x6e9f2800 + 16, /AF 640 crop 2/], [0x6e9e9030 + 16, /live ratio 9/], [0x6e9e1fa0 + 24, /LCD 3/],
    [0x6f0f1a41, /inconsistent Image Aspect/], [0x6f0f1aca, /Image Aspect wrap/],
    [0x6e9b9552 + 32, /crop 4/], [0x6f1e3c7c + 8, /Image Aspect page 2/]]) {
    const value = lab.e.r16(address);
    try {
      lab.e.w16(address, value + 1);
      assert.throws(() => checkGeometry(lab, list), error);
    } finally { lab.e.w16(address, value); }
  }
  function screen(key, group, state, rgb) {
    if (key) press(lab, key);
    const snap = capture(lab);
    assert.deepEqual([snap.guiSuper, snap.guiState, snap.aspect, snap.picture], [group, state, 1, 2], key);
    for (let i = 0; i < 256; i++) {
      assert.equal(e.store.get(0x9a900400 + i * 4) >>> 0, e.r32(0x606056f8 + i * 4) >>> 0, `palette ${i}`);
    }
    assert.equal(createHash('sha256').update(display(e, snap.pixels).rgb).digest('hex'), rgb, key);
  }
  const live = 'a49d975bf60139bc56b23ad4d62487f4b0c01e3247d922d81f6e82aec61e46a7';
  screen('', 2, 3, live);
  checkFramePlane(lab);
  screen('', 2, 3, live);
  screen('MENU', 3, 2, 'f84383a73414b17ceb74eb509c8b0217dbe5e3cb835ab345c9a2e94442bcbf35');
  const stopped = frames.frames;
  screen('DOWN', 3, 2, '2bb9d694e436f19d767f862df9da38eace4eb5e54258d8d95d83e703240132de');
  screen('OK', 3, 3, '838079a60a2c91930339dc324691109c098b28492e5f24d92d4539be167349c6');
  assert.equal(frames.frames, stopped);
  press(lab, 'MENU');
  assert.equal(frames.starts, 2);
  assert.equal(frames.requests, 2);
  assert.equal(frames.replies, 2);
  assert.ok(frames.frames >= stopped + 20);
  screen('', 2, 3, live);
  // With the lens interlock released CUSTOM opens Live Guide. The first
  // frame is the guide panel; INFO shows its six icons and first selection.
  screen('CUSTOM', 4, 9, '38836f8611dd9008ca0a12d94943323f5c3008f682975d91ba9c68a42ff15bcb');
  screen('INFO', 4, 6, '7588d12f4144a15f0c432e2e560dae30b6870fa55a03cd3fb1dec79c28d12823');
  screen('HALF', 2, 3, 'fbe8296043752dbe71b4558ef771f1b104ed7be3a2e4ad4e4c1d3df417d857dd');
  screen('INFO', 2, 4, '36605040ce8e2addf77aa7c8d90f7970ff865badf1f9fac62f8ad1b46057eae7');
  screen('OK', 4, 2, '37651748a1e96e200e4b1266482310f778e46083f83557dde9931a9e104f9560');
  assert.ok(e.errLog.every(line => line.includes('0x2a001001')), e.errLog.join('\n'));
});

// Run the firmware's rectangle rasteriser on the displayed AF plane.
// The host supplies a target, not the pixels. The native clear uses its ID.
function checkFramePlane(lab, withBox) {
  const { e } = lab;
  const img = e.r32(0x6034cb18) >>> 0;
  assert.equal(e.store.get(0x9a900040) >>> 0, img);
  assert.equal(e.r16(0x6067c59a), 360);
  const id = [e.r16(0x606051f8), e.r16(0x606051fa)].find(id => {
    const result = callAt(lab, 0x6e76cb82, [0xf0, 44], { 0: id });
    return result.ok && (result.d0 >>> 0) === img;
  });
  assert.ok(id);
  const box = 0x30200;
  for (const [i, v] of [100, 80, 32, 24].entries()) e.w16(box + i * 2, v);
  e.w32(0x3f004, 1);
  e.w32(0x3f008, 0);
  const draw = callAt(lab, 0x6efbdb76, [0xf0, 72], { 0: 1, 1: 2, 4: img, 5: box });
  assert.ok(draw.ok && draw.d0 === 0);
  const { rgb, stats } = display(e, plane(e));
  // Two source pixels per side in a 32 x 24 frame, doubled in both axes.
  assert.equal(stats.img3, (32 * 24 - 28 * 20) * 4);
  let green = 0;
  for (let j = 0; j < rgb.length; j += 3) {
    if (rgb[j] < 4 && rgb[j + 1] > 250 && rgb[j + 2] < 4) green++;
  }
  assert.equal(green, stats.img3);
  withBox?.();
  assert.ok(callAt(lab, 0x6efbdb5a, [0, 4], { 0: id }).ok);
  assert.ok(e.rd(img, 448 * 240).every(v => v === 0));
}

// Exercise the same MN10300 probe against the planes selected by a running
// camera. Keep it off the display: only the guest commits layer changes.
if (process.env.E085_MARKS) test('E085 marks yield to a native AF frame on the booted guest', integration, async () => {
  const lab = await boot(replayImage);
  const { e } = lab;
  const before = capture(lab);
  const frame = e.r32(0x6034cb10) >>> 0, af = e.r32(0x6034cb18) >>> 0;
  assert.equal(e.store.get(0x9a900030) & 0x28, 0x28);
  assert.equal(e.store.get(0x9a900038) >>> 0, frame);
  // flipIdx can point to the NEXT frame. Match the displayed address instead.
  const buffers = [0, 1, 2].map(i => e.r32(0x606065b0 + 16 * i) >>> 0);
  assert.equal(buffers.filter(a => a === frame).length, 1);
  const code = 0x6ea6d000, args = 0x30400, out = 0xaea80000, size = 448 * 240;
  const probe = readFileSync(process.env.E085_MARKS);
  const video = Buffer.alloc(1600 * 480, 20);
  video[240 * 1600 + 802] = 60;
  video[320 * 1600 + 960] = 235;
  const saved = [[frame, video.length], [code, probe.length], [args, 36], [out, size]]
    .map(([a, n]) => [a, Buffer.from(e.rd(a, n))]);
  function run(busy) {
    const original = Buffer.from(e.rd(af, size));
    e.wr(out, Buffer.alloc(size, 0xa5));
    const result = callAt(lab, code, [0, 0], { 0: args });
    assert.ok(result.ok, result.why);
    assert.equal(result.d0, busy ? 0 : 1);
    assert.ok(original.equals(e.rd(af, size)));
    assert.equal(e.store.get(0x9a900040) >>> 0, af);
    const data = e.rd(out, size);
    if (busy) return assert.ok(data.every(x => x === 0xa5));
    assert.equal(data[120 * 448 + 200], 5);
    assert.equal(data[160 * 448 + 240], 6);
    assert.equal(data.filter(x => x === 5 || x === 6).length, 8);
  }
  try {
    e.wr(code, probe);
    e.wr(frame, video);
    [frame, out, af, 40, 0, 680, 480, 40, 235].forEach((v, i) => e.w32(args + i * 4, v));
    run(false);
    checkFramePlane(lab, () => run(true));
    run(false);
  } finally {
    for (const [a, bytes] of saved) e.wr(a, bytes);
  }
  assert.equal(capture(lab).screen, before.screen);
  assert.equal(e.denied.length, 0);
});

test('separate CLI boots: save Image Aspect via the menu and reload from settings banks', integration, t => {
  const dir = mkdtempSync(join(tmpdir(), 'ep3-replay-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const card = join(dir, 'source'), state = join(dir, 'state.json');
  mkdirSync(card);
  writeFileSync(join(card, 'KEEP.TXT'), 'original');
  function run(...keys) {
    const r = spawnSync(process.execPath, [fileURLToPath(new URL('../ep3.mjs', import.meta.url)),
      '--out', dir, '--card', card, '--state', state, ...keys], { encoding: 'utf8', timeout: 3600000 });
    assert.equal(r.status, 0, r.stderr);
    assert.match(r.stdout, /SD blocks: [1-9]\d* read, [1-9]\d* written in memory/);
    return r.stdout.split('\n').filter(line => line.includes(' {"guiSuper"')).map(line => JSON.parse(line.slice(line.indexOf('{'))));
  }
  const shots = run('MENU', 'RIGHT', 'UP', 'RIGHT', 'DOWN', 'DOWN', 'DOWN', 'DOWN', 'DOWN', 'UP', 'OK', 'MENU');
  assert.deepEqual(shots.map(s => s.aspect), [...Array(11).fill(1), 9, 9]);
  const pages = [
    '76639173f2cc4c540af5c660fb5a54d558a0d44407739fab017cb06bdbb533bd',
    '33784aa99d4986ad3e35744348d005507469faa51f2a90469c55e2d2587cd79c',
    'a66ec8a9cf353df53f46070ed4e9a174b8e95386acebf68b4960252687faad17',
    '5abd58194c25da6441e8e79f84ab058531c42f82272650bb7c89f5018d826261',
    '9dc904ddf514b6ca5f855bf751518486b4fa17164443355c9e58de5f09c40c75',
  ];
  assert.deepEqual(shots.slice(4, 11).map(s => s.screen), [...pages, pages[0], pages[4]]);
  assert.deepEqual([shots.at(-1).guiSuper, shots.at(-1).guiState], [2, 3]);
  const [restored, opened, natural, flat, closed] = run('OK', 'UP', 'RIGHT', 'OK');
  assert.equal(restored.aspect, 9);
  assert.equal(restored.picture, 2);
  assert.deepEqual([opened, natural, flat, closed].map(s => [s.guiSuper, s.guiState, s.picture]),
    [[4, 2, 2], [4, 2, 2], [4, 2, 3], [2, 3, 3]]);
  const [saved, reopened, back] = run('OK', 'LEFT');
  assert.deepEqual([saved, reopened, back].map(s => [s.guiSuper, s.guiState, s.picture, s.aspect]),
    [[2, 3, 3, 9], [4, 2, 3, 9], [4, 2, 2, 9]]);
  assert.notEqual(natural.screen, flat.screen);
  assert.equal(reopened.screen, flat.screen);
  assert.equal(back.screen, natural.screen);
  assert.deepEqual(readdirSync(card), ['KEEP.TXT']);
  assert.equal(readFileSync(join(card, 'KEEP.TXT'), 'utf8'), 'original');
});

test('interactive INFO cycle: reload histogram and image-only, ignore invalid input and stop at quit', integration, t => {
  const dir = mkdtempSync(join(tmpdir(), 'ep3-info-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const cli = fileURLToPath(new URL('../ep3.mjs', import.meta.url));
  const help = spawnSync(process.execPath, [cli, '--help'], { encoding: 'utf8' });
  assert.equal(help.status, 0);
  assert.match(help.stdout, /Keys: INFO MENU/);
  for (const [before, after] of [[3, 4], [4, 9], [9, 3]]) {
    const run = spawnSync(process.execPath, [cli, '-i', '--out', dir, '--state', join(dir, 'state.json')], {
      input: '\nMENU unknown\ninfo\nquit\nMENU\n', encoding: 'utf8', timeout: 3600000,
    });
    assert.equal(run.status, 0, run.stderr);
    assert.equal(run.stdout.match(/^Keys:/gm).length, 2);
    const screens = run.stdout.split('\n').filter(line => line.includes(' {"guiSuper"')).map(line => JSON.parse(line.slice(line.indexOf('{'))));
    assert.deepEqual(screens.map(s => [s.guiSuper, s.guiState]), [[2, before], [2, after]]);
    assert.notEqual(screens[0].screen, screens[1].screen);
    const info = readFileSync(join(dir, '001-INFO.pgm'));
    assert.equal(createHash('sha256').update(info.subarray(-720 * 480)).digest('hex'), screens[1].screen);
    const png = readFileSync(join(dir, '001-INFO.png'));
    assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [720, 480]);
  }
});
