// S-CAM intercepts command 7 before the native queue drains at
// 6e818b0b. Retain the live request's mode pointer for an idle replay.
import assert from 'node:assert/strict';
import { A, callAt, runStart, stopAtIdle } from './lv.mjs';
import { boot } from './session.mjs';

export async function liveMechanism(image, { battery = false, card } = {}) {
  const modes = [];
  const lab = await boot(image, { card, start(lab) {
    const { e, cpu } = lab;
    if (battery) {
      e.unhook(A.battCheck);
      e.adc[0] = 745;
    }
    const cam = e.hooks.get(0x6e818246), submit = cam.fn;
    cam.fn = (...args) => {
      const packet = cpu.R[4] >>> 0;
      if (e.r16(packet) === 7 && e.r32(packet + 40) === 0x6e8787c1) {
        const mode = e.r32(packet + 8);
        assert.ok(mode, 'missing live mode');
        modes.push([mode, e.r32(mode)]);
      }
      return submit(...args);
    };
    try { return runStart(lab); } finally { cam.fn = submit; }
  } });
  assert.ok(stopAtIdle(lab));
  assert.ok(modes.length > 2 && modes.every(([, mode]) => mode === 1), 'live AE requests');
  const [pointer, value] = modes.at(-1);
  assert.equal(lab.e.r32(pointer), value, 'live mode changed before replay');
  const result = callAt(lab, 0x6e818eaf, [0, 4], { 4: pointer });
  assert.ok(result.ok, result.why);
  assert.deepEqual([value, lab.e.r8(0x605aed0d)], [1, 4], 'live HSSC');
  return lab;
}
