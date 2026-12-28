// Exercise invalid inputs and the MN10300 calling convention independently
// of the slower booted checks. Only the services at the breakpoints are mocked.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { R, S, PC, SP, MDR, A0, D0 } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st8, st16, st32, ld8, ld32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const stack = 0x3f000, ret = 0x30100;
const ctor = 0x6ea6d400, fn = ctor + 0x23, paired = ctor + 0x8d;
const setter = 0x6e630db8, hook = 0x6e85bef9, enable = 0x6e85beee, stock = 0x6f060562;
const loader = 0x6ea6d800, back = 0x6e89af70, open = 0x6e7b7518, read = 0x6e7b75d8, close = 0x6e7b7540;
const mount = 0x6059c92c, mark = 0x30600, slot = 0x6e948a64;

function load(address, path) {
  initMemory(10 << 20);
  resetInterp();
  const pages = [0, 0x60500000, 0x60600000, 0x60700000, 0x6e600000, 0x6e700000, 0x6e800000, 0x6e900000, 0x6ea00000, 0x6f000000];
  for (const [i, base] of pages.entries()) {
    addRegion({ base, size: 0x100000, kind: K_RAM, off: DRAM_OFF + i * 0x100000, name: 'probe' });
  }
  dbgWrite(address, readFileSync(path));
}

function invoke(entry, arg, target, services) {
  R.fill(0);
  R[PC] = entry;
  R[SP] = stack;
  R[MDR] = ret;
  R[D0] = arg;
  // MOV_TASK calls the wait wrapper with a 12-byte frame (ret [],12).
  // The constructor and the event callback use an unadjusted stack.
  const returnSlot = entry === loader ? stack + 12 : stack;
  st32(returnSlot, ret);
  S.insns = 0;
  S.limit = 20000;
  S.fault = null;
  setBreakpoints([target, ...services.keys()]);
  const calls = [];
  for (let i = 0; i < 5; i++) {
    assert.equal(run(S.limit), RUN_BP, JSON.stringify(S.fault));
    const pc = R[PC];
    if (pc === target) break;
    calls.push(pc);
    R[SP] += services.get(pc)(calls.length);
    R[PC] = R[MDR];
  }
  assert.deepEqual([R[PC], R[SP], ld32(returnSlot)], [target, stack, ret]);
  return calls;
}

if (process.env.E085_FN) test('E085 Fn: preserve constructor return and translate only a paired release', () => {
  load(ctor, process.env.E085_FN);
  const services = new Map([
    [hook, () => { assert.equal(R[A0], fn); return 0; }],
    [enable, () => 0],
    [setter, n => {
      assert.deepEqual([R[D0], R[D0 + 1], R[A0], R[A0 + 1]], [n === 1 ? 0x3162 : 0x92b2, 0, 0, 169]);
      return 16;
    }],
  ]);
  assert.deepEqual(invoke(ctor, 0, stock, services), [hook, enable]);
  assert.equal(R[MDR], ret);
  function key(group, input, expected = input, flag = 0) {
    st8(0x607147a8, group);
    assert.deepEqual(invoke(fn, input, ret, services), flag ? [setter, setter] : []);
    assert.deepEqual([R[D0], ld8(paired)], [expected, flag]);
  }
  for (const group of [1, 3, 4, 6]) {
    key(group, 0x0200000b);
    key(group, 0x0201000b);
  }
  for (const code of [0x02000008, 0x0201000b, 0x02000089]) key(2, code);
  key(2, 0x0200000b, 0x02000004, 1);
  key(4, 0x0201000b, 0x02010004);
  key(4, 0x0201000b);
});

function checkCurve({ mounted = 1, seen = 0, fp = 0x1234, size = 528, bad, valid, flags = 0, magic = 'LUT1', rc = 0, last = 1023 }) {
  const data = Buffer.alloc(529);
  data.write(magic);
  data.writeUInt16LE(flags, 6);
  for (let i = 0; i < 256; i++) data.writeUInt16LE(i * 4, 16 + i * 2);
  data.writeUInt16LE(last, 526);
  if (bad !== undefined) data.writeUInt16LE(0, 16 + bad * 2);
  const expected = Buffer.alloc(516, 0xa5);
  dbgWrite(slot - 2, expected);
  st16(mount, mounted);
  st32(mark, seen);
  st32(0x60605e70, 1000);
  st32(stack + 8, 0xffffffff);
  const calls = invoke(loader, 0, back, new Map([
    [open, () => {
      assert.equal(Buffer.from(dbgRead(R[A0], 18)).toString(), 'C:\\LOOKS\\ART2.LUT\0');
      assert.equal(R[A0 + 1], 0x6e9735b8);
      R[A0] = fp;
      return 16;
    }],
    [read, () => {
      assert.deepEqual([R[A0], R[D0], R[D0 + 1], R[A0 + 1]], [0x31000, 1, 529, fp]);
      dbgWrite(R[A0], data.subarray(0, size));
      R[D0] = size;
      return 24;
    }],
    [close, () => { assert.equal(R[A0], fp); R[D0] = rc; return 12; }],
  ]));
  assert.deepEqual(calls, !mounted || seen ? [] : fp ? [open, read, close] : [open]);
  assert.deepEqual([R[D0], ld32(stack + 8), ld32(mark)], [1000, 0, seen || mounted]);
  if (valid) data.copy(expected, 2, 16, 528);
  assert.ok(expected.equals(dbgRead(slot - 2, 516)), 'curve and guards');
}

if (process.env.E085_CURVE) test('E085 curve: accept equal samples, reject malformed files before any write', () => {
  load(loader, process.env.E085_CURVE);
  for (const input of [{ valid: true }, { mounted: 0 }, { seen: 1 }, { fp: 0 }, { rc: -1 }, { size: 527 },
    { size: 529 }, { magic: 'LUT0' }, { flags: 32 }, { bad: 1, valid: true }, { bad: 2 }, { bad: 255 }, { last: 1024 }]) {
    checkCurve(input);
  }
});
