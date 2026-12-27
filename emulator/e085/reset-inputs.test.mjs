import assert from 'node:assert/strict';
import test from 'node:test';
import { resetInputs } from './reset-inputs.mjs';

test('E085: cold boot samples the attached card independently of lens and shutter', () => {
  for (const card of [null, new Uint8Array(512)]) {
    for (const initial of [0, 0x0c, 0x1f, 0x85]) {
      const e = { ports: initial, pins: new Map([[0xbe, 0], [0x35, 0]]) };
      resetInputs(e, card);
      assert.equal(e.ports, (initial & ~0x16) | (card ? 0x16 : 0x12));
      assert.deepEqual(e.pins, new Map([[0x35, 0], [0xbe, 1], [0xa0, 1], [2, 1], [3, 1],
        [0x05000005, 1], [0x0500000b, 1], [0x05000011, 1]]));
    }
  }
});
