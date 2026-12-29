// Exercise the E108 rule search against the guest's shadow settings.
// Stop after the native map lookup, before it calls the setting writer.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { stock } from './boot.mjs';
import { readBin } from '../../third_party/om-emu/emu/host/boot.mjs';
import { R, S, PC, SP } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st8, st16, st32,
  ld16, ld32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const image = process.env.E108_DRIVE_IMAGE;
const base = 0x7e101020, sp = 0x605df000, drive = 0x7e521b14;
const values = [0, 1, 11, 5, 4, 24, 25, 16, 17, 23, 13, 12];
const single = new Map([[1, 0], [11, 0], [13, 12], [23, 12]]);

function load(file) {
  const { rom, stock: original } = readBin(file, 'E108');
  assert.equal(original, file === stock);
  initMemory(32 << 20);
  resetInterp();
  addRegion({ base, size: rom.length, off: DRAM_OFF, kind: K_RAM, name: 'MAIN' });
  addRegion({ base: 0x605d0000, size: 0x20000, off: DRAM_OFF + 0x1000000, kind: K_RAM, name: 'settings' });
  dbgWrite(base, rom);
  st8(0x605ed96c, 1);
  assert.equal(createHash('sha256').update(dbgRead(0x7e511918, 3224)).digest('hex'),
    '02492c49b03caa62c37daae7e9aa3a0d6b9dfd44d4b98123689bcaf3321e3178', 'stock rules and maps');
  assert.equal(ld16(drive), 2075);
  assert.deepEqual(values.map((_, i) => ld32(0x7e53bd98 + 4 * i)), values);
}

function begin(pc) {
  R.fill(0);
  R[PC] = pc;
  R[SP] = sp;
  S.insns = 0;
  S.limit = 50000;
  S.fault = null;
}

function until(...pcs) {
  setBreakpoints(pcs);
  assert.equal(run(S.limit), RUN_BP, `Drive at ${R[PC].toString(16)}: ${S.fault}`);
  assert.ok(pcs.includes(R[PC]));
  assert.equal(R[SP], sp);
  return R[PC];
}

function dependencies(item) {
  begin(0x7e3de9ef);
  R[0] = item;
  until(0x7e3dea10);
  const p = R[4];
  if (!p) return [];
  assert.equal(ld16(p), item);
  const n = ld16(p + 8), list = ld32(p + 4);
  assert.ok(n > 0 && n < 64);
  return Array.from({ length: n }, (_, i) => ld16(list + 2 * i));
}

function search(settings, index) {
  begin(0x7e3de4e2);
  R[0] = 1; // The preceding comparison can leave d0 nonzero. The guest must clear the index.
  for (const [key, value] of settings) {
    const addr = key === 15206 ? 0x605dcb2c + 206 * 4 : 0x605dbbb4 + key * 4;
    st32(addr, value);
  }
  st32(sp + 12, ld32(drive + 4));
  st16(sp + 58, ld16(drive + 8));
  st32(sp + 24, drive);
  st8(sp + 32, 0);
  until(0x7e3de5ee);
  // Several rules collapse to the same map after removing bursts.
  // Check the first matching row, including the no-match exit.
  assert.equal(ld32(sp + 8), index, 'first Drive rule');
  assert.equal(R[7], Number(index < ld16(drive + 8)), 'Drive match flag');
  assert.equal(ld32(sp + 12), ld32(drive + 4) + index * 16, 'Drive rule address');
  if (!R[7]) return { blocked: values.map(() => 0), grey: 0, map: values };
  const row = ld32(sp + 12);
  assert.equal(ld16(row + 12), 12);
  const map = values.map(value => {
    begin(0x7e3de64e);
    st16(sp + 36, value);
    st16(sp + 42, 0xffff);
    until(0x7e3de688);
    return ld16(sp + 42);
  });
  const availability = (operation, value) => {
    begin(0x7e3de6e0);
    R[0] = operation;
    st16(sp + 60, value);
    st16(sp + 56, 0);
    until(0x7e3de809);
    return ld16(sp + 56);
  };
  return { blocked: values.map(v => availability(0, v)), grey: availability(2, 0), map };
}

