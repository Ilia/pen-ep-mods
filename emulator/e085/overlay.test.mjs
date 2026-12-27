import test from 'node:test';
import assert from 'node:assert/strict';
import { boot, capture, display, plane, press, selectEnglish } from './session.mjs';
import { callAt } from './lv.mjs';
import { filmBody } from './film-text.mjs';
import { checkLabel } from './overlay.mjs';

// Replay just the installed register store with DISPLAY's current shadow.
// Use the private stack at the same idle boundary as the native rasteriser.
function commit({ e, cpu }, stock) {
  const { R, PC, SP, PSW } = cpu, saved = R.slice();
  e.hook(0x6e8904c9, 'after-store', () => 'stop');
  try {
    R[PC] = 0x6e8904c3;
    R[PSW] &= ~0x800;
    R[SP] = 0x3f000;
    R[0] = stock;
    assert.equal(e.run({ maxInsns: 300000 }).why, 'hook:after-store');
    assert.equal(R[SP], 0x3f000);
    assert.equal(e.r32(0x6034cb18) >>> 0, stock);
  } finally {
    R.set(saved);
    e.unhook(0x6e8904c9);
  }
}

function checkHandoff(lab, snap) {
  const { e } = lab;
  const stock = e.r32(0x6034cb18) >>> 0;
  const id = [e.r16(0x606051f8), e.r16(0x606051fa)].find(value => {
    const address = callAt(lab, 0x6e76cb82, [0xf0, 44], { 0: value });
    return address.ok && (address.d0 >>> 0) === stock;
  });
  assert.ok(id && e.rd(stock, 448 * 240).every(v => !v), 'expected a blank native AF buffer');
  const box = 0x30200;
  for (const [i, v] of [100, 80, 32, 24].entries()) e.w16(box + 2 * i, v);
  e.w32(0x3f004, 1);
  e.w32(0x3f008, 0);
  const draw = callAt(lab, 0x6efbdb76, [0xf0, 72], { 0: 1, 1: 2, 4: stock, 5: box });
  assert.ok(draw.ok && draw.d0 === 0);
  const original = Buffer.from(e.rd(stock, 448 * 240));
  commit(lab, stock);
  assert.equal(e.store.get(0x9a900040) >>> 0, stock);
  assert.deepEqual(Buffer.from(e.rd(stock, original.length)), original);
  const { rgb, stats } = display(e, plane(e));
  assert.equal(stats.img3, 832);
  let green = 0;
  for (let i = 0; i < rgb.length; i += 3) {
    if (rgb[i] < 4 && rgb[i + 1] > 250 && rgb[i + 2] < 4) green++;
  }
  assert.equal(green, 832);
  assert.ok(callAt(lab, 0x6efbdb5a, [0, 4], { 0: id }).ok);
  commit(lab, stock);
  checkLabel(e, snap, 'LEICA M');
}

const image = process.env.E085_EXIF_IMAGE;
if (image) test('E085: film label yields to native AF, clean INFO, MENU and Live Control', async () => {
  const lab = await boot(image);
  const { e } = lab;
  assert.ok(['O', 'M'].includes(filmBody(e)));
  selectEnglish(lab);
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
  assert.deepEqual(e.denied, []);
  assert.ok(e.errLog.every(line => line.includes('0x2a001001')));
});
