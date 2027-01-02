// E085 MOV arms a one-shot timer for seven ART previews. Run the actual
// timer service at the earliest unmasked instruction and again just before
// dispatch. The lab clock normally misses the gap between those two.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { BASE, ROM_LEN } from './lv.mjs';
import { R, S, SP, PC, PSW, MDR } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, ld8, ld16, ld32, st16 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const file = process.env.E085_POSITION_MAIN;
const stack = 0x80000, stub = 0x10000, timer = 0x604433cc, busy = 0x60605fae;

function step(start, ...stops) {
  R[PC] = start;
  S.insns = 0;
  S.limit = 20000;
  S.fault = null;
  setBreakpoints(stops);
  assert.equal(run(S.limit), RUN_BP, `MOV timer at ${R[PC].toString(16)}: ${JSON.stringify(S.fault)}`);
  return R[PC];
}

function tick() {
  const interrupted = R.slice();
  R[4] = timer;
  R[5] = 0x6e640428;
  R[SP] = 0x70000;
  step(stub, stub + 2);
  assert.equal(R[SP], 0x70000);
  R.set(interrupted);
}

function init(main) {
  initMemory(20 << 20);
  resetInterp();
  for (const [i, base] of [0, 0x60400000, 0x60600000, 0x6e600000].entries()) {
    addRegion({ base, size: (i === 3 ? 14 : 1) << 20, off: DRAM_OFF + i * 0x100000, kind: K_RAM, name: 'timer' });
  }
  dbgWrite(BASE, main);
  dbgWrite(stub, Buffer.from([0xf0, 0xf1])); // calls (a1)
  R.fill(0);
  R[SP] = stack;
  R[PSW] = 0xf00;
  step(0x6e64033d, 0x6e640367); // initialise all 16 slots
}

function arm(delay, early) {
  st16(stack + 48, delay);
  // The timer allocator restores its own mask first. Stop at MOV's
  // restore, then at its return address, before MOV can write anything.
  step(0x6e89d209, 0x6e64006d);
  assert.deepEqual([R[0], R[1], R[4], R[5]], [1, delay, 0x6e89cd1b, busy - 14]);
  step(R[PC], R[MDR]);
  step(R[PC], 0x6e623b40);
  step(R[PC], R[MDR]);
  assert.equal(R[PSW] & 0xf00, 0xf00);
  assert.deepEqual([ld16(timer + 4), ld32(timer + 12), ld32(timer + 16), ld16(timer + 20)],
    [1, 0x6e89cd1b, busy - 14, Math.floor(delay / 10) + 1]);
  if (early) tick();
  step(R[PC], 0x6e89d24d);
  if (!early) tick();
  assert.equal(R[SP], stack);
  // Skip the image operation itself; exercise MOV's real skip counter.
  step(0x6e89d2e8, 0x6e89d301);
  for (let skipped = 0; skipped <= 255; skipped++) {
    step(0x6e89ba50, 0x6e89ba69);
    if (step(0x6e89d209, 0x6e89d216, 0x6e89d2e8) === 0x6e89d216) {
      return [skipped, ld8(busy), ld16(timer + 4)];
    }
    step(0x6e89d2e8, 0x6e89d301);
    tick();
    tick();
  }
  assert.fail('MOV did not resume after counter wrap');
}

if (file) test('E085: ART cannot lose expiry when MOV restores interrupts', () => {
  const main = readFileSync(file);
  assert.equal(main.length, ROM_LEN);
  for (const [delay, skipped] of [[85, 4], [50, 3], [0, 0]]) {
    for (const early of [false, true]) {
      init(main);
      assert.deepEqual(arm(delay, early), [skipped, 0, 0], `delay ${delay}, early ${early}`);
    }
  }
});
