// E108 has two distinct numbering schemes for White and Black. Exercise
// the application, the service's range check and the live job separately.
import assert from 'node:assert/strict';
import test from 'node:test';
import { stock } from './boot.mjs';
import { readBin } from '../../third_party/om-emu/emu/host/boot.mjs';
import { R, S, PC, SP, MDR } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st16, st32, ld16, ld32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const base = 0x7e101020, sp = 0x60208000, object = 0x60209000, input = 0x6020a000;
const done = 0x6020b000, getter = 0x7e9f590f, service = 0x7ea0b263;
const main = readBin(stock, 'E108').rom;

function load() {
  initMemory(32 << 20);
  resetInterp();
  addRegion({ base, size: main.length, off: DRAM_OFF, kind: K_RAM, name: 'MAIN' });
  addRegion({ base: 0x60200000, size: 0x100000, off: DRAM_OFF + 0x1000000, kind: K_RAM, name: 'peaking' });
  addRegion({ base: 0x605de000, size: 4096, off: DRAM_OFF + 0x1100000, kind: K_RAM, name: 'live settings' });
  dbgWrite(base, main);
}

function begin(pc) {
  R.fill(0);
  R[PC] = pc;
  R[SP] = sp;
  R[MDR] = done;
  st32(sp, done);
  S.insns = 0;
  S.limit = 500;
  S.fault = null;
}

function stop(pc, frame = 0) {
  setBreakpoints([pc]);
  assert.equal(run(S.limit), RUN_BP, `peaking at ${R[PC].toString(16)}`);
  assert.deepEqual([R[PC], R[SP]], [pc, sp - frame]);
}

// Supply the two services at their real call boundaries. Their native
// return instructions pop the frames created by the application.
function setting(id, value) {
  stop(getter, 24);
  assert.equal(R[0], id);
  R[0] = value;
  R[PC] = 0x7e9f5955;
}

function request(button, enabled, value, expected) {
  begin(button ? 0x7e9fc177 : 0x7ea0752a);
  R[2] = 3;
  if (!button) setting(571, enabled);
  if (button || enabled === 1) setting(570, value);
  stop(service, 12);
  assert.equal(R[4], button ? 0x7ec47ca8 : 0x7ec630c4);
  R[4] = object;
  R[PC] = 0x7ea0b27c;
  stop(0x7e6ab706);
  assert.deepEqual([R[4], R[5], R[0], R[1]], [object, expected, button ? 0 : 1000, button ? 0 : 3]);
}

test('E108: Peaking button and MF Assist translate White and Black independently', () => {
  load();
  begin(0x7e6a81be);
  R[4] = object;
  stop(done);
  assert.equal(ld32(object), 0x7e902eb4);
  assert.equal(ld32(ld32(object) + 100), 0x7e6ab706);
  for (const [value, colour] of [[1, 2], [2, 1], [0, 1], [3, 1], [4, 1], [255, 1]]) {
    request(true, 0, value, colour);
    request(false, 1, value, colour);
    request(false, 0, value, 0);
    request(false, 2, value, 0);
  }
});

test('E108: startMFAssist sends only codes 0–2 to the normal request path', () => {
  load();
  for (const colour of [0, 1, 2, 3, 4, 255, 0x10001]) {
    begin(0x7e64c0d9);
    R[2] = 3;
    R[7] = 0x5555;
    st32(sp + 16, colour);
    if (colour > 2) {
      stop(0x7e64c117);
      assert.equal(R[7], 0);
    } else {
      stop(0x7e64c12c);
      assert.equal(R[7], colour);
      // Supply the allocated object and callback, then let the firmware
      // build the complete request including its base-class fields.
      st32(sp + 20, 1000);
      R[PC] = 0x7e64c144;
      R[4] = input;
      R[6] = object;
      st32(object + 44, 0x12345678);
      stop(0x7e64c151);
      assert.deepEqual([ld32(object), ld16(object + 4), ld32(object + 28), ld16(object + 32),
        ld32(object + 36), ld32(object + 40), ld32(object + 44)],
        [0x7e8d1808, 0x4027, input, 1000, 3, colour, 0x12345678]);
    }
  }
});

function live(colour, restrictions, mode) {
  begin(0x7e70202a);
  R[4] = object;
  R[0] = colour;
  st32(object + 388, 0x55);
  st32(object + 392, restrictions);
  stop(done);
  assert.equal(ld32(object + 388), colour);
  begin(0x7e6ff6ee);
  R[4] = object;
  R[5] = input;
  st32(input, mode);
  st32(sp - 188 + 32, 0x5555aaaa);
  stop(0x7e6ff768, 188);
  const packet = ld32(R[SP] + 20);
  assert.equal(packet, sp - 188 + 32);
  assert.equal(ld16(packet), 0xaaaa);
  assert.equal(ld32(object + 392), restrictions);
  const flags = ld16(packet + 2);
  // The consumer translates bit 15 into bit 14 in a separate word.
  st32(0x605de220, 0x0123abcd);
  begin(0x7e3664b8);
  R[4] = packet + 2;
  stop(0x7e3664d0);
  assert.equal(ld32(0x605de220), flags & 0x8000 ? 0x4123abcd : 0x0123abcd);
  return flags;
}

test('E108: peaking sets only live-job bit 15 and obeys all four restriction bits', () => {
  load();
  for (const colour of [0, 1, 2]) {
    for (const mode of [0, 1, 2, 3, 4]) {
      for (let mask = 0; mask < 256; mask++) {
        const flag = colour !== 0 && mask < 16 ? 0x8000 : 0;
        assert.equal(live(colour, mask, mode), flag | (mode === 4 ? 0 : mode));
      }
    }
  }
});

function parameters(mode, second, colour) {
  const params = object + 256;
  const expected = Buffer.alloc(128, 0x55);
  dbgWrite(params, expected);
  st32(object + 96, params);
  st16(input + 6, mode);
  begin(second ? 0x7e407587 : 0x7e4072d0);
  st32(sp + 28, object);
  st32(sp + 32, input);
  R[2] = 188;
  R[6] = object + 96;
  R[7] = input + 6;
  stop(second ? 0x7e4075db : 0x7e40731f);
  if (colour) expected[87] = 3;
  if (!colour || !second) expected[97] = colour ? 14 : 0;
  expected[98] = (second ? 4 : 2) + (colour ? 8 : 0);
  expected[109] = colour;
  assert.deepEqual(Buffer.from(dbgRead(params, 128)), expected);
}

test('E108: both peaking ISP passes and signed blend weights preserve neighbouring modes', () => {
  load();
  for (const [mode, colour, weight] of [[187, 0, 0xff00], [188, 1, 0x0800], [189, 2, 0xf800], [190, 0, 0xff00]]) {
    parameters(mode, false, colour);
    parameters(mode, true, colour);
    begin(0x7e407708);
    st16(input + 6, mode);
    R[6] = input + 6;
    R[7] = object;
    st32(object + 32, 0x55555555);
    st32(object + 36, 0x55555555);
    stop(0x7e40775a);
    assert.deepEqual([ld16(object + 32), ld16(object + 34), ld16(object + 36), ld16(object + 38)],
      [colour ? 2048 : 256, weight, colour ? 0x310 : 0x210, 0x5555]);
  }
});
