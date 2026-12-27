import assert from 'node:assert/strict';

export function checkRecording(trace, slot, now, paired = false) {
  const copies = paired ? ['EXIF', 'EXIF'] : ['EXIF'];
  const expected = ['88/10', ...copies, ['88/10', 0]];
  if ([0, 1, 3, 4, 8].includes(slot)) expected.push('88/13', ['88/13', 0]);
  assert.deepEqual(trace.recording, expected, 'native recording replies');
  const pause = ['113/1b', ['113/1b', 0]], release = ['109/7', 0];
  const review = trace.order[13 + copies.length] === '113/1b' ? [...pause, release] : [release, ...pause];
  assert.deepEqual(trace.order, [
    0x02000100, '109/0', ['109/0', 0], 0x02000101,
    '109/b', ...pause, '113/1c', ['113/1c', 0], ['109/b', 0],
    ...copies, 0x02010101, 0x02010100, '109/7', ...review, '113/1c', ['113/1c', 0],
  ]);
  const video = trace.video.filter(([t]) => now - t < 250).map(([, address]) => address);
  assert.ok(new Set(video).size >= 2 && video.every(Boolean), 'frozen video after review');
}
