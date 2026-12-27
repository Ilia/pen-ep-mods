import assert from 'node:assert/strict';

export function tagValue(bytes, ifd, tag, type, count) {
  const length = bytes.readUInt16LE(ifd);
  assert.ok(ifd >= 8 && ifd + 6 + length * 12 <= bytes.length, 'invalid MakerNote directory');
  const entries = Array.from({ length }, (_, i) => ifd + 2 + i * 12);
  const found = entries.filter(at => bytes.readUInt16LE(at) === tag);
  assert.equal(found.length, 1, `MakerNote tag ${tag.toString(16)}`);
  const [at] = found;
  assert.equal(bytes.readUInt16LE(at + 2), type);
  if (count !== undefined) assert.equal(bytes.readUInt32LE(at + 4), count);
  return [bytes.readUInt32LE(at + 8), bytes.readUInt32LE(at + 4)];
}

export function makerNote({ tiff, exif }) {
  const [at, length] = tagValue(tiff, exif, 0x927c, 7);
  assert.ok(at + length <= tiff.length, 'truncated MakerNote');
  const maker = tiff.subarray(at, at + length);
  assert.equal(maker.toString('hex', 0, 12), '4f4c594d5055530049490300');
  return maker;
}
