// The stock SLOW LIMIT popup is shared with MIN SHUTTER. Compare the
// complete selection cycle, including negative Tv values for long exposures.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { STOCK } from '../check_e085_lv.mjs';
import { A, CALL, callAt, openLab, replayFor, runStart, startupChecks, stopAtIdle } from './lv.mjs';
import { capture, dialSample, display, plane, press } from './session.mjs';
import { checkMetering } from './exposure.mjs';
import { liveControls } from './film-text.mjs';
import { exposureValues } from './photo.mjs';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { checkReview, reviewTrace } from './recview.mjs';

const metering = process.env.E085_METERING_IMAGE;
const image = metering || process.env.E085_MIN_IMAGE || process.env.E085_EXIF_IMAGE;
const probe = process.env.E085_MIN_PROBE;
const screens = {
  stock: [
    'f3efcc8da96764276477cf000a2996ae331cc402b5ff1492cc2d72eafcc4c71b',
    '37c5dc46beb17b381112ef890e3a0c7e28fbe9a16ec599e14c21c546b71dc2da',
    'fe4f0abe061efbb951345a9f5a368c9b96509d7bb25bb446162b5739cd657055',
    'f5f668f39840485487517982bf47d8a685a592e139b1a652f95ede44175f34e1',
    '5e73882ed68cfdbf47a5ea99c9ec55216ea4f619a9de8302a6b0ae984a9147ee',
  ],
  moved: [
    '5d9b77a81f850af56c647f3157c1b8a581e841c9c8d4953bb9c310abf6ff94c0',
    '8149142b78326f8e3449918aad437f298ef9d4701e6e632cd97e66ca4ba59ea2',
    'f8f37126491600b43a9cf8ed7518a3e82cda0dffd6c7978ce93461d3e5bf5fe4',
    '195b15b7d7526f4b5bc4c08584326b3e2691c90ecc6d35c87e9491253395f0c5',
    '4f99cbc8b9791ce183d25dd0a07047181eb405b5d6a1970705e331c38cabd56f',
  ],
  revised: [
    'a0a88b311d736de3fc7c0b6641d957533f665730ee39c58d2c3719401c4d6153',
    '507305c2a0242f83f9217da179d773dad7e0760847e9e5d177fb8b04802905fc',
    '4508f7cc1aa70ea2bb351456a44e328f6387a30b286117b00b86a4d42faef8e4',
    '6f33ab1ce81add069da12e20057e485aff4910a8699532781fea99da483c440b',
    '2eef8a14669f353bd3356c396d5ef4494ce5c6684836d14011232b038fcb58a6',
  ],
};

async function start(moved, flashState) {
  const lab = await openLab(moved ? image : STOCK, { flashState });
  if (moved && probe) {
    const edits = JSON.parse(readFileSync(probe));
    assert.equal(edits.length, 5);
    for (const { block, offset, old, new: hex } of edits) {
      const src = lab.fw.blocks[block];
      assert.equal(hex.length, old.length);
      assert.equal(Buffer.from(src.data.subarray(offset, offset + old.length / 2)).toString('hex'), old);
      lab.e.flash.write(src.block.load + 32 + offset, Buffer.from(hex, 'hex'));
    }
  }
  assert.deepEqual(startupChecks(runStart(lab)).filter(([, ok]) => !ok), []);
  return lab;
}

function keys(lab, sequence) {
  for (const key of sequence.split(' ')) press(lab, key);
}

function cursor({ e }, tab, row, digest) {
  assert.deepEqual([e.r16(0x603536a0), e.r16(0x603536a2)], [tab, row]);
  if (digest) assert.equal(createHash('sha256').update(display(e, plane(e)).rgb).digest('hex'), digest);
}

function values(lab) {
  assert.ok(stopAtIdle(lab));
  return [269, 172, 356].map(id => {
    const result = callAt(lab, A.info, CALL.info, { 0: id });
    assert.ok(result.ok, `read ${id}`);
    return result.d0 << 16 >> 16;
  });
}

function openSpeed(lab, moved, digest) {
  const [tab, row] = moved ? [4, 48] : [5, 45];
  keys(lab, 'MENU DOWN DOWN DOWN RIGHT DOWN RIGHT DOWN OK DOWN DOWN DOWN RIGHT RIGHT DOWN OK MENU LEFT UP RIGHT');
  keys(lab, 'DOWN '.repeat(tab) + 'RIGHT');
  cursor(lab, tab, moved ? 41 : 44);
  if (moved) {
    keys(lab, 'DOWN DOWN DOWN DOWN DOWN DOWN');
    cursor(lab, 4, 47);
  }
  press(lab, 'DOWN');
  cursor(lab, tab, row, digest);
  assert.deepEqual(values(lab), [1536, 1920, 1], 'initial speed, X-Sync and ISO-Auto');
  return [tab, row];
}

