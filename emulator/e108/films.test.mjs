// E108 1.8: compare selected data and the actual outputs of the ISP
// parameter routines. These routines do not encode or display pixels.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { stock } from './boot.mjs';
import { readBin } from '../../third_party/om-emu/emu/host/boot.mjs';
import { R, S, PC, SP, MDR, A0, D0 } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st8, st16, st32, ld16 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const base = 0x7e101020, ctx = 0x60200000, out = ctx + 4096, stack = ctx + 0xf000, done = stack + 512;
const scratch = Buffer.alloc(0x10000);
const recipes = readFileSync(new URL('../../builds/e-p1-no-ibis-peaking-films-v21.json', import.meta.url));
assert.equal(createHash('sha256').update(recipes).digest('hex'), 'f5009c968b2f2afdfbebdf061bc248a0de27813d9b7ebb725ed6d2d4a4d3a30b');
const ep1 = new Map(JSON.parse(recipes).ops.filter(o => !o.block && o.new).map(o => [Number(o.offset), Buffer.from(o.new, 'hex')]));

function load(file) {
  const { rom, stock: original } = readBin(file, 'E108');
  assert.equal(original, file === stock);
  initMemory(32 << 20);
  resetInterp();
  addRegion({ base, size: rom.length, kind: K_RAM, off: DRAM_OFF, name: 'MAIN' });
  addRegion({ base: ctx, size: scratch.length, kind: K_RAM, off: DRAM_OFF + 0x1000000, name: 'ISP fixture' });
  dbgWrite(base, rom);
}

function enter(pc, frame) {
  dbgWrite(ctx, scratch);
  R.fill(0);
  R[PC] = pc;
  R[SP] = stack - frame;
  R[MDR] = done;
  st32(stack, done);
  S.insns = 0;
  S.limit = 100000;
  S.fault = null;
}

function until(end = done) {
  setBreakpoints([end]);
  assert.equal(run(S.limit), RUN_BP, `ISP at ${R[PC].toString(16)}: ${S.fault}`);
  assert.equal(R[PC], end);
  if (end === done) assert.equal(R[SP], stack);
}

function curve(mode, flags, variant, bypass = 0, override = 0, subtype = 0) {
  // Use the real call frame and check the saved registers after return.
  enter(0x7e232c17, 0);
  R[D0 + 2] = 0x1234;
  R[D0 + 3] = 0x5678;
  R[A0 + 2] = 0x9876;
  R[D0] = 1;
  R[D0 + 1] = variant;
  R[A0] = override;
  R[A0 + 1] = bypass;
  st8(stack + 4, flags);
  st8(stack + 8, mode);
  st8(stack + 24, 11);
  st8(stack + 28, subtype);
  until(0x7e232c1c);
  assert.deepEqual([R[SP], R[D0 + 2], R[D0 + 3], R[A0 + 2]], [stack, 0x1234, 0x5678, 0x9876]);
  const ptr = R[A0];
  assert.ok(ptr >= base && ptr + 512 <= base + 0xefffc0, `curve pointer ${mode}`);
  return [ptr, Buffer.from(dbgRead(ptr, 512))];
}

// These early returns take priority over the mode switch. With both
// requests set the bypass must win, including for the redirected modes.
function earlyCurves() {
  for (const mode of [69, 70, 71, 72, 73, 74, 78, 79, 80, 81, 82, 83, 147, 150]) {
    for (const [bypass, override, subtype, address, digest] of [
      [1, 1, 2, 0x7e4482c0, '8ef45d7de8746b48e7b04fe690d045885cde1c1e62d03fefd3304f50281a538a'],
      [0, 1, 2, 0x7e44fec0, 'c3ac8e6d254fa1893ed6a6c43e5d02e9472f7513501c8d3d1b34a37a9d6afec6'],
      [0, 1, 1, 0x7e44fcc0, '076a27c79e5ace2a3d47f9dd2e83e4ff6ea8872b3c2218f66c92b89b55f36560'],
    ]) {
      const [ptr, data] = curve(mode, 0, 0, bypass, override, subtype);
      assert.equal(ptr, address, `Y override ${mode}`);
      assert.equal(createHash('sha256').update(data).digest('hex'), digest);
    }
  }
}

