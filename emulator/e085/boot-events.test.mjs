import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { observeEvents } from './boot-events.mjs';

function trace(rows, stale = false) {
  const cpu = { R: new Uint32Array(8) };
  const record = { fn: () => e.evLog.push([e.evLog.length + 100, cpu.R[0] | 0]) };
  const e = { hooks: new Map([[0x6ee1eaea, record]]), evLog: [], r32(at) {
    assert.equal(at, cpu.R[6] + 24);
    return cpu.R[6] - 1000;
  } };
  const report = observeEvents(e, cpu);
  for (const [receiver, id] of rows) {
    cpu.R[6] = receiver + 1000;
    cpu.R[0] = id;
    record.fn();
  }
  if (stale) e.evLog.pop();
  return report();
}

test('E085: boot requires every ordered OXF delivery at each destination', () => {
  const digest = createHash('sha256').update('[[9,0],[22,1],[-9,0],[22,2],[9,0]]').digest('hex');
  const expected = `5 across 3 destinations: ${digest}`;
  assert.equal(trace([[1, 9], [2, 22], [1, -9], [3, 22], [1, 9]]), expected);
  assert.equal(trace([[8, 9], [6, 22], [8, -9], [7, 22], [8, 9]]), expected);
  for (const bad of [
    [[6, 22], [7, 22], [8, 9], [8, -9], [8, 9]],
    [[1, -9], [2, 22], [1, 9], [3, 22], [1, 9]],
    [[1, 9], [2, 22], [2, -9], [3, 22], [1, 9]],
    [[1, 9], [2, 22], [1, -9], [3, 22], [1, 8]],
    [[1, 9], [2, 22], [1, -9], [3, 22]],
  ]) assert.notEqual(trace(bad), expected);
  assert.throws(() => trace([[0, 9]]), /missing OXF destination/);
  assert.throws(() => trace([[1, 9]], true), /incomplete OXF log/);
});
