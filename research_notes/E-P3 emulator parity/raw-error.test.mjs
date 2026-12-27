// Stock E085 1.6 can write an ORF after an encoder error. File existence
// and a valid MakerNote cannot stand in for successful IRQ completion.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { STOCK } from '../../emulator/check_e085_lv.mjs';
import { callBytes } from '../../emulator/e085/frames.mjs';
import { field } from '../../emulator/e085/photo.mjs';
import { attachRawEngine } from '../../emulator/e085/raw-engine.mjs';
import { checkRawFile } from '../../emulator/e085/raw-capture.mjs';
import { boot, capture, press } from '../../emulator/e085/session.mjs';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { R, S, PC, SP } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, setProbes, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, ld16, ld32, st16, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const jobPointer = 0x60642380, strip = 12403200, error = 35344;

test('E085 RAW: native handler checks capacity and gives error priority over completion', () => {
  const main = readFileSync(new URL('../../build/OLY_E_085_1600_0000_0000/b0.bin', import.meta.url));
  assert.equal(createHash('sha256').update(main).digest('hex'),
    'cbb40cf70deebd5371cc11e52a011efe4738ab245f18634e4cface57070343de');
  initMemory(16 << 20);
  resetInterp();
  const caller = 0x60610000, job = 0x60620000, lengths = 0x60630000, stack = 0x60640000;
  for (const [base, size, offset] of [[0x6e601420, main.length, 0], [0x60600000, 0x50000, 0xe00000],
    [0x9a000000, 0x1000, 0xf00000]]) {
    addRegion({ base, size, off: DRAM_OFF + offset, kind: K_RAM, name: 'RAW completion' });
  }
  dbgWrite(0x6e601420, main);
  dbgWrite(caller, Buffer.from(callBytes(caller, 0x6eb09e61, 0x20, 8)));
  st32(jobPointer, job);
  st32(job + 12, lengths);
  st16(job + 18, 3040);
  st32(0x9a000140, strip);
  st32(0x9a000144, 17);
  st32(0x9a000148, 23);
  st32(0x9a00016c, 0x1234);
  setBreakpoints([caller + 7]);
  try {
    for (const [status, capacity, result, count, copied, extra, rows = 3040, second = 55, third = 66] of [
      [4, strip + 1, 0, strip, strip, 0x1234],
      [4, strip, 0, strip, strip, 0x1234],
      [4, strip - 1, error, strip - 1, strip, 0x1234],
      [8, strip + 1, error, strip + 1, 77, 88],
      [12, strip + 1, error, strip + 1, 77, 88],
      [0, strip + 1, 99, strip + 1, 77, 88],
      // Direct handler input: an unrelated bit alone is not completion
      // or error. The stock ISR masks it out before this call.
      [1, strip + 1, 99, strip + 1, 77, 88],
      // The native handler sums every strip, including a short last
      // strip. These are routine controls, separate from the device model.
      [4, strip + 17, 0, strip + 17, strip, 0x1234, 1520, 17],
      [4, strip + 39, error, strip + 39, strip, 0x1234, 1519, 17, 23],
      [4, strip + 40, 0, strip + 40, strip, 0x1234, 1519, 17, 23],
    ]) {
      st32(job + 8, capacity);
      st16(job + 20, rows);
      st32(lengths, 77);
      st32(lengths + 4, 55);
      st32(lengths + 8, 66);
      st32(lengths + 12, 44);
      st16(job + 52, 88);
      st16(job + 54, 99);
      R.fill(0);
      R[0] = status;
      R[6] = 123;
      R[SP] = stack;
      R[PC] = caller;
      S.insns = 0;
      S.fault = null;
      S.limit = 500;
      assert.equal(run(S.limit), RUN_BP, JSON.stringify(S.fault));
      assert.deepEqual([R[PC], R[SP], R[6], R[0]], [caller + 7, stack, 123, 1]);
      assert.deepEqual([ld16(job + 54), ld32(job + 8), ld32(lengths), ld16(job + 52)],
        [result, count, copied, extra], `status ${status}, capacity ${capacity}`);
      assert.deepEqual([4, 8, 12].map(i => ld32(lengths + i)), [second, third, 44], `strip height ${rows}`);
    }
  } finally {
    setBreakpoints([]);
  }
});

test('E085 RAW: stock error IRQ still saves the capacity-sized file and returns to shooting', async () => {
  const lab = await boot(STOCK);
  const { e, frames, cpu } = lab;
  attachRawEngine(e, { encodeError: true });
  for (const key of 'OK DOWN DOWN DOWN LEFT LEFT OK'.split(' ')) press(lab, key);
  const before = frames.starts, events = [];
  let record;
  const probes = new Map([
    [0x6eb09b12, () => e.mmioRead(0x9a000004, 4, true)],
    [0x6eb09e61, () => cpu.R[0]],
    [0x6eb09ea0, () => {
      // The caller reuses this memory by the time the camera is idle.
      const job = e.r32(jobPointer);
      return [e.r16(job + 54), e.r32(job + 8), e.mmioRead(0x9a000004, 4, true)];
    }],
    [0x6e8d8007, () => {
      record = Buffer.from(e.rd(e.r32(cpu.R[cpu.SP] + 12), 16168));
      return record.readUInt16LE(14856);
    }],
  ]);
  setProbes(probes.keys(), pc => events.push(probes.get(pc)()));
  try {
    press(lab, 'SHUTTER');
  } finally {
    setProbes([], null);
  }
  assert.deepEqual(events, [8, 8, [error, 19845120, 0], 2]);
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState, snap.picture, frames.starts], [2, 3, 2, before + 1]);
  const files = listFat(e.card.img).filter(f => f.path.startsWith('/DCIM/'));
  assert.deepEqual(files.map(f => [f.path, f.size]), [['/DCIM/100OLYMP/P1010001.ORF', 21281280]]);
  const data = Buffer.from(files[0].data());
  assert.equal(data.length, files[0].size);
  assert.equal(data.readUInt32LE(0), 0x4f524949);
  const root = data.readUInt32LE(4);
  assert.deepEqual([0x111, 0x117].map(id => field(data, root, id, 4, 1)), [1436160, 19845120]);
  const exif = field(data, root, 0x8769, 4, 1);
  const maker = data.subarray(field(data, exif, 0x927c, 7, 1433000));
  const at = field(maker, field(maker, 12, 0x2040, 13, 1), 0x635, 7, 5120);
  assert.ok(maker.subarray(at, at + 5120).equals(record.subarray(9532, 14652)));
  assert.throws(() => checkRawFile(files[0], record, { effect: 0, strength: 0 }), assert.AssertionError);
});
