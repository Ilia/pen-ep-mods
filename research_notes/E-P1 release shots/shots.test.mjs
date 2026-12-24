// Host tests of shots.mjs's helpers on a fake core.   node --test "research_notes/E-P1 release shots/shots.test.mjs"
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { BACK, PALETTE, PLANE, batterySample, hookPasses, ink, planeRgba, readPalette, scale } from './shots.mjs';

function fakeCore(run) {
  const bytes = new Map();
  const mem = {ld8:a => bytes.get(a >>> 0) ?? 0, st8:(a, v) => bytes.set(a >>> 0, v & 255),
    dbgWrite:(a, b) => b.forEach((v, i) => bytes.set((a >>> 0) + i, v)),
    dbgRead:(a, n) => Uint8Array.from({length:n}, (_, i) => bytes.get((a >>> 0) + i) ?? 0)};
  const cpu = {R:new Int32Array(16), D0:0, PC:9, SP:8, S:{limit:0, fault:null}, resetCpu(l) { this.S.limit = l; }, setFetchGuard() {}};
  const it = {RUN_BP:1, resetInterp() {}, setBreakpoints(l) { this.bp = l; }, setProbes(l, f) { this.fn = f; }, run() { return run(core); }};
  const core = {mem, cpu, it};
  return core;
}

test('scale repeats each pixel k x k', () => {
  const s = scale({width:2, height:1, rgba:Uint8Array.from([1, 2, 3, 4, 5, 6, 7, 8])}, 2);
  assert.deepEqual([s.width, s.height], [4, 2]);
  assert.deepEqual([...s.rgba.subarray(0, 16)], [1, 2, 3, 4, 1, 2, 3, 4, 5, 6, 7, 8, 5, 6, 7, 8]);
  assert.deepEqual([...s.rgba.subarray(16, 20)], [1, 2, 3, 4]);
});

test('planeRgba: index 0 black, a palette entry, an entry the palette lacks magenta', () => {
  const p = planeRgba(Uint8Array.from([0, 1, 9]), [[0, 0, 0], [255, 255, 255]], 3, 1);
  assert.deepEqual([...p.rgba], [0, 0, 0, 255, 255, 255, 255, 255, 255, 0, 255, 255]);
});

test('readPalette reads R G B per 4-byte entry; ink counts the box', () => {
  const core = fakeCore(() => 1);
  core.mem.dbgWrite(PALETTE + 4, [255, 254, 253, 0]);
  assert.deepEqual(readPalette(core.mem, 2), [[0, 0, 0], [255, 254, 253]]);
  const plane = new Uint8Array(76800); plane[6 * 320 + 40] = 1; plane[0] = 1;
  assert.equal(ink(plane, {x:40, y:6, w:2, h:2}), 1);
});

test('hookPasses answers the getter from the settings, runs the plane services and returns the plane', () => {
  const settings = new Map([[0xc011, 70], ['row4930', 1]]);
  const seen = [];
  const core = fakeCore(c => {
    const {R} = c.cpu;
    R[0] = 0xc011; c.it.fn(0x6f1c0401); seen.push(R[0]);
    R[0] = 0x85d4; R[1] = 4930; c.it.fn(0x6f1c0401); seen.push(R[0]);
    c.it.fn(0x6f52f2c5); R[0] = 2; c.it.fn(0x6f520f17); c.it.fn(0x6f1b300c); c.it.fn(0x6f5220cb); c.it.fn(0x6f5342ad);
    c.mem.st8(PLANE + 5, 7);
    assert.deepEqual(c.it.bp, [BACK]);
    return 1;
  });
  const plane = hookPasses(core, settings, 2);
  assert.deepEqual(seen, [70, 1, 70, 1]);
  assert.equal(plane[5], 7);
  assert.equal(core.mem.ld8(0x6025b909), 2);
  assert.throws(() => hookPasses(fakeCore(c => { c.cpu.R[0] = 0x1234; c.it.fn(0x6f1c0401); return 1; }), settings, 1), /setting 4660/);
  assert.throws(() => hookPasses(fakeCore(() => 2), settings, 1), /stopped/);
});

test('batterySample enters the capture stub with the raw value and needs its return', () => {
  let got;
  batterySample(fakeCore(c => { got = [c.cpu.R[9] >>> 0, c.cpu.R[0], c.cpu.R[1]]; return 1; }), 738);
  assert.deepEqual(got, [0x6f1e0fa5, 738, 1]);
  assert.throws(() => batterySample(fakeCore(() => 3), 738), /did not return/);
});
