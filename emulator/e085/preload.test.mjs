import assert from 'node:assert/strict';
import test from 'node:test';
import { STOCK } from '../check_e085_lv.mjs';
import { openLab } from './lv.mjs';
import { checkPreload } from './preload.mjs';

test('E085: reject extra host-supplied reset bytes even with the reviewed copy limit', async t => {
  const { fw } = await openLab(STOCK);
  const rom = Buffer.from(fw.rom);
  const notices = t.mock.method(console, 'error', () => {});
  for (const end of [0x6ea6c974, 0x6ea80000]) {
    rom.writeUInt32LE(end, 0x4ec);
    rom[0xebe0] ^= 1; // First byte supplied by a guest request.
    checkPreload(rom);
    for (const offset of [0, 0x4ea, 0x4ef, 0x7400, 0xebdf]) {
      rom[offset] ^= 1;
      assert.throws(() => checkPreload(rom), /unreviewed E085 reset preload/);
      rom[offset] ^= 1;
    }
  }
  assert.equal(notices.mock.callCount(), 1);
  assert.match(notices.mock.calls[0].arguments[0], /assumes.*0x6E60190C/);
});
