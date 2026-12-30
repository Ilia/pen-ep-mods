import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

// Composite over the same neutral video as the shooting replay. The crop
// includes transparent pixels and can catch a lingering native icon.
const outlined = {
  100: [1088, 'c3792e29c139e8759294fced14c0658348b7e9642f34b66d9b19b7d92d68ca12'],
  50: [952, 'd81c674126eb629c2b4878e063f9b7689590e3c2c744ac48434202cd47b4e776'],
};
const boxed = {
  100: [3744, '123b374de6221f802e98228b1506c9c88ed3e9bf15f0186c1d50dd53e85dd3f4'],
  50: [3744, '03fa6dab1cf314b5b241397e8730df71000d073f8ddc331945a8089929c08b65'],
};

export function checkBattery(rgb, value, small) {
  const [x, y, w, h] = small ? [24, 56, 72, 24] : [48, 12, 104, 36];
  const [pixels, digest] = (small ? outlined : boxed)[value];
  const hash = createHash('sha256');
  for (let row = y; row < y + h; row++) {
    const start = 3 * (row * 720 + x);
    hash.update(rgb.subarray(start, start + w * 3));
  }
  assert.equal(hash.digest('hex'), digest, `${value}% on LCD`);
  return pixels;
}
