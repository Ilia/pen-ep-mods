// E108 1.8: run the two native AspectFrame writers for a full-size job
// with a separate chosen crop. This checks the record, not ORF encoding.
import assert from 'node:assert/strict';
import test from 'node:test';
import { stock } from './boot.mjs';
import { readBin } from '../../third_party/om-emu/emu/host/boot.mjs';
import { R, S, PC, SP, A0 } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, ld32, st8, st16, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const record = 0x60200000, job = record + 0x5000, stack = record + 0xf000;
const native = [[1, 0, 0, 4607, 3455], [3, 0, 432, 4607, 3023], [2, 0, 192, 4607, 3263],
  [4, 576, 0, 4031, 3455], [9, 1008, 0, 3599, 3455]];
const extra = [[5, 144, 0, 4463, 3455], [6, 0, 576, 4607, 2879],
  [8, 0, 740, 4607, 2715], [7, 0, 876, 4607, 2579]];

function load(file) {
  const { rom, stock: original } = readBin(file, 'E108');
  assert.equal(original, file === stock);
  initMemory(32 << 20);
  resetInterp();
  addRegion({ base: 0x7e101020, size: rom.length, kind: K_RAM, off: DRAM_OFF, name: 'MAIN' });
  addRegion({ base: record, size: 0x10000, kind: K_RAM, off: DRAM_OFF + 0x1000000, name: 'still job' });
  dbgWrite(0x7e101020, rom);
}

function writer(start, end, [id, ...frame], enabled, override) {
  R.fill(0);
  R[PC] = start;
  R[SP] = stack;
  R[A0 + 2] = job;
  st32(stack + 4, record);
  st32(stack + 8, 0);
  st32(stack + 104, job);
  st16(job + 146, 1);
  st8(record + 17518, id);
  st8(record + 17519, enabled);
  st8(record + 17590, override);
  dbgWrite(record + 4981, Buffer.alloc(12, 0xa5));
  S.limit = 10000;
  S.insns = 0;
  S.fault = null;
  setBreakpoints([end]);
  assert.equal(run(S.limit), RUN_BP, `writer at ${R[PC].toString(16)}: ${S.fault}`);
  assert.deepEqual([R[PC], R[SP]], [end, stack]);
  const bytes = Buffer.from(dbgRead(record + 4981, 12));
  assert.deepEqual([bytes[0], bytes[2], bytes[11]], [0xa5, 1, 0xa5]);
  const bounds = [3, 5, 7, 9].map(i => bytes.readUInt16LE(i));
  assert.deepEqual([bytes[1], ...bounds], enabled || override ? [id, ...frame] : native[0],
    `AspectFrame ${id} at ${start.toString(16)}`);
}

function compare(choices) {
  for (const row of choices) {
    for (const flags of [[1, 0], [0, 1], [0, 0]]) {
      writer(0x7e3f2b4d, 0x7e3f2c7b, row, ...flags);
      writer(0x7e3f971e, 0x7e3f97b7, row, ...flags);
    }
  }
}

test('E108: both full-frame writers retain stock crops and honour the override', () => {
  load(stock);
  compare(native);
  st16(0x7e552ef0 + 80, 2590);
  assert.throws(() => compare([native[1]]), /AspectFrame 3/);
});

const image = process.env.E108_ASPECT_IMAGE;
if (image) test('E108: both full-frame writers centre all nine packed crops', () => {
  load(image);
  compare([...native, ...extra]);
  for (const id of [6, 7]) {
    const entry = 0x7e552858 + (id - 1) * 4;
    const original = ld32(entry);
    assert.equal(original, 0x7e3f2ba3);
    const selected = extra.filter(row => row[0] === id);
    try {
      st32(entry, 0x7e3f2bcc);
      assert.throws(() => compare(selected), new RegExp(`AspectFrame ${id}`));
    } finally {
      st32(entry, original);
    }
    compare(selected);
  }
});
