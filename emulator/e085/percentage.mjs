import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

// Composite over the same neutral video as the shooting replay. The crop
// includes transparent pixels and can catch a lingering native icon.
const outlined = {
  100: [1236, '9e342d5eb92dce68b18c1c4a142874dbe0d9c3bb5ba3c6fad4845b4f085a427b'],
  50: [984, '762e4c97c6708af82604ddd8e2286991cf5d0b135fb2f878434c2a135a7c3572'],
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
