// Read the TIFF directories in the guest's APP1 segment. A matching string
// in the thumbnail or image payload is not evidence for ImageDescription.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

export function field(tiff, ifd, tag, type, count) {
  assert.ok(ifd >= 8 && ifd + 2 <= tiff.length, 'directory outside APP1');
  const entries = tiff.readUInt16LE(ifd);
  assert.ok(ifd + 2 + entries * 12 + 4 <= tiff.length, 'truncated TIFF directory');
  const offsets = Array.from({ length: entries }, (_, i) => ifd + 2 + 12 * i);
  const hits = offsets.filter(p => tiff.readUInt16LE(p) === tag);
  assert.equal(hits.length, 1, `tag ${tag.toString(16)}`);
  const p = hits[0];
  assert.equal(tiff.readUInt16LE(p + 2), type);
  assert.equal(tiff.readUInt32LE(p + 4), count);
  return tiff.readUInt32LE(p + 8);
}

export function checkPhoto(file, width, height, description = 'OLYMPUS DIGITAL CAMERA') {
  const data = Buffer.from(file.data());
  assert.equal(data.length, file.size);
  assert.equal(data.readUInt32BE(0), 0xffd8ffe1);
  const end = 4 + data.readUInt16BE(4);
  assert.ok(end >= 20 && end <= data.length, 'invalid APP1 length');
  assert.equal(data.toString('hex', 6, 12), '457869660000');
  const tiff = data.subarray(12, end);
  assert.equal(tiff.readUInt32LE(0), 0x002a4949);
  const root = tiff.readUInt32LE(4);
  const text = field(tiff, root, 0x10e, 2, 32);
  assert.ok(text + 32 <= tiff.length, 'description outside APP1');
  assert.equal(tiff[text + 31], 0, 'unterminated ImageDescription');
  assert.equal(tiff.toString('latin1', text, text + 32).replace(/[\0 ]+$/, ''), description);
  const exif = field(tiff, root, 0x8769, 4, 1);
  assert.equal(field(tiff, exif, 0xa002, 4, 1), width, 'EXIF width');
  assert.equal(field(tiff, exif, 0xa003, 4, 1), height, 'EXIF height');
  return { tiff, root, exif };
}

// The display version must not leak into the JPEG Software field.
export function exposureValues(file, program) {
  const { tiff, root, exif } = checkPhoto(file, 4032, 3024);
  const software = field(tiff, root, 0x131, 2, 32);
  assert.equal(tiff.toString('latin1', software, software + 32), 'Version 1.6'.padEnd(31) + '\0');
  assert.equal(field(tiff, exif, 0x8822, 3, 1), program);
  const iso = field(tiff, exif, 0x8827, 3, 1);
  assert.equal(field(tiff, exif, 0x9209, 3, 1), 24);
  const at = field(tiff, exif, 0x829a, 5, 1);
  assert.ok(at + 8 <= tiff.length, 'exposure time outside APP1');
  return [tiff.readUInt32LE(at), tiff.readUInt32LE(at + 4), iso];
}

export function checkExposure(file, program, time) {
  assert.deepEqual(exposureValues(file, program), [...time, 1600]);
}

// Keep digests, not live FAT references: a later burst can reuse a cluster
// and change a previous file without changing its directory entry.
export function checkBurstFiles(files, previous, exposures, description) {
  assert.ok(exposures >= 2, `only ${exposures} exposure(s) for ${description}`);
  assert.equal(files.length, previous.length + exposures, 'one file per exposure');
  const hashes = [];
  for (let i = 0; i < files.length; i++) {
    const path = `/DCIM/100OLYMP/P101${String(i + 1).padStart(4, '0')}.JPG`;
    const file = files.find(f => f.path === path);
    assert.ok(file, path);
    const bytes = file.data();
    const digest = createHash('sha256').update(bytes).digest('hex');
    if (i < previous.length) {
      assert.equal(bytes.length, file.size, `previous burst size: ${path}`);
      assert.equal(digest, previous[i], `previous burst changed: ${path}`);
    } else {
      checkPhoto({ size: file.size, data: () => bytes }, 4032, 3024, description);
    }
    hashes.push(digest);
  }
  return hashes;
}
