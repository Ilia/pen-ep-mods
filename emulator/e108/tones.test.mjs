// Exercise both native E108 calls to the RGB selector. The four sets of
// 24 curves are stock data, including Light Tone for modes 147 and 150.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { stock } from './boot.mjs';
import { readBin } from '../../third_party/om-emu/emu/host/boot.mjs';
import { R, S, PC, SP, A0 } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st32, ld32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const base = 0x7e101020, curves = 0x7e43b98c, sp = 0x60200800;
const callers = [[0x7e22ed8d, 48, 44, 40], [0x7e2342b0, 112, 116, 108]];
const image = process.env.E108_TONE_IMAGE;

function load(file) {
  const { rom, stock: original } = readBin(file, 'E108');
  assert.equal(original, file === stock);
  initMemory(32 << 20);
  resetInterp();
  addRegion({ base, size: rom.length, kind: K_RAM, off: DRAM_OFF, name: 'MAIN' });
  addRegion({ base: sp - 2048, size: 4096, kind: K_RAM, off: DRAM_OFF + 0x1000000, name: 'RGB stack' });
  dbgWrite(base, rom);
  const samples = Buffer.from(dbgRead(curves, 96 * 512));
  assert.equal(createHash('sha256').update(samples).digest('hex'),
    'f4c6f8f79bce928995734d9bc4832481b69554d054ef4a09d3445ccf168dcb62', 'stock tone data');
  return samples;
}

// First curve of each pair, independently of the guest's hash table.
function slot(mode, alternate, bypass, modified) {
  if (bypass) return 22;
  if (modified && [71, 72, 80, 81].includes(mode)) return 0;
  if ([71, 80].includes(mode)) return 4;
  if ([72, 81, 147, 150].includes(mode)) return 6;
  if ([85, 87].includes(mode)) return 8;
  if ([102, 103].includes(mode)) return 14;
  if ([167, 168].includes(mode)) return 16;
  if ([163, 164, 169, 170].includes(mode)) return 0;
  return alternate ? 2 : 0;
}

function select([pc, red, green, blue], mode, flags, second, alternate, bypass) {
  R.fill(0);
  R[PC] = pc;
  R[SP] = sp;
  R[0] = alternate;
  R[1] = second;
  R[A0] = sp + red;
  R[A0 + 1] = sp + green;
  for (const i of [red, green, blue]) st32(sp + i, 0);
  st32(sp + 4, bypass);
  st32(sp + 8, flags);
  st32(sp + 12, mode);
  st32(sp + 20, sp + blue);
  S.insns = 0;
  S.limit = 2000;
  S.fault = null;
  setBreakpoints([pc + 5]);
  assert.equal(run(S.limit), RUN_BP, `RGB stop ${R[PC].toString(16)}`);
  assert.deepEqual([R[PC], R[SP]], [pc + 5, sp]);
  return [red, green, blue].map(i => ld32(sp + i));
}

function check(samples, modified, mode) {
  for (const [alternate, bypass] of [[0, 0], [1, 0], [1, 1]]) {
    const first = slot(mode, alternate, bypass, modified);
    const rgb = first === 8 || first === 16;
    for (const [row, flags] of [0, 0x80, 7, 4].entries()) {
      for (const second of [0, 1]) {
        const pointers = select(callers[alternate], mode, flags, second, alternate, bypass);
        for (const [channel, pointer] of pointers.entries()) {
          const index = 24 * row + first + (rgb ? second * 3 + channel : second);
          const offset = index * 512;
          assert.equal(pointer, curves + offset, `RGB mode ${mode}/${flags}/${second}/${channel}`);
          assert.ok(samples.subarray(offset, offset + 512).equals(dbgRead(pointer, 512)), 'RGB samples');
        }
      }
    }
  }
}

test('E108: native RGB pointers and samples for 256 modes, eight columns and bypass', () => {
  const samples = load(stock);
  for (let mode = 0; mode < 256; mode++) check(samples, false, mode);
});

if (image) test('E108: only four film modes use the new Natural RGB route', () => {
  const samples = load(image);
  for (let mode = 0; mode < 256; mode++) check(samples, true, mode);
  for (const [mode, address, wrong] of [
    [71, 0x7e47a14c, 0x7e22f62b], [72, 0x7e47a154, 0x7e22f634],
    [80, 0x7e47a194, 0x7e22f62b], [81, 0x7e47a19c, 0x7e22f634],
    [147, 0x7e47a1ac, 0x7e22f6b0], [150, 0x7e47a1c4, 0x7e22f6b0],
  ]) {
    const original = ld32(address);
    try {
      st32(address, wrong);
      assert.throws(() => check(samples, true, mode), new RegExp(`RGB mode ${mode}/`));
    } finally {
      st32(address, original);
    }
    check(samples, true, mode);
  }
});
