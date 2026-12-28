// The display code uses a zero-based index, unlike the review and
// setting services. Run the size lookup and both origin writers. An
// unchanged second table can still centre the wrong part of the frame.
import assert from 'node:assert/strict';
import { R, SP, A0, D0 } from '../third_party/om-emu/emu/src/core/cpu.mjs';
import { st32, ld16 } from '../third_party/om-emu/emu/src/core/mem.mjs';

function dimensions({ enter, until, ctx }, ep3, index) {
  // Include the guest's table pointer load. The preceding calculation
  // divides an unrelated dimension by two.
  enter(ep3 ? 0x6e89e4f2 : 0x7e3a48c6, 256);
  R[D0 + 1] = 2;
  st32(R[SP] + 12, ctx);
  st32(ctx, index);
  until(ep3 ? 0x6e89e545 : 0x7e3a4911);
  const size = R[SP] + (ep3 ? 192 : 186);
  return [ld16(size), ld16(size + 2)];
}

function primary({ enter, until, ctx, out }, ep3, index) {
  const origin = ep3 ? 0x60605e18 : out + 12;
  enter(ep3 ? 0x6e89e20e : 0x7e3a766c, 32);
  R[A0] = ep3 ? ctx : out;
  R[A0 + 1] = ctx;
  R[A0 + 2] = ctx;
  st32(ctx + 4, index);
  st32(origin, 0xffffffff);
  until(ep3 ? 0x6e89e262 : 0x7e3a76b4);
  return [ld16(origin + 12), ld16(origin), ld16(origin + 2)];
}

function secondary({ enter, until, ctx }, ep3, index) {
  const origin = ep3 ? 0x60606278 : 0x605e8fac;
  enter(ep3 ? 0x6e8a0a81 : 0x7e3a6f23, 32);
  R[A0 + 3] = ctx;
  st32(ctx, index);
  st32(origin, 0xffffffff);
  until(ep3 ? 0x6e8a0ac3 : 0x7e3a6f4c);
  return [ld16(origin), ld16(origin + 2)];
}

export function checkLiveWindow(machine, code, wide) {
  const ep3 = code === '085';
  const extra = wide ? [[608, 480], [640, 320], [640, 236], [640, 274]]
    : [[600, 480], [560, 480], [576, 480], [640, 456]];
  const sizes = [[640, 480], [640, 426], [640, 360], [480, 480], ...extra, [360, 480]];
  for (const [index, [w, h]] of sizes.entries()) {
    const id = index + 1, x = (640 - w) / 2, y = (480 - h) / 2;
    const label = `E${code} live window ${id}`;
    assert.deepEqual(dimensions(machine, ep3, index), [w, h], `${label} dimensions`);
    assert.deepEqual(primary(machine, ep3, index), [id, x, y], `${label} primary`);
    assert.deepEqual(secondary(machine, ep3, index), [x, y], `${label} secondary`);
  }
}
