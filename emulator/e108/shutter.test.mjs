import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { checkPhoto } from '../e085/photo.mjs';
import { checkLive, start } from './live.mjs';
import { makerNote, tagValue } from './makernote.mjs';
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
const additions = [
  { size: [4320, 3456], origin: [5, 16, 0], review: [600, 480, 563, 480] },
  { size: [4608, 2304], origin: [6, 0, 80], review: [720, 360, 720, 240] },
  { size: [4608, 1976], origin: [8, 0, 103], review: [720, 308, 720, 175] },
  { size: [4608, 1704], origin: [7, 0, 122], review: [720, 265, 720, 130] },
];

function checkGeometry(trace, sizes, { size, origin, review }) {
  const main = [5, 9].includes(origin[0]) ? 0x01000240 : 0x41000200;
  assert.deepEqual(sizes, [[main, ...size], [0x01000240, 160, 120]], 'JPEG jobs');
  assert.ok(trace.origins.length, 'missing live origin');
  for (const row of trace.origins) assert.deepEqual(row, origin, 'stale live origin');
  const [w, h, w2, h2] = review;
  assert.deepEqual(trace.review, [[0x7e73900e, w, h], [0x7e7390b0, w2, h2]], 'review areas');
}

// A Natural JPEG uses the primary rectangle with its low bits cleared.
// The smaller secondary result is not the rectangle passed to review.
function reviewProbes({ e, cpu: { R, SP } }, events) {
  const rect = p => [0, 2, 4, 6].map(i => e.r16(p + i));
  return new Map([
    [0x7e738f2f, () => events.push(['lcd', ...[392, 394, 400, 402].map(i => e.r16(R[4] + i))])],
    [0x7e73899e, () => events.push(['primary', ...rect(e.r32(R[SP] + 28))])],
    [0x7e739011, () => events.push(['input', R[0], R[1]])],
    [0x7e7393b9, () => events.push(['secondary', ...rect(R[5])])],
    [0x7e7389a1, () => events.push(['review', ...rect(e.r32(R[SP] + 64))])],
    [0x7e7391fb, () => events.push(['return', R[0]])],
  ]);
}

function checkReview(events, [w, h, w2, h2]) {
  assert.deepEqual(events, [
    ['lcd', 3, 2, 720, 480], ['primary', 360, 240, w, h], ['input', w, h],
    ['secondary', 360, 240, w2, h2], ['review', 360, 240, w & ~1, h & ~1], ['return', 0],
  ], 'LCD review handoff');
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
  const events = [];
  let trace;
  try {
    trace = shutter(lab, reviewProbes(lab, events));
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
  checkReview(events, aspect.review);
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

test('E108: MakerNote directory includes its final pointer and requires a unique tag', () => {
  const bytes = Buffer.from('4f4c594d5055530049490300010040200d00010000002000000000000000', 'hex');
  assert.deepEqual(tagValue(bytes, 12, 0x2040, 13, 1), [32, 1]);
  assert.throws(() => tagValue(bytes.subarray(0, -1), 12, 0x2040, 13, 1), /invalid MakerNote directory/);
  assert.throws(() => tagValue(bytes, 12, 0x1112, 1, 2), /MakerNote tag 1112/);
  const duplicate = Buffer.concat([bytes.subarray(0, 26), bytes.subarray(14)]);
  duplicate.writeUInt16LE(2, 12);
  assert.throws(() => tagValue(duplicate, 12, 0x2040, 13, 1), /MakerNote tag 2040/);
});

function checkCrop(photo, { origin: [id], size: [width, height] }) {
  const maker = makerNote(photo);
  const [processing] = tagValue(maker, 12, 0x2040, 13, 1);
  const [ratio] = tagValue(maker, processing, 0x1112, 1, 2);
  assert.equal(ratio, id * 257, 'chosen and recorded aspect IDs');
  const [frame] = tagValue(maker, processing, 0x1113, 3, 4);
  assert.deepEqual([0, 2, 4, 6].map(i => maker.readUInt16LE(frame + i)),
    [0, 0, width - 1, height - 1], 'JPEG AspectFrame');
}

function checkFiles(files, previous, aspect) {
  assert.equal(files.length, previous.length + 1, 'one file per shot');
  for (const [i, file] of files.entries()) {
    assert.equal(file.path, `/DCIM/100OLYMP/PB14${String(i + 1).padStart(4, '0')}.JPG`);
    assert.equal(file.size, 4023296);
    if (i < previous.length) assert.equal(digest(file), previous[i], 'previous file changed');
  }
  const photo = checkPhoto(files.at(-1), ...aspect.size);
  checkCrop(photo, aspect);
  if (!previous.length) {
    assert.throws(() => checkCrop(photo, { ...aspect, origin: [3] }), /aspect IDs/);
    assert.throws(() => checkCrop(photo, { ...aspect, size: [4608, 2592] }), /AspectFrame/);
  }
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

function sequence(shots, change, file) {
  const lab = start({ file });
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

const image = process.env.E108_ASPECT_IMAGE;
if (image) test('E108: nine packed choices and wrap preserve earlier files, live view and MakerNotes', () => {
  sequence([...aspects, ...additions, aspects[0]], true, image);
});

if (image) test('E108: Live Control commits 5:4 to the file and MENU cancellation preserves it', () => {
  const lab = start({ file: image });
  checkLive(lab, true);
  attachStill(lab);
  for (const key of ['OK', 'DOWN', 'DOWN', 'LEFT', 'LEFT', 'LEFT', 'LEFT']) press(lab, key);
  assert.equal(press(lab, 'OK'), '4d60457a2bf65898803c248d52a76701e425b2793eae49e6aee5a62b9456d26a');
  capture(lab, additions[0]);
  checkFiles(listFat(lab.e.card.img), [], additions[0]);
  for (const key of ['MENU', 'RIGHT', 'UP']) press(lab, key);
  const row = '6f9f8314d5d97ba0607a95acb8dcff22ac012e8ed4f5f0b4a51597b2ccf40813';
  assert.equal(press(lab, 'UP'), row);
  assert.equal(press(lab, 'RIGHT'), 'e82b9e014c9c3ab5dddb1abe6bf2a7f04d8a888a5e16d15c78e00cfb8f21f0a2');
  assert.equal(press(lab, 'UP'), '728fad568e41702b22806db7df41174005cc3015b5941cd145ed84351dae6c59', '3:4');
  assert.equal(press(lab, 'MENU'), row, 'cancel');
  assert.equal(press(lab, 'MENU'), '4f50495e968bb0f13cab2a1f0fea0d9643a7e752c56a1534e3d8ba51273bee07');
});
