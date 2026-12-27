// CapRev_RecView scales the image shown straight after the exposure.
// Playback and live view use other paths. Supply a 4:3 display and the
// setting reads, then run both scalers to their native returns.
import assert from 'node:assert/strict';
import { R, A0, D0, SP, PC, MDR } from '../third_party/om-emu/emu/src/core/cpu.mjs';
import { st16, st32, ld32 } from '../third_party/om-emu/emu/src/core/mem.mjs';

const profiles = {
  '085': { primary: 0x6ec652b3, secondary: 0x6ec6539e, display: 348,
    getter: 0x6e85e1d8, frame: 16, aspect: 392, mode: 13 },
  '108': { primary: 0x7e738f2f, secondary: 0x7e739011, display: 392,
    getter: 0x7e355dbb, frame: 4, aspect: 271, mode: 10 },
};

function area({ enter, until, ctx, out, stack, done }, p, id, secondary, mode, flag) {
  enter(secondary ? p.secondary : p.primary, secondary ? 28 : 32);
  R[A0] = ctx;
  R[A0 + 1] = out;
  R[D0] = secondary ? 640 : 1;
  R[D0 + 1] = 480;
  st16(ctx + p.display, 4);
  st16(ctx + p.display + 2, 3);
  st16(ctx + p.display + 8, 640);
  st16(ctx + p.display + 10, 480);
  if (flag) st32(ctx + 372, 1);
  const settings = [[p.aspect, id]];
  if (!secondary) settings.push([p.mode, mode]);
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

export function checkReviewArea(machine, code, wide) {
  const p = profiles[code];
  const full = [640, 480];
  // IDs 6–8 have stock handlers even on bodies that omit them from the menu.
  const extra = wide ? [[640, 320], [640, 240], [640, 272]] : [[560, 480], [576, 480], [640, 457]];
  const sizes = [full, full, [640, 426], [640, 360], [480, 480], [600, 480],
    ...extra, [360, 480], full];
  for (const [id, expected] of sizes.entries()) {
    const label = `E${code} immediate review ${id}`;
    assert.deepEqual(area(machine, p, id, false, 0, false), expected, `${label} primary`);
    assert.deepEqual(area(machine, p, id, true, 0, false), expected, `${label} secondary`);
    assert.deepEqual(area(machine, p, id, false, 4, false), full, `${label} mode override`);
    if (code === '085') assert.deepEqual(area(machine, p, id, false, 0, true), full, `${label} flag override`);
  }
}
