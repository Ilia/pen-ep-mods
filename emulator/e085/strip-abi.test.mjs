// Drive the two independent Live Control handlers, including the one
// not reached by the normal shooting replay. Keep the stock field lookup.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { R, S, SP, PC, MDR } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, st8, st32, ld32, ld16, ld8 } from '../../third_party/om-emu/emu/src/core/mem.mjs';
import { jmpBytes } from './frames.mjs';

const base = 0x6e601420, table = 0x6ea7e800, entry = 0x6ea7e900, lookup = 0x6f0b7357;
const stack = 0x3f000, ret = 0x31000, param = 0x34000;
const codes = [1, 3, 2, 4, 9, 5, 6, 8, 7];

function invoke(pc, target, frame, d0 = 0, d1 = 0, field = 0, back = ret) {
  R.fill(0);
  R[SP] = stack - frame; R[PC] = pc; R[MDR] = ret;
  R[0] = d0; R[1] = d1; R[5] = field;
  st32(stack, back);
  S.insns = 0; S.limit = 4000; S.fault = null;
  // Catch a call into the immediate of cmp 8, or into the instruction
  // preceding the expected continuation, even if it would fall through.
  setBreakpoints([target, target - 1, entry + 0xc4, 0x6f0468a5, 0x6f0468a7]);
  assert.equal(run(S.limit), RUN_BP, `entry ${pc.toString(16)} at ${R[PC].toString(16)}`);
  assert.equal(R[PC] >>> 0, target);
  assert.equal(R[SP], target === 0x6ea7e3ec ? stack - frame : stack);
  assert.equal(ld32(stack), back);
  return R[0];
}

function shooting() {
  for (const [code, item, index] of [[1, 2, 0], [2, 4, 1], [3, 3, 4], [4, 5, 3], [9, 6, 2],
    [5, 7, 5], [6, 8, 6], [7, 9, 7], [8, 10, 8], [10, 11, 0]]) {
    st32(stack + 4, code);
    const extra = code >= 5 && code <= 8;
    const target = extra ? 0x6effbc40 : code === 1 ? 0x6effbc02 : 0x6effbbef;
    assert.equal(invoke(entry + 0x1b0, target, 0), extra ? item : code);
    invoke(entry + 0x1e0, 0x6f0468c4, 0, item);
    assert.equal(R[2], index);
  }
  for (const addr of [0x6effbbe3, 0x6f0ac53e, 0x6f0ac558, 0x6f0ac57d, 0x6f0b0c95, 0x6f0b0c75,
    0x6f0b8db4, 0x6f0ae0d6, 0x6f0f19a7, 0x6f0c96a4]) {
    invoke(entry + 0x140, addr === 0x6f0c96a4 ? 0x6ea7e3ec : addr, 12, 0, 0, 0, addr);
  }
}

function check(bytes, stock) {
  initMemory(4 << 20);
  resetInterp();
  for (const [i, base] of [0, 0x6ea00000, 0x6f000000, 0x6ef00000].entries()) {
    addRegion({ base, size: 0x100000, kind: K_RAM, off: DRAM_OFF + i * 0x100000, name: 'strip' });
  }
  dbgWrite(lookup, stock.subarray(lookup - base, 0x6f0b73fe - base));
  dbgWrite(0x6f0468a6, stock.subarray(0x6f0468a6 - base, 0x6f0468c4 - base));
  for (const pc of [0x6f0b736e, 0x6f0b73b5]) dbgWrite(pc, Buffer.from('00e8a76e', 'hex'));
  dbgWrite(lookup, Uint8Array.from(jmpBytes(lookup, entry)));
  dbgWrite(entry, bytes);
  const grid = process.env.E085_SCP === '1';
  for (const addr of [0x6f098ca8, 0x6f0993cd, 0x6f099a9e, 0x6f09a02c]) {
    assert.equal(invoke(entry + 0x140, grid ? addr : 0x6ea7e3ec, 12, 7, 0, 0, addr), 7);
    assert.equal(invoke(entry + 0x140, 0x6ea7e3ec, 12, 8, 0, 0, addr + 1), 8);
  }
  const records = codes.map((code, i) => {
    if (i < 5) {
      const at = 0x6f1cf12e - base + [0, 4, 1, 3, 2][i] * 14;
      return stock.subarray(at, at + 14);
    }
    const icon = 2194 + 2 * (i - 5);
    return Buffer.from(new Uint16Array([0, code, icon, icon + 1, 1052 + i - 5, 563, grid ? 2202 + i - 5 : 873]).buffer);
  });
  dbgWrite(table + 80, Buffer.concat(records));
  shooting();
  assert.equal(invoke(lookup, ret, 12, 0, 1, 3), 0);
  st32(stack + 20, param);
  st8(param + 9, 9);
  assert.equal(invoke(entry + 0x70, 0x6f0b35d5, 0), 0);
  for (const [i, code] of codes.entries()) {
    const start = Math.min(4, Math.max(0, i - 2)), pos = i - start;
    for (const [field, expected] of [[0, records[i].readUInt16LE(4)], [1, records[i].readUInt16LE(6)],
      [2, records[i].readUInt16LE(12)], [3, pos + 2]]) {
      assert.equal(invoke(lookup, ret, 12, code, 1, field), expected);
      assert.equal(ld8(table + 70), start);
    }
    for (let slot = 0; slot < 5; slot++) {
      const row = records[start + slot];
      for (const [field, offset] of [[0, 4], [1, 6], [2, 12], [4, 2], [5, 2], [6, 10]]) {
        assert.equal(invoke(lookup, ret, 12, slot + 2, 0, field), row.readUInt16LE(offset));
      }
    }
    for (const [offset, back, home] of [[0x70, 0x6f0b35d5, 20], [0x90, 0x6f0c0ec0, 16]]) {
      for (const delta of [-1, 1]) {
        invoke(lookup, ret, 12, code, 1, 3);
        st32(stack + home, param);
        st8(param + 9, (pos + delta + 5) % 5);
        const value = invoke(entry + offset, back, 0);
        assert.equal(ld8(param + 9), value);
        assert.equal(ld16(table + 14 * value + 2), codes[(i + delta + 9) % 9]);
      }
    }
  }
}

if (process.env.E085_STRIP) test('E085: nine aspect fields, shooting indices and both directions in both handlers', () => {
  check(readFileSync(process.env.E085_STRIP), readFileSync('build/OLY_E_085_1600_0000_0000/b0.bin'));
});
