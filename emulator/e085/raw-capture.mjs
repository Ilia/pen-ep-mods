// A RAW shutter release in ART can save both ORF and JPEG. The same
// record is reused, so snapshot the two outputs at the copy, not at idle.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { checkPhoto, field } from './photo.mjs';
import { press } from './session.mjs';

const digest = data => createHash('sha256').update(data).digest('hex');
const original = 'OLYMPUS DIGITAL CAMERA';

function checkMaker(maker, raw, effect, strength) {
  assert.equal(maker.toString('latin1', 0, 12), 'OLYMPUS\0II\x03\0');
  const settings = field(maker, 12, 0x2020, 13, 1);
  for (const [id, count] of [[0x529, 4], [0x52f, 20]]) {
    const offset = field(maker, settings, id, 3, count);
    assert.ok(offset + count * 2 <= maker.length, 'truncated ART pair');
    assert.deepEqual([maker.readUInt16LE(offset), maker.readUInt16LE(offset + 2)],
      raw && id === 0x529 ? [0, 0] : [effect, strength], `saved ART ${id.toString(16)}`);
  }
}

// An ORF stores the selected crop inside the active 4032×3024 area,
// not the larger sensor strip. A JPEG is already cropped.
function checkCrop(maker, image, record, raw, [id, width, height]) {
  const x = raw ? (4032 - width) / 2 : 0, y = raw ? (3024 - height) / 2 : 0;
  const expected = [id, raw ? 1 : id, x, y, x + width - 1, y + height - 1];
  const offsets = [0, 2, 4, 6];
  assert.deepEqual([record[4456], record[4457], ...offsets.map(i => record.readUInt16LE(4458 + i))],
    expected, 'shot crop');
  const ratio = field(maker, image, 0x1112, 1, 2);
  const crop = field(maker, image, 0x1113, 3, 4);
  assert.ok(crop + 8 <= maker.length, 'truncated crop');
  assert.deepEqual([ratio & 255, ratio >>> 8, ...offsets.map(i => maker.readUInt16LE(crop + i))],
    expected, 'saved crop');
}

export function checkRawFile(file, record, { name = original, effect, strength, aspect = [1, 4032, 3024, 3090432] }) {
  const raw = record.readUInt16LE(14856) === 2;
  const data = Buffer.from(file.data());
  assert.equal(data.length, file.size);
  assert.equal(file.size, raw ? 13839360 : aspect[3]);
  const tiff = raw ? data : checkPhoto(file, aspect[1], aspect[2], name).tiff;
  assert.equal(tiff.readUInt32LE(0), raw ? 0x4f524949 : 0x002a4949);
  const root = tiff.readUInt32LE(4);
  if (raw) {
    const tags = [0x100, 0x101, 0x111, 0x116, 0x117];
    assert.deepEqual(tags.map(tag => field(tiff, root, tag, 4, 1)),
      [4080, 3040, 1436160, 3040, 12403200], 'RAW dimensions and strip');
  }
  const text = field(tiff, root, 0x10e, 2, 32);
  assert.deepEqual(tiff.subarray(text, text + 32), Buffer.from(name.padEnd(31) + '\0'));
  const exif = field(tiff, root, 0x8769, 4, 1);
  const size = raw ? 1433000 : 10368;
  const start = field(tiff, exif, 0x927c, 7, size);
  assert.equal(start, raw ? 3160 : 3208);
  const maker = tiff.subarray(start, start + size);
  assert.equal(maker.length, size);
  checkMaker(maker, raw, effect, strength);
  const image = field(maker, 12, 0x2040, 13, 1);
  checkCrop(maker, image, record, raw, aspect);
  if (raw) {
    const offset = field(maker, image, 0x635, 7, 5120);
    const saved = maker.subarray(offset, offset + 5120);
    assert.equal(saved.toString('ascii', 0, 4), 'CMIO');
    assert.ok(saved.equals(record.subarray(9532, 14652)), 'saved RAW colour record');
  }
  return digest(data);
}

