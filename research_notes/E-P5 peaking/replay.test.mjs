import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { callBytes } from '../../build/lab/emulator/e085/frames.mjs';
import { checkRun, stock } from '../../build/lab/emulator/e108/boot.mjs';
import { checkLive, start } from '../../build/lab/emulator/e108/live.mjs';
import { press } from '../../build/lab/emulator/e108/menu.mjs';
import { attachStill } from '../../build/lab/emulator/e108/still.mjs';
import { attachRawEngine } from '../../build/lab/emulator/e108/raw-engine.mjs';
import { checkFile, rawShot } from '../../build/lab/emulator/e108/raw-capture.mjs';
import { checkRecording } from '../../build/lab/emulator/e108/recording.mjs';
import { listFat } from '../../build/lab/third_party/om-emu/emu/src/boot/e101card.mjs';
import { setProbes } from '../../build/lab/third_party/om-emu/emu/src/core/interp.mjs';
import { setWatchpoints } from '../../build/lab/third_party/om-emu/emu/src/core/mem.mjs';

const build = fileURLToPath(new URL('../../build/lab/build/', import.meta.url));
const packed = name => build + `e-p5-v27-${name}/card/DCOLYMP/E1089999.BIN`;
const reports = build + 'reports/';
const reader = (...args) => execFileSync('python3', ['-I', 'firmware/camera/pen_camera.py', ...args]);
const english = 'MENU UP RIGHT DOWN RIGHT DOWN OK MENU';
const down = n => 'DOWN '.repeat(n);
const keys = (lab, sequence) => sequence.split(' ').forEach(k => press(lab, k));
const colour = (v, fast = false) => [v, v, fast ? v : 1, 1, 0];
const change = (id, name, before, after) => ({ id, name, before, after });
const pick = (from, to, fast = false) => change(570, 'Peaking Settings', colour(from, fast), colour(to, fast));
const off = [0, 0, 0, 0, 0], on = [1, 1, 0, 0, 0];

function boot(file, flashState, fast = true) {
  const lab = start({ file, flashState, fast });
  checkLive(lab, fast);
  return lab;
}

// Same native idle-core formatter as the second-window regression.
function report({ e, cpu: { R, SP, PC, PSW } }) {
  e.onIdle = () => 'stop';
  try {
    assert.equal(e.run({ maxLabMs: 200, maxMs: 60000 }).why, 'hook:idle');
  } finally { e.onIdle = null; }
  const base = 0x30000, stack = 0x3f000, saved = R.slice();
  const ram = Buffer.from(e.rd(base, stack - base + 64));
  const pos = e.console.length, writes = e.card.writes;
  assert.equal(Buffer.from(e.rd(0x7e34ce45, 16)).toString('hex'), '8078dda0aa000080084320fcdc125a4b');
  e.hook(base + 7, 'report', () => 'stop');
  try {
    e.wr(base, callBytes(base, 0x7e34ce45, 0xf0, 64));
    R[PC] = base;
    R[SP] = stack;
    R[PSW] &= ~0x800;
    assert.equal(e.run({ maxInsns: 10e6, maxMs: 60000 }).why, 'hook:report');
    assert.equal(R[SP], stack);
    assert.equal(e.card.writes, writes);
    return e.console.slice(pos);
  } finally {
    e.unhook(base + 7);
    R.set(saved);
    e.wr(base, ram);
  }
}

function compare(before, after, expected) {
  const path = after + (before.includes('stock-') ? '.stock.expected' : '.expected');
  writeFileSync(path, JSON.stringify(expected));
  reader('check', before, after, '--expect', path);
}

