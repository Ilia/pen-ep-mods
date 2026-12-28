// E085 1.6: observe the shutter decision and RecView without adding CPU
// stops. A breakpoint can shift the decision by an entire display frame.
import assert from 'node:assert/strict';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';

// The LCD advertises 3:2 on a 640×480 grid. The second scaler takes the
// first rectangle as its input. Only the first rectangle goes to DISPLAY,
// with its low bits cleared. These are not the isolated 4:3 scaler sizes.
const lcdSizes = [
  null, [568, 480, 568, 480], [640, 480, 640, 426], [640, 405, 640, 303],
  [426, 480, 319, 480], [533, 480, 500, 480], [640, 360, 640, 240],
  [640, 265, 640, 130], [640, 308, 640, 175], [320, 480, 180, 480],
];

export function checkLcdReview({ e, cpu }, code, shoot) {
  const combined = e.r32(0x6ee88388) === 0x6e87a923;
  const archived = { 7: [640, 270, 640, 135], 8: [640, 306, 640, 173] };
  const [w, h, w2, h2] = (!combined && archived[code]) || lcdSizes[code];
  const { R, SP } = cpu;
  const rect = p => [0, 2, 4, 6].map(i => e.r16(p + i));
  const samples = new Map([
    [0x6ec652b3, () => [348, 350, 356, 358].map(i => e.r16(R[4] + i))],
    [0x6ec652cf, () => [R[0]]],
    [0x6ec654d4, () => rect(R[5])],
    [0x6ec6539e, () => [R[0], R[1]]],
    [0x6ec653ae, () => [R[0]]],
    [0x6ec655d3, () => rect(R[5])],
    [0x6ec6421e, () => rect(e.r32(R[SP] + 4))],
    [0x6ecba5c2, () => []],
  ]);
  const events = [];
  setProbes(samples.keys(), pc => events.push([pc, ...samples.get(pc)()]));
  try {
    shoot();
  } finally {
    setProbes([], null);
  }
  assert.deepEqual(events, [
    [0x6ec652b3, 3, 2, 640, 480], [0x6ec652cf, code],
    [0x6ec654d4, 320, 240, w, h], [0x6ec6539e, w, h], [0x6ec653ae, code],
    [0x6ec655d3, 320, 240, w2, h2], [0x6ec6421e, 320, 240, w & ~1, h & ~1],
    [0x6ecba5c2],
  ], `LCD review ${code}`);
}

const sites = new Map([
  [0x6e86ecea, 'pause'], [0x6e86ed32, 'resume'],
  [0x6eca233c, 'quick'], [0x6edc028d, 'decision'],
  [0x6edc0323, 'released'], [0x6edc046d, 'held'],
  [0x6ecba4fe, 'start'], [0x6ecba5c2, 'view'],
  [0x6ec67dbf, 'timeout'], [0x6ecba455, 'standby'],
]);

export function observeReview(e, shoot) {
  const events = [];
  setProbes(sites.keys(), pc => events.push([sites.get(pc), e.labMs(), e.ports & 2]));
  try {
    shoot();
    return events;
  } finally {
    setProbes([], null);
  }
}

// HALF is active low. Only the 850 ms boundary trial can straddle the
// decision. Sample the input before the guest branches, independently
// of both the native path it takes and the requests sent to TAKE_FUNC.
export function checkRelease(events, expected) {
  const decision = events.find(([name]) => name === 'decision');
  assert.ok(decision, 'missing shutter decision');
  const pairs = decision[2] ? 1 : 2;
  if (expected !== 'boundary') assert.equal(pairs, expected, 'HALF at end of burst');
  const path = pairs === 1 ? ['quick', 'decision', 'released'] : ['decision', 'held', 'resume', 'pause'];
  assert.deepEqual(events.map(([name]) => name),
    ['pause', ...path, 'start', 'view', 'timeout', 'resume', 'standby'], 'native review sequence');
  const duration = events.at(-3)[1] - events.at(-4)[1];
  // Allow 100 ms either side of five seconds for display and timer phase.
  assert.ok(duration >= 4900 && duration <= 5100, `review lasted ${duration} ms`);
  return pairs;
}