function select(lab, moved) {
  const refs = !moved ? screens.stock : liveControls(lab.e) ? screens.revised : screens.moved;
  const [tab, row] = openSpeed(lab, moved, refs[0]);
  for (const [i, key] of ['INFO', 'INFO', 'RIGHT', 'UP', 'OK'].entries()) {
    press(lab, key);
    cursor(lab, tab, row, refs[[1, 0, 2, 3, 4][i]]);
  }
  const saved = [1450, 1920, 1];
  assert.deepEqual(values(lab), saved);
  keys(lab, 'RIGHT DOWN MENU');
  assert.deepEqual(values(lab), saved, 'cancelled change');
  return saved;
}

function exposure(lab, previous, brightness, program, expected) {
  const { e, frames } = lab;
  frames.brightness = brightness;
  assert.equal(replayFor(e, 1200).why, 'labtime');
  const starts = frames.starts;
  const trace = reviewTrace(lab);
  try { press(lab, 'SHUTTER'); } finally { trace.stop(); }
  checkReview(e, trace);
  assert.equal(frames.starts, starts + 1);
  assert.equal(e.card.unknown.size, 0);
  const files = listFat(e.card.img).filter(f => f.path.startsWith('/DCIM/'));
  assert.equal(files.length, previous.size + 1);
  const digest = file => createHash('sha256').update(file.data()).digest('hex');
  for (const [path, hash] of previous) {
    assert.equal(digest(files.find(f => f.path === path)), hash, `previous photo changed: ${path}`);
  }
  const path = `/DCIM/100OLYMP/P101000${files.length}.JPG`;
  const file = files.find(f => f.path === path);
  assert.ok(file, path);
  const [numerator, denominator, iso] = exposureValues(file, program);
  assert.equal(numerator, 1);
  assert.ok(expected.some(([d, i]) => d === denominator && i === iso),
    `${path}: unexpected 1/${denominator} s ISO ${iso} at brightness ${brightness}`);
  previous.set(path, digest(file));
}

// Separate cold boots keep menu position, flash defaults and the light
// history identical. In the darker scene both settings hit the ISO ceiling.
async function meteredPhotos(moved, speed) {
  const lab = await start(moved);
  const previous = new Map();
  openSpeed(lab, moved);
  keys(lab, speed === 1280 ? 'RIGHT UP UP UP OK' : 'RIGHT DOWN DOWN DOWN DOWN DOWN OK');
  keys(lab, 'MENU MENU MENU MENU');
  assert.deepEqual(values(lab), [speed, 1920, 1]);
  // The key sequences reach different AE frames. Allow only the observed
  // adjacent steps, never a common bright-scene result for the two speeds.
  for (const [dial, program, fast, dim] of [
    ['A', 3, [[200, 1000]], [[80, 1600]]],
    ['P', 2, [[200, 1000], [200, 1250]], [[60, 1600], [80, 1600]]],
  ]) {
    lab.frames.brightness = 2;
    dialSample(lab.e, dial);
    assert.equal(replayFor(lab.e, 5000).why, 'labtime');
    exposure(lab, previous, 2, program, speed === 1280 ? [[100, 640], [125, 640]] : fast);
    exposure(lab, previous, 0, program, dim);
  }
  assert.deepEqual(values(lab), [speed, 1920, 1]);
}

if (image) test('E085: Auto ISO responds to the menu speed before reaching its ceiling', async () => {
  for (const moved of [false, true]) {
    await meteredPhotos(moved, 1280);
    await meteredPhotos(moved, 1920);
  }
});

function cycle(lab, saved) {
  const limits = [1920, ...Array.from({ length: 38 }, (_, i) => Math.trunc((22 - i) * 256 / 3))];
  for (let i = 1; i <= limits.length; i++) {
    keys(lab, 'RIGHT UP OK');
    assert.deepEqual(values(lab), [limits[(6 + i) % limits.length], ...saved.slice(1)], `UP ${i}`);
  }
}

async function replay(moved) {
  const lab = await start(moved);
  const saved = select(lab, moved);
  cycle(lab, saved);
  if (moved) {
    keys(lab, 'LEFT DOWN RIGHT');
    cursor(lab, 5, 51, 'ed617cae76064f024179614ca76295f554693bed5e984faf81a699a413181079');
    keys(lab, 'RIGHT UP MENU DOWN');
    cursor(lab, 5, 52);
    press(lab, 'DOWN');
    cursor(lab, 6, 53);
  }
  keys(lab, 'MENU MENU MENU MENU');
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState], [2, 3]);
  assert.deepEqual(values(lab), saved);
  // The lab does not finish power-off. Let the native bank save commit
  // the restored settings once, then discard RAM for the final boot.
  const pending = lab.e.flashStateDoc();
  const committed = await start(moved, pending);
  assert.deepEqual(values(committed), saved, 'guest bank save');
  const { flash } = committed.e.flashStateDoc();
  assert.ok(flash.length && JSON.stringify(flash) !== JSON.stringify(pending.flash), 'bank was not written');
  assert.deepEqual(values(await start(moved, { flash })), saved, 'flash-only restart');
}

if (image && !metering) test('E085: MIN SHUTTER preserves the stock popup, neighbours and saved speed', async () => {
  await replay(false);
  await replay(true);
  // Use fresh settings, not the bank from the popup test.
  checkMetering(await start(false));
  checkMetering(await start(true));
});
