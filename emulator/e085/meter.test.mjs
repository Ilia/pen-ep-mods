import assert from 'node:assert/strict';
import test from 'node:test';
import { A, CALL, callAt, readCells, replayFor } from './lv.mjs';
import { boot, capture, display, enableAid, press, selectEnglish } from './session.mjs';
import { frameMeter, filmBody } from './film-text.mjs';
import { checkLabel } from './overlay.mjs';
import { checkMeter } from './meter.mjs';

function focus(lab, value) {
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState], [4, 2]);
  for (const [tag, expected] of [[0x3162, 35], [0xc021, value]]) {
    const saved = callAt(lab, A.getter, CALL.getter, { 0: tag, 1: 0, 4: 0 });
    assert.deepEqual([saved.ok, saved.d0], [true, expected]);
  }
  const info = callAt(lab, A.info, CALL.info, { 0: 35 });
  assert.deepEqual([info.ok, info.d0, readCells(lab.e).mf], [true, value, value]);
  checkLabel(lab.e, snap, null);
}

// When both planes are busy, MOV can have sampled once since publishing.
// DISPLAY can be one more step behind the published key during decay.
function screen(lab, group, state, expected, preceding = expected, older = preceding) {
  const { e } = lab;
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState, snap.picture], [group, state, 2]);
  if (expected === null) return checkLabel(e, snap, null);
  const active = e.r32(0x6ea75000) >>> 0;
  assert.ok([0xaea80000, 0xaea9a400].includes(active));
  const shown = e.store.get(0x9a900040) >>> 0;
  assert.ok([0xaea80000, 0xaea9a400].includes(shown));
  if (expected === preceding) assert.equal(shown, active);
  assert.equal(e.r8(0x6ea7500a), expected);
  const published = e.r8(0x6ea75006) - 1;
  assert.ok(published === expected || (frameMeter(e) && published === preceding), 'stale MOV plane');
  const last = published === expected ? preceding : older;
  checkMeter(display(e, snap.pixels), shown === active ? published : last, 0,
    Boolean(process.env.E085_FRAME_IMAGE) || frameMeter(e));
}

// Supply luma inputs only. Neither the focus flag nor the meter record
// is written by the test. The firmware rotates the displayed frame.
function chart({ e }, contrast) {
  const frames = [0, 1, 2].map(i => e.r32(0x606065b0 + 16 * i) >>> 0);
  assert.deepEqual(frames, [0xada76300, 0xadb66300, 0xad986300]);
  const data = Buffer.alloc(1600 * 480, contrast);
  for (let y = 144; y < 336; y += 4) {
    for (let x = 232; x < 488; x += 4) data[1600 * y + 2 * x] = 0;
  }
  for (const address of frames) e.wr(address, data);
  // Give the closing frame six contrast samples to travel its full range.
  assert.equal(replayFor(e, frameMeter(e) && contrast === 255 ? 300 : 200).why, 'labtime');
}

const image = process.env.E085_FRAME_IMAGE || process.env.E085_EXIF_IMAGE;
if (image) test('E085: Live Control MF drives the relative meter on the shooting LCD', async () => {
  const lab = await boot(image);
  const { e } = lab;
  const version = filmBody(e);
  assert.ok(['M', 'B', 'Z'].includes(version));
  selectEnglish(lab);
  if ('BZ'.includes(version)) enableAid(lab, 7041);
  screen(lab, 2, 3, null);
  press(lab, 'OK');
  for (let i = 0; i < 8; i++) press(lab, 'DOWN');
  focus(lab, 0);
  for (const value of [2, 1]) {
    press(lab, 'RIGHT');
    focus(lab, value);
  }
  press(lab, 'OK');
  chart(lab, 0);
  screen(lab, 2, 3, 0);
  assert.equal(e.r16(0x6ea75008), 24);
  chart(lab, 255);
  screen(lab, 2, 3, 96);
  assert.equal(e.r16(0x6ea75008), 1530);
  chart(lab, 120);
  const decay = [1530];
  for (let i = 0; i < 7; i++) decay.push(decay.at(-1) - (decay.at(-1) >> 5));
  const sample = decay.indexOf(e.r16(0x6ea75008));
  assert.ok(sample >= 5, `expected 5–7 updates after 200 ms, got ${sample}`);
  const reading = i => Math.floor(720 * 96 / decay[i]);
  screen(lab, 2, 3, reading(sample), reading(sample - 1), reading(sample - 2));
  chart(lab, 255);
  for (const [key, group, state, level] of [
    ['INFO', 2, 4, 96], ['INFO', 2, 9, null], ['INFO', 2, 3, 96],
    ['MENU', 3, 2, null], ['MENU', 2, 3, 96],
  ]) {
    press(lab, key);
    screen(lab, group, state, level);
  }
  press(lab, 'OK');
  press(lab, 'LEFT');
  focus(lab, 2);
  press(lab, 'OK');
  screen(lab, 2, 3, null);
  assert.deepEqual(e.denied, []);
  assert.ok(e.errLog.every(line => line.includes('0x2a001001')));
});