function luminance(reference) {
  const rows = [];
  for (let mode = 0; mode < 256; mode++) {
    for (const [flags, variant] of [[0, 0], [0, 1], [3, 0]]) {
      const row = curve(mode, flags, variant);
      const slot = [69, 70, 71, 72, 73, 74, 78, 79, 80, 81, 82, 83].indexOf(mode);
      if (reference && slot >= 0) {
        assert.deepEqual(row[1], ep1.get(0x16cf54 + (slot % 6) * 512), `film curve ${mode}/${flags}/${variant}`);
      } else if (reference) {
        assert.deepEqual(row, reference[rows.length], `unrelated curve ${mode}/${flags}/${variant}`);
      }
      rows.push(row);
    }
  }
  return rows;
}

function wheel(mode) {
  // Enter after cache selection. Execute the switch and all twelve stores.
  enter(0x7e2310ec, 112);
  st8(R[SP] + 16, mode);
  st32(stack + 4, out);
  dbgWrite(out, Buffer.alloc(24, 0x55));
  until();
  assert.equal(R[D0], 1);
  return Buffer.from(dbgRead(out, 24));
}

function gains(mode) {
  enter(0x7e231ab5, 16);
  R[A0] = out;
  R[A0 + 1] = out + 2;
  R[D0] = 1;
  R[D0 + 1] = mode;
  until();
  return [ld16(out), ld16(out + 2)];
}

function colour(films) {
  // The shot-record constructor copies the same controls through
  // independent addresses. Capture the record before reusing scratch RAM.
  enter(0x7e220237, 8);
  R[A0] = out;
  until();
  const shot = Buffer.from(dbgRead(out, 1892));
  const scale = films ? [256, 0, 256, 256, 256, 282] : [281, 384, 256, 281, 281, 282];
  for (const [i, gain] of scale.entries()) {
    for (const mode of [69 + i, 78 + i]) {
      assert.deepEqual(gains(mode), [144, 182].map(v => gain * v >> 8), `Cb/Cr ${mode}`);
      if (i === 5) continue; // Grainy Film takes the native neutral branch.
      const offset = 1284 + 24 * i;
      const row = wheel(mode);
      assert.deepEqual(shot.subarray(offset, offset + 24), row, `shot wheel ${mode}`);
      if (films) assert.deepEqual(row, Buffer.concat([ep1.get(0x1718e8 + 24 * i), ep1.get(0x1718f4 + 24 * i)]), `wheel ${mode}`);
      assert.equal(shot.readUInt32LE(1644 + 4 * i), gain * 65537, `shot gain ${mode}`);
    }
  }
  return shot;
}

function whiteBalance(shot, films) {
  const pairs = [[200, 278], [250, 231], [264, 218], [235, 282], [306, 254]];
  if (films) pairs.splice(0, 2, [276, 238], [232, 284]);
  for (const [i, v] of pairs.flat().entries()) assert.equal(shot.readUInt16LE(4 + i * 2), v, 'shot WB');
  for (const [mode, picture, slot] of [[71, 0, 0], [80, 0, 0], [0, 102, 0], [73, 0, 1], [82, 0, 1],
    [0, 105, 1], [145, 0, 2], [146, 0, 2], [0, 110, 2], [3, 3, -1]]) {
    for (const variant of [0, 2, 3]) {
      enter(0x7e23f6e8, 20);
      R[A0] = ctx;
      st32(ctx, out);
      st16(ctx + 8, mode);
      st16(ctx + 10, picture);
      st8(ctx + 16, variant);
      st16(out, 256);
      st16(out + 6, 256);
      until();
      let index = slot;
      if (slot === 0 && variant === 2) index = 2;
      if (slot === 1 && variant >= 2) index = variant + 1;
      assert.deepEqual([ld16(out), ld16(out + 6)], pairs[index] ?? [256, 256], `WB ${mode}/${picture}/${variant}`);
    }
  }
}

