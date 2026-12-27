import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { checkPhoto } from '../e085/photo.mjs';
import { makerNote, tagValue } from './makernote.mjs';
import { shutter } from './shutter.mjs';

const width = 4640, height = 3472, strip = width * height;
const original = 'OLYMPUS DIGITAL CAMERA';
const labels = ['LEICA M', 'PRO-MIST', 'ORANGE & TEAL', 'EVERYTHING', 'TRI-X 400', 'CINE 800'];
const effects = [[0, 0], [2, 1280], [1, 2304], [3, 1280], [4, 1280], [6, 1280], [5, 2304], [9, 2304], [10, 1280]];
const text = s => Buffer.from(s.padEnd(31) + '\0');

// The job is cached, the three data pointers uncached. Compare the
// corresponding physical regions, including the entire output capacity.
export function descriptor(e) {
  const job = e.r32(0x605fc678);
  assert.ok(job >= 0x60000000 && job + 56 <= 0x80000000 && job % 4 === 0, 'RAW descriptor outside DRAM');
  const [input, output, capacity, lengths] = [0, 4, 8, 12].map(i => e.r32(job + i));
  assert.deepEqual([16, 18, 20, 22].map(i => e.r16(job + i)), [width, height, height, 12], 'sensor setup');
  assert.ok(capacity >= strip && capacity % 32 === 0, 'RAW capacity');
  const spans = [[job + 0x40000000, 56], [input, width * height * 2], [output, capacity], [lengths, 4]];
  spans.sort(([a], [b]) => a - b);
  let end = 0xa0000000;
  for (const [at, size] of spans) {
    assert.ok(at % 4 === 0 && at >= end && at + size <= 0xc0000000, 'overlapping or invalid RAW address');
    end = at + size;
    assert.ok(end <= 0xbe101000 || at >= 0xbf000fe0, 'RAW buffer in MAIN');
  }
  assert.deepEqual([0x84, 0x88, 0x8c, 0x94, 0xc0, 0xc4, 0x104, 0x108].map(i => e.store.get(0x9a000000 + i)),
    [input, 0xe800e8, output, capacity / 32, 0, 7, 0x0d901220, height], 'RAW register setup');
  return { job, lengths, capacity };
}

export function rawShot(lab, count, error = false, probes = new Map()) {
  const { e, cpu: { R, SP } } = lab;
  const events = [], records = [];
  const status = () => e.mmioRead(0x9a000004, 4, true);
  const address = () => e.r32(R[SP] + 12);
  let job, lengths, capacity, source;
  const trace = shutter(lab, new Map([
    ...probes,
    [0x7e5c3b3b, () => {
      ({ job, lengths, capacity } = descriptor(e));
      assert.equal(status(), 0);
      events.push('start');
    }],
    [0x7e5c390f, () => {
      assert.equal(e.mmioRead(0x9a000008, 4, true), 508);
      events.push(status());
    }],
    [0x7e5c3c52, () => {
      assert.equal(status(), 0, 'RAW IRQ not acknowledged');
      events.push(R[0]);
    }],
    [0x7e5c3c91, () => {
      assert.equal(e.r32(0x605fc678), job);
      assert.equal(e.r32(job + 12), lengths);
      assert.equal(e.r16(job + 54), error ? 35344 : 0);
      assert.equal(e.r32(job + 8), error ? capacity : strip);
      if (!error) assert.equal(e.r32(lengths), strip);
      events.push('result');
    }],
    [0x7e3e7471, () => {
      source = address();
      const record = Buffer.from(e.rd(source, 20000));
      assert.deepEqual(record.subarray(1448, 1480), text(original));
      records.push(record);
      events.push(record.readUInt16LE(17376));
    }],
    [0x7e3e749d, () => {
      assert.equal(address(), source);
      assert.ok(records.at(-1).equals(e.rd(source, 20000)), 'writer changed its input');
      events.push('return');
    }],
  ]));
  const irq = error ? 8 : 4;
  const expected = ['start', irq, irq, 'result', 2, 'return'];
  if (count === 2) expected.push(0, 'return');
  assert.deepEqual(events, expected, 'RAW event order');
  return { trace, records };
}

