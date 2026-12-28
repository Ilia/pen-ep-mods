// The no-lens input to still AE is 100. With the lab's dark frame the
// camera hits its ISO ceiling, so the saved time can exceed MIN SHUTTER.
import assert from 'node:assert/strict';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { A, CALL, callAt, replayFor, stopAtIdle } from './lv.mjs';
import { dialSample, press } from './session.mjs';
import { checkExposure } from './photo.mjs';

const input = 0x6e873e59, stored = 0x6e873e65, limits = 0x6e873e8a, done = 0x6e873f4c;

function observe({ e, cpu }, pc) {
  const { R, SP } = cpu;
  if (pc === input) {
    const mode = R[4];
    return [pc, R[0], e.r8(mode + 3), e.r8(mode + 6), ...[16, 20, 22, 24].map(i => e.r16(mode + i))];
  }
  if (pc === stored) return [pc, e.r16(R[5] + 46)];
  if (pc === limits) {
    const program = R[SP] + 20;
    return [pc, R[0] & 0xffff, e.r8(program + 30), ...[22, 24, 26].map(i => e.r16(program + i) << 16 >> 16)];
  }
  return [pc, e.r16(e.r32(R[7] + 16) + 46)];
}

// Command 7 takes 16.683 ms. Grids delivered sooner than that were
// already in flight when HALF went down. Count them separately so they
// cannot make up for missing readings during metering or after release.
function checkGrids(times, calculations) {
  const pending = times.filter(t => t < 16.683).length;
  assert.ok(pending <= 2, 'unexpected pending preview grids');
  const half = times.slice(pending, pending + 5);
  assert.equal(half.length, 5, 'HALF metering grids');
  assert.ok(half[0] >= 40 && half[4] < 150, 'HALF metering window');
  assert.deepEqual(calculations.slice(0, 3), [pending + 5, pending + 5, pending + 5],
    'grids before the three still calculations');
  const resumed = times.slice(pending + 5);
  assert.equal(resumed.length, 601, 'dark metering grids after release');
  assert.ok(resumed[0] >= 850 && resumed[0] < 880 && resumed.at(-1) >= 7830, 'meter restart');
}

function shoot(lab, key, speed, threshold) {
  const events = [], times = [], calculations = [];
  const start = lab.e.labMs();
  // A recycled statistics buffer once changed the second P shot to
  // 1/15 s without changing any of the Auto ISO thresholds.
  const raw = 0x6e8711ac;
  setProbes([input, stored, limits, done, raw], pc => {
    if (pc === input) calculations.push(times.length);
    if (pc !== raw) return events.push(observe(lab, pc));
    const samples = lab.e.rd(lab.cpu.R[5] >>> 0, 18 * 18 * 4);
    assert.ok(samples.every(byte => byte === 0), `stale metering grid ${times.length}`);
    times.push(lab.e.labMs() - start);
  });
  try {
    press(lab, 'SHUTTER');
  } finally {
    setProbes([], null);
  }
  // Check every completed calculation, not just a matching sample from
  // the preview loop. The four sites span the native still-AE routine.
  assert.equal(events.length, 31 * 4, 'still exposure events');
  checkGrids(times, calculations);
  for (let i = 0; i < events.length; i += 4) {
    assert.deepEqual(events.slice(i, i + 4), [
      [input, 100, key, 0, 1920, 2304, 1536, speed], [stored, threshold],
      [limits, 0, key, 3072, threshold, -1536], [done, threshold],
    ]);
  }
}

export function checkMetering(lab) {
  const { e } = lab;
  const cases = [
    ['P', 1536, 1701], ['P', 1920, 1920],
    ['A', 1920, 1920], ['A', 1280, 1701],
  ];
  for (const [i, [dial, speed, threshold]] of cases.entries()) {
    dialSample(e, dial);
    assert.equal(replayFor(e, 5000).why, 'labtime');
    assert.ok(stopAtIdle(lab));
    assert.ok(callAt(lab, 0x6e85e22a, [0xe0, 20], { 0: 269, 1: speed }).ok);
    const read = callAt(lab, A.info, CALL.info, { 0: 269 });
    assert.deepEqual([read.ok, read.d0], [true, speed]);
    shoot(lab, dial === 'P' ? 3 : 4, speed, threshold);
    const files = listFat(e.card.img).filter(f => f.path.startsWith('/DCIM/'));
    assert.equal(files.length, i + 1);
    const file = files.find(f => f.path === `/DCIM/100OLYMP/P101000${i + 1}.JPG`);
    assert.ok(file, `missing ${dial} exposure ${i + 1}`);
    checkExposure(file, dial === 'P' ? 2 : 3, [10, 20]);
  }
}
