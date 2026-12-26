import assert from 'node:assert/strict';
import test from 'node:test';
import { checkPhoto } from './photo.mjs';

// Minimal little-endian APP1 with a second copy of the description outside
// the segment. The guest recording tests supply real FAT directory entries.
function photo() {
  const bytes = Buffer.from([
    'ffd8ffe1006c457869660000', '49492a0008000000',
    '0200', '0e0102002000000044000000', '698704000100000026000000', '00000000',
    '0200', '02a0040001000000e0080000', '03a0040001000000d00b0000', '00000000',
    '00'.repeat(64),
  ].join(''), 'hex');
  bytes.write('OLYMPUS DIGITAL CAMERA', 80);
  bytes.copy(bytes, 112, 80, 112);
  return { data: () => bytes, size: bytes.length };
}

test('E085 photo: require both EXIF dimensions and the primary description', () => {
  const file = photo();
  checkPhoto(file, 2272, 3024);
  assert.throws(() => checkPhoto(file, 4032, 3024), /EXIF width/);
  assert.throws(() => checkPhoto(file, 2272, 2272), /EXIF height/);
  assert.throws(() => checkPhoto(file, 2272, 3024, 'Velvia'), /OLYMPUS DIGITAL CAMERA/);
  file.size++;
  assert.throws(() => checkPhoto(file, 2272, 3024), assert.AssertionError);
});

test('E085 photo: refuse damaged headers, duplicate fields and pointers into the payload', () => {
  for (const [offset, hex, reason = assert.AssertionError] of [
    [0, '00'], [4, '000f', /invalid APP1 length/], [4, 'ffff', /invalid APP1 length/],
    [6, '00'], [12, '00'], [16, '04000000', /directory outside APP1/],
    [16, '63000000', /directory outside APP1/], [20, '0800', /truncated TIFF directory/],
    [22, '0f01', /tag 10e/], [24, '04'], [26, '1f'], [30, '64000000', /description outside APP1/],
    [34, '0e01', /tag 10e/], [42, 'ffffffff', /directory outside APP1/],
    [52, '03a0', /tag a002/], [80, '41', /ALYMPUS/], [111, '20', /unterminated ImageDescription/],
  ]) {
    const file = photo();
    file.data().write(hex, offset, 'hex');
    assert.throws(() => checkPhoto(file, 2272, 3024), reason, `damage at ${offset}`);
  }
});
