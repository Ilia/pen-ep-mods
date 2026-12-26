// Run both E085 MakerNote writers from the aspect decision to the last
// coordinate store. A full-frame job (aspect 1) must retain the chosen crop
// in the metadata. This does not exercise RAW encoding or write an ORF.
import assert from 'node:assert/strict';
import test from 'node:test';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { R, S, PC, SP, A0 } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st8, st16, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';
import { BASE, STOCK_SHA, openLab } from './lv.mjs';

const record = 0x60200000, job = record + 0x5000, stack = record + 0xf000;
const stock = new URL('../../build/OLY_E_085_1600_0000_0000/b0.bin', import.meta.url);
const native = [[1, 0, 0, 4031, 3023], [3, 0, 376, 4031, 2647], [2, 0, 168, 4031, 2855],
  [4, 504, 0, 3527, 3023], [9, 880, 0, 3151, 3023]];
const extra = [[5, 128, 0, 3903, 3023], [6, 0, 504, 4031, 2519],
  [8, 0, 648, 4031, 2375], [7, 0, 768, 4031, 2255]];

function load(ops = []) {
  const main = readFileSync(stock);
  assert.equal(createHash('sha256').update(main).digest('hex'), STOCK_SHA);
  for (const op of ops.filter(op => op.block === 0)) {
    const offset = Number(op.offset), bytes = Buffer.from(op.new, 'hex');
    assert.equal(main.toString('hex', offset, offset + bytes.length), op.expect);
    main.set(bytes, offset);
  }
  mapMain(main);
}

function mapMain(main) {
  initMemory(32 << 20);
  resetInterp();
  addRegion({ base: BASE, size: main.length, kind: K_RAM, off: DRAM_OFF, name: 'MAIN' });
  addRegion({ base: record, size: 0x10000, kind: K_RAM, off: DRAM_OFF + 0x1000000, name: 'still job' });
  dbgWrite(BASE, main);
}

function checkWriter(start, stop, [code, ...bounds], flag, override) {
  R.fill(0);
  R[PC] = start;
  R[SP] = stack;
  R[A0] = job;
  R[A0 + 3] = record;
  st32(stack + 4, record);
  st32(stack + 8, 0); // large image
  st32(stack + 104, job);
  st16(job + 138, 1);
  st8(record + 14986, code);
  st8(record + 14987, flag);
  st8(record + 15054, override);
  dbgWrite(record + 4455, Buffer.alloc(12, 0xa5));
  S.limit = 10000;
  S.insns = 0;
  S.fault = null;
  setBreakpoints([stop]);
  assert.equal(run(S.limit), RUN_BP, `writer at ${R[PC].toString(16)}: ${S.fault}`);
  assert.deepEqual([R[PC], R[SP]], [stop, stack]);
  const data = Buffer.from(dbgRead(record + 4455, 12));
  const frame = [3, 5, 7, 9].map(i => data.readUInt16LE(i));
  const expected = flag || override ? [code, ...bounds] : native[0];
  assert.deepEqual([data[0], data[2], data[11]], [0xa5, 1, 0xa5]);
  assert.deepEqual([data[1], ...frame], expected, `AspectFrame ${code} at ${start.toString(16)}`);
}

function compare(rows) {
  for (const row of rows) {
    for (const [flag, override] of [[1, 0], [0, 1], [0, 0]]) {
      checkWriter(0x6e8e4c72, 0x6e8e4da0, row, flag, override);
      checkWriter(0x6e8e9ca9, 0x6e8e9d42, row, flag, override);
    }
  }
}

test('stock E085: both full-frame MakerNote paths preserve the five native crops', () => {
  load();
  compare(native);
  st16(0x6e9fb338 + 2 * 36, 2270);
  assert.throws(() => compare([native[1]]), /AspectFrame 3/);
});

const { E085_ASPECT_OPS: ops, E085_ASPECT_IMAGE: image } = process.env;
if (ops || image) test('E085: full-frame MakerNotes for all nine aspect choices', async () => {
  assert.ok(!(image && ops), 'choose a complete image or research operations');
  if (image) {
    const { fw } = await openLab(image, { card: null });
    assert.ok(!fw.stock);
    mapMain(fw.rom);
  } else load(JSON.parse(readFileSync(ops)));
  compare([...native, ...extra]);
  // Restore the stock full-height branch for 2:1. It must no longer pass.
  st32(0x6e9fb0a4, 0x6e8e4cf1);
  assert.throws(() => compare([extra[1]]), /AspectFrame 6/);
});
