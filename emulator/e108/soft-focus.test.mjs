// E108 Soft Focus can be a Picture Mode or a switch on another effect.
// Exercise the native queue builder separately from the pass-four job.
import assert from 'node:assert/strict';
import test from 'node:test';
import { stock } from './boot.mjs';
import { readBin } from '../../third_party/om-emu/emu/host/boot.mjs';
import { R, S, PC, SP } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st16, st32, ld32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const base = 0x7e101020, input = 0x60200000, queue = input + 256, job = input + 512, sp = input + 2048;
const image = process.env.E108_SOFT_IMAGE;

function load(file) {
  const { rom, stock: original } = readBin(file, 'E108');
  assert.equal(original, file === stock);
  initMemory(32 << 20);
  resetInterp();
  addRegion({ base, size: rom.length, kind: K_RAM, off: DRAM_OFF, name: 'MAIN' });
  addRegion({ base: input, size: 4096, kind: K_RAM, off: DRAM_OFF + 0x1000000, name: 'Soft Focus' });
  dbgWrite(base, rom);
}

function step(from, to, stack = sp) {
  R[PC] = from;
  S.insns = 0;
  S.limit = 2000;
  S.fault = null;
  setBreakpoints([to, 0x7e4029ac]);
  assert.equal(run(S.limit), RUN_BP, `Soft Focus stop ${R[PC].toString(16)}`);
  assert.deepEqual([R[PC], R[SP]], [to, stack], 'Soft Focus continuation');
}

function select(type, mode, soft, second, extra, used) {
  R.fill(0);
  R[SP] = sp;
  R[3] = used;
  st32(sp + 8, input);
  st32(sp + 12, queue);
  dbgWrite(input, Buffer.alloc(104));
  st16(input, type);
  st16(input + 2, 1);
  st16(input + 6, mode);
  st16(input + 10, soft);
  st16(input + 24, second);
  st16(input + 28, extra);
  const expected = Buffer.alloc(88, 0x55);
  dbgWrite(queue, expected);
  const enabled = mode === 69 || soft === 1 || (type === 3 && second !== 0 && (second === 69 || extra === 1));
  if (enabled && used < 4) {
    expected[52 + used * 8] = 3;
    expected.writeUInt32LE(0x7e4024d0, 56 + used * 8);
  }
  // Between the two logging calls. Stop before the next effect.
  step(0x7e40b6fd, 0x7e40b823);
  assert.deepEqual(Buffer.from(dbgRead(queue, expected.length)), expected, 'Soft Focus queue');
  assert.equal(R[7] | 0, enabled ? used < 4 ? 1 : -1 : 0, 'queue result');
}

function dispatch() {
  for (let mode = 0; mode < 256; mode++) {
    for (const flag of [0, 1, 2]) {
      select(2, mode, flag, 69, 1, 0);
      select(3, 3, 0, mode, flag, 3);
    }
  }
  select(2, 69, 0, 0, 0, 4);
  select(3, 69, 0, 3, 0, 2);
  select(2, 325, 0, 0, 0, 1);
}

function passFour() {
  // The dispatcher gets the input through queue +8. Enter its search
  // after the logging calls, with passes 1–3 complete and 4 pending.
  R.fill(0);
  R[SP] = sp;
  R[6] = queue;
  st32(queue + 8, input);
  st32(queue + 12, 0x7ffff);
  step(0x7e4024f4, 0x7e4095c5, sp - 28);
  assert.deepEqual([R[7], ld32(R[SP] + 4), ld32(R[SP] + 8)], [0x7e556edc, queue, input]);
  // The logger can clobber d0. The first load must replace the
  // terminator before the dispatcher tests the list.
  R[0] = 0xffffffff;
  step(0x7e4095e9, 0x7e40960d, sp - 28);
  assert.deepEqual([R[2], R[4], R[5], R[6], R[7]], [0x7ffff, input, queue, 0x7e402889, 0x7e556f00],
    'Soft Focus continuation');
  step(0x7e40960d, 0x7e402889, sp - 28);
}

function weights() {
  R.fill(0);
  R[SP] = sp;
  R[6] = job;
  st32(sp + 16, input);
  const expected = Buffer.alloc(64, 0x55);
  dbgWrite(job, expected);
  step(0x7e402924, 0x7e402936);
  expected.writeUInt16LE(150, 32);
  expected.writeUInt16LE(106, 34);
  assert.deepEqual(Buffer.from(dbgRead(job, 64)), expected, 'Soft Focus weights');
}

function exercise(file) {
  load(file);
  dispatch();
  passFour();
  weights();
  for (const [address, check, reason] of [[0x7e40b810, dispatch, /Soft Focus queue/],
    [0x7e556f08, passFour, /Soft Focus continuation/], [0x7e214718, weights, /Soft Focus weights/]]) {
    const saved = ld32(address);
    try {
      st32(address, address === 0x7e214718 ? saved ^ 256 : 0x7e4029ac);
      assert.throws(check, reason);
    } finally {
      st32(address, saved);
    }
    check();
  }
}

test('E108: stock Soft Focus switches, pass-four dispatch and complementary weights', () => exercise(stock));
if (image) test('E108: film tables preserve the native Soft Focus path', () => exercise(image));
