// One ART 2 selection, a second of preview and one native exposure.
// Only the guest's job descriptors, DISPLAY buffers and metadata are
// meaningful here. The emulator does not implement the image filters.
import assert from 'node:assert/strict';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { checkPhoto } from '../e085/photo.mjs';
import { checkRun, stock } from './boot.mjs';
import { checkLive, start } from './live.mjs';
import { makerNote, tagValue } from './makernote.mjs';
import { press } from './menu.mjs';
import { shutter } from './shutter.mjs';
import { attachStill } from './still.mjs';
import { driveFirst, filmFirst } from './film-control.mjs';

const image = process.env.E108_BLEND_IMAGE;
const smooth = process.env.E108_PREVIEW_IMAGE;
const restricted = process.env.E108_DRIVE_IMAGE;
const mov = 0x7e39f486, blend = 0x7e402936, serialise = 0x7e3e6e29;

function checkJobs(jobs, sharp, still) {
  const live = [2, 8, 69, 0, sharp, 256 - sharp];
  const shot = [1, 3, 69, 0, sharp, 256 - sharp];
  if (still) {
    const index = jobs.findIndex(row => row[0] === 1);
    assert.ok(index > 0 && index < jobs.length - 1, 'missing live or still blend');
    assert.deepEqual(jobs[index], shot, 'still blend');
  }
  assert.ok(jobs.length >= 9, 'missing blend jobs');
  assert.equal(jobs.filter(row => row[0] === 1).length, Number(still), 'still job count');
  for (const row of jobs) if (row[0] !== 1) assert.deepEqual(row, live, 'live blend');
}

function checkVideo(video, start, end, fast = false) {
  assert.ok(video.length >= 59 && video.length <= 61, 'preview wakes');
  assert.equal(new Set(video.map(([, addr]) => addr)).size, 3, 'preview rotation');
  const limit = (fast ? 2 : 6) * 16.683 + 2;
  let last = start, previous, runs = 0;
  for (const [t, addr] of video) {
    assert.ok(addr, 'empty video buffer');
    if (addr === previous) continue;
    assert.ok(t - last <= limit, 'stalled preview');
    runs++;
    previous = addr;
    last = t;
  }
  assert.ok(end - last <= limit, 'stale preview');
  if (fast) assert.ok(runs >= 52, 'slow video rotation');
}

function blendJob({ e, cpu: { R, SP } }) {
  const input = e.r32(R[SP] + 16);
  return [0, 2, 6, 10].map(i => e.r16(input + i)).concat(e.r16(R[6] + 32), e.r16(R[6] + 34));
}

function checkFast(jobs, intervals, commands, started, finished) {
  const n = intervals.length;
  assert.ok(n >= 52 && n <= 61, 'fast ART 2 job count');
  assert.deepEqual(intervals, Array(n).fill(30), 'fast ART 2 interval');
  assert.ok(Math.abs(jobs.length - n) <= 1, 'missing fast blend');
  assert.equal(commands.length, started);
  assert.ok(Math.abs(started - finished) <= 1, 'fast IMG completion');
  assert.ok(commands.every(c => c === 0x01000000 || c === 0x04000000));
  for (const code of [0x01000000, 0x04000000]) {
    assert.ok(Math.abs(commands.filter(v => v === code).length - 2 * n) <= 2, 'fast IMG passes');
  }
}

function preview(lab, sharp, fast) {
  const { e, cpu, frames } = lab, jobs = [], video = [], intervals = [], commands = [];
  const start = e.labMs(), before = { ...frames.image };
  e.wHooks.set(0x9c000040, cmd => commands.push(cmd));
  setProbes([mov, blend, 0x7e39f85d], pc => {
    if (pc === mov && (cpu.R[0] & 1)) {
      assert.equal(e.store.get(0x9a900030) & 0x21, 0x21, 'preview display disabled');
      video.push([e.labMs(), e.store.get(0x9a900038)]);
    }
    if (pc === blend) jobs.push(blendJob(lab));
    if (pc === 0x7e39f85d) intervals.push(cpu.R[0]);
  });
  try {
    checkRun(e, e.run({ maxLabMs: 1000, maxInsns: 250020000, maxMs: 60000, clock() {
      const { user, system } = process.cpuUsage();
      return (user + system) / 1000;
    } }));
  } finally {
    setProbes([], null);
    e.wHooks.delete(0x9c000040);
  }
  checkVideo(video, start, e.labMs(), fast);
  checkJobs(jobs, sharp, false);
  if (fast) return checkFast(jobs, intervals, commands, frames.image.started - before.started,
    frames.image.finished - before.finished);
  assert.equal(jobs.length, 10, 'ART 2 preview jobs');
  assert.deepEqual(intervals, Array(10).fill(85), 'ART 2 interval');
  assert.deepEqual([frames.image.started - before.started, frames.image.finished - before.finished], [40, 40]);
  assert.equal(commands.length, 40);
  for (const code of [0x01000000, 0x04000000]) assert.equal(commands.filter(v => v === code).length, 20);
}