function checkpoint(lab, image, name, value, assist, before, expected = [], baseline = value) {
  const { e } = lab;
  assert.deepEqual([0xe34, 0xe35, 0x308].map(i => e.r8(e.r32(0x603b9f2c + 8*i))), [value, assist, 1]);
  assert.deepEqual([0x6042e294, 0x6041d7df, 0x605ea1e3, 0x605ea1e5].map(a => e.r8(a)), [2, 0, 2, 0]);
  const path = reports + image + '-' + name;
  writeFileSync(path + '.txt', report(lab));
  const snapshot = reader('snapshot', 'e-p5', path + '.txt');
  writeFileSync(path + '.json', snapshot);
  const { settings } = JSON.parse(snapshot);
  assert.equal(Object.keys(settings).length, 821);
  assert.deepEqual(settings[570], colour(value, name === 'fast'));
  if (before) compare(before, path + '.json', expected);
  if (image !== 'stock') compare(reports + 'stock-' + name + '.json', path + '.json',
    baseline === value ? [] : [pick(baseline, value, name === 'fast')]);
  return path + '.json';
}

function commit(file, lab) {
  const writer = boot(file, lab.e.flashStateDoc());
  const { flash } = writer.e.flashStateDoc();
  assert.ok(flash.length);
  return flash;
}

function settings(file, image, count) {
  const lab = boot(file);
  keys(lab, english);
  const initial = checkpoint(lab, image, 'english', 1, 0);
  const idle = checkpoint(lab, image, 'idle', 1, 0, initial);
  keys(lab, `MENU UP UP RIGHT RIGHT ${down(6)}RIGHT DOWN RIGHT DOWN MENU`);
  const cancel = checkpoint(lab, image, 'cancel-assist', 1, 0, idle);
  keys(lab, 'RIGHT DOWN OK');
  const enabled = checkpoint(lab, image, 'assist', 1, 1, cancel, [
    change(571, 'MF Assist Peaking', off, on), change(572, null, off, on)]);
  keys(lab, `MENU MENU DOWN DOWN DOWN RIGHT ${down(12)}RIGHT`);
  const moved = press(lab, 'DOWN');
  assert.notEqual(moved, press(lab, 'UP'));
  assert.equal(moved, press(lab, 'DOWN'));
  press(lab, 'MENU');
  let previous = checkpoint(lab, image, 'cancel-colour', 1, 1, enabled);
  for (let n = 1; n < 12; n++) {
    keys(lab, 'RIGHT DOWN OK');
    previous = checkpoint(lab, image, `step${n}`, n % count + 1, 1, previous,
      [pick((n-1) % count + 1, n % count + 1)], n % 2 + 1);
  }
  keys(lab, 'MENU MENU');
  const flash = commit(file, lab);
  for (const fast of [true, false]) {
    const restart = boot(file, { flash: structuredClone(flash) }, fast);
    checkpoint(restart, image, fast ? 'fast' : 'ordinary', count, 1, previous, fast ? [
      change(570, 'Peaking Settings', colour(count), colour(count, true)),
      change(571, 'MF Assist Peaking', on, [1,1,1,0,0])] : [], 2);
  }
}

function reverse(file, image, count) {
  const lab = boot(file);
  keys(lab, english);
  // The picker is unavailable with both activation routes disabled.
  keys(lab, `MENU UP UP RIGHT DOWN RIGHT RIGHT RIGHT ${down(8)}OK MENU MENU`);
  keys(lab, `DOWN DOWN RIGHT ${down(12)}`.trim());
  const labels = new Set();
  setWatchpoints([{ lo: 0x7e127100, hi: 0x7e127128, kind: 1, id: 0 }], {
    log({ addr }) { labels.add(addr); },
  });
  try {
    keys(lab, `RIGHT ${down(11)}OK`);
  } finally { setWatchpoints([], null); }
  if (image === 'edges') assert.deepEqual(labels, new Set(Array.from({ length: 10 }, (_, i) => 0x7e127100 + i*4)));
  const picked = checkpoint(lab, image, 'first-colour', count, 0, reports + image + '-assigned.json',
    [pick(1, count)], 2);
  keys(lab, `MENU UP UP UP RIGHT ${down(6)}RIGHT DOWN RIGHT DOWN OK`);
  const enabled = checkpoint(lab, image, 'then-assist', count, 1, picked, [
    change(571, 'MF Assist Peaking', off, on)], 2);
  keys(lab, 'RIGHT DOWN OK');
  const disabled = checkpoint(lab, image, 'disable', count, 0, enabled, [
    change(571, 'MF Assist Peaking', on, off)], 2);
  keys(lab, `MENU MENU DOWN DOWN DOWN RIGHT ${down(12)}RIGHT DOWN OK MENU MENU`);
  const restored = checkpoint(lab, image, 'white', 1, 0, disabled, [pick(count, 1)]);
  compare(reports + image + '-assigned.json', restored, []);
}

