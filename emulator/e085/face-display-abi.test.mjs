// Start at each real call and stop at the first instruction after
// the displaced moves. Poison volatile registers at both services.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { R, S, PC, SP } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const ops = process.env.E085_FACE_DISPLAY;
const getter = 0x6e630d6b, composite = 0x6e8cdb00, stack = 0x40000;

function stop(...sites) {
  setBreakpoints(sites);
  assert.equal(run(S.limit), RUN_BP, `display hook ${R[PC].toString(16)}: ${JSON.stringify(S.fault)}`);
  return R[PC];
}

function check(site, end, id, mode) {
  dbgWrite(stack - 128, Buffer.alloc(128, 0xa5));
  R.fill(0);
  R.set([id, 45, 123, 234, 345, 456, 567, 678]);
  R[SP] = stack;
  R[PC] = site;
  S.fault = null;
  S.insns = 0;
  S.limit = 300;
  // The eight-byte frame saves d2 only. An extra d3 save corrupts the
  // outgoing call slot, which the nested call then overwrites.
  assert.equal(stop(0x6e87a949, end), 0x6e87a949);
  assert.equal(R[SP], stack - 8);
  const frame = Buffer.from(dbgRead(R[SP], 12));
  assert.deepEqual([0, 4, 8].map(i => frame.readUInt32LE(i)), [0xa5a5a5a5, 123, site + 7]);
  if (id === 358) {
    assert.equal(stop(getter, composite, end), getter);
    assert.deepEqual([R[0], R[1], R[4], R[SP]], [0xc021, 0, 0, stack - 20]);
    R[0] = mode;
    R[1] = R[4] = R[5] = 999;
    assert.equal(stop(0x6e87a960, end), 0x6e87a960);
    assert.deepEqual([R[2], R[3], R[SP]], [id, 234, stack - 8]);
  }
  const off = id === 358 && mode === 1;
  if (!off) {
    assert.equal(stop(getter, composite, end), composite);
    assert.deepEqual([R[0], R[SP]], [id, stack - 96]);
    R[0] = R[1] = R[5] = 888;
    R[4] = 0x60609ea0;
    assert.equal(stop(0x6e87a974, end), 0x6e87a974);
    assert.deepEqual([R[2], R[3], R[6], R[7], R[SP]], [id, 234, 567, 678, stack - 8]);
  }
  assert.equal(stop(end), end);
  const ptr = off ? 0x6ea14dd8 : 0x60609ea0;
  assert.deepEqual([R[0], R[1], R[4]], [id, ptr, ptr]);
  assert.deepEqual([R[SP], R[2], R[3], R[6], R[7]], [stack, 123, 234, 567, 678]);
}

if (ops) test('E085: Face Priority display redirects only the two MF lookups', () => {
  initMemory(16 << 20);
  resetInterp();
  addRegion({ base: 0, size: 1 << 20, off: DRAM_OFF, kind: K_RAM, name: 'stack' });
  addRegion({ base: 0x6e600000, size: 14 << 20, off: DRAM_OFF + (1 << 20), kind: K_RAM, name: 'MAIN' });
  for (const edit of JSON.parse(readFileSync(ops))) {
    dbgWrite(0x6e601420 + Number(edit.offset), Buffer.from(edit.new, 'hex'));
  }
  dbgWrite(getter, Buffer.from([0xdf, 0xc0, 12]));
  dbgWrite(composite, Buffer.from([0xdf, 0xf0, 88]));
  for (const [site, end] of [[0x6e8cd83b, 0x6e8cd842], [0x6e8cda82, 0x6e8cda8b]]) {
    for (const id of [35, 357, 358, 359, 571]) {
      for (const mode of [0, 1, 2, 3, 255]) check(site, end, id, mode);
    }
  }
});
