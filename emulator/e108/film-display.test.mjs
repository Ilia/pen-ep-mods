// Count changes at combined DISPLAY commits. A MOV wake alone does
// not show that another image reached the display controller.
import assert from 'node:assert/strict';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { checkRun, stock } from './boot.mjs';
import { checkLive, start } from './live.mjs';
import { press } from './menu.mjs';
import { attachStill } from './still.mjs';

const image = process.env.E108_PREVIEW_IMAGE;
const mov = 0x7e39f486, rounded = 0x7e39f9a4, blend = 0x7e402936;
const modes = [2, 70, 69, 71, 72, 74, 73, 86, 85];
const intervals = [0, 0, 85, 0, 0, 55, 55, 85, 55];
// Number of IMG operations of each kind per update.
const passes = [[0, 2], [0, 2], [2, 2], [0, 2], [0, 2], [0, 2], [1, 1], [3, 2], [0, 2]];

function sample({ e, cpu: { R }, frames }) {
  const start = e.labMs(), before = { ...frames.image };
  const video = [], jobs = [], commands = [], weights = [];
  let wakes = 0;
  e.wHooks.set(0x9a900030, flags => {
    if ((flags & 0x21) !== 0x21) return;
    const addr = e.store.get(0x9a900038);
    if (video.at(-1)?.[1] !== addr) video.push([e.labMs() - start, addr]);
  });
  e.wHooks.set(0x9c000040, command => commands.push(command));
  setProbes([mov, rounded, blend], pc => {
    if (pc === mov && (R[0] & 1)) wakes++;
    if (pc === rounded) jobs.push([e.r8(0x605ea1e3), e.r8(0xa087d195), R[3]]);
    if (pc === blend) weights.push([e.r16(R[6] + 32), e.r16(R[6] + 34)]);
  });
  try {
    checkRun(e, e.run({ maxLabMs: 1000, maxInsns: 250020000, maxMs: 60000, clock() {
      const { user, system } = process.cpuUsage();
      return (user + system) / 1000;
    } }));
  } finally {
    e.wHooks.delete(0x9a900030);
    e.wHooks.delete(0x9c000040);
    setProbes([], null);
  }
  return { wakes, video, jobs, commands, weights, end: e.labMs() - start,
    started: frames.image.started - before.started, finished: frames.image.finished - before.finished };
}

function checkDisplay({ video, end, wakes }, delay) {
  assert.ok(wakes >= 59 && wakes <= 61, 'MOV cadence');
  assert.equal(new Set(video.map(([, addr]) => addr)).size, 3, 'video rotation');
  const [low, high, ticks] = delay === 85 ? [9, 11, 6] : delay === 55 ? [14, 16, 4] : [52, 61, 2];
  // The first commit may still show the last buffer of the preceding second.
  assert.ok(video.length >= low && video.length <= high + 1, `DISPLAY count ${video.length}`);
  let previous = 0;
  for (const [time, addr] of video) {
    assert.ok(addr && time >= previous && time - previous <= ticks * 16.683 + 3, `DISPLAY gap ${time - previous}`);
    previous = time;
  }
  assert.ok(end - previous <= ticks * 16.683 + 3, 'stale last DISPLAY');
}

function checkJobs({ jobs, started, finished, commands, weights }, slot, patched, delay) {
  const expected = [slot ? 99 + slot : 2, modes[slot], delay];
  for (const row of jobs) assert.deepEqual(row, expected, 'preview selection');
  const count = jobs.length;
  if (delay) assert.equal(count, delay === 85 ? 10 : 15, 'stock interval');
  else assert.ok(count >= 52 && count <= 61, `fast jobs ${count}`);
  assert.equal(commands.length, started);
  assert.ok(Math.abs(finished - started) <= 1, 'unfinished IMG jobs');
  assert.ok(commands.every(v => v === 0x01000000 || v === 0x04000000), 'unexpected IMG command');
  for (const [i, code] of [0x01000000, 0x04000000].entries()) {
    const n = commands.filter(v => v === code).length, perJob = passes[slot][i];
    assert.ok(Math.abs(n - perJob * count) <= perJob, `IMG ${code}: ${n} for ${count} jobs`);
  }
  if (slot === 2) {
    assert.ok(Math.abs(weights.length - count) <= 1, 'missing blend');
    for (const pair of weights) assert.deepEqual(pair, patched ? [218, 38] : [150, 106], 'preview blend');
  } else assert.equal(weights.length, 0, 'unrequested blend');
}

function replay(file) {
  const lab = start({ file }), { e } = lab;
  checkLive(lab, true);
  attachStill(lab);
  for (let slot = 0; slot < modes.length; slot++) {
    if (slot) {
      const keys = slot === 1 ? 'OK UP RIGHT RIGHT RIGHT RIGHT RIGHT OK' : 'OK RIGHT OK';
      for (const key of keys.split(' ')) press(lab, key);
    }
    const errors = new Map(e.errSeen);
    const result = sample(lab);
    const fast = file !== stock && [2, 5, 6].includes(slot);
    const delay = fast ? 0 : intervals[slot];
    console.log(`ART ${slot}: ${result.video.length} video runs, ${result.jobs.length} jobs, ${result.finished} completions`);
    checkDisplay(result, delay);
    checkJobs(result, slot, file !== stock, delay);
    assert.deepEqual(e.errSeen, errors);
    assert.deepEqual([lab.frames.starts, lab.frames.stops], [1, 0]);
  }
}

test('E108: stock DISPLAY cadence on Natural and ART 1–8', () => replay(stock));
if (image) test('E108: six smooth film previews and stock Natural, ART 7 and ART 8', () => replay(image));
