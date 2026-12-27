import assert from 'node:assert/strict';
import test from 'node:test';
import { checkRecording } from './recording.mjs';

test('E108: paired recording needs both writers and an uninterrupted review pause', () => {
  // Stock ART 1, RAW selected. Release can finish on either side of the
  // pause but never between the request and its acknowledgement.
  const order = [
    0x02000100, '109/0', ['109/0', 0], 0x02000101, '109/b',
    '113/1b', ['113/1b', 0], '113/1c', ['113/1c', 0], ['109/b', 0],
    'EXIF', 'EXIF', 0x02010101, 0x02010100, '109/7',
    '113/1b', ['113/1b', 0], ['109/7', 0], '113/1c', ['113/1c', 0],
  ];
  const recording = ['88/10', 'EXIF', 'EXIF', ['88/10', 0], '88/13', ['88/13', 0]];
  const trace = { order, recording, video: [[751, 1], [990, 2]] };
  const check = value => checkRecording(value, 1, 1000, true);
  check(trace);
  const early = order.slice();
  early.splice(15, 3, order[17], order[15], order[16]);
  check({ ...trace, order: early });
  const mixed = order.slice();
  mixed.splice(15, 3, order[15], order[17], order[16]);
  assert.throws(() => check({ ...trace, order: mixed }), assert.AssertionError);
  for (const field of ['order', 'recording']) {
    for (const [i, event] of trace[field].entries()) {
      const bad = structuredClone(trace);
      bad[field].splice(i, 1);
      assert.throws(() => check(bad), assert.AssertionError);
      if (Array.isArray(event)) {
        bad[field].splice(i, 0, [event[0], 1]);
        assert.throws(() => check(bad), assert.AssertionError);
      }
    }
  }
  for (const video of [[[750, 1], [980, 2]], [[980, 0], [990, 2]], [[980, 2], [990, 2]]]) {
    assert.throws(() => check({ ...trace, video }), /frozen video/);
  }
});
