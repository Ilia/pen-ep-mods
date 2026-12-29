// Run the linked popup routines with the native caller's frame. Stop at
// the original MF Assist routines, GUI setter and repaint boundaries.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { R, S, PC, SP } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st8, st16, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const binary = process.env.E085_POPUP;
const show = 0x6ea71200, up = show + 0xd0, down = show + 0xe0, save = show + 0xf0;
const read = 0x6e85e1d8, write = 0x6f0fdbc4, context = 0x6f0a1167, notify = 0x6f0cb77a;
const original = new Map([[up, 0x6f0cb746], [down, 0x6f0cb798], [save, 0x6f0cb7ea]]);
const ends = new Map([[show, 0x6f0cb6c6], [up, 0x6f0cb721], [down, 0x6f0cb728], [save, 0x6f0cb736]]);
const obj = 0x20000, stack = 0x40000;
const toggle = [[0, 191], [1, 198]];
const rows = [
  [3, 26, toggle], [0, 10, toggle], [3, 25, toggle],
  [0, 8, [[0, 191], [1, 1347], [2, 1348], [3, 1349]]],
  [0, 9, [[1, 284], [0, 616], [2, 267]]],
  [3, 30, [[0, 191], [1, 284], [2, 616], [3, 267]]],
];

function init() {
  initMemory(8 << 20);
  resetInterp();
  for (const [i, base] of [0, 0x60300000, 0x6e800000, 0x6ea00000, 0x6f000000, 0x6f100000].entries()) {
    addRegion({ base, size: 0x100000, kind: K_RAM, off: DRAM_OFF + i * 0x100000, name: 'popup' });
  }
  dbgWrite(show, readFileSync(binary));
  for (const [i, [, , choices]] of rows.entries()) {
    const at = i < 3 ? 0x6f1e7050 : 0x6ea75c00 + 128 * (i - 3);
    if (i >= 3) st32(0x6f1e8c28 + 4 * (i - 3), at);
    for (const [j, [value, text]] of choices.entries()) {
      st32(at + j * 24, value);
      st32(at + j * 24 + 8, text);
    }
  }
  // Return from each stub with the stock register mask and frame size.
  for (const [pc, regs, size] of [[context, 0, 4], [notify, 0xb0, 16], [read, 0xc0, 16], [write, 0xe0, 32],
    [original.get(up), 0xb0, 16], [original.get(down), 0xb0, 16], [original.get(save), 0, 4]]) {
    dbgWrite(pc, Buffer.from([0xdf, regs, size]));
  }
}

function cursor(tab, index, id, actualTab = tab) {
  st16(0x603536a0, actualTab);
  st16(0x603536a2, index);
  st16(0x6ea75100 + index * 16, tab);
  st32(0x6ea75104 + index * 16, id);
}

function invoke(entry, saved) {
  R.fill(0);
  R.set([12, 13, 14, 15, obj, 17, 18, 19]);
  R[PC] = entry;
  R[SP] = stack;
  st32(stack + 8, obj);
  st32(stack + 12, obj + 1742);
  S.insns = 0;
  S.limit = 5000;
  S.fault = null;
  const stops = new Set([read, write, context, notify, ...original.values(), ...ends.values()]);
  const calls = [];
  for (;;) {
    setBreakpoints([...stops]);
    assert.equal(run(S.limit), RUN_BP, `${R[PC].toString(16)} ${JSON.stringify(S.fault)}`);
    const pc = R[PC];
    if (pc === ends.get(entry)) break;
    assert.ok(stops.delete(pc));
    if (pc === read) {
      calls.push([read, R[0]]);
      R[0] = saved;
    } else if (pc === write) calls.push([write, R[0], R[1]]);
    else if (pc === context) calls.push([context, R[4], R[5]]);
    else if (pc === notify) calls.push([notify, R[4], R[5], R[2]]);
    else calls.push([pc, R[4]]);
  }
  assert.deepEqual([R[SP], R[2], R[3], R[6], R[7]], [stack, 14, 15, 18, 19]);
  return calls;
}

function checkModel(tab, choices, pick) {
  // Include untouched fields, unused rows and the byte after the object.
  const expected = Buffer.alloc(1749, 0xa5);
  expected[1747] = pick;
  expected.writeUInt16LE(528 + tab, 168);
  expected.writeUInt16LE(choices.length, 174);
  expected.writeUInt16LE(choices.length, 178);
  for (const [i, [, label]] of choices.entries()) {
    const p = 182 + 40 * i;
    expected[p] = i === pick ? 2 : 1;
    expected[p + 1] = 0;
    expected[p + 7] = 2;
    expected.writeUInt16LE(label, p + 8);
  }
  assert.deepEqual(Buffer.from(dbgRead(obj, expected.length)), expected);
}

const repaint = [[notify, obj, obj, obj + 168]];
if (binary) test('E085 popup: all six rows load, wrap both ways and save the underlying value', () => {
  init();
  for (const [i, [tab, index, choices]] of rows.entries()) {
    cursor(tab, index, 7040 + i);
    for (const [pick, [value]] of choices.entries()) {
      dbgWrite(obj, Buffer.alloc(1749, 0xa5));
      st8(obj + 1747, 0); // A valid leftover pick must not override the saved value.
      assert.deepEqual(invoke(show, value), [[read, 7040 + i], [context, obj, obj + 1742]]);
      checkModel(tab, choices, pick);
      for (const [key, delta] of [[up, -1], [down, 0], [down, 1], [up, 0]]) {
        assert.deepEqual(invoke(key), repaint);
        const next = (pick + delta + choices.length) % choices.length;
        checkModel(tab, choices, next);
        assert.deepEqual(invoke(save), [[write, 7040 + i, choices[next][0]]]);
      }
    }
  }
});

if (binary) test('E085 popup: ignore stale selections and restore from the saved setting', () => {
  init();
  cursor(0, 9, 7044);
  dbgWrite(obj, Buffer.alloc(1749, 0xa5));
  for (const invalid of [3, 255]) {
    st8(obj + 1747, invalid);
    assert.deepEqual(invoke(save), []);
    assert.deepEqual(invoke(up, 0), [[read, 7044], ...repaint]);
    checkModel(0, rows[4][2], 1);
  }
  assert.deepEqual(invoke(show, 123), [[read, 7044], [context, obj, obj + 1742]]);
  checkModel(0, rows[4][2], 0);
});

if (binary) test('E085 popup: MF Assist and unrelated cursors retain stock behaviour', () => {
  init();
  const before = Buffer.alloc(1749, 0xa5);
  dbgWrite(obj, before);
  for (const args of [[0, 7, 413], [3, 25, 7042, 0], [0, 79, 7040], [0, 8, 7039], [0, 8, 7046]]) {
    cursor(...args);
    assert.deepEqual(invoke(show), [[context, obj, obj + 1742]]);
    for (const [entry, target] of original) assert.deepEqual(invoke(entry), [[target, obj]]);
    assert.deepEqual(Buffer.from(dbgRead(obj, before.length)), before);
  }
});