function toggle({ e, cpu: { R } }, value, candidate) {
  const errors = new Map(e.errSeen), requests = [], video = [], curves = [];
  const black = candidate ? [2, 6, 10].includes(value) : value !== 1;
  const tint = candidate && [3, 4, 7, 8, 11, 12].includes(value);
  const expected = tint ? (value % 2 ? 0xc0000066 : 0xc0006666) : 0xc0666666;
  const mask = 0xb58a7f00;
  const curve = [0x7e4500c0, 0x7e127800, 0x7e127c00][(value-1) >> 2] + (black ? 512 : 0);
  const shift = [0, -14, 14][(value-1) >> 2];
  const expectedTable = Array.from({ length: 256 }, (_, i) => {
    const index = Math.max(0, Math.min(255, (black ? 255-i : i) + shift));
    return e.r16(0x7e4500c0 + 2*index);
  });
  let table = null, uploads = 0;
  let blends = 0, completed = 0, startTime, elapsed = 0;
  setProbes([0x7e70202a, 0x7e407774, 0x7e40777b, 0x7e213daa], pc => {
    if (pc === 0x7e70202a) requests.push(R[0]);
    if (pc === 0x7e213daa) {
      curves.push(R[5]);
      if (R[5] === curve) table = [];
    }
    if (pc === 0x7e407774) {
      assert.equal(e.r16(R[6]), black ? 189 : 188);
      assert.equal(e.r32(R[7] + 4), mask);
      assert.equal(e.r32(R[7] + 32), black ? 0xf8000800 : 0x08000800);
      e.w32(mask, 0xc0666666);
      startTime = e.labMs();
    }
    if (pc === 0x7e40777b) {
      assert.equal(e.r32(mask), expected);
      elapsed = Math.max(elapsed, e.labMs() - startTime);
      blends++;
    }
  });
  e.wHooks.set(0x9a900030, flags => {
    if ((flags & 0x21) === 0x21) video.push(e.store.get(0x9a900038));
  });
  e.mmioLog = (dir, addr, width, word) => {
    if (table && dir === 'w' && addr >= 0x9c005400 && addr < 0x9c005800) {
      assert.deepEqual([addr, width], [0x9c005400 + table.length*4, 4]);
      table.push(word);
      if (table.length === 256) {
        assert.deepEqual(table, expectedTable);
        table = null;
        uploads++;
      }
    }
    if (dir === 'w' && addr === 0x9e004424 && word === 1) {
      assert.notEqual(requests.at(-1), 0);
      completed++;
    }
  };
  try {
    for (const request of [black ? 1 : 2, 0]) {
      e.pins.set(0x31, 0);
      e.at(e.labMs() + 100, () => e.pins.set(0x31, 1));
      checkRun(e, e.run({ maxLabMs: 700, maxInsns: 400e6, maxMs: 60000 }));
      assert.equal(requests.at(-1), request);
      assert.deepEqual(e.errSeen, errors);
      assert.ok(blends >= 2 && completed >= blends);
      assert.ok(new Set(video).size >= 2);
      video.length = 0;
    }
  } finally {
    e.wHooks.delete(0x9a900030);
    e.mmioLog = null;
    setProbes([], null);
  }
  assert.deepEqual(requests, [black ? 1 : 2, 0]);
  assert.equal(uploads, blends);
  assert.equal(curves.filter(x => x === curve).length, blends);
  assert.equal(curves.filter(x => x === (black ? 0x7e44fac0 : 0x7e44f8c0)).length, blends);
  console.log({ value, blends, completed, elapsed });
}

