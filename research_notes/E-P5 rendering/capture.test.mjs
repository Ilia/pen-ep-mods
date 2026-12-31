import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import test from 'node:test';
import { start, checkLive, checkWindow } from '../../build/lab/emulator/e108/live.mjs';
import { checkRun } from '../../build/lab/emulator/e108/boot.mjs';
import { press } from '../../build/lab/emulator/e108/menu.mjs';
import { attachStill } from '../../build/lab/emulator/e108/still.mjs';
import { attachRawEngine } from '../../build/lab/emulator/e108/raw-engine.mjs';
import { rawShot, checkFile } from '../../build/lab/emulator/e108/raw-capture.mjs';
import { checkRecording } from '../../build/lab/emulator/e108/recording.mjs';
import { listFat } from '../../build/lab/third_party/om-emu/emu/src/boot/e101card.mjs';
import { setProbes } from '../../build/lab/third_party/om-emu/emu/src/core/interp.mjs';

const file = process.env.E108_NEUTRAL;
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const modes = [2,100,101,102,103,104,105,106,107,108,109,119,120];
const reference = 'build/natural.json';
const keys = (lab, path) => path.split(' ').forEach(k => press(lab, k));

function preview({ e, cpu: { R }, frames }, slot) {
  const { started, finished } = frames.image;
  const before = frames.frames, ticks = [], wb = [], commands = new Set();
  e.wHooks.set(0x9c000040, value => commands.add(value));
  setProbes([0x7e39f9a4, 0x7e23f6e8, 0x7e402936], pc => {
    if (pc === 0x7e402936) assert.fail('Soft Focus blend');
    if (pc === 0x7e39f9a4) ticks.push([e.r8(0xa087d195), R[3]]);
    if (pc === 0x7e23f6e8) wb.push([e.r16(R[4]+8), e.r16(R[4]+10), e.r8(R[4]+16)]);
  });
  try {
    checkRun(e, e.run({maxLabMs:260, maxMs:30000}));
  } finally {
    setProbes([], null);
    e.wHooks.delete(0x9c000040);
  }
  assert.equal(e.r8(0x605ea1e3), modes[slot]);
  assert.ok(ticks.length >= 14 && wb.length >= 14);
  for (const tick of ticks) assert.deepEqual(tick, [2,0]);
  for (const tuple of wb) assert.deepEqual(tuple, [3,2,0]);
  const jobs = frames.image.started - started;
  assert.ok(Math.abs(jobs - 2 * (frames.frames - before)) <= 2);
  assert.ok(Math.abs(frames.image.finished - finished - jobs) <= 1);
  return [...commands].sort();
}

function capture(lab, slot) {
  const { e, cpu: { R, SP }, frames } = lab;
  const errors = new Map(e.errSeen), events = [], jobs = [];
  const { starts, stops } = frames;
  assert.deepEqual([e.r8(0x6041d9a1), e.r8(0x6041d9c0)], [1,1]);
  const video = preview(lab, slot);
  const probes = new Map([
    [0x7e232c1c, () => events.push(['Y', e.r8(R[SP]+8), R[4], digest(e.rd(R[4],512))])],
    [0x7e22f5d4, () => events.push(['RGB', R[3]])],
    [0x7e2305af, () => events.push(['matrix', e.r8(R[7]+87), e.r32(R[7]+20),
      Buffer.from(e.rd(R[2],18)).toString('hex')])],
    [0x7e402936, () => assert.fail('still blend')],
    [0x7e5c39af, () => events.push('RAW')],
    [0x7e5c3cb8, () => events.push('lengths')],
    [0x7e3e6e29, () => events.push(['TIFF', e.r16(R[4]+17376)])],
  ]);
  e.wHooks.set(0x9c000040, v => { if (v && v !== 0x1000000 && v !== 0x4000000) jobs.push(v); });
  const { trace, records } = rawShot(lab, 2, false, probes);
  e.wHooks.delete(0x9c000040);
  checkWindow({trace}, [1,0,0]);
  checkRecording(trace, 0, e.labMs(), true);
  assert.deepEqual([frames.starts - starts, frames.stops - stops], [1,1]);
  assert.equal(e.card.unknown.size, 0);
  assert.deepEqual(e.errSeen, errors);
  assert.equal(e.r8(0x6042e294), modes[slot]);
  const files = listFat(e.card.img).slice(-2);
  assert.deepEqual(files.map(f => f.path.slice(-3)), ['ORF','JPG']);
  files.forEach((f,i) => checkFile(f, records[i], 0, false));
  const colour = records.map(r => [44,898,1324,1684].map((off,i) =>
    digest(r.subarray(11412+off, 11412+off+[20,36,120,20][i]))));
  return { video, jobs, events, colour };
}

test('Natural and all twelve ART selections use the same live and paired recording jobs', () => {
  const control = file && JSON.parse(readFileSync(reference));
  const runs = [];
  for (const first of file ? [1,7] : [1]) {
    const lab = start({file, sizeMiB:240});
    checkLive(lab, true);
    attachStill(lab);
    attachRawEngine(lab.e);
    keys(lab, 'OK DOWN DOWN DOWN LEFT LEFT LEFT LEFT LEFT OK OK UP UP UP UP OK');
    for (const slot of [0, ...(file ? Array.from({length:6}, (_,i) => first+i) : [0])]) {
      if (slot) keys(lab, 'OK ' + 'RIGHT '.repeat(slot === first ? first+4 : 1) + 'OK');
      const run = capture(lab, slot);
      console.log('slot', slot, 'processing', digest(JSON.stringify(run)));
      if (file) assert.deepEqual(run, control[Number(slot !== 0)]);
      else runs.push(run);
    }
  }
  if (!file) writeFileSync(reference, JSON.stringify(runs, null, 2));
});
