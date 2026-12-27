import assert from 'node:assert/strict';
import test from 'node:test';
import { checkLive, checkWindow, start } from './live.mjs';

test('E108: stock fast and ordinary starts deliver native replies, MOV and DISPLAY updates', () => {
  for (const fast of [true, false]) {
    const lab = start({ fast });
    assert.equal(lab.e.noFast, false, 'OK read override active');
    assert.equal(lab.e.pins.get(0x35), 1, 'OK still held');
    checkLive(lab, fast);
    checkWindow(lab, [1, 0, 0]);
    for (const origins of [[], [[1, 0, 0], [7, 0, 122]], [[7, 0, 122], [1, 0, 0]]]) {
      assert.throws(() => checkWindow({ trace: { origins } }, [1, 0, 0]), /startup crop/);
    }
    const { trace, frames } = lab;
    const reject = (change, reason) => assert.throws(() =>
      checkLive({ ...lab, trace: { ...trace, ...change } }, fast), reason);
    reject({ ok: [Number(!fast)] }, /initial OK sample/);
    if (fast) {
      reject({ fast: trace.fast.slice(1) }, /fast start replies/);
      reject({ fast: [[0x7e144711, 0, 1], ...trace.fast.slice(1)] }, /fast start replies/);
      reject({ starts: [1] }, /fallback/);
    } else {
      const [id] = trace.starts;
      reject({ starts: [id, id] }, /native live request/);
      reject({ replies: [[id, 1], [id, 0]] }, /native live reply/);
      reject({ replies: [[id + 1, 0]] }, /native live reply/);
    }
    reject({ ready: trace.ready.slice(1) }, assert.AssertionError);
    reject({ handoffs: [] }, assert.AssertionError);
    reject({ wakes: trace.wakes.map(t => t - 200) }, /stale MOV/);
    reject({ displays: trace.displays.map(t => t - 200) }, /stale DISPLAY/);
    reject({ video: trace.video.slice(1) }, /live buffers per commit/);
    reject({ video: trace.video.map((v, i) => i ? trace.video[0] : trace.video[1]) }, /live buffers/);
    reject({ video: [0, ...trace.video.slice(1)] }, /live buffers/);
    const store = new Map(lab.e.store);
    for (const flags of [1, 32]) {
      store.set(0x9a900030, flags);
      assert.throws(() => checkLive({ ...lab, e: { store, r8: lab.e.r8.bind(lab.e), r32: lab.e.r32.bind(lab.e),
        labMs: lab.e.labMs.bind(lab.e) } }, fast), /video or OSD disabled/);
    }
    reject({ paints: trace.paints - 1 }, /IMG completions/);
    assert.throws(() => checkLive({ ...lab, frames: { ...frames, stops: 1 } }, fast), assert.AssertionError);
    console.log({ fast, frames, wakes: trace.wakes.length, displays: trace.displays.length,
      buffers: new Set(trace.video).size, lastWake: trace.wakes.at(-1), lastDisplay: trace.displays.at(-1) });
  }
});
