import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

// MAIN up to the vector page is supplied by the host. The only reviewed
// exception is the immediate operand of the existing segment-1 read.
// In particular, do not accept code or data added in prefix padding.
export function checkPreload(rom) {
  const hash = createHash('sha256').update(rom.subarray(0, 0xebe0)).digest('hex');
  if (hash === '3f4050de605320415f86c88d687c249a131d3a6efb6e1a474457c2545200fad3') return;
  assert.equal(hash, '236af38d6d34be0a371283bd91bf283097bdf081ad1af5d7f9146ef82d278028',
    'unreviewed E085 reset preload');
  console.error('E085 emulator assumes the first-stage loader supplies the extended copy limit at 0x6E60190C');
}
