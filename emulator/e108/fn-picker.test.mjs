// E108: run the native first-match search, mapping and availability
// checks, then the two parent-row lookups and the 24-byte row renderer.
import assert from 'node:assert/strict';
import test from 'node:test';
import { stock } from './boot.mjs';
import { readBin } from '../../third_party/om-emu/emu/host/boot.mjs';
import { R, S, PC, SP, MDR } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, st8, st16, st32,
  ld8, ld16, ld32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const image = process.env.E108_PICKER_IMAGE;
const base = 0x7e101020, sp = 0x605df000, out = sp + 128, done = sp + 0x100;
const buttons = [[47, 0x7e521ba0, 83], [49, 0x7e521bc8, 83], [48, 0x7e521bb4, 80]];
const choices = [[111, 203], [271, 70]];

function load(file) {
  const { rom, stock: original } = readBin(file, 'E108');
  assert.equal(original, file === stock);
  initMemory(32 << 20);
  resetInterp();
  addRegion({ base, size: rom.length, off: DRAM_OFF, kind: K_RAM, name: 'MAIN' });
  addRegion({ base: 0x605d0000, size: 0x20000, off: DRAM_OFF + 0x1000000, kind: K_RAM, name: 'settings' });
  dbgWrite(base, rom);
  st8(0x605ed96c, 1);
}

function begin(pc, frame = 0) {
  R.fill(0);
  R[PC] = pc;
  R[SP] = sp - frame;
  R[MDR] = done;
  st32(sp, done);
  S.insns = 0;
  S.limit = 50000;
  S.fault = null;
}

function stop(pc) {
  setBreakpoints([pc]);
  assert.equal(run(S.limit), RUN_BP, `Fn at ${R[PC].toString(16)}: ${JSON.stringify(S.fault)}`);
  assert.deepEqual([R[PC], R[SP]], [pc, sp]);
}

function select(desc, i, stockMain) {
  const rules = stockMain.readUInt32LE(desc - base + 4);
  const row = rules + i * 16;
  for (const id of [24, 44, 109, 111, 279, 324, 444, 539]) st32(0x605dbbb4 + 4 * id, 7);
  if (i < ld16(desc + 8)) {
    const cond = stockMain.readUInt32LE(row - base);
    for (let j = 0; j < stockMain.readUInt16LE(row - base + 4); j++) {
      const at = cond - base + 8 * j;
      assert.equal(stockMain.readUInt32LE(at + 4), 0);
      st32(0x605dbbb4 + 4 * stockMain.readUInt16LE(at), stockMain.readUInt16LE(at + 2));
    }
  }
  begin(0x7e3de4e2);
  R[0] = 0xff; // The first instruction must clear the rule index.
  st32(sp + 12, ld32(desc + 4));
  st32(sp + 24, desc);
  st8(sp + 32, 0);
  st16(sp + 58, ld16(desc + 8));
  stop(0x7e3de5ee);
  assert.deepEqual([ld32(sp + 8), ld32(sp + 12), R[7]], [i, row, Number(i < ld16(desc + 8))], 'first Fn rule');
  return row;
}

function checkMap(row, original, extended) {
  const source = original.readUInt32LE(row + 8 - base) - base;
  const size = original.readUInt16LE(row + 12 - base);
  const pairs = new Map();
  for (let i = 0; i < size; i++) {
    const p = source + 4 * i;
    pairs.set(original.readUInt16LE(p), original.readUInt16LE(p + 2));
  }
  if (extended) {
    for (const [id] of choices) pairs.set(id, pairs.get(106) === 106 ? id : pairs.get(106));
  }
  assert.equal(ld32(row + 12), pairs.size, 'Fn map length');
  const offered = new Set(pairs.values());
  let cursor = ld32(row + 8);
  for (const [input, result] of pairs) {
    // Unrecognised inputs pass through. An identity result alone does
    // not prove that the input occurs in the installed map.
    assert.equal(ld16(cursor), input, 'Fn map input');
    cursor += 4;
    begin(0x7e3de64e);
    st16(sp + 36, input);
    st16(sp + 42, 0xffff);
    stop(0x7e3de688);
    assert.equal(ld16(sp + 42), result, `Fn result for ${input}`);
    begin(0x7e3de6e0);
    assert.equal(ld16(R[PC]), 0x00a0, 'availability starts with cmp 0,d0');
    st16(sp + 60, input);
    st16(sp + 56, 0);
    stop(0x7e3de809);
    assert.equal(ld16(sp + 56), offered.has(input) ? 0 : 256, `Fn availability for ${input}`);
  }
}

