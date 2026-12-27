// Use the actual E085 string getter, language selector and 34 resource
// directories. The second header word locates the following font data.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { callBytes } from './frames.mjs';
import { R, S, PC, SP } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st8, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const probe = process.env.E085_MENU_OPS;
const getter = 0x6efe8caf, base = 0x6e601420, stub = 0x20000, stack = 0x40000;
const resource = 0xaff7d000, table = 0x60351790;
const decoded = 'build/OLY_E_085_1600_0000_0000';

function init() {
  initMemory(8 << 20);
  resetInterp();
  for (const [i, address] of [0, 0x60300000, 0x6ea00000, 0x6ef00000, 0xaff00000].entries()) {
    const page = { base: address, size: 0x100000, kind: K_RAM, off: DRAM_OFF + 0x100000 * i, name: 'text' };
    addRegion(page);
    if (address === 0x6ea00000) addRegion({ ...page, base: 0xaea00000 });
  }
  const main = readFileSync(`${decoded}/b0.bin`);
  const ops = JSON.parse(readFileSync(probe));
  dbgWrite(getter, main.subarray(getter - base, 0x6efe8cee - base));
  for (const address of [0x6efe8cb7, 0x6ea71700, 0x6ea75e00]) {
    const edit = ops.find(op => op.at === address);
    const offset = address - base;
    assert.equal(main.subarray(offset, offset + edit.new.length / 2).toString('hex'), edit.old);
    dbgWrite(address, Buffer.from(edit.new, 'hex'));
  }
  dbgWrite(stub, Buffer.from(callBytes(stub, getter, 0x80, 8)));
  setBreakpoints([stub + 7]);
}

function lookup(id) {
  R[PC] = stub;
  R[SP] = stack;
  R[0] = id;
  R[2] = 123;
  S.insns = 0;
  S.limit = 200;
  S.fault = null;
  assert.equal(run(S.limit), RUN_BP);
  assert.equal(R[SP], stack);
  assert.equal(R[2], 123);
  return R[4] >>> 0;
}

if (probe) test('E085 menu text: preserve all 1,341 lookups in each of the 34 stock directories', () => {
  init();
  const block = readFileSync(`${decoded}/b1.bin`);
  for (let i = 1; i <= 34; i++) {
    const start = block.readUInt32LE(i * 16) - 0x42700020;
    const data = block.subarray(start, start + block.readUInt32LE(i * 16 + 4));
    const dir = data.readUInt32LE(0);
    assert.equal(data.readUInt32LE(4) - dir, 1341 * 4);
    dbgWrite(resource, data);
    st32(table, dir);
    st8(0x6034e130, 0);
    for (let id = 0; id < 1341; id++) {
      assert.equal(lookup(id), data.readUInt32LE(dir - resource + 4 * id), `language ${i}, id ${id}`);
    }
    assert.deepEqual(Buffer.from(dbgRead(resource, data.length)), data);
  }
});

if (probe) test('E085 menu text: only 1341–1355 use private labels, in either selector bank', () => {
  init();
  const labels = ['BATTERY %', 'FOCUS METER', 'FILM NAME', 'PEAKING', 'PEAKING LVL', 'ZEBRA',
    'Red', 'Yellow', 'White', 'Show battery percentage.', 'Show relative contrast in MF.',
    'Show the active film name.', 'Mark edges in MF.', 'Set edge sensitivity.', 'Mark bright highlights.'];
  for (const bank of [0, 1]) {
    const dir = resource + bank * 0x2000;
    st32(table + 4 * bank, dir);
    st8(0x6034e130, bank);
    for (const id of [1340, 1356]) {
      st32(dir + 4 * id, dir + id);
      assert.equal(lookup(id), dir + id);
    }
    for (const [i, name] of labels.entries()) {
      const addr = lookup(1341 + i + bank * 65536);
      assert.equal(addr, 0xaea75e00 + i * 64);
      const expected = Buffer.alloc(64);
      expected.write(name, 'utf16le');
      assert.deepEqual(Buffer.from(dbgRead(addr, 64)), expected);
    }
  }
});
