import assert from 'node:assert/strict';
import test from 'node:test';
import { PC, R, S } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { probeStep } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { checkLcdReview, checkRelease, observeReview } from './recview.mjs';

test('LCD review passes the first rectangle to both the second scaler and DISPLAY', () => {
  // Dimensions from the native branches and the private stubs, before
  // scaling for the panel. Use separate addresses for all three records.
  const native = [null, [640, 480], [624, 416], [640, 360], [480, 480],
    [640, 512], [640, 320], [640, 236], [640, 274], [384, 512]];
  function replay(code, combined, damage) {
    const old = { 7: [640, 240], 8: [640, 272] };
    const [w, h] = (!combined && old[code]) || native[code];
    function fit(width, height, a, b) {
      const limit = Math.floor(h * a / b);
      return w < limit ? [Math.floor(width * w / limit), height] :
        [width, Math.floor(height * h / Math.floor(w * b / a))];
    }
    const first = fit(640, 480, 3, 2), second = fit(...first, 4, 3);
    const output = first.map(n => n - n % 2);
    const memory = new Map([[348, 3], [350, 2], [356, 640], [358, 480],
      [0x6ee88388, combined ? 0x6e87a923 : 0], [5004, 3000]]);
    for (const [i, size] of [first, second, output].entries()) {
      [320, 240, ...size].forEach((v, j) => memory.set(1000 * (i + 1) + 2 * j, v));
    }
    if (damage) memory.set(damage, 999);
    const e = { r16: a => memory.get(a), r32: a => memory.get(a) };
    const cpu = { R: [0, 0, 0, 0, 0, 1000, 0, 0, 5000], SP: 8 };
    function visit(pc, x, y) {
      cpu.R[0] = x; cpu.R[1] = y;
      R[PC] = pc; S.insns++; probeStep();
    }
    checkLcdReview({ e, cpu }, code, () => {
      visit(0x6ec652b3);
      visit(0x6ec652cf, code);
      visit(0x6ec654d4);
      visit(0x6ec6539e, ...first);
      visit(0x6ec653ae, code);
      cpu.R[5] = 2000;
      visit(0x6ec655d3);
      visit(0x6ec6421e);
      visit(0x6ecba5c2);
    });
  }
  for (let code = 1; code <= 9; code++) {
    replay(code, true);
    replay(code, false);
  }
  for (const at of [348, 350, 356, 358, 1004, 1006, 2004, 2006, 3000, 3002, 3004, 3006, 0x6ee88388]) {
    assert.throws(() => replay(7, true, at), /LCD review 7/);
  }
});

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
