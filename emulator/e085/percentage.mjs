import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

// Composite over the same neutral video as the shooting replay. The crop
// includes transparent pixels and can catch a lingering native icon.
const outlined = {
  100: [1236, '9e342d5eb92dce68b18c1c4a142874dbe0d9c3bb5ba3c6fad4845b4f085a427b'],
  50: [984, '762e4c97c6708af82604ddd8e2286991cf5d0b135fb2f878434c2a135a7c3572'],
};
const count = {
  100: [1248, '8df5718c26fb9c5fe30761d5d1e8ab3f14f78f12cc7ad930c1df48ea2d02776a'],
  50: [1076, '54c9a9c5eb6dec36ba792b0bc3463737278a1ab79dfed89ada0d95272392a7c9'],
};
const native = {
  100: [0, 'd614a287aaf4975ef30bb77fda4b9b008d6d1c339e890ad6cd8b86336c1b8d8d'],
  50: [0, '09f38616d55463268802e294baa91cac72d29a9e7158eed3fe00946e1858bfc2'],
};
const boxed = {
  100: [3744, '123b374de6221f802e98228b1506c9c88ed3e9bf15f0186c1d50dd53e85dd3f4'],
  50: [3744, '03fa6dab1cf314b5b241397e8730df71000d073f8ddc331945a8089929c08b65'],
};

export function checkBattery(rgb, value, style) {
  const [x, y, w, h] = { native: [24, 55, 72, 28], count: [24, 56, 72, 28], outlined: [24, 56, 72, 24], boxed: [48, 12, 104, 36] }[style];
  const [pixels, digest] = { native, count, outlined, boxed }[style][value];
  const hash = createHash('sha256');
  for (let row = y; row < y + h; row++) {
    const start = 3 * (row * 720 + x);
    hash.update(rgb.subarray(start, start + w * 3));
  }
  assert.equal(hash.digest('hex'), digest, `${value}% on LCD`);
  return pixels;
}
