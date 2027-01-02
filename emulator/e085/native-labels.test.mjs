import assert from 'node:assert/strict';
import { writeFileSync } from 'node:fs';
import test from 'node:test';
import { A, openLab, runStart } from './lv.mjs';
import { capture, display, enableAid, press, selectEnglish } from './session.mjs';
import { checkFilmRow } from './overlay.mjs';
import { checkBattery } from './percentage.mjs';

const image = process.env.E085_NATIVE_LABELS;
const noReadback = process.env.E085_WRITE_ONLY_PALETTE;

function crop(rgb, left, top, width, height) {
  const rows = [];
  for (let y = top; y < top + height; y++) {
    const start = (720 * y + left) * 3;
    rows.push(rgb.subarray(start, start + width * 3));
  }
  return Buffer.concat(rows);
}

async function checkLabels(file, writeOnly) {
  const lab = await openLab(file);
  const { e } = lab;
  // Keep the real writes for LCD composition. Only CPU reads of the
  // P8 palette lose their echo. This models a possible hardware limit.
  if (writeOnly) {
    const read = e.mmioRead.bind(e);
    e.mmioRead = (a, w, dbg) => !dbg && a >= 0x9a900400 && a < 0x9a900800 ? 0 : read(a, w, dbg);
  }
  e.unhook(A.battCheck);
  e.adc[0] = 745;
  assert.equal(runStart(lab).stop, 'labtime');
  selectEnglish(lab);
  enableAid(lab, 7040);
  enableAid(lab, 7042);
  for (const key of 'OK UP RIGHT RIGHT RIGHT RIGHT RIGHT OK'.split(' ')) press(lab, key);
  const snap = capture(lab);
  assert.deepEqual([snap.guiState, snap.picture, e.r32(0x6ea75004) >>> 24], [3, 100, 100]);
  if (writeOnly) {
    const counter = 0x9a900410;
    assert.ok(e.store.get(counter), 'missing stock counter colour');
    assert.equal(e.mmioRead(counter, 4, false), 0);
    assert.equal(e.mmioRead(counter, 4, true), e.store.get(counter));
    assert.ok(!e.seen.has(`r 0x${counter.toString(16)}`), 'debug inspection logged a CPU palette read');
  }
  const { rgb } = display(e, snap.pixels);
  if (process.env.E085_LCD_RGB) writeFileSync(process.env.E085_LCD_RGB, rgb);
  const battery = crop(rgb, 24, 55, 72, 28);
  const film = crop(rgb, 12, 377, 172, 28);
  const shades = [battery, film].map(data => new Set(data).size);
  assert.ok(shades.every(n => n >= 6), `LCD shades: battery ${shades[0]}, film ${shades[1]}`);
  for (const [data, width] of [[battery, 72], [film, 172]]) {
    const stride = width * 3;
    assert.ok(data.some((v, i) => !(Math.floor(i / stride) & 1) && data[i + stride] !== v), 'doubled rows');
    assert.ok(data.some((v, i) => !(Math.floor(i / 3) & 1) && data[i + 3] !== v), 'doubled columns');
  }
  assert.equal(checkBattery(rgb, 100, 'native'), 0);
  assert.equal(checkFilmRow(rgb, 'LEICA M', 'native'), 0);
  for (const state of [4, 9, 3]) {
    press(lab, 'INFO');
    const next = capture(lab);
    assert.equal(next.guiState, state);
    const lcd = display(e, next.pixels);
    if (state === 9) {
      assert.equal(lcd.stats.p8, 0, 'clean INFO');
      assert.equal(e.r8(0x6ea7501c), 0);
    } else {
      assert.ok(crop(lcd.rgb, 24, 55, 72, 28).equals(battery));
      assert.ok(crop(lcd.rgb, 12, 377, 172, 28).equals(film));
    }
  }
}

if (image) test('E085: Battery % and Film name have native resolution and shaded edges',
  () => checkLabels(image, false));
if (noReadback) test('E085: both enabled labels remain visible without LCD palette readback',
  () => checkLabels(noReadback, true));
