import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { stock } from './boot.mjs';
import { checkLive, start } from './live.mjs';
import { tagValue } from './makernote.mjs';
import { press } from './menu.mjs';
import { checkFile, descriptor, rawShot } from './raw-capture.mjs';
import { attachRawEngine } from './raw-engine.mjs';
import { checkRecording } from './recording.mjs';
import { attachStill } from './still.mjs';

const image = process.env.E108_DESCRIPTION_IMAGE;

test('E108: RAW buffers require disjoint DRAM and the corresponding hardware setup', () => {
  function setup(index, value, mismatch = false) {
    const words = [0xa0a1c200, 0xb63a6240, 0x1895000, 0xbda5ca98, 4640, 3472, 3472, 12, 0x604b8740];
    const regs = [words[0], 0xe800e8, words[1], words[2] / 32, 0, 7, 0x0d901220, 3472];
    if (index !== undefined) words[index] = value;
    if (!mismatch) [regs[0], regs[2], regs[3]] = [words[0], words[1], words[2] / 32];
    const store = new Map([0x84, 0x88, 0x8c, 0x94, 0xc0, 0xc4, 0x104, 0x108]
      .map((off, i) => [0x9a000000 + off, regs[i]]));
    return descriptor({ store, r32: a => a === 0x605fc678 ? words[8] : words[(a - words[8]) / 4],
      r16: a => words[4 + (a - words[8] - 16) / 2] });
  }
  assert.deepEqual(setup(), { job: 0x604b8740, lengths: 0xbda5ca98, capacity: 0x1895000 });
  assert.equal(setup(8, 0x60000000).job, 0x60000000);
  assert.equal(setup(2, 16110080).capacity, 16110080);
  assert.equal(setup(2, 16110112).capacity, 16110112);
  assert.equal(setup(3, 0xbffffffc).lengths, 0xbffffffc);
  assert.throws(() => setup(1, 0xb63a6280, true), /register/);
  for (const [index, value] of [[8, 0x5ffffffc], [8, 0x7fffffcc], [8, 0x604b8742], [0, 0x60a1c200],
    [1, 0xa0a1c204], [1, 0xbffff000], [2, 0x1895001], [2, 16110048], [3, 0xa04b8740],
    [3, 0xbda5ca99], [3, 0xbe101000], [3, 0xb7800000], [4, 4624], [5, 3456], [6, 1], [7, 14]]) {
    assert.throws(() => setup(index, value), assert.AssertionError);
  }
});

function prepare(file, encodeError) {
  const lab = start({ file, sizeMiB: 240 });
  checkLive(lab, true);
  assert.equal(lab.e.card.img.byteLength, 240 << 20);
  attachStill(lab);
  attachRawEngine(lab.e, { encodeError });
  for (const key of 'OK DOWN DOWN DOWN LEFT LEFT OK'.split(' ')) press(lab, key);
  return lab;
}

function expose(lab, slot, error = false) {
  const { e, frames } = lab;
  assert.deepEqual([e.r8(0x6041d9a1), e.r8(0x6041d9c0)], [slot ? 1 : 4, 1], 'quality tuple');
  assert.equal(e.r8(0x605ea1e3), slot ? 99 + slot : 2, 'live Picture Mode');
  const { starts, stops } = frames, errors = new Map(e.errSeen);
  const { trace, records } = rawShot(lab, slot ? 2 : 1, error);
  checkRecording(trace, slot, e.labMs(), slot !== 0);
  assert.deepEqual([frames.starts - starts, frames.stops - stops], [1, 1]);
  assert.deepEqual(e.errSeen, errors);
  assert.equal(e.card.unknown.size, 0);
  assert.equal(e.store.get(0x9a900030) & 0x21, 0x21);
  assert.doesNotMatch(e.console, /Damage ON/);
  return records;
}

test('E108: encoder error 35344 still produces a capacity-sized ORF, rejected as a successful shot', () => {
  const lab = prepare(stock, true);
  const [record] = expose(lab, 0, true);
  const files = listFat(lab.e.card.img);
  assert.deepEqual(files.map(f => [f.path, f.size]), [['/DCIM/100OLYMP/PB140001.ORF', 27234304]]);
  const data = Buffer.from(files[0].data());
  assert.equal(tagValue(data, data.readUInt32LE(4), 0x117, 4, 1)[0], 25776128);
  assert.throws(() => checkFile(files[0], record, 0, false), assert.AssertionError);
});

function damage(file, record, slot, named) {
  const data = Buffer.from(file.data());
  const run = () => checkFile({ ...file, data: () => data }, record, slot, named);
  const root = data.readUInt32LE(4);
  const [strip] = tagValue(data, root, 0x111, 4, 1);
  const [name] = tagValue(data, root, 0x10e, 2, 32);
  const note = data.subarray(3572, 3572 + 1454604);
  const [image] = tagValue(note, 12, 0x2040, 13, 1);
  const [crop] = tagValue(note, image, 0x1113, 3, 4);
  // Both ART pairs, last CMIO byte, description NUL and bottom crop edge.
  for (const at of [3572 + 5154, 3572 + 5322, 3572 + 13012 + 5763, name + 31, 3572 + crop + 6]) {
    data[at] ^= 1;
    assert.throws(run, assert.AssertionError);
    data[at] ^= 1;
  }
  const entry = Array.from({ length: data.readUInt16LE(root) }, (_, i) => root + 2 + 12 * i)
    .find(at => data.readUInt16LE(at) === 0x117);
  data.writeUInt32LE(data.length - strip + 1, entry + 8);
  assert.throws(run, /ORF strip/);
}

function series(file) {
  const lab = prepare(file, false), history = [];
  for (let slot = 0; slot <= 8; slot++) {
    if (slot) {
      const keys = slot === 1 ? 'OK UP UP UP UP RIGHT RIGHT RIGHT RIGHT RIGHT OK' : 'OK RIGHT OK';
      for (const key of keys.split(' ')) press(lab, key);
    }
    const records = expose(lab, slot);
    const files = listFat(lab.e.card.img);
    const before = files.slice(0, history.length);
    assert.deepEqual(before.map(f => [f.path, createHash('sha256').update(f.data()).digest('hex')]),
      history, 'earlier file changed');
    const fresh = files.slice(history.length);
    const stem = `/DCIM/100OLYMP/PB14000${slot + 1}`;
    assert.deepEqual(fresh.map(f => f.path), slot ? [`${stem}.ORF`, `${stem}.JPG`] : [`${stem}.ORF`]);
    for (const [i, f] of fresh.entries()) {
      history.push([f.path, checkFile(f, records[i], slot, file !== stock)]);
    }
    if (slot === 1) damage(fresh[0], records[0], slot, file !== stock);
  }
  assert.equal(history.length, 17);
}

test('E108: Natural RAW and eight ART pairs preserve stock descriptions and earlier files', () => series(stock));
if (image) test('E108: RAW and JPEG agree on six film names and preserve both neighbours', () => series(image));