function checkShot(trace, now) {
  // As in the stock aspect replay, release can finish on either side
  // of the complete review pause. Both replies must precede resume.
  const pause = ['113/1b', ['113/1b', 0]], release = ['109/7', 0];
  const review = trace.order[14] === '113/1b' ? [...pause, release] : [release, ...pause];
  assert.deepEqual(trace.order, [
    0x02000100, '109/0', ['109/0', 0], 0x02000101,
    '109/b', '113/1b', ['113/1b', 0], '113/1c', ['113/1c', 0], ['109/b', 0],
    'EXIF', 0x02010101, 0x02010100, '109/7', ...review, '113/1c', ['113/1c', 0],
  ], 'ART 2 capture order');
  assert.deepEqual(trace.recording, ['88/10', 'EXIF', ['88/10', 0]], 'ART 2 recording');
  assert.deepEqual(trace.bins, [[4096, 0, 0, 0, 0, 0, 0, 0]], 'ART 2 statistics');
  assert.ok(trace.origins.length);
  for (const origin of trace.origins) assert.deepEqual(origin, [1, 0, 0], 'ART 2 live origin');
  assert.deepEqual(trace.review, [[0x7e73900e, 640, 480], [0x7e73900e, 640, 480],
    [0x7e7390b0, 640, 480]], 'ART 2 review');
  const wakes = trace.wakes.filter(t => now - t < 100);
  assert.ok(wakes.length >= 5 && wakes.length <= 7, 'MOV after review');
  const recent = trace.video.filter(([t]) => now - t < 350).map(([, addr]) => addr);
  assert.ok(recent.every(Boolean) && new Set(recent).size === 3, 'frozen after review');
}

function checkArt(photo) {
  const maker = makerNote(photo);
  const [settings] = tagValue(maker, 12, 0x2020, 13, 1);
  for (const [tag, count] of [[0x529, 4], [0x52f, 20]]) {
    const [at] = tagValue(maker, settings, tag, 3, count);
    assert.ok(at + count * 2 <= maker.length, 'truncated ART field');
    assert.deepEqual([maker.readUInt16LE(at), maker.readUInt16LE(at + 2)], [1, 0x900], 'ART 2 pair');
  }
}

function expose(lab, jobs) {
  const { e, cpu } = lab, modes = [], sizes = [];
  e.wHooks.set(0x9c000040, command => {
    if (command === 0x41000200 || command === 0x01000240) {
      sizes.push([command, e.store.get(0x99404068), e.store.get(0x9940406c)]);
    }
  });
  try {
    const trace = shutter(lab, new Map([
      [blend, () => jobs.push(blendJob(lab))],
      [serialise, () => {
        const p = cpu.R[4];
        modes.push([e.r8(p + 17471), e.r8(p + 18147), ...[3554, 3556, 3722, 3724].map(i => e.r16(p + i))]);
      }],
    ]));
    assert.deepEqual(modes, [[101, 0, 1, 0x900, 1, 0x900]], 'recorded Picture Mode and ART fields');
    assert.deepEqual(sizes, [[0x41000200, 4608, 3456], [0x01000240, 160, 120]], 'ART 2 JPEG jobs');
    return trace;
  } finally {
    e.wHooks.delete(0x9c000040);
  }
}

function capture(file, sharp, fast = false, select) {
  const lab = start({ file }), { e, frames } = lab;
  checkLive(lab, true);
  attachStill(lab);
  if (select) select(lab);
  else for (const key of 'OK UP RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT OK'.split(' ')) press(lab, key);
  const errors = new Map(e.errSeen), writes = e.card.writes;
  assert.deepEqual(listFat(e.card.img), []);
  preview(lab, sharp, fast);
  const jobs = [], { starts, stops } = frames;
  const trace = expose(lab, jobs);
  checkShot(trace, e.labMs());
  checkJobs(jobs, sharp, true);
  assert.equal(e.store.get(0x9a900030) & 0x21, 0x21, 'shooting display after review');
  if (fast) preview(lab, sharp, true);
  assert.deepEqual([frames.starts - starts, frames.stops - stops], [1, 1]);
  assert.deepEqual(e.errSeen, errors);
  assert.doesNotMatch(e.console, /Damage ON/);
  assert.equal(e.r8(0x60533ade), 0, 'lens sync');
  assert.ok(e.card.writes > writes);
  assert.equal(e.card.unknown.size, 0);
  const files = listFat(e.card.img);
  assert.deepEqual(files.map(f => [f.path, f.size]), [['/DCIM/100OLYMP/PB140001.JPG', 4023296]]);
  const description = file === process.env.E108_DESCRIPTION_IMAGE ? 'PRO-MIST' : 'OLYMPUS DIGITAL CAMERA';
  checkArt(checkPhoto(files[0], 4608, 3456, description));
}

test('E108: stock ART 2 preview, still blend and recording', () => capture(stock, 150));
// The standalone blend probe retains stock cadence. When the same
// image supplies both changes, the fast test checks both sets of weights.
if (image && image !== smooth) test('E108: PRO-MIST live and still blend, saved JPEG and recovery', () => capture(image, 218));
if (smooth) test('E108: fast PRO-MIST before and after a native exposure', () => capture(smooth, 218, true));
if (restricted) {
  for (const [name, select] of [
    ['Drive 1 then film', (lab, patched) => driveFirst(lab, 0, patched)],
    ['Drive 11 then film', (lab, patched) => driveFirst(lab, 1, patched)],
    ['film then Drive', filmFirst],
  ]) {
    test(`E108: ${name}, stock selection and one restricted exposure`, () => {
      const control = start({ file: stock });
      checkLive(control, true);
      select(control, false);
      capture(restricted, 218, true, lab => select(lab, true));
    });
  }
}
