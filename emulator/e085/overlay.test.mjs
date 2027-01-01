import test from 'node:test';
import assert from 'node:assert/strict';
import { boot, capture, enableAid, press, selectEnglish } from './session.mjs';
import { checkHandoff } from './af-handoff.mjs';
import { filmBody, labelStyle } from './film-text.mjs';
import { checkLabel } from './overlay.mjs';

const image = process.env.E085_EXIF_IMAGE;
if (image) test('E085: film label yields to native AF, clean INFO, MENU and Live Control', async () => {
  const lab = await boot(image);
  const { e } = lab;
  const version = filmBody(e);
  assert.ok(['O', 'M', 'B', 'Z'].includes(version));
  selectEnglish(lab);
  if ('BZ'.includes(version)) enableAid(lab, 7042);
  for (const key of ['OK', 'UP', ...Array(5).fill('RIGHT'), 'OK']) press(lab, key);
  const first = capture(lab);
  assert.deepEqual([first.guiSuper, first.guiState, first.picture], [2, 3, 100]);
  checkLabel(e, first, 'LEICA M');
  for (const [key, group, state, name] of [
    ['INFO', 2, 4, 'LEICA M'], ['INFO', 2, 9, null], ['INFO', 2, 3, 'LEICA M'],
    ['MENU', 3, 2, null], ['MENU', 2, 3, 'LEICA M'], ['OK', 4, 2, null], ['OK', 2, 3, 'LEICA M'],
  ]) {
    press(lab, key);
    const snap = capture(lab);
    assert.deepEqual([snap.guiSuper, snap.guiState, snap.picture], [group, state, 100]);
    checkLabel(e, snap, name);
  }
  checkHandoff(lab, capture(lab));
  if (['count', 'native'].includes(labelStyle(e))) {
    for (const key of ['OK', 'RIGHT', 'RIGHT', 'OK']) press(lab, key);
    for (const [i, state] of [3, 4, 9, 3].entries()) {
      if (i) press(lab, 'INFO');
      const snap = capture(lab);
      assert.deepEqual([snap.guiSuper, snap.guiState, snap.picture], [2, state, 102]);
      checkLabel(e, snap, state === 9 ? null : 'ORANGE & TEAL');
    }
  }
  assert.deepEqual(e.denied, []);
  assert.ok(e.errLog.every(line => line.includes('0x2a001001')));
});
