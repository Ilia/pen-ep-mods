import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

// The first guest transfer begins at the vector page. Nothing in that
// transfer proves that a physical loader includes changes before it.
export function checkPreload(rom) {
  assert.equal(createHash('sha256').update(rom.subarray(0, 0xefe0)).digest('hex'),
    'dbca7b6f048177e4a7f29877b7952ae9aeb25431b2c6a2828378aaa03d404a55',
    'unverified E108 reset preload');
}
