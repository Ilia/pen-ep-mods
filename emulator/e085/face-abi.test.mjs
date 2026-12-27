// Exercise the linked E085 stubs with the two different native call
// conventions. Keep rule 79 and its 4013 lookup in the execution path.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { callBytes } from './frames.mjs';
import { R, S, PC, SP } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const stub = process.env.E085_FACE_STUB;
const caller = 0x20000, stack = 0x40000, fd = 0x6e87a900, rule = fd + 35;
const getter = 0x6e630d6b, info = 0x6e85e1d8;

function init() {
  initMemory(16 << 20);
  resetInterp();
  addRegion({ base: 0, size: 1 << 20, off: DRAM_OFF, kind: K_RAM, name: 'caller' });
  addRegion({ base: 0x6e600000, size: 14 << 20, off: DRAM_OFF + (1 << 20), kind: K_RAM, name: 'MAIN' });
  const main = readFileSync(new URL('../../build/OLY_E_085_1600_0000_0000/b0.bin', import.meta.url));
  dbgWrite(0x6e601420, main);
  dbgWrite(fd, readFileSync(stub));
  dbgWrite(getter, Buffer.from([0xdf, 0xc0, 12]));
  dbgWrite(info, Buffer.from([0xdf, 0xc0, 16]));
}

function stop(...sites) {
  setBreakpoints(sites);
  assert.equal(run(S.limit), RUN_BP, `face hook ${R[PC].toString(16)}: ${JSON.stringify(S.fault)}`);
  return R[PC];
}

function invoke(entry, mode, value) {
  const grey = entry === rule;
  const bytes = grey ? [0xf0, 0xf0] : callBytes(caller, fd, 0xc0, 12);
  const done = caller + bytes.length;
  dbgWrite(caller, Buffer.from(bytes));
  R.fill(0);
  R.set([grey ? 57 : 0x9121, grey ? 111 : 0, 123, 234, grey ? rule : 0, 456, 567, 678]);
  R[PC] = caller;
  R[SP] = stack;
  S.fault = null;
  S.insns = 0;
  S.limit = 500;
  assert.equal(stop(getter, info, done), getter);
  assert.deepEqual([R[0], R[1], R[4], R[SP]], [0xc021, 0, 0, stack - (grey ? 16 : 24)]);
  R[0] = mode;
  R[1] = R[4] = R[5] = 999;
  // Run the getter's return instruction before rearming its breakpoint.
  assert.equal(stop(done, fd + 13, rule + 19), grey ? rule + 19 : fd + 13);
  if (mode !== 1) {
    assert.equal(stop(getter, info, done), grey ? info : getter);
    if (grey) assert.deepEqual([R[0], R[SP]], [4013, stack - 32]);
    else assert.deepEqual([R[0], R[1], R[4], R[SP]], [0x9121, 0, 0, stack - 12]);
    R[0] = value;
    R[1] = R[4] = R[5] = 888;
  }
  assert.equal(mode === 1 ? stop(getter, info, done) : stop(done), done);
  assert.deepEqual([R[SP], R[2], R[3], R[6], R[7]], [stack, 123, 234, 567, 678]);
  return R[0];
}

if (stub) test('E085 face hooks preserve the caller, saved values and the stock rule 79 bit', () => {
  init();
  for (const mode of [0, 1, 2, 3, 255]) {
    for (const value of [0, 1, 15, 16, 17, 255]) {
      assert.equal(invoke(fd, mode, value), mode === 1 ? 0 : value);
      assert.equal(invoke(rule, mode, value), Number(mode === 1 || (value & 16) !== 0));
    }
  }
});