function button(file, image, count) {
  const lab = boot(file);
  keys(lab, english);
  keys(lab, `MENU UP UP RIGHT DOWN RIGHT RIGHT RIGHT ${down(8)}OK MENU MENU MENU`);
  const assigned = checkpoint(lab, image, 'assigned', 1, 0, reports + image + '-english.json', [
    change(47, null, [15132,15132,15132,15132,0], [572,572,15132,15132,0]), change(572, null, off, on)]);
  const flash = commit(file, lab);
  for (const fast of [true, false]) {
    const restored = boot(file, { flash: structuredClone(flash) }, fast);
    const path = fast ? 'fn-fast' : 'fn-ordinary';
    const before = checkpoint(restored, image, path, 1, 0, assigned);
    for (let value = 1; value <= count; value++) {
      // Isolate the consumer from the independently tested menu and persistence.
      restored.e.w8(0x6042e4cd, value);
      toggle(restored, value, image === 'edges');
    }
    restored.e.w8(0x6042e4cd, 1);
    checkpoint(restored, image, path + '-off', 1, 0, before);
  }
}

function capture(file, image) {
  const lab = start({ file, sizeMiB: 240 });
  checkLive(lab, true);
  const { e } = lab;
  attachStill(lab);
  attachRawEngine(e);
  keys(lab, 'OK DOWN DOWN DOWN LEFT LEFT LEFT LEFT LEFT OK OK UP UP UP UP OK');
  keys(lab, english);
  keys(lab, `MENU UP UP RIGHT DOWN RIGHT RIGHT RIGHT ${down(8)}OK MENU MENU`);
  assert.equal(e.r16(0x6042bb98), 572);
  keys(lab, `DOWN DOWN RIGHT ${down(12)}RIGHT DOWN DOWN OK MENU MENU`);
  const value = image === 'stock' ? 1 : 3;
  const before = checkpoint(lab, image, 'ready', value, 0, null, [], 1);
  const errors = new Map(e.errSeen);
  let blends = 0;
  setProbes([0x7e407774], () => blends++);
  try {
    e.pins.set(0x31, 0);
    e.at(e.labMs() + 100, () => e.pins.set(0x31, 1));
    checkRun(e, e.run({ maxLabMs: 700, maxInsns: 400e6, maxMs: 60000 }));
  } finally { setProbes([], null); }
  assert.ok(blends > 0);
  const active = checkpoint(lab, image, 'active', value, 0, before, [], 1);
  const events = [];
  const { trace, records } = rawShot(lab, 2, false, new Map([
    [0x7e407774, () => events.push('blend')],
    [0x7e1ccf76, () => events.push(lab.cpu.R[0])],
    [0x7e3e6e29, () => events.push('writer')],
  ]));
  assert.deepEqual(events.slice(events.indexOf(0x02000101), events.indexOf(0x02010100) + 1),
    [0x02000101, 'writer', 'writer', 0x02010101, 0x02010100]);
  // With peaking active stock sends another request at half-press and
  // on release. Require both replies before checking the normal sequence.
  const order = trace.order.slice();
  for (const i of [18, 1]) assert.deepEqual(order.splice(i, 2), ['113/1d', ['113/1d', 0]]);
  checkRecording({ ...trace, order }, 0, e.labMs(), true);
  assert.deepEqual(e.errSeen, errors);
  const files = listFat(e.card.img).filter(f => /\.(JPG|ORF)$/.test(f.path));
  assert.deepEqual(files.map(f => f.path.slice(-3)), ['ORF', 'JPG']);
  console.log(image, files.map((f, i) => checkFile(f, records[i], 0, false)));
  checkpoint(lab, image, 'shot', value, 0, active, [], 1);
}

for (const [image, file, count, digest] of [
  ['stock', stock, 2, 'cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd'],
  ['colours', packed('colours'), 4, 'fd9999ba2ceca801b3bf5ccdbdd419fc997a2a117a12438f931ca71a196c2799'],
  ['edges', packed('edges'), 12, '37bf60e36983375cdf19e5cc7ecbb8d9fefafffb477ce1efb1bff131c22e0a38'],
]) {
  for (const replay of [settings, button, reverse, capture]) test(`${image} ${replay.name}`, () => {
    mkdirSync(reports, { recursive: true });
    assert.equal(createHash('sha256').update(readFileSync(file)).digest('hex'), digest);
    replay(file, image, count);
  });
}
