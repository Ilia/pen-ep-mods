// E108 single exposure, no lens. S-CAM owns the primary completion.
// The sequencer also interrupts the secondary callback with a bit in d1.
import assert from 'node:assert/strict';
import { jmpBytes } from '../e085/frames.mjs';

const prepare = 0x7e26f5f6, expose = 0x7e26f795;
const phases = new Map([
  [prepare, [0x7e26f5d3, 0x440000, 0x11c00, [0x400000, 0x40000]]],
  // The two-stage handler changes from event 29 to event 28.
  // On a repeat shot the guest can already be waiting for 28 alone.
  [expose, [0x7e26f7a3, 0x214480c4, 0x11c20,
    [0x20000000, 0x80, 0x400000, 0x40000, 0x40, 4, 0x1000000, 0x8000, 0x8000]]],
]);

function exponent(e, cpu) {
  // The next shift discards the bit rotated in from C. Only mark C
  // defined at these two verified exponent extractions in soft multiply.
  for (const pc of [0x7e1c5b41, 0x7e1c5b49]) {
    e.hook(pc, 'multiply exponent', () => {
      assert.deepEqual([...e.rd(pc, 5)], [0xf2, 0x83, 0xf8, 0xc7, 24], 'expected rol; lsr 24');
      cpu.R[cpu.UNDEF] &= ~cpu.C;
    });
  }
}

// 0x7E26F41F sets packet +16 to the statistics block. The 0x80
// handler copies eight saturation bins at +96 before APICAL reads them.
function saturation(e, packet) {
  const stats = e.r32(packet + 16);
  assert.equal(stats, 0x60546c30, 'unexpected still statistics buffer');
  assert.deepEqual([e.r8(stats + 80), e.r8(stats + 81)], [1, 8], 'expected eight enabled bins');
  for (let i = 0; i < 8; i++) e.w16(stats + 96 + i * 2, i === 0 ? 4096 : 0);
}

function schedule(e, packet, primary, done) {
  const [callback, mask, base, events] = phases.get(primary);
  const check = () => assert.deepEqual(
    [e.r16(packet), e.r32(packet + 40), e.r32(packet + 44), e.r32(packet + 48)],
    [7, primary, callback, mask], 'unexpected still packet');
  check();
  const phase = e.r32(0x60547188);
  if (primary === expose) assert.ok([0x7e26f89d, 0x7e26f88f].includes(phase), 'unknown exposure phase');
  for (const [i, bit] of events.entries()) {
    // Keep the last interrupt after the 16.683 ms primary completion.
    if (bit === 0x8000 && i === 7 && phase === 0x7e26f88f) continue;
    const at = base + 16 * i;
    e.wr(at, [0xfc, 0xcd, bit & 255, bit >>> 8 & 255, bit >>> 16 & 255, bit >>> 24,
      ...jmpBytes(at + 6, callback)]);
    e.at(e.labMs() + 1 + 2 * i, () => {
      check();
      if (bit === 0x8000) assert.equal(e.r32(0x60547188), i === 7 ? 0x7e26f89d : 0x7e26f88f,
        'unexpected exposure callback');
      if (bit === 0x80) saturation(e, packet);
      e.post(at, packet);
      if (i === events.length - 1) done();
    });
  }
}

// The block-transfer callback checks R1 at +44 and a second response
// at +48 (0x7E29C72E/38). The card supplies only R1. Initialise the
// unused word before submission so a fresh error still reaches the guest.
function blockTransfers(e) {
  const issue = e.sdCmd;
  e.sdCmd = (record, ...args) => {
    if (e.r32(record + 8) === 0x7e29c6e3) e.w32(record + 48, 0);
    return issue(record, ...args);
  };
}

export function attachStill({ e, cpu }) {
  // Table storage only. No encoder or compressed sensor data.
  e.block(0x99400000, 'JPEG registers');
  blockTransfers(e);
  exponent(e, cpu);
  const cam = e.hooks.get(0x7e2f89d2), submit = cam.fn;
  let busy = false;
  cam.fn = (...args) => {
    const packet = cpu.R[4] >>> 0, primary = e.r32(packet + 40);
    // The two end packets reuse the exposure callback. They get only
    // their ordinary primary completion, even while exposure is active.
    if (e.r16(packet) === 7 && phases.has(primary)) {
      assert.ok(!busy, 'overlapping still events');
      schedule(e, packet, primary, () => { busy = false; });
      busy = true;
    }
    return submit(...args);
  };
}
