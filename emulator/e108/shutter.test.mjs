import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { checkPhoto } from '../e085/photo.mjs';
import { checkLive, start } from './live.mjs';
import { press } from './menu.mjs';
import { shutter } from './shutter.mjs';
import { attachStill } from './still.mjs';

function checkTrace(trace, now) {
  // The release reply can arrive before the review pause request,
  // or after its acknowledgement. Both precede the resume request.
  const pause = ['113/1b', ['113/1b', 0]], release = ['109/7', 0];
  const review = trace.order[14] === '113/1b' ? [...pause, release] : [release, ...pause];
  assert.deepEqual(trace.order, [
    0x02000100, '109/0', ['109/0', 0], 0x02000101,
    '109/b', '113/1b', ['113/1b', 0], '113/1c', ['113/1c', 0], ['109/b', 0],
    'EXIF', 0x02010101, 0x02010100,
    '109/7', ...review, '113/1c', ['113/1c', 0],
  ], 'shutter, capture, serialization and review order');
  assert.deepEqual(trace.recording, ['88/10', 'EXIF', ['88/10', 0], '88/13', ['88/13', 0]], 'recording order');
  assert.deepEqual(trace.bins, [[4096, 0, 0, 0, 0, 0, 0, 0]], 'APICAL input');
  const wakes = trace.wakes.filter(t => now - t < 100);
  assert.ok(wakes.length >= 5 && wakes.length <= 7, 'MOV did not resume');
  const video = trace.video.filter(([t]) => now - t < 100).map(([, address]) => address);
  assert.ok(new Set(video).size >= 2 && video.every(Boolean), 'frozen video after review');
}

// A deadline can fall exactly on VSync. Count a frame as undelivered
// only if both live callbacks are still queued for the same packet.
function deferred(e) {
  const ring = 0x6043f4e4, head = e.r32(ring + 384), tail = e.r32(ring + 388);
  const pending = [];
  for (let i = 1; i <= ((head - tail) & 31); i++) {
    const record = ring + ((tail + i) & 31) * 12;
    const callback = e.r32(record);
    if (callback === 0x11900 || callback === 0x11910) pending.push([callback, e.r32(record + 4)]);
  }
  if (!pending.length) return 0;
  const packet = pending[0][1];
  assert.ok(packet);
  assert.deepEqual(pending, [[0x11900, packet], [0x11910, packet]]);
  assert.equal(e.m.devices.clock.t, e.vsc.next - e.vsc.period, 'old live callbacks still pending');
  return 1;
}

// Menu order is different from the numeric aspect IDs. The second
// review scaler takes the first rectangle as input, not the full LCD.
const aspects = [
  { size: [4608, 3456], origin: [1, 0, 0], review: [640, 480, 640, 480] },
  { size: [4608, 2592], origin: [3, 0, 60], review: [720, 405, 720, 303] },
  { size: [4608, 3072], origin: [2, 0, 27], review: [720, 480, 720, 426] },
  { size: [3456, 3456], origin: [4, 80, 0], review: [480, 480, 360, 480] },
  { size: [2592, 3456], origin: [9, 140, 0], review: [360, 480, 202, 480] },
];

function checkGeometry(trace, sizes, { size, origin, review }) {
  const main = origin[0] === 9 ? 0x01000240 : 0x41000200;
  assert.deepEqual(sizes, [[main, ...size], [0x01000240, 160, 120]], 'JPEG jobs');
  assert.ok(trace.origins.length, 'missing live origin');
  for (const row of trace.origins) assert.deepEqual(row, origin, 'stale live origin');
  const [w, h, w2, h2] = review;
  assert.deepEqual(trace.review, [[0x7e73900e, w, h], [0x7e7390b0, w2, h2]], 'review areas');
}

