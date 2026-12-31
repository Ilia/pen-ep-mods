// Run stock selector fragments in isolation. No peripherals, boot or card.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import test from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const emu = pathToFileURL(resolve(process.env.OM_EMU || `${root}/third_party/om-emu`, 'emu/src') + '/');
const { walkBytes, decodeBlock } = await import(new URL('fw/olyfw.mjs', emu));
const { R, PC, SP, A0, step } = await import(new URL('core/cpu.mjs', emu));
const { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st32, ld32 } = await import(new URL('core/mem.mjs', emu));
const sp = 0x60200800;
const digest = bytes => createHash('sha256').update(bytes).digest('hex');

function load(name, sha, base) {
  const file = new Uint8Array(readFileSync(resolve(process.env.PEN_STOCK || `${root}/firmware`, name)));
  assert.equal(digest(file), sha);
  const block = walkBytes(file).blocks[0];
  const { data, cksum_ok } = decodeBlock(file.subarray(0, block.len + 64), block);
  assert.ok(cksum_ok);
  initMemory(32 << 20);
  addRegion({ base, size: data.length, kind: K_RAM, off: DRAM_OFF, name: 'MAIN' });
  addRegion({ base: sp - 2048, size: 4096, kind: K_RAM, off: DRAM_OFF + 0x1000000, name: 'stack' });
  dbgWrite(base, data);
  return () => assert.equal(digest(dbgRead(base, data.length)), digest(data));
}

function until(pc, stop) {
  R[PC] = pc;
  R[SP] = sp;
  for (let i = 0; i < 160; i++) {
    if (stop(R[PC])) return R[PC];
    step();
  }
  assert.fail(`selector did not stop at ${R[PC].toString(16)}`);
}

const regions = 0x6e9511cc;
const special = new Map([[21, 8], [25, 10], [29, 12], [32, 14], [37, 20],
  [36, 22], [45, 22], [50, 22], [63, 22]]);

function regionIndex(mode, a1, d0, d1) {
  if (special.has(mode)) return special.get(mode) + d1;
  if (mode === 91 || mode === 93) return 24;
  if (mode === 96 || mode === 97 || d0) return 0;
  return 2 * a1 + d1;
}

function checkRegion(mode, bits) {
  R.fill(0);
  R[A0] = mode;
  R[A0 + 1] = bits >> 2;
  R[0] = (bits >> 1) & 1;
  R[1] = bits & 1;
  const index = regionIndex(mode, R[A0 + 1], R[0], R[1]);
  until(0x6e765367, pc => dbgRead(pc, 3)[0] === 0xde);
  assert.deepEqual([...dbgRead(R[PC], 3)], [0xde, 0xf0, 0x14]);
  assert.equal(R[A0], regions + index * 3028, `E085 ${mode}:${bits}`);
  assert.equal(ld32(R[A0] + 3024), index === 24 ? 0x41 : 0x38f);
  return R[A0];
}

test('E085: returned address and final word for 256 modes × eight register combinations', () => {
  const intact = load('OLY_E_085_1600_0000_0000.BIN', '1fb43cbd58ba5d16672bcf304546c4787c279a29f6eb5c5e7626351a5a2a1e13', 0x6e601420);
  const addresses = new Set();
  for (let mode = 0; mode < 256; mode++) {
    for (let bits = 0; bits < 8; bits++) addresses.add(checkRegion(mode, bits));
  }
  assert.equal(addresses.size, 17);
  assert.equal(new Set([...addresses].map(p => digest(dbgRead(p, 3028)))).size, 3);
  const mask = regions + 3024;
  st32(mask, 0x387);
  assert.throws(() => checkRegion(0, 0), assert.AssertionError);
  st32(mask, 0x38f);
  intact();
});

const pairs = [[69, 78], [70, 79], [71, 80], [72, 81], [73, 82], [86, 88], [85, 87], [91, 93],
  [145, 146], [102, 103], [106, 107], [108, 109], [118, 122], [119, 123], [153, 154], [167, 168]];
const chroma = 0x7e438a28;
const offsets = [0, 16, 32, 49, 65, 81];

function checkChroma(mode) {
  R.fill(0);
  R[A0] = sp + 108;
  R[A0 + 1] = sp + 112;
  for (let i = 2; i < 6; i++) st32(sp + 4 * i, sp + 108 + 4 * i);
  for (let i = 0; i < 6; i++) st32(sp + 108 + 4 * i, 0);
  st32(sp + 40, mode);
  const pc = until(0x7e229ff0, p => [0x7e22a528, 0x7e22a491, 0x7e22a45f].includes(p));
  const index = pairs.findIndex(pair => pair.includes(mode));
  if (index < 0) {
    assert.equal(pc, [96, 97, 165, 166].includes(mode) ? 0x7e22a45f : 0x7e22a491);
    return;
  }
  assert.equal(pc, 0x7e22a528);
  const actual = offsets.map((_, i) => ld32(sp + 108 + 4 * i));
  assert.deepEqual(actual, offsets.map(o => chroma + index * 98 + o), `E108 ${mode}`);
  return actual;
}

test('E108: six ordered pointers on 32 modes and correct branch on the other 224', () => {
  const intact = load('OLY_E_108_1800_0000_0000.BIN', 'cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd', 0x7e101020);
  const payloads = new Set();
  for (let mode = 0; mode < 256; mode++) {
    const pointers = checkChroma(mode);
    if (!pointers) continue;
    assert.equal(digest(dbgRead(pointers[0], 49)), digest(dbgRead(pointers[3], 49)));
    payloads.add(digest(dbgRead(pointers[0], 98)));
  }
  assert.equal(payloads.size, 4);
  assert.equal(digest(dbgRead(chroma, 16 * 98)), '3360a6723bd9346e0479207302aa0b4accc022c19a2764e3034144bce761db77');
  // The halves have identical bytes. Switch their starting addresses in guest RAM.
  const first = 0x7e22a023, second = 0x7e22a044;
  const left = Buffer.from(dbgRead(first, 4)), right = Buffer.from(dbgRead(second, 4));
  assert.equal(left.readUInt32LE(), chroma);
  assert.equal(right.readUInt32LE(), chroma + 49);
  dbgWrite(first, right);
  dbgWrite(second, left);
  assert.throws(() => checkChroma(69), assert.AssertionError);
  dbgWrite(first, left);
  dbgWrite(second, right);
  const entry = 0x7e478e90 + 4;
  const original = ld32(entry);
  st32(entry, ld32(entry - 4));
  assert.throws(() => checkChroma(70), assert.AssertionError);
  st32(entry, original);
  intact();
});
