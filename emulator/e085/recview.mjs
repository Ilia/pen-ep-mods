// E085 1.6: observe the shutter decision and RecView without adding CPU
// stops. A breakpoint can shift the decision by an entire display frame.
import assert from 'node:assert/strict';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';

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
