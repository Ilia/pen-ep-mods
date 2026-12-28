// Native MOV decisions, not a measurement of LCD refresh. In particular
// 0xffff means no interval, but the second routine compares its low byte.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { stock } from './boot.mjs';
import { readBin } from '../../third_party/om-emu/emu/host/boot.mjs';
import { R, S, PC, SP } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, st8, st16, ld8 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const base = 0x7e101020, ram = 0x602a9b40, tables = 0x602adcea;
const sp = 0x602b0000, effects = sp + 128, counter = 0x605e9522, modeByte = 0xa087d195;
const image = process.env.E108_FILM_IMAGE;

function load(file) {
  const { rom, stock: original } = readBin(file, 'E108');
  assert.equal(original, file === stock);
  initMemory(32 << 20);
  resetInterp();
  addRegion({ base, size: rom.length, off: DRAM_OFF, kind: K_RAM, name: 'MAIN' });
  addRegion({ base: ram, size: 0x1c3e4, off: DRAM_OFF + 0x1000000, kind: K_RAM, name: 'reset data' });
  for (const [i, addr] of [counter, modeByte].entries()) {
    addRegion({ base: addr & 0xfffff000, size: 4096, off: DRAM_OFF + 0x1100000 + i * 4096, kind: K_RAM, name: 'MOV' });
  }
  dbgWrite(base, rom);
  // Same bytes as the second reset transfer, viewed via the CPU alias.
  const start = 0x4074e000 - 0x402c0020;
  const data = rom.subarray(start, start + 0x1c3e4);
  dbgWrite(ram, data);
  assert.equal(createHash('sha256').update(data.subarray(tables - ram, tables - ram + 660)).digest('hex'),
    'e74c65c1e1bf036bd944913e8f883a664bd717951ac4a4e7f3c0f853895b339a');
}

function decide(mode, kind, flags, previous) {
  R.fill(0);
  R[PC] = 0x7e39f8b7;
  R[SP] = sp;
  R[4] = effects;
  st16(sp + 28, kind);
  st8(modeByte, mode);
  st8(counter - 1, 1);
  st8(counter, previous);
  for (const offset of [2, 3, 4, 6]) st8(effects + offset, Number(flags.includes(offset)));
  S.fault = null;
  S.insns = 0;
  S.limit = 2000;
  // Enter the skip routine at its first instruction, not one byte
  // earlier in the preceding routine's return frame.
  setBreakpoints([0x7e3a8ca8, 0x7e3a8ca9]);
  assert.equal(run(S.limit), RUN_BP);
  assert.deepEqual([R[PC], R[SP], R[0], R[1]], [0x7e3a8ca9, sp - 20, kind, mode]);
  setBreakpoints([0x7e39f944]);
  assert.equal(run(S.limit), RUN_BP, `MOV stop ${R[PC].toString(16)}`);
  assert.deepEqual([R[PC], R[SP], R[6]], [0x7e39f944, sp, effects]);
  return [R[2], ld8(counter - 1), ld8(counter)];
}

function check(data) {
  // Each row contains three groups of five (no effect, +2, +3, +6,
  // +4). The priority of simultaneous switches differs from their order.
  const rows = [79, 78, 80, 81, 83, 82, 87, 93, 97, 164, 183];
  for (const [i, mode] of rows.entries()) {
    for (const [kind, group] of [[5, 0], [6, 0], [3, 1], [4, 2]]) {
      for (const [flags, column] of [[[], 0], [[2], 1], [[3], 2], [[6], 3], [[4], 4],
        [[2, 3, 4, 6], 1], [[3, 4, 6], 2], [[4, 6], 4]]) {
        const index = 30 * i + 10 * group + 2 * column;
        const interval = data.readUInt16LE(index);
        const limit = data.readUInt16LE(index + 330) & 255;
        for (const n of [0, 1, 253, 254, 255]) {
          const next = (n + 1) & 255;
          const state = next < limit ? [1, next] : [0, 0];
          assert.deepEqual(decide(mode, kind, flags, n),
            [interval === 65535 ? 0 : interval, ...state], `MOV ${mode}/${kind}/${flags}/${n}`);
        }
      }
    }
  }
}

function exercise(file) {
  load(file);
  const data = Buffer.from(readBin(stock, 'E108').rom.subarray(0x49218a, 0x49218a + 660));
  check(data);
  for (const [at, value] of [[tables + 30, 55], [tables + 330 + 30, 2]]) {
    const old = data.readUInt16LE(at - tables);
    try {
      st16(at, value);
      assert.throws(() => check(data), /MOV 78\/5/);
    } finally {
      st16(at, old);
    }
    check(data);
  }
}

test('E108: stock MOV interval and skip decisions across ART effects', () => exercise(stock));
if (image) test('E108: film tables preserve MOV intervals and skip decisions', () => exercise(image));
