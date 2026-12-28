// Call the E085 info hooks with their stock frames. The parameter service
// is a breakpoint here; the booted replay uses the actual settings banks.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { callBytes } from './frames.mjs';
import { R, S, PC, SP } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, ld32, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const binary = process.env.E085_ROWS;
const get = 0x6ea71000, set = get + 0x50, link = get + 0xa0;
const stub = 0x20000, stack = 0x40000, end = stub + 7;
const read = 0x6e630d6b, write = 0x6e630db8, loop = 0x6e8fa685;
const getBack = 0x6e85e1dd, setBack = 0x6e85e230;
const limits = [2, 2, 2, 4, 3, 4];
const heads = 0x60610b74, nodes = 0x6ea75b00;

function init() {
  initMemory(8 << 20);
  resetInterp();
  for (const [i, base] of [0, 0x60600000, 0x6e600000, 0x6e800000, 0x6ea00000].entries()) {
    addRegion({ base, size: 0x100000, kind: K_RAM, off: DRAM_OFF + 0x100000 * i, name: 'rows' });
  }
  dbgWrite(get, readFileSync(binary));
  dbgWrite(read, Buffer.from([0xdf, 0xc0, 12]));
  dbgWrite(write, Buffer.from([0xdf, 0xe0, 16]));
}

function step(stops) {
  setBreakpoints(stops);
  assert.equal(run(S.limit), RUN_BP, `row instruction ${R[PC].toString(16)}: ${JSON.stringify(S.fault)}`);
  return R[PC];
}

function invoke(entry, id, value) {
  const frame = entry === get ? [0xc0, 16] : entry === set ? [0xe0, 20] : [0xb0, 12];
  dbgWrite(stub, Buffer.from(callBytes(stub, entry, ...frame)));
  R.fill(0);
  R.set([id, value, 123, 234, 345, 456, 567, 678]);
  R[SP] = stack;
  R[PC] = stub;
  S.insns = 0;
  S.limit = 2000;
  S.fault = null;
  st32(stack - frame[1] + 4, 0x12345678);
  // A short jump into zero-filled test RAM can run through to the
  // breakpoint. In MAIN those bytes are the preceding MOV's operand.
  const beforeLoop = Array.from({ length: 6 }, (_, i) => loop - 1 - i);
  return step([end, getBack, setBack, read, write, loop, ...beforeLoop]);
}

function returned() {
  assert.deepEqual([R[PC], R[SP], R[2], R[3], R[6], R[7]], [end, stack, 123, 234, 567, 678]);
}

if (binary) test('E085 row store: private words, value limits and rejected writes', () => {
  init();
  for (const [i, count] of limits.entries()) {
    for (const value of [0, 1, 2, 3, 4, -1, 256, 0x10001]) {
      const valid = value >= 0 && value < count;
      const args = [0x85d4, 10728 + i, 0];
      assert.equal(invoke(get, 7040 + i, 987), read);
      assert.deepEqual([R[0], R[1], R[4], R[SP]], [...args, stack - 28]);
      R[0] = value;
      assert.equal(step([end]), end);
      returned();
      assert.equal(R[0], valid ? value : 0);
      assert.equal(invoke(set, 7040 + i, value), valid ? write : end);
      if (valid) {
        assert.deepEqual([R[0], R[1], R[4], R[5], R[SP]], [...args, value, stack - 36]);
        assert.equal(step([end]), end);
      }
      returned();
    }
  }
});

if (binary) test('E085 row store: other info IDs resume both original prologues', () => {
  init();
  for (const id of [0, 8, 413, 580, 6000, 7039, 7046, 65535, 0x10008]) {
    assert.equal(invoke(get, id, 987), getBack);
    assert.deepEqual([R[0], R[3], R[SP], ld32(R[SP] + 4)], [0, id & 65535, stack - 16, 0]);
    assert.equal(invoke(set, id, 987), setBack);
    assert.deepEqual([R[0], R[1], R[2], R[6], R[SP], ld32(R[SP] + 4)], [0, 987, id & 65535, 987, stack - 20, 0]);
  }
});

if (binary) test('E085 row store: link after all 402 records and retain every stock chain', () => {
  init();
  const original = Array.from({ length: 128 }, (_, i) => 0x60610d74 + 8 * i);
  original.forEach((p, i) => st32(heads + 4 * i, p));
  const guard = Buffer.alloc(56, 0xa5);
  dbgWrite(nodes - 4, guard);
  assert.equal(invoke(link, 0, 401), loop);
  assert.deepEqual([R[1], R[6], R[7]], [401, 567, 678]);
  assert.deepEqual(Buffer.from(dbgRead(nodes - 4, 56)), guard);
  assert.equal(invoke(link, 0, 402), end);
  returned();
  for (const [i, old] of original.entries()) {
    const addr = ld32(heads + 4 * i);
    if (i >= limits.length) {
      assert.equal(addr, old);
      continue;
    }
    assert.equal(addr, nodes + 8 * i);
    assert.equal(ld32(addr + 4), old);
    const record = ld32(addr);
    assert.deepEqual([ld32(record), ld32(record + 8), ld32(record + 12), ld32(record + 16)],
      [128 * 65536 + 7040 + i, 0, 65536 + limits[i], 256]);
    assert.deepEqual([...dbgRead(ld32(record + 4), limits[i])], [0, 1, 2, 3].slice(0, limits[i]));
  }
  for (const at of [nodes - 4, nodes + 48]) assert.equal(ld32(at) >>> 0, 0xa5a5a5a5);
});