function capture(lab, aspect) {
  const { e, frames } = lab;
  const before = frames.frames - deferred(e);
  const { starts, stops } = frames, errors = new Map(e.errSeen), writes = e.card.writes;
  const sizes = [];
  e.wHooks.set(0x9c000040, command => {
    if (command === 0x41000200 || command === 0x01000240) {
      sizes.push([command, e.store.get(0x99404068), e.store.get(0x9940406c)]);
    }
  });
  let trace;
  try {
    trace = shutter(lab);
  } finally {
    e.wHooks.delete(0x9c000040);
  }
  assert.deepEqual(e.errSeen, errors);
  assert.doesNotMatch(e.console, /Damage ON/);
  assert.deepEqual([frames.starts - starts, frames.stops - stops], [1, 1]);
  assert.equal(trace.wakes.length, frames.frames - deferred(e) - before);
  assert.equal(e.store.get(0x9a900030) & 0x21, 0x21);
  assert.equal(e.r8(0x60533ade), 0, 'lens sync');
  checkGeometry(trace, sizes, aspect);
  assert.ok(e.card.writes > writes);
  assert.equal(e.card.unknown.size, 0);
  checkTrace(trace, e.labMs());
  return trace;
}

const digest = file => createHash('sha256').update(file.data()).digest('hex');

test('E108: only a complete live pair queued at this VSync can defer a MOV wake', () => {
  const words = new Map([[0x6043f664, 1], [0x6043f668, 30],
    [0x6043f658, 0x11900], [0x6043f65c, 42], [0x6043f4e4, 0x11910], [0x6043f4e8, 42],
    [0x6043f4f0, 0x11920], [0x6043f4fc, 0x11900]]); // stale entry after head
  const e = { r32: a => words.get(a), m: { devices: { clock: { t: 90 } } }, vsc: { next: 100, period: 10 } };
  assert.equal(deferred(e), 1);
  for (const [address, value] of [[0x6043f4e8, 43], [0x6043f658, 0x11910], [0x6043f4e4, 0x11920]]) {
    const bad = new Map(words).set(address, value);
    assert.throws(() => deferred({ ...e, r32: a => bad.get(a) }), assert.AssertionError);
  }
  e.vsc.next++;
  assert.throws(() => deferred(e), /old live/);
  words.set(0x6043f668, 1);
  assert.equal(deferred(e), 0);
});

function checkFiles(files, previous, aspect) {
  assert.equal(files.length, previous.length + 1, 'one file per shot');
  for (const [i, file] of files.entries()) {
    assert.equal(file.path, `/DCIM/100OLYMP/PB14${String(i + 1).padStart(4, '0')}.JPG`);
    assert.equal(file.size, 4023296);
    if (i < previous.length) assert.equal(digest(file), previous[i], 'previous file changed');
  }
  checkPhoto(files.at(-1), ...aspect.size);
  previous.push(digest(files.at(-1)));
}

function damage(trace, now) {
  const reject = (change, reason) => assert.throws(() => checkTrace({ ...trace, ...change }, now), reason);
  reject({ order: trace.order.slice(1) }, /order/);
  reject({ order: trace.order.toSpliced(9, 0, ['109/b', 1]) }, /order/);
  reject({ recording: trace.recording.toSpliced(2, 0, ['88/10', 1]) }, /recording order/);
  reject({ bins: [Array(8).fill(0)] }, /APICAL/);
  reject({ wakes: trace.wakes.slice(0, 10) }, /MOV/);
  reject({ video: trace.video.map(([t]) => [t, 1]) }, /frozen/);
}

function sequence(shots, change) {
  const lab = start();
  checkLive(lab, true);
  attachStill(lab);
  const { e } = lab, previous = [];
  assert.deepEqual(listFat(e.card.img), []);
  for (const [i, aspect] of shots.entries()) {
    if (i && change) {
      const menu = press(lab, 'MENU');
      if (i === 1) assert.equal(menu, 'c28b81d3e24e60cc14f52ba42280b799ab50a9076dcc5aa9ce300e936f454cf7');
      for (const key of ['RIGHT', 'UP', 'UP', 'RIGHT', 'DOWN', 'OK', 'MENU']) press(lab, key);
    }
    const trace = capture(lab, aspect);
    checkFiles(listFat(e.card.img), previous, aspect);
    if (!i) damage(trace, e.labMs());
  }
}

test('E108: six stock shots without a menu visit preserve earlier files and resume live view', () => {
  sequence(Array(6).fill(aspects[0]), false);
});

test('E108: five native aspects and wrap match live origins, review areas and saved EXIF', () => {
  sequence([...aspects, aspects[0]], true);
});
