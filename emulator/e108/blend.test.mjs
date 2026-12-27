// Exercise the installed call, native complementary weight stores and
// reload of the saved input. The same call handles composite effects.
import assert from 'node:assert/strict';
import test from 'node:test';
import { stock } from './boot.mjs';
import { readBin } from '../../third_party/om-emu/emu/host/boot.mjs';
import { R, PC, SP, S } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, setBreakpoints, run, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st32, st8 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const input = 0x60200000, sp = input + 2048, job = input + 512;
const image = process.env.E108_BLEND_IMAGE;

function check(type, mode, soft, expected) {
  const data = Buffer.alloc(104);
  data.writeUInt16LE(type);
  data.writeUInt16LE(mode, 6);
  data.writeUInt16LE(soft, 10);
  data.writeUInt16LE(69, 24);
  data.writeUInt16LE(1, 28);
  dbgWrite(input, data);
  const output = Buffer.alloc(64, 0x55);
  dbgWrite(job, output);
  st32(sp + 16, input);
  R.fill(0);
  R[SP] = sp;
  R[PC] = 0x7e402924;
  R[6] = job;
  S.insns = 0;
  S.limit = 100;
  S.fault = null;
  // Check the two exits as well as their results. A jump one byte
  // short can execute a stray instruction and still return 150.
  setBreakpoints([0x7e12de16, 0x7e12de18, 0x7e12de19, 0x7e214717, 0x7e214718]);
  assert.equal(run(S.limit), RUN_BP, 'blend exit');
  if (expected === 218) {
    assert.equal(R[PC], 0x7e12de16, 'PRO-MIST return');
    assert.equal(Buffer.from(dbgRead(R[PC], 3)).toString('hex'), 'de0000', 'leaf return');
  } else if (R[PC] === 0x7e12de19) {
    setBreakpoints([0x7e214717, 0x7e214718]);
    assert.equal(run(S.limit), RUN_BP);
  }
  if (expected === 150) assert.equal(R[PC], 0x7e214718, 'native getter entry');
  setBreakpoints([0x7e402938]);
  assert.equal(run(S.limit), RUN_BP, 'blend return');
  assert.deepEqual([R[PC], R[SP], R[4], R[6]], [0x7e402938, sp, input, job]);
  assert.deepEqual(Buffer.from(dbgRead(input, data.length)), data, 'saved input');
  output.writeUInt16LE(expected, 32);
  output.writeUInt16LE(256 - expected, 34);
  assert.deepEqual(Buffer.from(dbgRead(job, output.length)), output, `blend ${type}/${mode}/${soft}`);
}

function exercise(file) {
  const { rom, stock: original } = readBin(file, 'E108');
  assert.equal(original, file === stock);
  initMemory(32 << 20);
  resetInterp();
  addRegion({ base: 0x7e101020, size: rom.length, off: DRAM_OFF, kind: K_RAM, name: 'MAIN' });
  addRegion({ base: input, size: 4096, off: DRAM_OFF + 0x1000000, kind: K_RAM, name: 'jobs' });
  dbgWrite(0x7e101020, rom);
  assert.equal(Buffer.from(dbgRead(0x7e214718, 6)).toString('hex'), '2c9600de0000', 'common getter');
  for (const type of [0, 1, 2, 3, 4, 257, 258]) {
    for (let mode = 0; mode < 256; mode++) {
      const film = !original && (type === 1 || type === 2) && mode === 69;
      for (const flag of [0, 1, 2]) check(type, mode, flag, film ? 218 : 150);
    }
    check(type, 325, 1, 150);
  }
  if (!original) {
    // Change the type and mode tests and the weight independently.
    for (const [at, bad, type] of [[0x7e12de05, 3, 1], [0x7e12de09, 3, 2],
      [0x7e12de10, 70, 1], [0x7e12de14, 150, 2]]) {
      try {
        st8(at, bad);
        assert.throws(() => check(type, 69, 0, 218),
          bad === 150 ? /blend 2\/69\/0/ : /PRO-MIST return/);
        if (bad === 150) {
          assert.equal(Buffer.from(dbgRead(0x7e12de13, 3)).toString('hex'), '2c9600', 'damaged weight');
        }
      } finally {
        st8(at, rom[at - 0x7e101020]);
      }
      check(type, 69, 0, 218);
    }
  }
}

test('E108: stock Soft Focus weights for single and composite inputs', () => exercise(stock));
if (image) test('E108: only single ART 2 live and still inputs use PRO-MIST weights', () => exercise(image));