function checkChoices(id, original, extended) {
  const desc = 0x7e5488d0 + 20 * (id - 47);
  const p = original.readUInt32LE(desc - base + 4) - base;
  const expected = Array.from({ length: id === 47 ? 20 : 26 }, (_, i) => original.readUInt16LE(p + 2 * i));
  if (extended) expected.push(111, 271);
  assert.deepEqual([ld16(desc), ld16(desc + 12), ld16(desc + 14)], [id, 2 * expected.length, 2]);
  const start = ld32(desc + 4);
  assert.deepEqual(expected.map((_, i) => ld16(start + 2 * i)), expected, 'button assignment order');
}

function labels(id, label, patched) {
  // Enter the caller so the two embedded pointers and loop limits
  // come from the installed image. Unmatched values leave both outputs.
  begin(0x7eacee18);
  const count = patched ? 32 : 30;
  assert.deepEqual([ld8(0x7eacee1f), ld8(0x7eacee31)], [count, count], 'parent lookup bounds');
  R[0] = id;
  R[7] = sp + 512;
  R[3] = out + 2;
  st32(out, 0xffffffff);
  st32(sp + 4, out);
  st32(sp + 16, id);
  stop(0x7eacee58);
  assert.deepEqual([ld16(out), ld8(out + 2), ld8(out + 3)],
    patched ? [label, 1, 255] : [65535, 255, 255], 'parent row');
}

function render(index, id, label, extended) {
  const desc = 0x7edde9f4 + 28 * index, menu = 0x7edd55c4 + 60 * index;
  const added = extended ? 2 : 0, count = [20, 26, 26][index] + added;
  assert.deepEqual([ld16(desc + 2), ld16(desc + 4), ld16(desc + 6), ld32(menu + 4)],
    [count, [10, 16, 23][index], count, [21, 28, 26][index] + added], 'picker bounds');
  for (const [pointer, length] of [[desc + 12, desc + 2], [desc + 20, desc + 6], [menu, menu + 4]]) {
    begin(0x7eac7af9, 24);
    R[0] = id;
    R[1] = ld16(length);
    R[5] = ld32(pointer);
    st32(sp + 4, out);
    st32(out, 0xffffffff);
    st32(out + 4, 0xffffffff);
    stop(done);
    assert.deepEqual([ld16(out), ld16(out + 2), ld16(out + 4), ld16(out + 6)],
      [extended ? 4 : 65535, 65535, extended ? label : 65535, 65535], 'Fn row');
  }
}

function exercise(file) {
  const original = Buffer.from(readBin(stock, 'E108').rom);
  load(file);
  const patched = file !== stock;
  for (const [id, label] of choices) labels(id, label, patched);
  for (const [index, [id, desc, n]] of buttons.entries()) {
    const extended = patched && id !== 48;
    assert.deepEqual([ld16(desc), ld16(desc + 8)], [id, n]);
    checkChoices(id, original, extended);
    for (let i = 0; i < n; i++) checkMap(select(desc, i, original), original, extended);
    select(desc, n, original);
    for (const [code, label] of choices) render(index, code, label, extended);
  }
}

test('E108: stock button rules and labels exclude both shortcuts', () => exercise(stock));
if (image) test('E108: two new button choices preserve the Movie picker and forced assignments', () => exercise(image));
