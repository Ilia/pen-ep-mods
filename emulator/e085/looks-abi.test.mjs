// Run the linked E085 loader. Only the three file RPCs are supplied here.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { R, S, PC, SP, MDR, A0, D0 } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st16, st32, ld8, ld32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const entry = 0x6ea77000, back = 0x6e89af70, state = 0x6ea78810, stack = 0x3f000;
const open = 0x6e7b7518, read = 0x6e7b75d8, close = 0x6e7b7540, dir = 0xaff8a974;
const plain = [67, 68, 66, 65, 64, 69];
const curves = [0x6e948c64, 0x6e948a64, 0x6e948e64, 0x6e949064, 0x6ea7f200, 0x6e949264];
const code = process.env.E085_SD;
const table = 0x6ea78a10;
const bytes = (a, n) => Buffer.from(dbgRead(a, n));

function reset(separateSettings = false) {
  initMemory(12 << 20);
  resetInterp();
  const pages = [0, 0x60500000, 0x60600000, 0x6e800000, 0x6e900000, 0x6ea00000, 0xaff00000];
  for (const [i, base] of pages.entries()) {
    const page = { base, size: 0x100000, kind: K_RAM, off: DRAM_OFF + i * 0x100000, name: 'loader' };
    addRegion(page);
    if (i >= 3 && i <= 5) {
      const off = separateSettings && i === 5 ? DRAM_OFF + 0x700000 : page.off;
      addRegion({ ...page, base: base + 0x40000000, off });
    }
  }
  dbgWrite(entry, readFileSync(code));
  dbgWrite(table, Buffer.alloc(24, 128));
  if (separateSettings) dbgWrite(table + 0x40000000, Buffer.alloc(24, 128));
  st32(state, 0);
  for (const a of curves) dbgWrite(a, Buffer.alloc(512, 0xa5));
  for (let i = 0; i < 6; i++) st32(0x6ea7f728 + 4 * i, i === 5 ? 0x6ea7f9c0 : 0);
}

function english() {
  for (let i = 0; i < 6; i++) {
    st32(dir + plain[i] * 4, 0xaff70000 + [0xd2fc, 0xd30c, 0xd2da, 0xd2c4, 0xd2ac, 0xd322][i]);
    st32(dir + (597 + i) * 4, 0xaff80000 + [0x29b4, 0x29d0, 0x29f2, 0x2a20, 0x2a42, 0x2a66][i]);
  }
}

function rpc(pc, index, data, closeError) {
  if (pc === open) {
    assert.equal(bytes(R[A0], 18).toString(), `C:\\LOOKS\\ART${index + 1}.LUT\0`);
    assert.equal(R[A0 + 1], 0x6e9735b8);
    R[A0] = data ? 0x2300 + index : 0;
    return 16;
  }
  if (pc === read) {
    assert.deepEqual([R[A0] >>> 0, R[A0 + 1], R[D0], R[D0 + 1]], [0xaea78400, 0x2300 + index, 1, 1025]);
    dbgWrite(R[A0] >>> 0, data.subarray(0, 1025));
    R[D0] = Math.min(1025, data.length);
    return 24;
  }
  assert.equal(R[A0], 0x2300 + index);
  R[D0] = index === closeError ? 1 : 0;
  return 12;
}

function invoke(files, mounted = 1, closeError = -1) {
  st16(0x6059c92c, mounted);
  st32(0x60605e70, 0x1324);
  st32(stack + 8, 99);
  st32(stack + 12, 0xabcdef);
  R.fill(0);
  R[PC] = entry;
  R[SP] = stack;
  const saved = [0x12, 0x23, 0x34, 0x45];
  for (const [i, r] of [2, 3, 6, 7].entries()) R[r] = saved[i];
  S.insns = 0;
  S.limit = 500000;
  S.fault = null;
  setBreakpoints([back, open, read, close]);
  const calls = [];
  let index = -1;
  for (;;) {
    assert.equal(run(S.limit), RUN_BP, `${R[PC].toString(16)} ${JSON.stringify(S.fault)}`);
    const pc = R[PC];
    if (pc === back) break;
    if (pc === open) index++;
    calls.push(pc);
    assert.ok(calls.length <= 18);
    const size = rpc(pc, index, files[index], closeError);
    R[SP] += size;
    R[PC] = R[MDR];
  }
  assert.deepEqual([R[SP], ld32(stack + 8), ld32(stack + 12), R[D0]], [stack, 0, 0xabcdef, 0x1324]);
  assert.deepEqual([R[2], R[3], R[6], R[7]], saved);
  assert.deepEqual(calls, files.flatMap(data => data ? [open, read, close] : [open]));
}

