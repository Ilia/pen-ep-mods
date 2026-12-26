import assert from 'node:assert/strict';
import test from 'node:test';
import { checkAspectHooks } from './aspect-hooks.mjs';

test('E085: an incomplete aspect window cannot fall back to the five-cell replay', () => {
  const sites = [
    [0x6f0b7357, 'f1e2001da1', 'dca9759cff'],
    [0x6f0b35cf, '5f142309f043', 'dca1b39cffcb'],
    [0x6f0c0eba, '5f102309f043', 'dcd6da9bffcb'],
    [0x6effbbe9, '5804a001c815', 'dcc72ea8ffcb'],
    [0x6f0468a0, 'a002c822a004', 'dc4082a3ffcb'],
    [0x6ea7e3e2, '5c0cfcd8a7', 'dc5e060000'],
  ];
  const memory = new Map();
  const e = { rd: (pc, n) => memory.get(pc).subarray(0, n) };
  for (const version of [1, 2]) {
    for (const row of sites) memory.set(row[0], Buffer.from(row[version], 'hex'));
    assert.equal(checkAspectHooks(e), version === 2);
    for (const [pc] of sites) {
      const bytes = memory.get(pc);
      for (let i = 0; i < bytes.length; i++) {
        bytes[i] ^= 1;
        assert.throws(() => checkAspectHooks(e), /aspect hook/);
        bytes[i] ^= 1;
      }
    }
  }
});
