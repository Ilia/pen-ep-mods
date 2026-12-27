// A later redraw can hide a wrong crop on the first live frame. Observe
// the native origin store and DISPLAY commits without stopping the guest.
import assert from 'node:assert/strict';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { runStart } from './lv.mjs';

const flags = 0x9a900030, primary = 0x6e89e262;

export function startWindow(lab, expected) {
  const { e } = lab;
  const previous = e.wHooks.get(flags);
  let origins = 0, video = 0, osd = false;
  setProbes([primary], () => {
    const origin = [0x60605e24, 0x60605e18, 0x60605e1a].map(a => e.r16(a));
    assert.deepEqual(origin, expected, 'startup crop');
    origins++;
  });
  e.wHooks.set(flags, value => {
    if (value & 0x20) {
      assert.ok(origins, 'video before crop');
      assert.ok(osd && (value & 1), 'video before or without OSD');
      assert.ok(e.store.get(0x9a900038), 'missing video buffer');
      video++;
    }
    if (value & 1) {
      assert.ok(e.store.get(0x9a90004c), 'missing OSD buffer');
      osd = true;
    }
    previous?.(value);
  });
  let obs;
  try {
    obs = runStart(lab);
  } finally {
    setProbes([], null);
    if (previous) e.wHooks.set(flags, previous);
    else e.wHooks.delete(flags);
  }
  assert.equal(obs.stop, 'labtime', obs.message);
  assert.ok(video, 'no live DISPLAY commit');
  return obs;
}
