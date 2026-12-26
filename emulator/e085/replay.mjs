// The staging check uses the same running guest as the startup checks.
// Use a native choice even on extended builds: code 9 must stay portrait.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { aspects, capture, checkGeometry, display, press } from './session.mjs';
import { checkPhoto } from './photo.mjs';

export function checkPages(pages, stock) {
  const native = [1, 3, 2, 4, 9];
  const order = pages.length === 9 ? [...native, 5, 6, 8, 7] : native;
  assert.deepEqual(pages.map(([id]) => id), order, 'Image Aspect order');
  const hashes = pages.map(([, hash]) => hash);
  assert.equal(new Set(hashes).size, order.length, 'duplicate Image Aspect screens');
  if (stock) assert.deepEqual(pages.slice(0, native.length), stock, 'native Image Aspect pixels');
  else assert.equal(pages.length, native.length, 'stock Image Aspect count');
}

function page(lab) {
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState], [3, 4], 'Image Aspect page');
  return createHash('sha256').update(display(lab.e, snap.pixels).rgb).digest('hex');
}

export async function replay(lab) {
  const { listFat } = await import('../../third_party/om-emu/emu/src/boot/e101card.mjs');
  const list = aspects(lab);
  checkGeometry(lab, list);
  for (const key of ['MENU', 'RIGHT', 'UP', 'RIGHT']) press(lab, key);
  const pages = [];
  for (const [id] of list) {
    pages.push([id, page(lab)]);
    press(lab, 'DOWN');
  }
  assert.equal(page(lab), pages[0][1], 'forward wrap');
  for (let i = list.length - 1; i >= 4; i--) {
    press(lab, 'UP');
    assert.equal(page(lab), pages[i][1], 'reverse wrap to portrait');
  }
  press(lab, 'OK');
  press(lab, 'MENU');
  const live = capture(lab);
  assert.deepEqual([live.guiSuper, live.guiState, live.aspect, live.picture], [2, 3, 9, 2], 'portrait selection');
  const { card } = lab.e;
  const before = card.writes;
  press(lab, 'SHUTTER');
  const after = capture(lab);
  assert.deepEqual([after.guiSuper, after.guiState, after.aspect], [2, 3, 9], 'portrait review');
  assert.ok(card.writes > before, 'no card writes during capture');
  assert.equal(card.unknown.size, 0, 'unsupported SD commands');
  const photos = listFat(card.img).filter(f => f.path.startsWith('/DCIM/'));
  assert.deepEqual(photos.map(f => f.path), ['/DCIM/100OLYMP/P1010001.JPG']);
  checkPhoto(photos[0], 2272, 3024);
  return pages;
}