function matrix(shot, films) {
  const original = [273, -14, -3, -7, 266, -3, -7, -14, 277];
  const mono = [102, 128, 26, 102, 128, 26, 102, 128, 26];
  const identity = [256, 0, 0, 0, 256, 0, 0, 0, 256];
  for (const [i, v] of original.entries()) {
    assert.equal(shot.readInt16LE(858 + 2 * i), films ? mono[i] : v);
    assert.equal(shot.readInt16LE(876 + 2 * i), v);
  }
  for (const mode of [3, 69, 70, 71, 79, 102, 103]) {
    for (const flags of [0, 0x10000, 0x20000]) {
      enter(0x7e2304cf, 96);
      R[A0 + 3] = ctx;
      R[D0 + 2] = out;
      R[D0 + 3] = out + 32;
      st32(ctx + 20, flags);
      st8(ctx + 87, mode);
      identity.forEach((v, i) => st16(out + 2 * i, v));
      until(0x7e2305af);
      const pop = mode === 70 || mode === 79;
      const active = !flags && (pop || mode === 102 || mode === 103);
      if (!active) assert.equal(R[A0], ctx + 20, 'matrix bypass before scratch setup');
      assert.equal(R[D0 + 2], active ? out + 32 : out);
      const data = Buffer.from(dbgRead(R[D0 + 2], 18));
      assert.deepEqual(identity.map((_, i) => data.readInt16LE(i * 2)), active ? pop && films ? mono : original : identity,
        `matrix ${mode}/${flags}`);
    }
  }
}

function compare(films) {
  earlyCurves();
  const shot = colour(films);
  whiteBalance(shot, films);
  matrix(shot, films);
}

// Corrupt the loaded guest, not the expected recipe. Check both the
// failure and the restoration so one fault cannot mask the next one.
function damaged(address, expected, value, check, reason) {
  // The wheel and matrix start on half-word boundaries. Use debugger
  // bytes so the fault we catch comes from the check, not an unaligned load.
  const old = Buffer.from(dbgRead(address, 4));
  assert.equal(old.readUInt32LE(), expected, 'unexpected damage target');
  const replacement = Buffer.alloc(4);
  replacement.writeUInt32LE(value);
  try {
    dbgWrite(address, replacement);
    assert.throws(check, reason);
  } finally {
    dbgWrite(address, old);
  }
  check();
}

test('E108: native colour controls agree with the stock shot record', () => {
  load(stock);
  compare(false);
  assert.equal(curve(74, 0, 0)[0], 0x7e4488c0);
  assert.equal(curve(74, 0, 1)[0], 0x7e448ac0);
  assert.equal(curve(147, 0, 0)[0], 0x7e44bcc0);
  assert.equal(curve(150, 0, 0)[0], 0x7e44bcc0);
});

const image = process.env.E108_FILM_IMAGE;
if (image) test('E108: six E-P1 curves, stock neighbours and native colour controls', () => {
  load(stock);
  const reference = luminance();
  load(image);
  // A jump via the unrelated selector at 0x7e232877 returns the same
  // data today. Neither private selector should depend on that code.
  for (const branch of [0x7e232786, 0x7e23278f]) {
    const jump = Buffer.from(dbgRead(branch, 3));
    assert.equal(jump[0], 0xcc);
    assert.equal(branch + jump.readInt16LE(1), 0x7e232977, 'direct Y return');
  }
  luminance(reference);
  compare(true);
  const curves = () => luminance(reference);
  damaged(0x7e47aafc, 0x7e23276e, 0x7e232789, curves, /unrelated curve 147/);
  damaged(0x7e47a9d0, 0x7e232789, 0x7e23276e, curves, /film curve 72/);
  damaged(0x7e12ddfc, 0x03f403f2, 0, curves, /film curve 74/);
  damaged(0x7e457402, 0x00160012, 0x12345678, () => colour(true), /wheel 69/);
  damaged(0x7e457634, 0, 0x01000100, () => colour(true), /Cb\/Cr 70/);
  const shot = colour(true);
  damaged(0x7e456d4c, 0x00ee0114, 0, () => whiteBalance(shot, true), /WB 71/);
  damaged(0x7e456eda, 0x00800066, 0, () => matrix(shot, true), /matrix 70/);
});
