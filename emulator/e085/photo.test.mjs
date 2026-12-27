import assert from 'node:assert/strict';
import test from 'node:test';
import { checkBurstFiles, checkPhoto } from './photo.mjs';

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

test('E085 burst: the second film must preserve every earlier file on the card', () => {
  function shot(n, name) {
    const file = photo();
    file.path = `/DCIM/100OLYMP/P101${n}.JPG`;
    file.data().writeUInt32LE(4032, 60);
    file.data().fill(0, 80, 112).write(name, 80);
    file.data()[143] = Number(n);
    return file;
  }
  const pair = [shot('0002', 'LEICA M'), shot('0001', 'LEICA M')];
  const previous = checkBurstFiles(pair, [], 2, 'LEICA M');
  assert.equal(previous.length, 2);
  assert.notEqual(previous[0], previous[1]);
  const all = [...pair, shot('0003', 'PRO-MIST'), shot('0004', 'PRO-MIST')];
  const check = () => checkBurstFiles(all, previous, 2, 'PRO-MIST');
  assert.deepEqual(check().slice(0, 2), previous);
  assert.throws(() => checkBurstFiles(pair.slice(1), [], 1, 'LEICA M'), /only 1 exposure/);
  assert.throws(() => checkBurstFiles(all, previous, 3, 'PRO-MIST'), /one file per exposure/);
  for (const file of pair) {
    file.size++;
    assert.throws(check, /previous burst size/);
    file.size--;
    file.data()[143] ^= 1;
    assert.throws(check, /previous burst changed/);
    file.data()[143] ^= 1;
  }
  for (const file of all.slice(2)) {
    file.size++;
    assert.throws(check, assert.AssertionError);
    file.size--;
    file.data().write('LEICA M\0', 80);
    assert.throws(check, /LEICA M/);
    file.data().write('PRO-MIST', 80);
  }
  all[2].path = all[3].path;
  assert.throws(check, /P1010003/);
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
