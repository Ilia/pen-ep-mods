import assert from 'node:assert/strict';
import { jmpBytes } from './frames.mjs';
import { filmBody } from './film-text.mjs';

// The normal key replay reaches only the primary handler. Check the jump
// on the secondary path too, and reject a candidate with only some hooks.
const hooks = [
  [0x6f0b7357, 'f1e2001da1', 0x6ea7e900],
  [0x6f0b35cf, '5f142309f043', 0x6ea7e970],
  [0x6f0c0eba, '5f102309f043', 0x6ea7e990],
  [0x6effbbe9, '5804a001c815', 0x6ea7eab0],
  [0x6f0468a0, 'a002c822a004', 0x6ea7eae0],
  [0x6ea7e3e2, '5c0cfcd8a7', 0x6ea7ea40],
];

export function checkAspectHooks(e) {
  const actual = hooks.map(([pc, old]) => Buffer.from(e.rd(pc, old.length / 2)).toString('hex'));
  if (hooks.every(([, old], i) => actual[i] === old)) return false;
  for (const [i, [pc, old, dest]] of hooks.entries()) {
    const jump = Buffer.from(jmpBytes(pc, dest)).toString('hex');
    assert.equal(actual[i], jump.padEnd(old.length, 'cb'), `aspect hook ${pc.toString(16)}`);
  }
  return true;
}

export function checkExtendedBody(e) {
  const serializer = Buffer.from(e.rd(0x6e8d7b5d, 5)).toString('hex');
  const names = serializer === 'dca32bfaff';
  if (!names) assert.equal(serializer, '430c2c4949', 'unexpected serializer entry');
  assert.equal(e.r32(0x6f058326), 0x6ea7f000);
  if (names) filmBody(e);
  else assert.equal(Buffer.from(e.rd(0x6ea7f000, 10)).toString('utf16le'), '%X.W\0');
}