function checkEffects(note, record, slot, raw) {
  assert.equal(record[17471], slot ? 99 + slot : 2);
  assert.equal(record[18147], [0, 1, 0, 1, 0, 1, 1, 0, 1][slot]);
  const [settings] = tagValue(note, 12, 0x2020, 13, 1);
  for (const [tag, n, offset] of [[0x529, 4, 3554], [0x52f, 20, 3722]]) {
    const [at] = tagValue(note, settings, tag, 3, n);
    assert.ok(at + 2 * n <= note.length, 'truncated ART field');
    const pair = raw && tag === 0x529 ? [0, 0] : effects[slot];
    assert.deepEqual([record.readUInt16LE(offset), record.readUInt16LE(offset + 2)], pair, 'recorded ART');
    assert.deepEqual([note.readUInt16LE(at), note.readUInt16LE(at + 2)], pair, 'saved ART');
  }
}

function checkCrop(note, record, raw, [id, w, h]) {
  const [image] = tagValue(note, 12, 0x2040, 13, 1);
  const [ratio] = tagValue(note, image, 0x1112, 1, 2);
  const [crop] = tagValue(note, image, 0x1113, 3, 4);
  assert.ok(crop + 8 <= note.length, 'truncated AspectFrame');
  const x = raw ? (4608 - w) / 2 : 0, y = raw ? (3456 - h) / 2 : 0;
  const expected = [id, raw ? 1 : id, x, y, x + w - 1, y + h - 1];
  const bounds = (b, at) => [0, 2, 4, 6].map(i => b.readUInt16LE(at + i));
  assert.deepEqual([record[4982], record[4983], ...bounds(record, 4984)], expected, 'recorded crop');
  assert.deepEqual([ratio & 255, ratio >>> 8, ...bounds(note, crop)], expected, 'saved crop');
}

export function checkFile(file, record, slot, named, aspect = [1, 4608, 3456]) {
  const raw = file.path.endsWith('.ORF');
  const data = Buffer.from(file.data());
  assert.equal(record.readUInt16LE(17376), raw ? 2 : 0);
  assert.equal(data.length, file.size);
  assert.equal(file.size, raw ? 17568256 : 4023296);
  const name = (named && labels[slot - 1]) || original;
  const tiff = raw ? data : checkPhoto(file, aspect[1], aspect[2], name).tiff;
  const root = tiff.readUInt32LE(4);
  const field = (id, type = 4, n = 1) => tagValue(tiff, root, id, type, n)[0];
  if (raw) {
    assert.equal(tiff.readUInt32LE(0), 0x4f524949);
    assert.deepEqual([0x100, 0x101, 0x111, 0x116, 0x117].map(id => field(id)),
      [width, height, 1458176, height, strip], 'ORF strip');
  }
  const at = field(0x10e, 2, 32), sw = field(0x131, 2, 32);
  assert.deepEqual(tiff.subarray(at, at + 32), text(name), 'ImageDescription');
  assert.deepEqual(tiff.subarray(sw, sw + 32), text('Version 1.8'), 'Software');
  const exif = field(0x8769);
  assert.deepEqual(tagValue(tiff, exif, 0x927c, 7), raw ? [3572, 1454604] : [3620, 12428]);
  const note = makerNote({ tiff, exif });
  if (raw) {
    const [image] = tagValue(note, 12, 0x2040, 13, 1);
    const [at] = tagValue(note, image, 0x635, 7, 5764);
    assert.equal(at, 13012);
    assert.equal(note.toString('ascii', at, at + 4), 'CMIO');
    assert.ok(note.subarray(at, at + 5764).equals(record.subarray(11412, 17176)), 'saved CMIO');
  }
  checkEffects(note, record, slot, raw);
  checkCrop(note, record, raw, aspect);
  return createHash('sha256').update(data).digest('hex');
}
