// Read the setting directory as 0x7E140C57 does. Live Control can have
// a pending selection in the second directory. Check committed values
// after OK, rather than inferring the selection from the highlighted icon.
import assert from 'node:assert/strict';
import { press } from './menu.mjs';

function setting(e, tag) {
  let row = 0x603b9f28 + 8 * (tag >>> 4);
  if (e.r16(0x603b9f24) && e.r32(row + 0x8004)) row += 0x8000;
  assert.equal(e.r16(row), tag, 'setting tag');
  const address = e.r32(row + 4);
  assert.ok(address, 'missing setting');
  return e.r8(address);
}

// Drive item 2075 is a tuple. Checking only its sequential byte
// cannot distinguish single from a timer, or the two burst speeds.
const drive = [0x8391, 0x85b1, 0x9a01, 0x8081, 0x8e61, 0x8e71, 0x99e1];
const single = [0, 0, 0, 0, 2, 0, 0];
const burst = [[1, 2, 1, 0, 2, 0, 0], [1, 0, 1, 0, 2, 0, 0]];

function check({ e }, mode, tuple) {
  assert.equal(setting(e, 0x9481), mode, 'saved Picture Mode');
  assert.equal(e.r8(0x605ea1e3), mode, 'live Picture Mode');
  assert.deepEqual(drive.map(tag => setting(e, tag)), tuple, 'committed Drive');
}

function keys(lab, path) {
  for (const key of path.split(' ')) press(lab, key);
}

export function driveFirst(lab, speed, restricted) {
  check(lab, 2, single);
  keys(lab, speed === 0 ? 'OK DOWN RIGHT OK' : 'OK DOWN RIGHT RIGHT OK');
  check(lab, 2, burst[speed]);
  keys(lab, 'OK UP UP RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT OK');
  check(lab, 101, restricted ? single : burst[speed]);
}

export function filmFirst(lab, restricted) {
  keys(lab, 'OK UP RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT OK');
  check(lab, 101, single);
  keys(lab, 'OK DOWN DOWN RIGHT OK');
  check(lab, 101, restricted ? [0, 0, 0, 1, 12, 0, 0] : burst[0]);
  keys(lab, 'OK LEFT OK');
  check(lab, 101, single);
}
