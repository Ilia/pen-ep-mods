// E108 has two independent producers of the shooting badge. MENU exit
// publishes group 43, whereas Live Control writes a cached display code.
import assert from 'node:assert/strict';
import { R, PC, SP, A0, D0 } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { ld8, ld16, ld32, st8, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

function group({ enter, until, ctx, out }, id, omitNormal, expected) {
  // Run the native table selection and both searches. Supply the result
  // of setting 271 at the return from its virtual getter.
  enter(0x7eadf4f1, 64);
  st32(R[SP] + 12, ctx);
  st32(R[SP] + 16, out);
  st32(R[SP] + 20, out + 4);
  st32(ctx + 1356, Number(omitNormal));
  st32(ctx + 1360, 5);
  until(0x7eadf54f);
  st32(R[SP] + 24, id);
  R[PC] = 0x7eadf563;
  until(0x7eadf58d);
  assert.deepEqual([ld8(out), ld8(out + 4), ld8(out + 5)], [...expected, 2], `group 43: ${id}`);
}

function producer({ enter, until }, id, code) {
  enter(0x7ea37ca9, 32);
  st32(R[SP] + 4, id);
  until(0x7ea37cbf, 0x7ea37cc2, 0x7ea37d00);
  if (id === 1) assert.equal(R[PC], 0x7ea37cc2, 'native 4:3 predicate');
  else if (!code) assert.equal(R[PC], 0x7ea37cbf, 'invalid aspect');
  else assert.deepEqual([R[PC], R[D0]], [0x7ea37d00, code], `display code: ${id}`);
}

function switches({ enter, until, ctx }, last) {
  // Enter before each layout's hide check and stop at the native draw
  // call. Unknown nonzero codes retain the original row-zero fallback.
  const rows = [0, 0, 0, 4, 1, 3, 2, 5, 6, 7, 8];
  for (const [entry, draw, hide, offset] of [
    [0x7ea74cf5, 0x7ea74d24, 0x7ea74d37, 0],
    [0x7ea7a2a5, 0x7ea7a2ec, 0x7ea7a2b9, 1099],
    [0x7ea9166a, 0x7ea91697, 0x7ea916a1, 0],
  ]) {
    for (const code of [...rows.keys(), 11, 255]) {
      enter(entry, 32);
      R[A0 + 2] = ctx;
      st8(ctx + 1119, 15);
      st8(ctx + offset, code);
      until(draw, hide);
      assert.deepEqual([R[PC], R[D0]], [code ? draw : hide, code <= last ? rows[code] : 0],
        `badge ${entry.toString(16)} code ${code}`);
    }
  }
}

function framing({ enter, until }, wide) {
  // A jump one byte early executes a zero byte before falling through
  // to the intended block, so a breakpoint alone cannot verify the edit.
  for (const branch of [0x7e3b49f5, 0x7e3b49f9]) {
    assert.equal(branch + ld8(branch + 1), wide ? 0x7e3b4a02 : 0x7e3b4a39, 'crop branch target');
  }
  const extra = wide ? [[19, 15], [2, 1], [65, 24], [21, 9]] : [[5, 4], [7, 6], [6, 5], [7, 5]];
  const ratios = [[4, 3], [3, 2], [16, 9], [6, 6], ...extra, [3, 4]];
  const focus = wide ? [[8, 312, 0, 240], [0, 320, 40, 200], [0, 320, 61, 179], [0, 320, 51, 189]]
    : [[10, 310, 0, 240], [20, 300, 0, 240], [16, 304, 0, 240], [0, 320, 6, 234]];
  for (const [index, [x, y]] of ratios.entries()) {
    const tall = x * 3 < y * 4;
    enter(0x7e3a8437, 16);
    R[D0 + 2] = index;
    until(0x7e3a848c, 0x7e3a8459, 0x7e3a8470);
    assert.deepEqual([R[PC], R[D0 + 1], R[D0]], [index === 0 ? 0x7e3a848c : tall ? 0x7e3a8470 : 0x7e3a8459, x, y]);
    enter(0x7e3b49df, 16);
    R[D0 + 2] = index;
    until(0x7e3b4a8e, 0x7e3b4a02, 0x7e3b4a39);
    assert.equal(R[PC], index === 0 ? 0x7e3b4a8e : tall ? 0x7e3b4a39 : 0x7e3b4a02);
  }
  for (const [entry, offset, stop, reg] of [[0x7e35f286, 22, 0x7e35f29a, A0], [0x7e38ec2c, 26, 0x7e38ec40, A0 + 1]]) {
    for (const [i, bounds] of focus.entries()) {
      enter(entry, 48);
      st8(R[SP] + offset, i + 5);
      until(stop);
      assert.deepEqual([0, 2, 4, 6].map(n => ld16(R[reg] + n)), bounds, `AF window ${i + 5}`);
    }
  }
}

export function checkAspectDisplay(lab, wide) {
  const codes = [0, 2, 4, 3, 5, ...(wide ? [7, 8, 10, 9] : [0, 0, 0, 0]), 6];
  const secondary = [0, 1, 2, 4, 5, 0, 0, 0, 0, 3];
  for (const id of [...codes.keys(), 10, 0xffffffff]) {
    producer(lab, id, codes[id]);
    const fields = [codes[id] ?? 0, secondary[id] ?? 0];
    group(lab, id, false, fields);
    group(lab, id, true, id === 1 ? [0, 0] : fields);
  }
  switches(lab, wide ? 10 : 6);
  framing(lab, wide);
  const count = wide ? 9 : 5;
  assert.deepEqual([ld32(0x7edabb48), ld16(0x7edb4912), ld16(0x7edb696a), ld16(0x7eddb31a)],
    [count, count, count, count], 'aspect panel counts');
}