// The job pointer uses the cached alias. Compare physical ranges before
// accepting the uncached strip, input and output addresses.
export function descriptor(e) {
  const job = e.r32(0x60642380);
  assert.ok(job >= 0x60000000 && job + 56 <= 0x70000000, 'RAW job outside DRAM');
  const [input, output, capacity, lengths] = [0, 4, 8, 12].map(i => e.r32(job + i));
  assert.equal(e.store.get(0x9a000084), input);
  assert.equal(e.store.get(0x9a00008c), output);
  assert.ok(input >= 0xa0000000 && input + 4080 * 3040 * 2 <= 0xb0000000, 'RAW input');
  assert.ok(output >= 0xa0000000 && output + capacity <= 0xb0000000 && capacity >= 12403200, 'RAW capacity');
  assert.ok(lengths >= 0xa0000000 && lengths + 4 <= 0xb0000000, 'RAW strip directory');
  assert.deepEqual([16, 18, 20, 22].map(i => e.r16(job + i)), [4080, 3040, 3040, 12]);
  const regions = [[job + 0x40000000, 56], [input, 4080 * 3040 * 2], [output, capacity], [lengths, 4]];
  regions.sort(([a], [b]) => a - b);
  for (const [i, [at, size]] of regions.entries()) {
    assert.equal(at % 4, 0, 'unaligned RAW buffer');
    if (i) assert.ok(regions[i - 1][0] + regions[i - 1][1] <= at, 'overlapping RAW buffers');
    assert.ok(at + size <= 0xae601420 || at >= 0xaf3813e0, 'RAW buffer overlaps MAIN');
  }
  return { job, lengths };
}

export function rawShot({ e, cpu, frames }, expected) {
  const { R, SP } = cpu;
  const order = [], records = [];
  let job, lengths, record, source;
  const before = frames.starts;
  const capture = () => Buffer.from(e.rd(e.r32(R[SP] + 12), 16168));
  const probes = new Map([
    [0x6eb09d71, () => { ({ job, lengths } = descriptor(e)); }],
    [0x6eb09b12, () => assert.equal(e.mmioRead(0x9a000004, 4, true), 4)],
    [0x6eb09e61, () => assert.equal(R[0], 4)],
    [0x6eb09ea0, () => {
      assert.equal(e.r32(0x60642380), job);
      assert.equal(e.r16(job + 54), 0);
      assert.equal(e.r32(job + 8), 12403200);
      assert.equal(e.r32(job + 12), lengths);
      assert.equal(e.r32(lengths), 12403200);
      assert.equal(e.mmioRead(0x9a000004, 4, true), 0);
    }],
    [0x6e8d8007, () => {
      record = capture();
      source = e.r32(R[SP] + 12);
      assert.deepEqual(record.subarray(1448, 1480), Buffer.from(original.padEnd(31) + '\0'));
    }],
    [0x6e8d8033, () => {
      assert.equal(e.r32(R[SP] + 12), source);
      assert.ok(capture().equals(record), 'name hook mutated the shared shot record');
      records.push(record);
    }],
  ]);
  setProbes(probes.keys(), pc => { order.push(pc); probes.get(pc)(); });
  try {
    press({ e, cpu, frames }, 'SHUTTER');
  } finally {
    setProbes([], null);
  }
  const pair = expected.mode >= 100;
  const sequence = [0x6eb09d71, 0x6eb09b12, 0x6eb09e61, 0x6eb09ea0, 0x6e8d8007, 0x6e8d8033];
  if (pair) sequence.push(0x6e8d8007, 0x6e8d8033);
  assert.deepEqual(order, sequence);
  assert.equal(frames.starts, before + 1);
  assert.equal(e.card.unknown.size, 0);
  return records;
}

export function checkRawFiles(img, previous, index, records, expected) {
  const files = listFat(img).filter(f => f.path.startsWith('/DCIM/'));
  assert.equal(files.length, previous.size + records.length);
  for (const [path, hash] of previous) {
    const old = files.find(f => f.path === path);
    assert.ok(old, `missing earlier file: ${path}`);
    assert.equal(digest(old.data()), hash, `earlier file changed: ${path}`);
  }
  const { mode, variant, effect, strength } = expected;
  for (const [i, record] of records.entries()) {
    const path = `/DCIM/100OLYMP/P101${String(index).padStart(4, '0')}.${i ? 'JPG' : 'ORF'}`;
    assert.ok(!previous.has(path));
    const file = files.find(f => f.path === path);
    assert.ok(file, path);
    assert.deepEqual([record[14947], record[15596], ...[14856, 14928, 14930, 3398, 3400, 3540, 3542]
      .map(a => record.readUInt16LE(a))], [mode, variant, i ? 0 : 2, 6, 6, i ? effect : 0, i ? strength : 0, effect, strength]);
    previous.set(path, checkRawFile(file, record, expected));
  }
}
