// Stock E085 still-AE threshold. Run the real fixed-point logarithm
// through the lab's bit-search device, including both PSW helpers.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { gio } from './e085dev.mjs';
import { callBytes } from './frames.mjs';
import { R, S, PC, SP } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, K_MMIO, dbgWrite, ld16, ld32, st8, st16, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const file = process.env.E085_AUTO_ISO_MAIN;
const stub = 0x20000, mode = 0x30000, stack = 0x40000;

function bitSearch(store) {
  return gio({ store, hook() {}, m: { devices: { intc: { drive() {} }, clock: { add() {} } } } });
}

test('E085 bit search reports leading and trailing zero counts and the empty sentinel', () => {
  const store = new Map(), device = bitSearch(store);
  assert.deepEqual([device.read(0x9a100104), device.read(0x9a100108)], [32, 32]);
  for (const [word, leading, trailing] of [[0, 32, 32], [1, 31, 0], [0x80000000, 0, 31],
    [0x80000001, 0, 0], [0x190000, 11, 16], [0x40008000, 1, 15]]) {
    store.set(0x9a100110, word);
    assert.deepEqual([device.read(0x9a100104), device.read(0x9a100108)], [leading, trailing]);
  }
});

function init() {
  const main = readFileSync(file);
  assert.equal(main.length, 0xd7ffc0);
  initMemory(16 << 20);
  resetInterp();
  addRegion({ base: 0, size: 1 << 20, off: DRAM_OFF, kind: K_RAM, name: 'caller' });
  addRegion({ base: 0x6e600000, size: 14 << 20, off: DRAM_OFF + (1 << 20), kind: K_RAM, name: 'MAIN' });
  dbgWrite(0x6e601420, main);
  const store = new Map();
  const device = bitSearch(store);
  addRegion({ base: 0x9a100000, size: 0x1000, kind: K_MMIO, name: 'GIO', dev: {
    read(a) {
      assert.equal(a, 0x9a100104);
      return device.read(a);
    },
    write(a, value) {
      assert.equal(a, 0x9a100110);
      store.set(a, value);
    },
  } });
  setBreakpoints([stub + 7]);
}

function invoke(d0, d1, a1, a0 = mode) {
  R.fill(0);
  R.set([d0, d1, 17, 18, a0, a1, 19, 20]);
  R[PC] = stub;
  R[SP] = stack;
  S.fault = null;
  S.insns = 0;
  S.limit = 500;
  assert.equal(run(S.limit), RUN_BP, `exposure at ${R[PC].toString(16)}: ${JSON.stringify(S.fault)}`);
  assert.deepEqual([R[PC], R[SP], R[2], R[3], R[6], R[7]], [stub + 7, stack, 17, 18, 19, 20]);
  return R[0];
}

function choices(at, id, count) {
  assert.deepEqual([ld16(at), ld16(at + 12), ld16(at + 14)], [id, count * 2, 2]);
  const values = ld32(at + 4);
  return Array.from({ length: count }, (_, i) => ld16(values + 2 * i) << 16 >> 16);
}

if (file) test('E085: native Auto ISO threshold respects SLOW LIMIT, focal floor and X-Sync', () => {
  init();
  dbgWrite(stub, Buffer.from(callBytes(stub, 0x6e8740e9, 0xa0, 12)));
  const syncs = choices(0x6ea167f4, 172, 6);
  const limits = choices(0x6ea16ca4, 269, 39);
  assert.deepEqual(syncs, [1920, 1877, 1792, 1706, 1621, 1536]);
  assert.deepEqual(limits, [1920, ...Array.from({ length: 38 }, (_, i) => Math.trunc((22 - i) * 256 / 3))]);
  // All these focal inputs are represented exactly by the six-bit mantissa.
  for (const focal of [16, 28, 32, 35, 40, 50, 63, 64, 80, 100, 124, 128, 160, 180, 200, 256]) {
    const floor = Math.max(1280, Math.round(256 * Math.log2(focal)));
    for (const sync of syncs) {
      st16(mode + 16, sync);
      for (const slow of limits) {
        st16(mode + 24, slow);
        for (const flash of [0, 1]) {
          st8(mode + 6, flash);
          const value = invoke(focal, 0, 0);
          assert.equal(value, Math.min(sync, Math.max(floor, slow)), JSON.stringify({ focal, sync, slow, flash }));
        }
      }
    }
  }
});

if (file) test('E085: P and A use the threshold; manual Tv only clips in the stock flash case', () => {
  init();
  dbgWrite(stub, Buffer.from(callBytes(stub, 0x6e874583, 0xe0, 16)));
  const user = mode + 128;
  st16(mode + 16, 1920);
  for (const [at, key] of [[0x6e9c25c4, 4], [0x6e9c25ee, 3]]) {
    assert.equal(ld16(at + 40), key);
    const corners = Array.from({ length: 5 }, (_, i) => ld16(at + 28 + 2 * i));
    for (const threshold of [1280, 1536, 1701, 1920]) {
      for (const flash of [0, 1]) {
        st8(mode + 6, flash);
        st8(mode + 7, 1);
        assert.deepEqual(corners.map(mark => invoke(mark, threshold, user)), [3072, 1920, threshold, -1536, threshold]);
      }
    }
  }
  for (const [on, type, special, fast] of [[0, 1, 0, 2304], [1, 1, 0, 1920], [1, 0, 0, 2304], [1, 1, 1, 2304]]) {
    st8(mode + 6, on);
    st8(mode + 7, type);
    st8(mode + 9, special);
    for (const [tv, expected] of [[2304, fast], [1280, 1280], [-512, -512]]) {
      st16(user, tv);
      assert.equal(invoke(0x9b00, 1536, user), expected);
    }
  }
});

if (file) test('E085: native P/A program builds the three shutter limits with and without flash', () => {
  init();
  // Same argument layout as the still-AE program builder: +46 in the
  // exposure record feeds the resolver, and the fifth argument is output.
  const exposure = mode + 128, user = mode + 256, out = mode + 384;
  st32(stack + 4, out);
  st16(mode + 16, 1920);
  st8(mode + 7, 1);
  for (const [record, key] of [[0x6e9c25c4, 4], [0x6e9c25ee, 3]]) {
    st8(out + 30, key);
    for (const [focal, slow, target] of [[16, -1280, 1280], [16, 1536, 1536], [100, 1536, 1701], [100, 1920, 1920]]) {
      st16(mode + 24, slow);
      for (const flash of [0, 1]) {
        st8(mode + 6, flash);
        dbgWrite(stub, Buffer.from(callBytes(stub, 0x6e8740e9, 0xa0, 12)));
        st16(exposure + 46, invoke(focal, 0, 0));
        dbgWrite(stub, Buffer.from(callBytes(stub, 0x6e8742c2, 0xf0, 40)));
        for (const at of [22, 24, 26]) st16(out + at, 0x5555);
        invoke(exposure, user, mode, record);
        assert.deepEqual([22, 24, 26].map(at => ld16(out + at) << 16 >> 16),
          [flash ? 1920 : 3072, target, flash ? slow : -1536], JSON.stringify({ key, focal, slow, flash }));
      }
    }
  }
});
