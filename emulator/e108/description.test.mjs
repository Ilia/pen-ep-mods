import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { checkPhoto } from '../e085/photo.mjs';
import { stock } from './boot.mjs';
import { checkLive, start } from './live.mjs';
import { press } from './menu.mjs';
import { shutter } from './shutter.mjs';
import { attachStill } from './still.mjs';
import { checkRecording } from './recording.mjs';

const image = process.env.E108_DESCRIPTION_IMAGE;
const names = ['LEICA M', 'PRO-MIST', 'ORANGE & TEAL', 'EVERYTHING', 'TRI-X 400', 'CINE 800'];

function checkFiles(files, history, name) {
  files.sort((a, b) => a.path.localeCompare(b.path));
  assert.equal(files.length, history.length + 1);
  const last = files.at(-1);
  assert.equal(last.path, `/DCIM/100OLYMP/PB14${String(files.length).padStart(4, '0')}.JPG`);
  assert.equal(last.size, 4023296);
  checkPhoto(last, 4608, 3456, name);
  const hashes = files.map(f => createHash('sha256').update(f.data()).digest('hex'));
  assert.deepEqual(hashes.slice(0, -1), history, 'earlier JPEG changed');
  history.push(hashes.at(-1));
}

function series(file) {
  const lab = start({ file }), { e, frames } = lab;
  checkLive(lab, true);
  attachStill(lab);
  const history = [];
  for (let slot = 0; slot <= 8; slot++) {
    if (slot) {
      const keys = slot === 1 ? 'OK UP RIGHT RIGHT RIGHT RIGHT RIGHT OK' : 'OK RIGHT OK';
      for (const key of keys.split(' ')) press(lab, key);
    }
    assert.equal(e.r8(0x605ea1e3), slot ? 99 + slot : 2, 'live Picture Mode');
    const { starts, stops } = frames, errors = new Map(e.errSeen);
    const trace = shutter(lab);
    checkRecording(trace, slot, e.labMs());
    assert.deepEqual([frames.starts - starts, frames.stops - stops], [1, 1]);
    assert.deepEqual(e.errSeen, errors);
    assert.equal(e.card.unknown.size, 0);
    const film = file !== stock && slot >= 1 && slot <= 6;
    checkFiles(listFat(e.card.img), history, film ? names[slot - 1] : 'OLYMPUS DIGITAL CAMERA');
  }
  assert.equal(history.length, 9);
}

test('E108: stock Natural and ART 1–8 keep the default description', () => series(stock));
if (image) test('E108: only six recorded films get JPEG descriptions', () => series(image));
