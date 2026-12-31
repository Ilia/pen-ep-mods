import assert from 'node:assert/strict';
import test from 'node:test';
import { STOCK } from '../check_e085_lv.mjs';
import { buildFat16, listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { attachRawEngine } from './raw-engine.mjs';
import { checkRawFile, checkRawFiles, descriptor, rawShot } from './raw-capture.mjs';
import { boot, capture, press } from './session.mjs';
import { field } from './photo.mjs';
import { runStart } from './lv.mjs';

const revised = process.env.E085_REVISED_IMAGE;
const ten = process.env.E085_TEN_IMAGE;
const zebraTrial = process.env.E085_ZEBRA_TRIAL;
const steadyTrial = process.env.E085_STEADY_TRIAL;
const mistTrial = process.env.E085_MIST_TRIAL;
const countTrial = process.env.E085_COUNT_TRIAL;
const smoothTrial = countTrial || process.env.E085_SMOOTH_TRIAL;
const frameTrial = smoothTrial || process.env.E085_FRAME_TRIAL;
const previewTrial = frameTrial || process.env.E085_PREVIEW_TRIAL;
const controls = previewTrial || mistTrial || steadyTrial || zebraTrial || process.env.E085_DISPLAY_IMAGE || revised || process.env.E085_CONTROLS_IMAGE;
const trialVersion = countTrial ? 'Q' : smoothTrial ? 'D' : frameTrial ? 'X' : previewTrial ? 'U' : mistTrial ? 'R' : steadyTrial ? 'N' : zebraTrial ? 'K' : process.env.E085_DISPLAY_IMAGE ? 'J' : revised ? 'H' : 'G';
const candidate = controls || ten || process.env.E085_EXIF_IMAGE;
const allSlots = ten || previewTrial;
const names = [undefined, 'Card 1', 'Card 2', 'Card 3', 'Card 4', 'Card 5', 'Card 6', undefined, 'Portra 400'];
const shots = [
  { mode: 2, variant: 0, effect: 0, strength: 0, keys: 'OK DOWN DOWN DOWN LEFT LEFT OK' },
  { mode: 100, variant: 1, effect: 2, strength: 1280, keys: 'OK UP UP UP UP RIGHT RIGHT RIGHT RIGHT RIGHT OK' },
  { mode: 101, variant: 0, effect: 1, strength: 2304 },
  { mode: 102, variant: 1, effect: 3, strength: 1280 },
  { mode: 103, variant: 0, effect: 4, strength: 1280 },
  { mode: 104, variant: 1, effect: 6, strength: 1280 },
  { mode: 105, variant: 1, effect: 5, strength: 2304 },
  { mode: 106, variant: 0, effect: 9, strength: 2304 },
  { mode: 107, variant: 0, effect: 10, strength: 1280 },
  { mode: 108, variant: 0, effect: 14, strength: 2304 },
  { mode: 109, variant: 0, effect: 20, strength: 2304 },
];

function cardLooks() {
  return Array.from({ length: ten ? 10 : 6 }, (_, i) => {
    const data = Buffer.alloc(722);
    data.write('LUT1');
    data[6] = 39; // wheels, matrix, WB and name
    for (let j = 0; j < 256; j++) data.writeUInt16LE(3 * j + i, 16 + 2 * j);
    for (let j = 0; j < 12; j++) data.writeInt16LE(j - 6 + i, 528 + 2 * j);
    for (let j = 0; j < 9; j++) data.writeInt16LE(30 + j + i, 552 + 2 * j);
    data.writeUInt16LE(64 + i, 570);
    data.writeUInt16LE(1023 - i, 572);
    data.write(`Card ${i + 1}`, 706);
    return { name: `ART${i + 1}.LUT`, data };
  });
}

function checkColour(record, files) {
  const cmio = record.subarray(9532, 14652);
  assert.deepEqual(cmio.subarray(44, 48), files[2].data.subarray(570, 574));
  assert.deepEqual(cmio.subarray(48, 52), files[5].data.subarray(570, 574));
  assert.deepEqual(cmio.subarray(898, 916), files[0].data.subarray(552, 570));
  for (const [i, slot] of [1, 0, 2, 3, 5].entries()) {
    assert.deepEqual(cmio.subarray(1324 + 24 * i, 1348 + 24 * i), files[slot].data.subarray(528, 552));
    assert.equal(cmio.readUInt32LE(1684 + 4 * i), 0x01000100);
  }
}

test('E085: RAW descriptors reject aliases, overlaps, truncation and mismatched hardware setup', () => {
  function setup(index, value, disagree = false) {
    const words = [0xa0942280, 0xaa208c80, 0x12ed000, 0xade24d98, 4080, 3040, 3040, 12];
    if (index !== undefined) words[index] = value;
    const job = 0x604ad518;
    return descriptor({
      r32: at => at === 0x60642380 ? job : words[(at - job) / 4],
      r16: at => words[(at - job - 16) / 2 + 4],
      store: new Map([[0x9a000084, words[0]], [0x9a00008c, words[1] + Number(disagree)]]),
    });
  }
  assert.deepEqual(setup(), { job: 0x604ad518, lengths: 0xade24d98 });
  // The strip directory need not follow the payload in physical RAM.
  assert.deepEqual(setup(3, 0xa0800000), { job: 0x604ad518, lengths: 0xa0800000 });
  assert.throws(() => setup(1, 0xaa208c80, true), assert.AssertionError);
  for (const [i, value] of [[0, 0x60942280], [0, 0xaffffffc], [1, 0xa0942280], [1, 0xae000000],
    [1, 0xaf400000], [2, 12403199], [2, 0xffffffff], [3, 0xa04ad518], [3, 0xa0942281], [3, 0xb0000000],
    [4, 4079], [5, 3039], [6, 1520], [7, 10]]) {
    assert.throws(() => setup(i, value), assert.AssertionError);
  }
});

function damagedOrf(img, record, expected) {
  const file = listFat(img).find(f => f.path.endsWith('0002.ORF'));
  const data = Buffer.from(file.data());
  const maker = data.subarray(3160);
  const settings = field(maker, 12, 0x2020, 13, 1);
  const image = field(maker, 12, 0x2040, 13, 1);
  const copy = { size: file.size, data: () => data };
  checkRawFile(copy, record, expected);
  // A sound directory must not excuse a bad shot record, or vice versa.
  for (const offset of [4456, 4457, 4458, 4460, 4462, 4464]) {
    const wrong = Buffer.from(record);
    wrong[offset] ^= 1;
    assert.throws(() => checkRawFile(copy, wrong, expected), /shot crop/);
  }
  const ratio = Array.from({ length: maker.readUInt16LE(image) }, (_, i) => image + 2 + 12 * i)
    .find(at => maker.readUInt16LE(at) === 0x1112);
  assert.ok(ratio);
  const crop = field(maker, image, 0x1113, 3, 4);
  for (const at of [ratio + 8, ratio + 9, crop, crop + 2, crop + 4, crop + 6]) {
    maker[at] ^= 1;
    assert.throws(() => checkRawFile(copy, record, expected), /saved crop/);
    maker[at] ^= 1;
  }
  const root = data.readUInt32LE(4);
  const strip = Array.from({ length: data.readUInt16LE(root) }, (_, i) => root + 2 + 12 * i)
    .find(at => data.readUInt16LE(at) === 0x117);
  assert.ok(strip);
  data[strip + 8] ^= 1;
  assert.throws(() => checkRawFile(copy, record, expected), /RAW dimensions and strip/);
  data[strip + 8] ^= 1;
  for (const at of [field(maker, settings, 0x529, 3, 4), field(maker, settings, 0x52f, 3, 20),
    field(maker, image, 0x635, 7, 5120) + 898]) {
    maker[at] ^= 1;
    assert.throws(() => checkRawFile(copy, record, expected), assert.AssertionError);
    maker[at] ^= 1;
  }
}

function noReaderStart(lab) {
  const { e, cpu } = lab;
  lab.lookOpens = [];
  e.hook(0x6e7b7518, 'watch file opens', () => {
    const path = Buffer.from(e.rd(cpu.R[4], 19)).toString('latin1').split('\0')[0];
    if (/LOOKS/i.test(path)) lab.lookOpens.push(path);
  });
  const obs = runStart(lab);
  assert.equal(Buffer.from(e.rd(0x6ea7f000, 10)).toString('utf16le'), `%X.${trialVersion}\0`);
  assert.deepEqual([...e.rd(0x6ea78810, 3)], [0, 0, 0]);
  return obs;
}

async function startSeries(trial, files) {
  const { img } = buildFat16({ entries: [{ name: 'DCIM', dir: { entries: [] } },
    { name: 'LOOKS', dir: { entries: files } }] }, { sizeMiB: allSlots ? 256 : 192 });
  const lab = await boot(candidate || STOCK, { card: img, start: trial ? noReaderStart : runStart });
  if (candidate && !trial) {
    assert.deepEqual([0, 4, 8].map(i => lab.e.r32(0xaea71900 + i)), [0xaea71b00, 1, ten ? 1023 : 63]);
  }
  attachRawEngine(lab.e);
  return { lab, img };
}

function expectedName(i, trial) {
  const builtins = [undefined, 'LEICA M', 'PRO-MIST', 'ORANGE & TEAL', 'EVERYTHING', 'TRI-X 400', 'CINE 800', undefined, 'Portra 400'];
  if (trial) return builtins[i];
  if (ten && i) return `Card ${i}`;
  return candidate ? names[i] : undefined;
}

async function captureSeries(trial) {
  const files = cardLooks();
  const { lab, img } = await startSeries(trial, files);
  const previous = new Map();
  for (const [i, shot] of shots.slice(0, allSlots ? 11 : 9).entries()) {
    const name = expectedName(i, trial);
    for (const key of (shot.keys ?? 'OK RIGHT OK').split(' ')) press(lab, key);
    const records = rawShot(lab, shot);
    const snap = capture(lab);
    assert.deepEqual([snap.guiSuper, snap.guiState, snap.picture, snap.aspect], [2, 3, shot.mode, 1]);
    if (candidate && !trial) for (const record of records) checkColour(record, files);
    checkRawFiles(lab.e.card.img, previous, i + 1, records, { ...shot, name });
    if (i === 1) damagedOrf(img, records[0], { ...shot, name });
  }
  assert.equal(previous.size, allSlots ? 21 : 17);
  if (trial) assert.deepEqual(lab.lookOpens, [], 'unexpected LUT opens');
  assert.deepEqual(listFat(img).filter(f => f.path.startsWith('/LOOKS/')).map(f => Buffer.from(f.data())),
    files.map(f => f.data));
}

if (controls) test(`E085: BODY 1.${trialVersion} ignores LUT files and saves built-in names in RAW and JPEG`, () => captureSeries(true));
else if (ten) test('E085: Natural RAW and all ten ART pairs preserve names, effects and colour data', () => captureSeries(false));
else test('E085: RAW Natural and paired ART files preserve the recorded effects and colour data', () => captureSeries(false));