function look(i, flags = 63) {
  const b = Buffer.alloc(722);
  b.write('LUT1');
  b.writeUInt16LE(flags, 6);
  for (let j = 0; j < 256; j++) b.writeUInt16LE(j * 3 + i, 16 + 2 * j);
  for (let j = 0; j < 12; j++) b.writeInt16LE(j - 6 + i, 528 + 2 * j);
  for (let j = 0; j < 9; j++) b.writeInt16LE(30 + i + j, 552 + 2 * j);
  b.writeUInt16LE(64 + i, 570);
  b.writeUInt16LE(1023 - i, 572);
  for (let j = 0; j < 64; j++) b.writeUInt16LE(1024 - j * (i + 1), 574 + j * 2);
  b.set([128, 128, 128], 702);
  b.write(`Card ${i + 1}`, 706);
  return b;
}

if (code) test('E085 LUT1: six slots, ABI, delayed mount, names and one run per reset', () => {
  reset();
  invoke([], 0);
  assert.equal(ld8(state), 0);
  const files = curves.map((_, i) => look(i));
  files[2].fill(90, 713);
  invoke(files);
  assert.deepEqual([...bytes(state, 3)], [1, 63, 63]);
  assert.equal(ld32(dir + 4 * 67), 0);
  english();
  invoke([]);
  for (const [i, data] of files.entries()) {
    assert.deepEqual(bytes(curves[i], 512), data.subarray(16, 528));
    const wheel = [1, 0, 2, 3, -1, 4][i];
    if (wheel >= 0) {
      assert.deepEqual(bytes(0x6e950bc2 + wheel * 24, 24), data.subarray(528, 552));
      assert.equal(ld32(0x6e950d30 + wheel * 4), 0x01000100);
    }
    assert.equal(ld32(0x6ea7f728 + 4 * i), 0x6ea7f740 + i * 128);
    assert.deepEqual(bytes(0x6ea7f740 + i * 128, 128), data.subarray(574, 702));
    assert.equal(bytes(0x6e87a780 + i * 16, 7).toString(), `Card ${i + 1}\0`);
    assert.deepEqual(bytes(0x6e87a787 + i * 16, 9), Buffer.alloc(9));
    const icon = ['03F', '041', '042', '043', '044', '045'][i];
    assert.equal(bytes(ld32(dir + 4 * plain[i]), 14).toString('utf16le'), `Card ${i + 1}\0`);
    assert.equal(bytes(ld32(dir + 4 * (597 + i)), 26).toString('utf16le'), `@A${icon}@Card ${i + 1}\0`);
  }
  assert.deepEqual(bytes(0x6e9506fa, 18), files[0].subarray(552, 570));
  assert.deepEqual(bytes(0x6e95056c, 4), files[2].subarray(570, 574));
  assert.deepEqual(bytes(0x6e950570, 4), files[5].subarray(570, 574));
});

function damaged() {
  const cases = [];
  for (const [i, end] of [552, 570, 574, 702, 705, 722].entries())
    cases.push(look(0, 1 << i).subarray(0, end - 1));
  cases.push(look(0, 0).subarray(0, 527), Buffer.concat([look(0), Buffer.alloc(303)]));
  for (const [at, values] of [[0, [0]], [2, [0]], [6, [64, 256]], [526, [0, 1024]],
    [550, [-129, 128]], [568, [-1025, 1024]], [572, [63, 1024]], [700, [-1, 1025]]]) {
    for (const v of values) {
      const data = look(0);
      data.writeUInt16LE(v & 0xffff, at);
      cases.push(data);
    }
  }
  const dip = look(0);
  dip.writeUInt16LE(dip.readUInt16LE(524) - 1, 526);
  cases.push(dip);
  for (const [at, values] of [[702, [-5, 5]], [703, [-6, 5]], [704, [-3, 2]], [706, [0, 31, 127]]]) {
    for (const v of values) {
      const data = look(0);
      data[at] = v;
      cases.push(data);
    }
  }
  cases.push(look(0).fill(65, 706));
  return cases;
}

