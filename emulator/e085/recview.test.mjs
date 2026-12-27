import assert from 'node:assert/strict';
import test from 'node:test';
import { PC, R, S } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { probeStep } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { checkRelease, observeReview } from './recview.mjs';

const end = [['start', 1071, 2], ['view', 1259, 2], ['timeout', 6270, 2],
  ['resume', 6331, 2], ['standby', 6332, 2]];
const quick = [['pause', 525, 0], ['quick', 770, 2], ['decision', 876, 2], ['released', 877, 2], ...end];
const held = [['pause', 492, 0], ['decision', 843, 0], ['held', 844, 0],
  ['resume', 959, 0], ['pause', 1070, 2], ...end];

test('non-stopping probes capture the contact at the branch and detach even on a fault', () => {
  let ticks = 0;
  const e = { ports: 0x1d, labMs: () => ++ticks };
  function visit(pc) {
    S.insns++;
    R[PC] = pc;
    probeStep();
  }
  const events = observeReview(e, () => {
    visit(0x6e86ecea);
    visit(0x6edc028d);
    visit(0x6edc046d);
    e.ports = 0x1f;
    visit(0x6e86ed32);
    visit(0x6eca233c);
    visit(0x6edc0323);
    visit(0x6ecba4fe);
    visit(0x6ecba5c2);
    visit(0x6ec67dbf);
    visit(0x6ecba455);
  });
  visit(0x6e86ecea);
  assert.deepEqual(events, [['pause', 1, 0], ['decision', 2, 0], ['held', 3, 0], ['resume', 4, 2],
    ['quick', 5, 2], ['released', 6, 2], ['start', 7, 2], ['view', 8, 2], ['timeout', 9, 2], ['standby', 10, 2]]);
  assert.throws(() => observeReview(e, () => { visit(0x6e86ecea); throw Error('guest fault'); }), /guest fault/);
  visit(0x6e86ecea);
  assert.equal(ticks, 11);
});

test('the HALF contact predicts the release path before checking review requests', () => {
  for (const [trace, count] of [[quick, 1], [held, 2]]) {
    assert.equal(checkRelease(trace, count), count);
    assert.equal(checkRelease(trace, 'boundary'), count);
    assert.throws(() => checkRelease(trace, 3 - count), /HALF at end/);
    for (let i = 0; i < trace.length; i++) {
      assert.throws(() => checkRelease(trace.toSpliced(i, 1), 'boundary'), /shutter decision|native review/);
      assert.throws(() => checkRelease(trace.toSpliced(i, 0, trace[i]), 'boundary'), /native review/);
    }
    const reversed = trace.map(([name, time, port]) => [name, time, name === 'decision' ? port ^ 2 : port]);
    assert.throws(() => checkRelease(reversed, 'boundary'), /native review/);
  }
});

test('both release paths require the five-second review interval', () => {
  for (const [trace, count] of [[quick, 1], [held, 2]]) {
    const timed = ms => trace.with(-3, ['timeout', 1259 + ms, 2]);
    for (const ms of [4900, 5100]) assert.equal(checkRelease(timed(ms), count), count);
    for (const ms of [4899, 5101]) assert.throws(() => checkRelease(timed(ms), count), /review lasted/);
  }
});
