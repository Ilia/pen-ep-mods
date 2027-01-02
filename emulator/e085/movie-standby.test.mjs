// Check both explicit Movie programmes and the effect inherited from
// stills in Program Auto. Do not start the encoder in this test.
import assert from 'node:assert/strict';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { liveMechanism } from './camtop.mjs';
import { A, CALL, callAt, replayFor } from './lv.mjs';
import { capture, dialSample, keyEvent, press, selectEnglish } from './session.mjs';
import { buildFat16 } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { trialLooks } from './sdxc.mjs';

function movieKeys(lab, keys) {
  for (const key of keys) {
    keyEvent(lab.e, key, false);
    assert.equal(replayFor(lab.e, 80).why, 'labtime');
    keyEvent(lab.e, key, true);
    assert.equal(replayFor(lab.e, key === 'OK' ? 4000 : 550).why, 'labtime');
  }
}

function measure(lab) {
  const { e, cpu } = lab;
  const errors = e.errLog.length, changes = [], timers = [], jobs = [], results = [];
  const hook = e.hooks.get(A.lvWaitRet), original = hook.fn;
  let previous, wakes = 0;
  hook.fn = (...args) => {
    if (cpu.R[0] & 1) {
      wakes++;
      const image = e.store.get(0x9a900038);
      assert.ok(image && (e.store.get(0x9a900030) & 0x20));
      if (previous !== image) changes.push(e.labMs());
      previous = image;
    }
    return original(...args);
  };
  const timer = e.r8(0x6e89d232) === 0xfc ? 0x6e89d238 : 0x6e89d232;
  setProbes([timer, 0x6e89d24d, 0x6e89d252], pc => {
    if (pc === timer) timers.push(cpu.R[1]);
    else if (pc === 0x6e89d24d) jobs.push(e.r8(0x60605fa0));
    else results.push(cpu.R[0]);
  });
  try {
    assert.equal(replayFor(e, 2000).why, 'labtime');
  } finally {
    hook.fn = original;
    setProbes([], null);
  }
  assert.deepEqual(e.errLog.slice(errors), []);
  assert.deepEqual(e.denied, []);
  return { wakes, changes, timers, jobs, results };
}

function checkStandby(lab, art) {
  const { e } = lab;
  const s = capture(lab);
  const programme = callAt(lab, A.info, CALL.info, { 0: 36 });
  assert.deepEqual([s.guiSuper, s.guiState, s.picture, programme.ok, programme.d0],
    [2, 15, art ? 104 : 2, true, art ? 83 : 76]);
  assert.equal(e.r8(0x60605fa0), art ? 83 : 0);
  const index = callAt(lab, 0x6e89f620, [0x80, 8]);
  assert.deepEqual([index.ok, index.d0], [true, 2], 'Full HD uses the 16:9 live-view index');
  const { wakes, changes, timers, jobs, results } = measure(lab);
  const gap = Math.max(0, ...changes.slice(1).map((t, i) => t - changes[i]));
  console.log('Movie', programme.d0, 'wakes', wakes, 'pictures', changes.length,
    'longest gap (ms)', gap, 'timers', [...new Set(timers)], 'jobs', jobs.length);
  assert.ok(wakes >= 118 && changes.length >= wakes - 1 && gap <= 19, 'Movie standby frame loss');
  assert.ok(Math.abs(jobs.length - (art ? wakes : 0)) <= 1);
  assert.deepEqual(timers, Array(jobs.length).fill(0));
  assert.deepEqual(jobs, Array(jobs.length).fill(83));
  assert.deepEqual(results, Array(jobs.length).fill(0));
}