if (code) test('E085 LUT1: missing, damaged and failed-close slots retain all built-in data', () => {
  for (const bad of damaged()) {
    reset();
    english();
    const ranges = [[table, 12], [table + 16, 4], [0x6e87a780, 48], [0x6e9506fa, 36], [0x6e950bc2, 72], [0x6e950d30, 12],
      [0x6e95056c, 4], [0x6ea7f728, 12], [0x6ea7f740, 384], [dir + 67 * 4, 8], [dir + 597 * 4, 12]];
    const before = ranges.map(([a, n]) => bytes(a, n));
    invoke([bad, null, look(2), look(3), bad, look(5)], 1, 2);
    assert.deepEqual([...bytes(state, 3)], [1, 40, 40]);
    assert.deepEqual(ranges.map(([a, n]) => bytes(a, n)), before);
    for (const i of [0, 1, 2, 4]) assert.deepEqual(bytes(curves[i], 512), Buffer.alloc(512, 0xa5));
    for (const i of [3, 5]) assert.deepEqual(bytes(curves[i], 512), look(i).subarray(16, 528));
  }
});

if (code) test('E085 LUT1: minimum, maximum, neutral defaults and translated pointers', () => {
  reset();
  english();
  st32(dir + 69 * 4, 1);
  st32(dir + 598 * 4, 2);
  const full = Buffer.concat([look(1), Buffer.alloc(302)]);
  full.set([252, 251, 254], 702);
  full.fill(65, 706, 721);
  full[721] = 0;
  for (const [at, v] of [[526, 1023], [528, -128], [550, 127], [552, -1024], [568, 1023], [700, 0]])
    full.writeInt16LE(v, at);
  const short = look(0, 0).subarray(0, 528);
  short.writeUInt16LE(0, 18);
  const upper = Buffer.from(full);
  upper.set([4, 4, 1], 702);
  invoke([short, full, short, upper, short, full]);
  assert.deepEqual([...bytes(state, 3)], [1, 63, 42]);
  assert.equal(ld32(dir + 69 * 4), 1);
  assert.equal(ld32(dir + 602 * 4) >>> 0, 0xaff82a66);
  assert.equal(ld32(dir + 68 * 4) >>> 0, 0xaff7d30c);
  assert.equal(ld32(dir + 598 * 4), 2);
  assert.deepEqual(bytes(0x6e950bda, 24), Buffer.alloc(24));
  assert.deepEqual(bytes(0x6e9506fa, 18), Buffer.from('000100000000000000010000000000000001', 'hex'));
  assert.equal(ld32(0x6e95056c), 0x01000100);
  assert.equal(ld32(0x6ea7f728), 0);
  reset();
  invoke(Array(6).fill(short));
  assert.deepEqual([...bytes(state, 3)], [1, 63, 0]);
  assert.deepEqual(bytes(0x6ea7f9c0, 128), Buffer.from('0004'.repeat(64), 'hex'));
  reset();
  invoke([552, 570, 574, 702, 705, 722].map((n, i) => look(i, 1 << i).subarray(0, n)));
  assert.deepEqual([...bytes(state, 3)], [1, 63, 32]);
  assert.equal(ld32(0x6ea7f734), 0x6ea7f8c0);
  assert.equal(ld32(0x6ea7f738), 0);
});

if (code && process.env.E085_SETTINGS === '1') test('E085 LUT1: only valid flagged slots change the three settings', () => {
  // Map the two aliases to separate storage to detect a missing write.
  reset(true);
  const files = curves.map((_, i) => look(i, i === 1 ? 32 : 16));
  const rows = [[-4, -5, -2], [1, 1, 1], [4, 4, 1], [2, 128, -1], [-3, 2, 0], [128, -3, 128]];
  for (const [i, f] of files.entries()) f.set([...rows[i], 77], 702);
  files[0] = files[0].subarray(0, 705);
  files[2] = files[2].subarray(0, 704);
  invoke(files, 1, 4);
  assert.deepEqual([...bytes(state, 3)], [1, 43, 2]);
  assert.deepEqual(bytes(table, 24), Buffer.from([
    252, 251, 254, 128, 128, 128, 128, 128, 128, 128, 128, 128,
    2, 128, 255, 128, 128, 128, 128, 128, 128, 253, 128, 128,
  ]));
  assert.deepEqual(bytes(table + 0x40000000, 24), bytes(table, 24));
});
