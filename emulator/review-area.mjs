// CapRev_RecView scales the image shown straight after the exposure.
// Playback and live view use other paths. Supply a 4:3 display and the
// setting reads, then run each scaler to its native return.
import assert from 'node:assert/strict';
import { R, A0, D0, SP, PC, MDR } from '../third_party/om-emu/emu/src/core/cpu.mjs';
import { st16, st32, ld32 } from '../third_party/om-emu/emu/src/core/mem.mjs';

const profiles = {
  '085': { primary: 0x6ec652b3, secondary: 0x6ec6539e, multi: 0x6ec65200, display: 348,
    getter: 0x6e85e1d8, frame: 16, aspect: 392, mode: 13 },
  '108': { primary: 0x7e738f2f, secondary: 0x7e739011, display: 392,
    getter: 0x7e355dbb, frame: 4, aspect: 271, mode: 10 },
};

const frames = { primary: 32, secondary: 28, multi: 24 };

function area({ enter, until, ctx, out, stack, done }, p, id, path, height, mode = 0, flag = false) {
  enter(p[path], frames[path]);
  R[A0] = ctx;
  R[A0 + 1] = out;
  // E108's primary path skips the mode read when its caller passes zero.
  R[D0] = path === 'secondary' ? 640 : Number(mode !== null);
  R[D0 + 1] = height;
  st16(ctx + p.display, 4);
  st16(ctx + p.display + 2, 3);
  st16(ctx + p.display + 8, 640);
  st16(ctx + p.display + 10, height);
  if (flag) st32(ctx + 372, 1);
  const settings = [[p.aspect, id]];
  if (path === 'primary' && mode !== null) settings.push([p.mode, mode]);
  for (const [key, value] of settings) {
    until(p.getter);
    assert.equal(R[D0], key, 'review setting');
    R[D0] = value;
    R[PC] = R[MDR];
    R[SP] += p.frame;
  }
  until(done);
  assert.equal(R[SP], stack, 'review return');
  return [ld32(out), ld32(out + 4)];
}

function sizes(wide, combined, height) {
  const full = [640, height];
  // Use the native integer scaling, before the caller clears the low bit.
  // A shorter target distinguishes a proportion from a hard-coded height.
  if (height === 436) {
    const extra = combined ? [[640, 290], [640, 214], [640, 248]]
      : wide ? [[640, 290], [640, 218], [640, 247]] : [[560, 436], [576, 436], [640, 415]];
    return [full, full, [640, 387], [640, 327], [480, 436], [600, 436], ...extra, [360, 436], full];
  }
  // IDs 6–8 have stock handlers even on bodies that omit them from the menu.
  // Pre-2.7 probes used JPEG rounding. Require the nearest display
  // pixel for the combined candidate, not the archived measurements.
  const extra = combined ? [[640, 320], [640, 236], [640, 274]]
    : wide ? [[640, 320], [640, 240], [640, 272]] : [[560, 480], [576, 480], [640, 457]];
  return [full, full, [640, 426], [640, 360], [480, 480], [600, 480],
    ...extra, [360, 480], full];
}

export function checkReviewArea(machine, code, wide, combined = false) {
  const p = profiles[code];
  for (const height of [480, 436]) {
    const full = [640, height];
    for (const [id, expected] of sizes(wide, combined, height).entries()) {
      const label = `E${code} immediate review ${id}`;
      assert.deepEqual(area(machine, p, id, 'primary', height), expected, `${label} primary ${height}`);
      assert.deepEqual(area(machine, p, id, 'secondary', height), expected, `${label} secondary ${height}`);
      assert.deepEqual(area(machine, p, id, 'primary', height, 4), full, `${label} mode override ${height}`);
      if (code === '085') {
        assert.deepEqual(area(machine, p, id, 'primary', height, 0, true), full, `${label} flag override ${height}`);
        // Event 5025 uses its own display rectangle and reads only Image Aspect.
        assert.deepEqual(area(machine, p, id, 'multi', height), expected, `${label} multi ${height}`);
      } else {
        assert.deepEqual(area(machine, p, id, 'primary', height, null), expected, `${label} no mode ${height}`);
      }
    }
  }
}