const file = process.env.E085_MOVIE_IMAGE;
if (file) test('E085: Movie standby keeps ART5 processing at Natural preview cadence', async () => {
  const lab = await liveMechanism(file);
  selectEnglish(lab);
  dialSample(lab.e, 'MOVIE');
  assert.equal(replayFor(lab.e, 5200).why, 'labtime');
  checkStandby(lab, false);
  movieKeys(lab, ['OK', 'UP', ...Array(8).fill('RIGHT'), 'OK']);
  checkStandby(lab, true);
  movieKeys(lab, ['OK', ...Array(8).fill('LEFT'), 'OK']);
  checkStandby(lab, false);
});

const retest = process.env.E085_RETEST_IMAGE;
const effects = [79, 78, 80, 81, 83, 82, 88, 87, 93, 97];

function checkCadence(slot, effect, { wakes, changes, timers, jobs, results }) {
  const gap = Math.max(0, ...changes.slice(1).map((t, i) => t - changes[i]));
  console.log('ART', slot, 'effect', effect, 'frames', changes.length, 'gap', gap);
  assert.ok(wakes >= 118 && changes.length >= wakes - 1 && gap <= 19, `ART${slot} Movie standby frame loss`);
  const direct = [1, 3, 4].includes(slot);
  if (direct) assert.equal(jobs.length, 0);
  else assert.ok(Math.abs(jobs.length - wakes) <= 1);
  assert.deepEqual(jobs, Array(jobs.length).fill(effect));
  assert.deepEqual(timers, Array(jobs.length).fill(0));
  assert.deepEqual(results, Array(jobs.length).fill(0));
}

function checkMovieArt(lab, slot, inherited) {
  const effect = effects[slot - 1];
  const s = capture(lab);
  const p = callAt(lab, A.info, CALL.info, { 0: 36 });
  assert.deepEqual([s.guiSuper, s.guiState, s.picture, p.ok, p.d0, lab.e.r8(0x60605fa0)],
    [2, 15, 99 + slot, true, inherited ? 76 : effect, effect]);
  checkCadence(slot, effect, measure(lab));
}

if (retest) test('E085: Movie inherits ART10 and previews all ten programmes at full cadence', async () => {
  const data = trialLooks().get('LOOKS/ART10.LUT');
  const { img } = buildFat16({ entries: [{ name: 'DCIM', dir: { entries: [] } },
    { name: 'LOOKS', dir: { entries: [{ name: 'ART10.LUT', data }] } }] }, { sizeMiB: 256 });
  const lab = await liveMechanism(retest, { card: img });
  const { e } = lab;
  assert.equal(e.r32(0xaea71908), 512);
  for (const key of 'MENU DOWN RIGHT DOWN RIGHT UP OK MENU'.split(' ')) press(lab, key);
  selectEnglish(lab);
  dialSample(e, 'A');
  assert.equal(replayFor(e, 5200).why, 'labtime');
  for (const key of ['OK', 'DOWN', 'DOWN', 'RIGHT', 'RIGHT', 'OK',
    'OK', 'UP', 'UP', 'UP', ...Array(14).fill('RIGHT'), 'OK']) press(lab, key);
  assert.equal(capture(lab).picture, 109);
  dialSample(e, 'MOVIE');
  assert.equal(replayFor(e, 5200).why, 'labtime');
  const get = tag => {
    const r = callAt(lab, A.getter, CALL.getter, { 0: tag, 1: 0, 4: 0 });
    assert.ok(r.ok);
    return r.d0;
  };
  assert.deepEqual([get(0x3151), get(0x3081), get(0x8561)], [0, 2, 5]);
  checkMovieArt(lab, 10, true);
  movieKeys(lab, ['OK']);
  for (let i = 0; i < 11 && get(0x3162) !== 252; i++) movieKeys(lab, ['UP']);
  assert.equal(get(0x3162), 252);
  movieKeys(lab, [...Array(4).fill('RIGHT'), 'OK']);
  for (let slot = 1; slot <= 10; slot++) {
    if (slot > 1) movieKeys(lab, ['OK', 'RIGHT', 'OK']);
    checkMovieArt(lab, slot, false);
  }
});