// Every native rule has a reachable witness. Fill unspecified conditions
// with non-matching values, including the two signed limits on item 4.
function witness(i) {
  const settings = new Map([4, 24, 44, 63, 109, 167, 482, 651, 755, 15206].map(k => [k, 7]));
  if (i < 55) {
    const row = 0x7e512240 + 16 * i;
    for (let j = 0; j < ld16(row + 4); j++) {
      const p = ld32(row) + 8 * j;
      assert.equal(ld32(p + 4), 0);
      settings.set(ld16(p), ld16(p + 2));
    }
  } else {
    settings.set(44, 0);
    settings.set(167, 1);
  }
  return settings;
}

function checkDependencies(patched) {
  const deps = [10, 47, 48, 49, 56, 90, 146, 216, 172, 112, 102, 245, 60, 272];
  assert.deepEqual(dependencies(111), patched ? [...deps, 2075] : deps);
  assert.deepEqual(dependencies(363), patched ? [2075] : []);
  assert.deepEqual(dependencies(651), [2075, 16, 167, 431]);
  assert.deepEqual(dbgRead(0x7e3de966, 4), dbgRead(0x7e3de9fd, 4), 'both dependency table references');
  assert.equal(dbgRead(0x7e3de96e, 1)[0], patched ? 100 : 99);
  assert.equal(dbgRead(0x7e3dea0d, 1)[0], patched ? 100 : 99);
  assert.equal(ld16(drive + 8), patched ? 109 : 55, 'Drive rule count');
  assert.equal(ld32(drive + 4), patched ? 0x7e12e8a0 : 0x7e512240, 'Drive table');
  // Every unrelated setting must keep the same list, including those
  // following Picture Mode in the copied directory.
  for (let i = 0; i < 99; i++) {
    const row = 0x7e52237c + 12 * i, key = ld16(row);
    if (key === 111) continue;
    const list = ld32(row + 4);
    assert.deepEqual(dependencies(key), Array.from({ length: ld16(row + 8) }, (_, n) => ld16(list + 2 * n)));
  }
}

function firstRule(i, pm, film, patched) {
  if (!patched) return i;
  const groups = [42, 43, 44, 49, 50, 51, 52, 53, 55];
  const start = i + 6 * groups.filter(row => row < i).length;
  if (!groups.includes(i)) return start;
  return start + (film ? pm - 100 : 6);
}

function trial(i, pm, variant, patched) {
  const settings = witness(i);
  settings.set(111, pm);
  settings.set(363, variant);
  const stockMap = i === 55 ? values : values.map((_, j) => ld16(ld32(0x7e512248 + 16 * i) + 4 * j + 2));
  const film = patched && pm >= 100 && pm <= 105 && (variant === 1 || pm === 101 || pm === 103);
  // Native HDR brackets force a specific sequence. They are not
  // ordinary user-selectable bursts.
  const map = film && i !== 47 && i !== 48 ? stockMap.map(v => single.get(v) ?? v) : stockMap;
  const blocked = values.map(v => map.includes(v) ? 0 : 256);
  const grey = new Set(map).size === 1 ? 256 : 0;
  const result = search(settings, firstRule(i, pm, film, patched));
  assert.deepEqual(result, { blocked, grey, map }, `rule ${i}, mode ${pm}, variant ${variant}`);
}

function damage(address, value, check, expected) {
  const old = ld16(address);
  assert.notEqual(old, value);
  try {
    st16(address, value);
    assert.throws(check, expected);
  } finally {
    st16(address, old);
  }
  check();
}

function exercise(file) {
  load(file);
  const patched = file !== stock;
  checkDependencies(patched);
  for (let i = 0; i <= 55; i++) {
    for (const pm of [2, 99, 100, 101, 102, 103, 104, 105, 106, 107, 119, 120]) {
      for (const variant of [0, 1, 2, 3]) trial(i, pm, variant, patched);
    }
  }
  if (patched) {
    const first = ld32(drive + 4) + 42 * 16;
    const run = () => trial(42, 100, 1, true);
    damage(ld32(first + 8) + 6, 1, run, /rule 42/);
    damage(ld32(first) + 10, 2, run, /first Drive rule/);
    damage(drive + 4, 0x2240, () => checkDependencies(true), /Drive table/);
    damage(drive + 8, 55, () => checkDependencies(true), /Drive rule count/);
    const index = Buffer.from(dbgRead(0x7e3de966, 4)).readUInt32LE();
    damage(index + 8 * 12 + 8, 14, () => checkDependencies(true), /deep-equal/);
  }
}

test('E108: native Drive availability and maps for all 55 rules and fallback', () => exercise(stock));
if (image) test('E108: both sequential speeds map to single only for film looks', () => exercise(image));
