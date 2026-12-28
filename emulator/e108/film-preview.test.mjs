// Run the caller from its selector guard through interval rounding.
// The MOV skip-table branch has a separate replay in film-cadence.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { stock } from './boot.mjs';
import { readBin } from '../../third_party/om-emu/emu/host/boot.mjs';
import { R, S, PC, SP } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgRead, dbgWrite, st8, st16, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const base = 0x7e101020, table = 0x7e4f3bc0, sp = 0x60200800;
const effects = 0x605e9524, picture = 0x605ea1e3, flags = 0xa087d1ad;
const image = process.env.E108_PREVIEW_IMAGE;
const inputs = [
  // ISP, Picture Mode, effect byte 1, flags, original interval
  [69, 101, 0, 2, 85], [74, 104, 1, 1, 55], [73, 105, 1, 2, 55],
];

function load(file) {
  const { rom, stock: original } = readBin(file, 'E108');
  assert.equal(original, file === stock);
  initMemory(32 << 20);
  resetInterp();
  addRegion({ base, size: rom.length, off: DRAM_OFF, kind: K_RAM, name: 'MAIN' });
  for (const [i, address] of [sp, effects, picture, flags].entries()) {
    addRegion({ base: address & 0xfffff000, size: 4096, off: DRAM_OFF + 0x1000000 + i * 4096,
      kind: K_RAM, name: 'preview' });
  }
  dbgWrite(base, rom);
  const dispatch = Buffer.from(dbgRead(table, 121 * 4));
  if (!original) {
    // A branch into the middle of another instruction can still arrive
    // at the expected interval. Require the reviewed linked bytes too.
    assert.equal(createHash('sha256').update(dbgRead(0x7e12de20, 166)).digest('hex'),
      'd04fbc8052d7da0cfcf6cf8b0492b66f7a2b3a2fec0c905f7aa80dc0c8210db2');
    for (const [i, branch] of [[0, 0x7e3a8aae], [4, 0x7e3a8ae3], [5, 0x7e3a8aca]]) {
      assert.equal(dispatch.readUInt32LE(i * 4), 0x7e12de20);
      dispatch.writeUInt32LE(branch, i * 4);
    }
  }
  assert.equal(createHash('sha256').update(dispatch).digest('hex'),
    '6ad8bc959dc835d4f6fbf87d9cb9abea1c56c5dc6d6787e9d96b3c034336a391');
}

function stop(pc) {
  setBreakpoints([pc]);
  assert.equal(run(S.limit), RUN_BP, `preview stop at ${R[PC].toString(16)}`);
  assert.deepEqual([R[PC], R[SP]], [pc, sp]);
}

function interval([mode, pm, style, bits], changes = [], extra = false) {
  R.fill(0);
  R[PC] = 0x7e39f83d;
  R[SP] = sp;
  st32(sp + 20, 0);
  st8(sp + 24, 0);
  st16(sp + 28, 6);
  st8(picture, pm);
  st8(picture + 2, style);
  st8(0x605ea208, 0);
  st8(0x605e95c2, 0);
  st8(0xa087d195, mode);
  st8(flags, bits);
  dbgWrite(effects, Uint8Array.of(mode, style, 0, 0, 0, 0, 0, 0, 0, 0));
  for (const [address, value] of changes) st8(address, value);
  S.fault = null;
  S.insns = 0;
  S.limit = 2000;
  stop(0x7e39f85d);
  assert.equal(dbgRead(R[PC], 1)[0], 0x82, 'return before mov d0,d2');
  if (extra) assert.equal(dbgRead(flags, 1)[0], bits + 16, 'only the extra effect bit');
  const raw = R[0];
  stop(0x7e39f946);
  const adjusted = R[2];
  stop(0x7e39f970);
  assert.equal(R[2], dbgRead(0x605e95c2, 1)[0] ? 85 : adjusted, 'before interval rounding');
  stop(0x7e39f9a4);
  return [raw, adjusted, R[3]];
}

function exercise(file) {
  load(file);
  for (const [input, rounded] of [[29, 0], [30, 0], [31, 55], [55, 55], [56, 85], [85, 85], [86, 155]]) {
    R.fill(0);
    R[PC] = 0x7e39f970;
    R[SP] = sp;
    R[2] = input;
    S.insns = 0;
    S.fault = null;
    S.limit = 100;
    stop(0x7e39f9a4);
    assert.equal(R[3], rounded, `round ${input}`);
  }
  for (const row of inputs) {
    const [mode, pm, style, bits, native] = row;
    const normal = [native, native, native];
    const selected = file === stock ? normal : [30, 30, 0];
    assert.deepEqual(interval(row), selected, `mode ${mode}`);
    for (const variant of [0, 1, 2, 3, 255]) {
      const expected = mode === 69 || variant === 1 ? selected : normal;
      assert.deepEqual(interval(row, [[picture + 2, variant]]), expected, `variant ${variant} of ${pm}`);
    }
    assert.deepEqual(interval(row, [[0x605e95c2, 1]]), [...selected.slice(0, 2), 85], 'late override');
    for (const change of [[picture, pm + 1], [flags, 3], [sp + 24, 1], [0x605ea208, 1],
      [effects, mode - 1], [effects + 1, style ^ 1], [sp + 29, 1]]) {
      assert.deepEqual(interval(row, [change]), normal, `guard ${change}`);
    }
    for (const kind of [0, 1, 2, 3, 4, 5, 7, 255]) {
      assert.deepEqual(interval(row, [[sp + 28, kind]]), normal, `kind ${kind}`);
    }
    for (let i = 2; i < 10; i++) assert.deepEqual(interval(row, [[effects + i, 1]]), normal, `effect ${i}`);
    const extra = [[flags, bits | 16], [effects + 2, 1]];
    assert.deepEqual(interval(row, extra, true), [native, native + 25, native === 55 ? 85 : 155]);
  }
  const controls = [[70, 100, 30], [71, 102, 30], [72, 103, 30], [86, 106, 85], [85, 107, 55]];
  const checked = new Set();
  for (const [mode, pm, ms] of controls) {
    assert.deepEqual(interval([mode, pm, 0, 2]), [ms, ms, ms === 30 ? 0 : ms]);
    checked.add(mode);
  }
  assert.equal(checked.size, 5, 'five distinct control modes');
  assert.ok(checked.has(86), 'Diorama control');
}

test('E108: stock preview interval, optional effect and rounding', () => exercise(stock));
if (image) test('E108: reduce only the three default film preview intervals', () => exercise(image));
