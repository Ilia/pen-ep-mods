import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildFat16, listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { STOCK } from '../check_e085_lv.mjs';
import { attachFrames } from './frames.mjs';
import { BASE, callAt, openLab, runStart, shootingDisplay, startupChecks } from './lv.mjs';
import { aspects, boot, capture, checkGeometry, checkNative, display, keyEvent, KEYS, plane, press } from './session.mjs';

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
  const e = { wr: (at, code) => memory.set(code, at), w16: (at, v) => memory.writeUInt16LE(v, at),
    r8: (at) => { assert.equal(at, 0x60551a00); return 0x16; },
    post: (at, data, length) => frames.push({ at, data, length }) };
  for (const [key, group, mask, size] of [['INFO', 6, 1, 2], ['MENU', 6, 2, 2], ['DOWN', 6, 512, 2], ['OK', 7, 1, 1]]) {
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
});

test('shutter closes half first and opens it last without changing other switches', () => {
  const cpu = { R: [0] }, changes = [], scheduled = [];
  let time, dropRelease = false;
  const e = {
    ports: 0x1f, pins: new Map([[0xa0, 1]]), denied: [], errLog: [],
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
  dropRelease = true;
  assert.throws(() => press({ e, cpu }, 'SHUTTER'), /wrong key events/);
  assert.equal(e.observe, undefined);
});

test('missing or wrong key edges, stopped emulation and denied reads fail even if the screen changes', () => {
  const cpu = { R: [0] }, events = [], samples = [];
  const e = { labMs: () => 17, post() {}, wr() {}, r8: () => 31, w16: (_, value) => samples.push(value),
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
  reply();
  assert.equal(stats.replies, 0);
  ram.writeUInt16LE(0, 200);
  reply();
  reply();
  assert.equal(stats.replies, 1);
});

const integration = { skip: process.env.E085_LV_INTEGRATION !== '1' };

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

// Replay the research operations in the virtual flash. Only the reset head
// is resident at power-on. The camera must load the extra pages itself.
const aspectOps = process.env.E085_ASPECT_OPS;
if (aspectOps) test('nine E085 aspects: reset copy, JPEG classes, LCD, AF and both menu wraps', async () => {
  const lab = await openLab(STOCK);
  const { e, fw } = lab;
  assert.ok(fw.stock);
  const ops = JSON.parse(readFileSync(aspectOps));
  assert.equal(ops.length, 333);
  for (const op of ops) {
    const block = fw.blocks[op.block], offset = Number(op.offset), data = Buffer.from(op.new, 'hex');
    assert.equal(Buffer.from(block.data.subarray(offset, offset + data.length)).toString('hex'), op.expect);
    block.data.set(data, offset);
    e.flash.write(block.block.load + 32 + offset, data);
  }
  assert.equal(e.r32(0x6e60190c), 0x6ea6c974);
  assert.equal(e.r32(0x6ea7e000), 0);
  e.w32(0x6e60190c, 0x6ea80000);
  assert.deepEqual(startupChecks(runStart(lab)).filter(([, ok]) => !ok), []);
  const from = 0x6ea6c974, end = 0x6ea80000;
  assert.ok(Buffer.from(e.rd(from, end - from)).equals(fw.rom.subarray(from - BASE, end - BASE)), 'segment-1 reset copy');
  const list = aspects(lab);
  assert.equal(list.length, 9);
  checkGeometry(lab, list);
  for (const [address, error] of [[0x6e9f2800 + 56, /AF 640 crop 7/], [0x6e9e1e78 + 74, /LCD 8/],
    [0x6e9e29ac + 8, /live ratio 5/], [0x6e9fb338 + 36 * 5 + 14, /JPEG height 6:7/]]) {
    const value = e.r16(address);
    try {
      e.w16(address, value + 1);
      assert.throws(() => checkGeometry(lab, list), error);
    } finally { e.w16(address, value); }
  }
  for (const key of ['MENU', 'RIGHT', 'UP', 'RIGHT']) press(lab, key);
  function page() {
    const snap = capture(lab);
    assert.deepEqual([snap.guiSuper, snap.guiState], [3, 4]);
    return snap.screen;
  }
  const pages = [];
  for (let i = 0; i < 9; i++) {
    pages.push(page());
    press(lab, 'DOWN');
  }
  assert.equal(new Set(pages).size, 9);
  assert.equal(page(), pages[0]);
  for (const i of [8, 7, 6, 5]) {
    press(lab, 'UP');
    assert.equal(page(), pages[i]);
    press(lab, 'OK');
    assert.equal(capture(lab).aspect, list[i][0]);
    press(lab, 'MENU');
    const live = capture(lab);
    assert.deepEqual([live.guiSuper, live.guiState, live.aspect], [2, 3, list[i][0]]);
    for (const key of ['MENU', 'RIGHT', 'UP', 'RIGHT']) press(lab, key);
    assert.equal(page(), pages[i]);
  }
});

test('stock E085: half-press exits MENU and both shutter switches reach the application', integration, async () => {
  const lab = await boot(STOCK);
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
  const pause = e.takeLog.slice(start).find(line => line.includes('queue 113 cmd 1b event'));
  assert.ok(pause && !pause.includes('FAKED'), 'native through-image pause');
  const id = parseInt(pause.match(/event ([\da-f]+)/)[1], 16);
  assert.deepEqual(replies.filter(([event]) => event === id), [[id, 0]]);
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
  screen('OK', 4, 9, '835cb9ed2d0f7569dc7d9c818929518ee6134247c074bf4d2f016a9aa1a52be7');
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
  const lab = await boot(process.env.E085_MARKS_IMAGE || STOCK);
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
  const [restored] = run();
  assert.equal(restored.aspect, 9);
  assert.equal(restored.picture, 2);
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
