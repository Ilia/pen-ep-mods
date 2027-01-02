// Exercise the firmware's consumers after the reader has returned. The
// selected bank must be the only way for any of them to see a card file.
import assert from 'node:assert/strict';
import { R, SP } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { dbgRead, dbgWrite, st8, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const selectors = [
  [86, 88, 0x6e949664], [85, 87, 0x6e949864], [91, 93, 0x6e949a64], [96, 97, 0x6e945e64],
];
const pairs = [[9, 2304], [10, 1280], [14, 2304], [20, 2304]];
const original = 'OLYMPUS DIGITAL CAMERA';
const bytes = (at, n) => Buffer.from(dbgRead(at, n));

function luminance({ enter, until, stack, done }, code, variant) {
  enter(0x6e76564c, stack - 12);
  st32(stack, done);
  R[1] = variant;
  st8(stack + 4, 0);
  st8(stack + 8, code);
  until(done);
  assert.equal(R[SP], stack);
  return R[4] >>> 0;
}

function checkCurves(lab, index, file) {
  const [still, live, builtin] = selectors[index];
  for (const code of [still, live]) for (const variant of [0, 1]) {
    const expected = index === 3 && variant ? 0x6e946064 : builtin;
    const selected = luminance(lab, code, variant);
    assert.equal(selected, file ? 0xaea76210 + 736 * index : expected, `Y ${code}:${variant}`);
    if (file) assert.deepEqual(bytes(selected, 512), file.subarray(16, 528));
  }
}

function checkDescription({ enter, until, stack, ctx }, mode, format, pair, text, expected) {
  const shot = Buffer.alloc(0x4000), out = ctx + 0x8000;
  shot[14947] = mode;
  shot[15596] = 1;
  shot.writeUInt16LE(format, 14856);
  shot.writeUInt16LE(pair[0], 3540);
  shot.writeUInt16LE(pair[1], 3542);
  enter(0x6e8d8007);
  st32(stack + 12, ctx);
  dbgWrite(ctx, shot);
  dbgWrite(out, Buffer.from(`!${text.padEnd(31)}\0!`));
  R[6] = out + 1 + 1044;
  until(0x6e8d800d);
  assert.deepEqual([R[SP], R[2], R[4]], [stack, 1, ctx]);
  assert.equal(bytes(out, 34).toString(), `!${expected.padEnd(31)}\0!`, `mode ${mode} format ${format}`);
  assert.ok(bytes(ctx, shot.length).equals(shot), 'overwrote the source shot');
}

function checkVignette({ enter, until, ctx, done }, mode, enabled) {
  enter(0x6ea7f600);
  R[5] = ctx;
  st8(ctx + 14947, mode);
  dbgWrite(ctx + 15590, Buffer.from([0, 1, 0, 1, 1, 1]));
  // A one-byte-short jump lands in the operand of the last store.
  // It can still reach the return with the expected six flags.
  assert.equal(until(0x6ea7f63c, 0x6ea7f63d, done), 0x6ea7f63d, 'vignette return boundary');
  until(done);
  assert.deepEqual([...bytes(ctx + 15590, 6)], enabled ? [1, 0, 1, 0, 0, 0] : [0, 1, 0, 1, 1, 1],
    `forced vignette ${mode}`);
}

function checkSettings({ enter, until, ctx, stack }, mode, file) {
  enter(0x6e793cd4);
  R[0] = mode;
  R[2] = ctx;
  dbgWrite(ctx, Buffer.alloc(0x4000, 0x55));
  until(0x6e793cdd);
  const shot = bytes(ctx, 0x4000);
  const expected = Buffer.alloc(shot.length, 0x55);
  expected[14947] = mode;
  if (file && file[6] & 16) {
    expected.writeInt16LE(file.readInt8(702), 14918);
    expected.writeInt16LE(file.readInt8(703), 14944);
    expected[14936] = file[704];
  }
  assert.ok(shot.equals(expected), `still settings ${mode}`);
  assert.deepEqual([R[SP], R[4], R[6]], [stack, 0, ctx + 14947]);
}

export function checkExtraSlots(lab, files, mask) {
  for (const [i, pair] of pairs.entries()) {
    const mode = i + 106, slot = i + 6;
    const file = mask & (1 << slot) ? files[slot] : null;
    const name = file && file[6] & 32 ? `Card ${slot + 1}` : mode === 107 ? 'Portra 400' : original;
    checkCurves(lab, i, file);
    checkVignette(lab, mode, Boolean(file && file[6] & 8));
    checkSettings(lab, mode, file);
    for (const format of [0, 1, 2]) {
      checkDescription(lab, mode, format, pair, original, name);
      checkDescription(lab, mode, format, pair, 'Owner', 'Owner');
    }
    for (const bad of [[pair[0] + 1, pair[1]], [pair[0], pair[1] + 1]]) {
      checkDescription(lab, mode, 2, bad, original, original);
    }
  }
  for (const mode of [99, 105, 110, 255]) checkVignette(lab, mode, false);
  for (const mode of [99, 110, 255]) {
    checkSettings(lab, mode, null);
    // The next bytes after the ten built-in names are the stock template,
    // which must never be mistaken for an eleventh 16-byte name.
    checkDescription(lab, mode, 0, [0, 0], original, original);
  }
  // These are not Dramatic Tone even though they use neighbouring loads.
  for (const code of [102, 103]) assert.equal(luminance(lab, code, 0), 0x6e949e64);
}
