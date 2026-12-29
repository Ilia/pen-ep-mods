// Reopen the selector from settings the guest wrote itself. A direct
// RAM edit does not exercise the Button Function commit or flash reload.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { start, checkLive } from './live.mjs';
import { panelPixels, press } from './menu.mjs';
import { checkFile } from './raw-capture.mjs';
import { checkRecording } from './recording.mjs';
import { shutter } from './shutter.mjs';
import { attachStill } from './still.mjs';

const file = process.env.E108_SELECTOR_IMAGE;
const natural = '4d37ae5d11949f8416a14bf9f8764b0632f1e11ab7345f10ed382345eaa89ee8';
const muted = '94047a1c54ae7b9e1c523c4551de5c4e6e0f8bb53ea00669b0bd21ddf975ea28';

function boot(flashState, fast = true) {
  const lab = start({ file, flashState, fast });
  checkLive(lab, fast);
  return lab;
}

function assignments(e, picture) {
  const values = [0x6042bb98, 0x6042bb9a, 0x6042bb9c].map(p => e.r16(p));
  assert.deepEqual(values, picture === 'FN' ? [111, 44, 271] : [271, 44, 111], 'saved assignments');
}

function restore(picture) {
  const lab = boot();
  const prefix = 'MENU UP RIGHT DOWN RIGHT DOWN OK MENU MENU UP UP RIGHT DOWN RIGHT RIGHT RIGHT ';
  const fn = picture === 'FN';
  const path = prefix + 'DOWN '.repeat(fn ? 10 : 11) + 'OK DOWN RIGHT ' +
    'DOWN '.repeat(fn ? 9 : 8) + 'OK MENU MENU MENU';
  for (const key of path.split(' ')) press(lab, key);
  assignments(lab.e, picture);
  const writer = boot(lab.e.flashStateDoc());
  assignments(writer.e, picture);
  const { flash } = writer.e.flashStateDoc();
  assert.ok(flash.length);
  const restored = boot({ flash }, fn);
  assignments(restored.e, picture);
  return restored;
}

// Include the name, every tile and the highlight, excluding the separate
// P/A/S/M badge to the left. Check before sending any directional input.
function strip(e) {
  const rgb = panelPixels(e);
  const hash = createHash('sha256');
  for (let y = 357; y < 480; y++) hash.update(rgb.subarray(3 * (720 * y + 92), 3 * 720 * (y + 1)));
  return hash.digest('hex');
}

function state(e, mode, aspect) {
  const address = e.r32(0x603b9f2c + 8 * 0x308);
  assert.deepEqual([e.r8(0x6042e294), e.r8(0x605ea1e3), e.r8(address)], [mode, mode, aspect],
    'saved Picture Mode, live Picture Mode and Image Aspect');
}

function open(lab, key, id) {
  const { e } = lab;
  press(lab, key);
  const event = key === 'FN' ? 0x01000032 : 0x01000036;
  assert.deepEqual([e.r32(0x606e48b4), e.r32(0x606e48b8), e.r32(0x606e48bc),
    e.r32(0x607a031c), e.r16(0x602c06ac), e.r32(0x602c06b0)], [id, event, 0, 10, id, 0],
    `${key}: application, release and GUI row`);
}

function closed(e, picture) {
  assert.deepEqual([e.r32(0x606e48b4), e.r32(0x606e48b8)], [2000, 0], 'direct selector still active');
  assignments(e, picture);
}

function expose(lab) {
  const { e, cpu: { R, SP } } = lab;
  attachStill(lab);
  const errors = new Map(e.errSeen), records = [];
  const trace = shutter(lab, new Map([[0x7e3e7471, () => {
    records.push(Buffer.from(e.rd(e.r32(R[SP] + 12), 20000)));
  }]]));
  checkRecording(trace, 2, e.labMs());
  assert.deepEqual(e.errSeen, errors);
  assert.equal(e.card.unknown.size, 0);
  assert.equal(records.length, 1);
  const files = listFat(e.card.img);
  assert.deepEqual(files.map(f => f.path), ['/DCIM/100OLYMP/PB140001.JPG']);
  checkFile(files[0], records[0], 2, file === process.env.E108_DESCRIPTION_IMAGE);
}

function replay(picture, aspect) {
  const lab = restore(picture), { e } = lab;
  open(lab, picture, 111);
  assert.equal(strip(e), natural);
  state(e, 2, 1);
  press(lab, 'RIGHT');
  assert.equal(strip(e), muted);
  state(e, 3, 1);
  press(lab, 'OK');
  closed(e, picture);
  open(lab, picture, 111);
  assert.equal(strip(e), muted);
  press(lab, 'LEFT');
  press(lab, 'MENU');
  closed(e, picture);
  press(lab, 'MENU');
  state(e, 2, 1);
  open(lab, aspect, 271);
  press(lab, 'RIGHT');
  press(lab, 'OK');
  closed(e, picture);
  state(e, 2, 3);
  open(lab, aspect, 271);
  press(lab, 'LEFT');
  press(lab, 'OK');
  closed(e, picture);
  state(e, 2, 1);
  open(lab, picture, 111);
  assert.equal(strip(e), natural);
  for (let i = 0; i < 6; i++) press(lab, 'RIGHT');
  press(lab, 'OK');
  closed(e, picture);
  state(e, 101, 1);
  expose(lab);
  open(lab, picture, 111);
  state(e, 101, 1);
  press(lab, 'OK');
  closed(e, picture);
}

if (file) {
  test('E108: Fn reopens Picture Mode after flash restore, Aspect and ART 2 capture', () => replay('FN', 'MAGNIFY'));
  test('E108: Magnify reopens Picture Mode after flash restore, Aspect and ART 2 capture', () => replay('MAGNIFY', 'FN'));
}
