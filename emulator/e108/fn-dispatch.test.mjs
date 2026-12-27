// Enter after the effective assignment read. Exercise the installed
// branch, the native dial service and both application routing tables.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { stock } from './boot.mjs';
import { readBin } from '../../third_party/om-emu/emu/host/boot.mjs';
import { R, PC, SP, S } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgRead, dbgWrite, st8, st32, ld32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const image = process.env.E108_ACTIONS_IMAGE;
const base = 0x7e101020, sp = 0x6052e000, event = sp + 256, receiver = sp + 512;
const direct = 0x7e9ff816, custom = 0x7e9f9cef, ignore = 0x7e9f9cbf;
const fn = 0x01000032, magnify = 0x01000036;
// Instruction operands need not be aligned; ld32 faults on those.
const word = a => Buffer.from(dbgRead(a, 4)).readUInt32LE(0);
const offset = a => Buffer.from(dbgRead(a, 4)).readInt32LE(0);
const native = [6, 9, 2255, 16, 271, 85, 2075, 296, 2338, 384];

function begin(pc) {
  R.fill(0);
  R[PC] = pc;
  R[SP] = sp;
  S.insns = 0;
  S.limit = 1000;
  S.fault = null;
}

function stop(...pcs) {
  setBreakpoints(pcs);
  assert.equal(run(S.limit), RUN_BP, `button dispatch at ${R[PC].toString(16)}`);
  assert.ok(pcs.includes(R[PC]));
}

function route(key, id, dial, shutter, expected) {
  begin(0x7e9f9c9d);
  R[0] = id;
  R[3] = 0x12345678;
  R[6] = event;
  R[7] = receiver;
  st32(event, key);
  st8(0x60523a54, dial);
  st8(0x60523da0, shutter & 2 ? 0xfd : 0x02);
  st8(0x60523d80, shutter & 1 ? 0xfe : 0x01);
  stop(direct, custom, ignore);
  assert.equal(R[PC], expected, `key ${key}, assignment ${id}, dial ${dial}, shutter ${shutter}`);
  assert.equal(ld32(event), key);
  if (expected === ignore) {
    assert.equal(R[SP], sp);
  } else {
    const frame = expected === direct ? 36 : 24;
    assert.deepEqual([R[0], R[3], R[4], R[5], R[SP]], [id, 0x12345678, receiver, event, sp - frame]);
  }
}

function rows(patched) {
  const first = patched ? 0x7e126700 : 0x7ec499fc;
  assert.deepEqual([word(0x7e9ff856), word(0x7e9ff85c)], [first, first], 'scan and initial sentinel check');
  assert.deepEqual(dbgRead(first, 224), dbgRead(0x7ec499fc, 224));
  const list = [6, 2075, 16, 9, 2255, 85, 296, 384, 271, 451, 595, 2338, 2346, 2347];
  if (patched) list.push(111);
  for (const [i, id] of list.entries()) {
    begin(0x7e9ff854);
    st32(sp + 4, id);
    stop(0x7e9ff876);
    const row = first + i * 16;
    const setting = id === 2346 ? 6 : id === 2347 ? 9 : id;
    assert.deepEqual([R[6], R[0]], [row, setting]);
    if (id === 111 || id === 271) {
      assert.deepEqual([0, 4, 8, 12].map(off => ld32(row + off)), [id, id, 2000, 0x5808]);
    }
  }
  begin(0x7e9ff854);
  st32(sp + 4, patched ? 2001 : 111);
  stop(0x7e9ff949);
  assert.equal(R[6], first + 16 * list.length, 'terminator');
  begin(0x7e9ff92e);
  st32(sp + 4, 111);
  stop(0x7e9ff936, 0x7e9ff949);
  assert.equal(R[PC], patched ? 0x7e9ff949 : 0x7e9ff936, 'preset write');
}

function exercise(file) {
  const { rom, stock: original } = readBin(file, 'E108');
  assert.equal(original, file === stock);
  initMemory(32 << 20);
  resetInterp();
  addRegion({ base, size: rom.length, off: DRAM_OFF, kind: K_RAM, name: 'MAIN' });
  addRegion({ base: 0x60520000, size: 65536, off: DRAM_OFF + 0x1000000, kind: K_RAM, name: 'UI_IN' });
  dbgWrite(base, rom);
  if (!original) {
    assert.equal(dbgRead(0x7e9f9c9d, 1)[0], 0xdc);
    assert.equal((0x7e9f9c9d + offset(0x7e9f9c9e)) >>> 0, 0x7e126800, 'installed dispatch');
    assert.equal(createHash('sha256').update(dbgRead(0x7e126800, 87)).digest('hex'),
      '4793af060fdc668f4b4b81bac830641edd3bb4c8384a49716afa61cfdca7b1c5');
  }
  rows(!original);
  for (const key of [fn, magnify, 0x01000022, 0x0100002e, 0x01000006, 0x02000023]) {
    for (const id of [...native, 44, 106, 2000, 2268, 2344, 15132, 0x1006f, 0x1010f]) {
      if (id !== 271) route(key, id, 255, 3, native.includes(id) ? direct : custom);
    }
    for (const id of [111, 271]) {
      for (const index of [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 255]) {
        for (const shutter of [0, 1, 2, 3]) {
          const shortcut = !original && (key === fn || key === magnify);
          const ready = [0, 1, 2, 8].includes(index) && shutter === 0;
          route(key, id, index, shutter, shortcut ? (ready ? direct : ignore) : (id === 271 ? direct : custom));
        }
      }
    }
  }
}

test('E108: native direct actions include Aspect but omit Picture Mode', () => exercise(stock));
if (image) test('E108: only idle P/A/S/M Fn and Magnify open the two direct actions', () => exercise(image));
