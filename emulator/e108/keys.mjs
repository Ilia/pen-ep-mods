// E-P5 1.8 UI_IN. The ADC decoder returns a one-hot sample. The key
// task compares it with the previous sample, then dispatches each edge.
import assert from 'node:assert/strict';
import { R, PC, SP, A0, D0 } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { ld8, ld16, ld32, st8, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const groups = 0x7e4237b0, emit = 0x7e1ccf76;
const ladder = [0x89, 7, 0x84, 6, 0x87, 8, 5, 0x1205];
const limits = [0, 19, 63, 110, 161, 215, 273, 332, 392, 637];

function sample({ enter, until, done, stack }, adc) {
  enter(0x7e1ce1cb, 12);
  R[D0] = adc;
  R[A0 + 1] = 0xffff; // The decoder must clear its result for a released key.
  until(done);
  assert.equal(R[SP], stack);
  return R[D0];
}

function transition({ enter, until, stack, ctx, done }, group, before, after, expected) {
  // Same call frame as 0x7E1CC9A1. Supply the two bytes in scratch
  // memory; use the actual group's bit count, records and polarity.
  enter(0x7e1cce00, 56);
  const desc = groups + 12 * group;
  R[D0] = ld8(desc + 9);
  R[D0 + 1] = 1;
  R[A0] = ctx;
  R[A0 + 1] = ctx + 4;
  st8(ctx, after);
  st8(ctx + 4, before);
  st32(stack + 4, ld32(desc));
  until(done, emit);
  assert.equal(ld8(ctx + 4), after, 'E108 UI_IN saved sample');
  if (before === after) {
    assert.equal(R[PC], done, 'E108 repeated level emitted an edge');
    assert.equal(R[SP], stack);
  } else {
    assert.deepEqual([R[PC], R[D0]], [emit, expected], 'E108 UI_IN key edge');
  }
}

export function checkKeys(lab) {
  // Stop at the first instruction of the emitter, before it can alter registers.
  assert.equal(0x7e1cce8d + ld16(0x7e1cce8e), emit, 'E108 UI_IN dispatch target');
  for (const [index, id] of ladder.entries()) {
    const pressed = sample(lab, limits[index]);
    assert.equal(pressed, 1 << index, 'E108 ADC lower limit');
    assert.equal(sample(lab, limits[index + 1] - 1), pressed, 'E108 ADC upper limit');
    transition(lab, 6, 0, pressed, 0x02000000 | id);
    transition(lab, 6, pressed, pressed);
    transition(lab, 6, pressed, 0, 0x02010000 | id);
  }
  // The ninth interval sets bit 8; the group 6 sender passes only one byte.
  assert.equal(sample(lab, 392), 256, 'E108 ADC ninth interval');
  assert.equal(sample(lab, 636), 256, 'E108 ADC last interval');
  assert.equal(sample(lab, 637), 0, 'E108 ADC release');
  assert.equal(sample(lab, 1023), 0, 'E108 ADC maximum');
  // Four active-low switches in the first byte of group 7. Check the
  // GIO mapping independently of the key records the sender reads.
  for (const [bit, pin, id] of [[2, 0x31, 0x120a], [3, 0x32, 0x1209], [4, 0x35, 4], [6, 0x42, 0x120b]]) {
    const at = 0x7e4234dc + 12 * bit, pressed = 0xff ^ (1 << bit);
    assert.deepEqual([ld32(at), ld32(at + 4), ld32(at + 8)], [pin, 3, 0], 'E108 UI_IN pin');
    transition(lab, 7, 0xff, pressed, 0x02000000 | id);
    transition(lab, 7, pressed, pressed);
    transition(lab, 7, pressed, 0xff, 0x02010000 | id);
  }
}
