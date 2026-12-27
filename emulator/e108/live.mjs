import assert from 'node:assert/strict';
import { checkStartup, openLab } from './boot.mjs';
import { attachFrames } from './frames.mjs';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';

const mov = 0x7e39f486, paint = 0x7e208f21, ready = 0x7e263864;
const posted = 0x7e3548cc, replied = 0x7e354985;
const fastFirst = 0x7e144711, fastLast = 0x7e14458d, handoff = 0x7e143627;
const initialOK = 0x7e1439cc, primary = 0x7e3a76b4;

function observe({ e, cpu }, trace) {
  const { R, SP } = cpu;
  // Read the same words as the consumers. In particular, quick start
  // receives two replies on its own queues before handing off to the GUI.
  setProbes([mov, paint, ready, posted, replied, fastFirst, fastLast, handoff, initialOK, primary], pc => {
    if (pc === initialOK) {
      trace.ok.push(R[0]);
      // Flash restoration shifts the first sample from 4.5 to 9.3 ms.
      // Release the real pin after that read, before the recovery scan.
      e.pins.set(0x35, 1);
    }
    if (pc === primary) trace.origins.push([24, 12, 14].map(n => e.r16(R[5] + n)));
    if (pc === mov && (R[0] & 1)) trace.wakes.push(e.labMs());
    if (pc === paint) {
      assert.deepEqual([R[0], e.r32(R[SP] + 20)], [0, 2], 'IMG wait');
      trace.paints++;
    }
    if (pc === ready) trace.ready.push(e.r32(R[SP] + 36));
    if (pc === fastFirst || pc === fastLast) trace.fast.push([pc, R[0], e.r16(R[SP] + 20)]);
    if (pc === handoff) trace.handoffs.push([R[0], R[1]]);
    if (pc === posted && (R[0] & 0xffff) === 113) {
      const msg = e.r32(R[SP] + 24);
      if (e.r32(msg + 8) === 0x19) trace.starts.push(e.r32(msg + 4));
    }
    if (pc === replied) {
      const id = e.r32(R[4] + 4);
      if (trace.starts.includes(id)) trace.replies.push([id, e.r16(R[4])]);
    }
  });
}

export function start({ fast = true, file, flashState, sizeMiB } = {}) {
  const lab = openLab({ fast: true, file, flashState, sizeMiB });
  const { e } = lab;
  e.pins.set(0x22, 1);
  if (!fast) e.pins.set(0x35, 0);
  const frames = attachFrames(lab);
  const trace = { wakes: [], paints: 0, displays: [], video: [], ready: [],
    fast: [], handoffs: [], starts: [], replies: [], ok: [], origins: [] };
  // The guest can update an OSD over a warning screen without any video.
  // Check the buffer that is active at each combined DISPLAY commit.
  e.wHooks.set(0x9a900030, value => {
    // E108 enables video before the OSD. A later combined commit can
    // conceal a transient full-frame crop on the first video frame.
    if (value & 0x20) {
      assert.ok(trace.origins.length, 'video before crop');
      assert.ok(e.store.get(0x9a900038), 'missing video pointer');
    }
    if ((value & 0x21) !== 0x21) return;
    trace.displays.push(e.labMs());
    trace.video.push(e.store.get(0x9a900038));
  });
  observe(lab, trace);
  try {
    const stop = e.run({ maxLabMs: 3500, maxInsns: 800e6, maxMs: 120000, clock() {
      const { user, system } = process.cpuUsage();
      return (user + system) / 1000;
    } });
    checkStartup(lab, stop);
  } finally {
    setProbes([], null);
    e.wHooks.delete(0x9a900030);
  }
  return { ...lab, frames, trace };
}

function checkReplies(trace, fast) {
  assert.deepEqual(trace.ok, [Number(fast)], 'initial OK sample');
  if (fast) {
    assert.deepEqual(trace.fast, [[fastFirst, 0, 0], [fastLast, 0, 0]], 'fast start replies');
    assert.deepEqual(trace.handoffs, [[1, 0]]);
    assert.deepEqual(trace.starts, [], 'unexpected fallback after fast start');
  } else {
    assert.deepEqual(trace.fast, []);
    assert.deepEqual(trace.handoffs, [[0, 0]]);
    assert.equal(trace.starts.length, 1, 'native live request');
    assert.deepEqual(trace.replies, [[trace.starts[0], 0]], 'native live reply');
  }
}

export function checkWindow({ trace }, expected) {
  assert.ok(trace.origins.length, 'no startup crop');
  for (const origin of trace.origins) assert.deepEqual(origin, expected, 'startup crop');
}

// Stock Grainy Film updates once per four VSyncs. Ordinary startup
// can end 61 ms after the last change, with one buffer in the last
// 100 ms. Check the transitions themselves, not repeated OSD commits.
function checkStockGrain({ e, frames, trace }, fast) {
  const changes = trace.video.flatMap((addr, i) => addr !== trace.video[i - 1] ? [i] : []);
  assert.deepEqual([frames.frames, trace.paints, trace.displays.length, changes.length],
    fast ? [201, 102, 112, 44] : [192, 96, 102, 46], 'stock Grainy Film cadence');
  const last = changes.slice(-4);
  assert.equal(new Set(last.map(i => trace.video[i])).size, 3, 'stock Grainy Film rotation');
  const times = last.map(i => trace.displays[i]);
  for (let i = 1; i < times.length; i++) {
    assert.ok(Math.abs(times[i] - times[i - 1] - 4 * 16.683) < 3, 'stock Grainy Film interval');
  }
  assert.ok(e.labMs() - times.at(-1) < 4 * 16.683 + 3, 'stale stock Grainy Film');
}

export function checkLive({ e, frames, trace, fw }, fast) {
  assert.deepEqual(trace.ready, [1, 0x80, 2, 4, 8]);
  assert.equal(e.r32(0x60545a30), 0, 'pending camera peripherals');
  checkReplies(trace, fast);
  assert.deepEqual([frames.starts, frames.stops], [1, 0]);
  assert.equal(e.r32(0x605e8aac), 1000);
  assert.ok(trace.wakes.length >= 180, 'MOV wakes');
  assert.ok(e.labMs() - trace.wakes.at(-1) < 100, 'stale MOV');
  assert.equal(trace.wakes.length, frames.frames, 'MOV delivery');
  assert.equal(trace.paints, frames.image.finished, 'IMG completions');
  assert.ok(trace.displays.length >= 30, 'DISPLAY commits');
  assert.ok(e.labMs() - trace.displays.at(-1) < 100, 'stale DISPLAY');
  assert.equal(trace.video.length, trace.displays.length, 'live buffers per commit');
  assert.ok(trace.video.every(Boolean), 'live buffers');
  if (fw.stock && e.r8(0x605ea1e3) === 104 && e.r8(0x605ea1e5) === 1) {
    checkStockGrain({ e, frames, trace }, fast);
  } else {
    assert.ok(trace.paints >= 2 * (frames.frames - 1), 'missing image jobs');
    const recent = trace.video.filter((_, i) => e.labMs() - trace.displays[i] < 100);
    assert.ok(new Set(recent).size >= 2, 'live buffers');
  }
  assert.equal(e.store.get(0x9a900030) & 0x21, 0x21, 'video or OSD disabled');
  assert.ok(e.store.get(0x9a90004c), 'missing shooting OSD');
  assert.deepEqual(e.errLog.filter(s => !s.includes('0x2a001001 from 7e23f485')), []);
}
