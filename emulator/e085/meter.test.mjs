import assert from 'node:assert/strict';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { A, CALL, callAt, readCells, replayFor } from './lv.mjs';
import { boot, capture, display, enableAid, keyEvent, press, selectEnglish } from './session.mjs';
import { frameMeter, filmBody, smoothMeter } from './film-text.mjs';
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

// This replay uses a neutral background. The native shooting brackets
// occupy a different layer from the meter, so check the final composite.
function checkCentre(rgb, expected) {
  let ink = 0;
  for (let y = 160; y < 320; y++) for (let x = 250; x < 470; x++) {
    const at = 3 * (720 * y + x);
    if (rgb[at] !== 40 || rgb[at + 1] !== 40 || rgb[at + 2] !== 40) ink++;
  }
  assert.equal(ink, expected, 'stock bracket pixels inside the MF frame');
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
  if (expected === preceding && preceding === older) assert.equal(shown, active);
  assert.equal(e.r8(0x6ea7500a), expected);
  const published = e.r8(0x6ea75006) - 1;
  assert.ok(published === expected || (frameMeter(e) && published === preceding), 'stale MOV plane');
  const last = published === expected && expected !== preceding ? preceding : older;
  const lcd = display(e, snap.pixels);
  if (process.env.E085_SMOOTH_IMAGE || smoothMeter(e)) checkCentre(lcd.rgb, 0);
  checkMeter(lcd, shown === active ? published : last, 0,
    Boolean(process.env.E085_FRAME_IMAGE) || frameMeter(e));
}

// Watch every DISPLAY store, not just the settled screenshot. A frozen
// plane would also look steady, so require changes in both directions.
function sweep(lab) {
  const { e } = lab;
  let count = 0;
  const levels = [];
  // Sample after the layer-enable store, since the controller can keep
  // a valid plane address even when it stops showing that plane.
  setProbes([0x6e89056b], () => {
    assert.ok(e.store.get(0x9a900030) & 8, 'MF layer disabled');
    const plane = e.store.get(0x9a900040) >>> 0;
    assert.ok([0xaea80000, 0xaea9a400].includes(plane), 'missing MF plane');
    for (const y of [73, 166]) for (const x of [117, 242])
      assert.equal(e.r8(plane + 448 * y + x), 1, 'missing white MF corner');
    let width = 0;
    while (width < 63 && e.r8(plane + 448 * 73 + 117 + width) === 1) width++;
    if (levels.at(-1) !== width) levels.push(width);
    count++;
  });
  try {
    for (const value of [255, 0, 0, 255]) chart(lab, value);
  } finally {
    setProbes([], null);
  }
  console.log('MF DISPLAY stores', count, 'white arm widths', levels.join(','));
  // DISPLAY commits at 30 Hz in this replay, half the MOV wake rate.
  assert.ok(count >= 35 && count <= 37, 'DISPLAY cadence over 1.2 seconds');
  const close = [12, 18, 24, 30, 37, 43, 49, 55, 63];
  assert.deepEqual(levels, [...close, ...close.slice(1, -1).reverse(), ...close]);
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
  // Allow for the median and eight steps from minimum to maximum.
  const settle = smoothMeter(e) ? 400 : 300;
  assert.equal(replayFor(e, frameMeter(e) && contrast === 255 ? settle : 200).why, 'labtime');
}

const image = process.env.E085_SMOOTH_IMAGE || process.env.E085_FRAME_IMAGE || process.env.E085_EXIF_IMAGE;

async function nativeTarget() {
  const lab = await boot(image);
  const { e } = lab;
  selectEnglish(lab);
  const setting = callAt(lab, A.info, CALL.info, { 0: 7041 });
  assert.deepEqual([setting.ok, setting.d0], [true, 0]);
  for (const key of ['OK', ...Array(8).fill('DOWN'), 'RIGHT', 'RIGHT', 'OK']) press(lab, key);
  for (const state of [3, 4, 9]) {
    if (state !== 3) press(lab, 'INFO');
    const snap = capture(lab);
    assert.deepEqual([snap.guiSuper, snap.guiState, readCells(e).mf], [2, state, 1]);
    checkLabel(e, snap, null);
    checkCentre(display(e, snap.pixels).rgb, state === 9 ? 0 : 154);
  }
  assert.deepEqual(e.denied, []);
}

// The stock controller can leave a valid address behind while withdrawing
// the layer. Check every commit during HALF and after returning to idle.
function halfPress(lab, level, expectWithdrawal = false) {
  const { e } = lab;
  const updates = [];
  const start = e.labMs();
  setProbes([0x6e89056b], () => {
    const shown = e.store.get(0x9a900040) >>> 0;
    const on = Boolean(e.store.get(0x9a900030) & 8);
    updates.push([Math.round(e.labMs() - start), on, shown, e.r32(0x6034cb18) >>> 0, e.r8(0x60551932)]);
  });
  try {
    keyEvent(e, 'HALF', false);
    assert.equal(replayFor(e, 400).why, 'labtime');
    assert.equal(e.r8(0x60551932), 1);
    const held = display(e, capture(lab).pixels);
    keyEvent(e, 'HALF', true);
    assert.equal(replayFor(e, 850).why, 'labtime');
    assert.equal(e.r8(0x60551932), 0);
    assert.ok(updates.length >= 36 && updates.length <= 39, 'DISPLAY cadence across HALF');
    const missing = updates.filter(([, on, shown]) => !on || ![0xaea80000, 0xaea9a400].includes(shown));
    assert.deepEqual(missing, [], 'MF layer disappeared during HALF');
    const withdrawn = updates.filter(([, , , native, half]) => !native && half === 1);
    console.log('MF HALF commits', updates.length, 'without native buffer', withdrawn.length);
    if (expectWithdrawal) assert.ok(withdrawn.length > 0, 'native frame never withdrawn during HALF');
    checkCentre(held.rgb, 0);
    checkMeter(held, level, 0, true);
    screen(lab, 2, 3, level);
  } finally {
    setProbes([], null);
  }
}

// On the first 1.D a 22 ms delay after returning to basic INFO
// lost six commits. Use only ordinary keys on an untouched scene.
async function withdrawnTarget() {
  const lab = await boot(image);
  const { e } = lab;
  selectEnglish(lab);
  enableAid(lab, 7041);
  for (const key of ['OK', ...Array(8).fill('DOWN'), 'RIGHT', 'RIGHT', 'OK']) press(lab, key);
  for (const state of [4, 9, 3]) {
    press(lab, 'INFO');
    screen(lab, 2, state, state === 9 ? null : 0);
  }
  assert.equal(replayFor(e, 22).why, 'labtime');
  halfPress(lab, 0, true);
  assert.deepEqual(e.denied, []);
}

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
  if (smoothMeter(e)) sweep(lab);
  chart(lab, 255);
  screen(lab, 2, 3, 96);
  assert.equal(e.r16(0x6ea75008), 1530);
  chart(lab, 120);
  const decay = [1530];
  for (let i = 0; i < 7; i++) decay.push(decay.at(-1) - (decay.at(-1) >> 5));
  const sample = decay.indexOf(e.r16(0x6ea75008));
  const smooth = smoothMeter(e);
  // The first lower sample cannot move the median. The next three
  // updates hit the travel limit before tracking the declining peak.
  assert.ok(sample >= (smooth ? 4 : 5), `unexpected peak decay after 200 ms: ${sample}`);
  const reading = i => smooth ? [96, 84, 72, 60, 51, 51, 54, 54][i] : Math.floor(720 * 96 / decay[i]);
  screen(lab, 2, 3, reading(sample), reading(sample - 1), reading(sample - 2));
  chart(lab, 255);
  for (const [key, group, state, level] of [
    ['INFO', 2, 4, 96], ['INFO', 2, 9, null], ['INFO', 2, 3, 96],
    ['MENU', 3, 2, null], ['MENU', 2, 3, 96],
  ]) {
    press(lab, key);
    screen(lab, group, state, level);
    if (smooth && key === 'INFO' && state === 3) halfPress(lab, 96);
  }
  press(lab, 'OK');
  press(lab, 'LEFT');
  focus(lab, 2);
  press(lab, 'OK');
  screen(lab, 2, 3, null);
  assert.deepEqual(e.denied, []);
  assert.ok(e.errLog.every(line => line.includes('0x2a001001')));
  if (smooth) {
    await nativeTarget();
    await withdrawnTarget();
  }
});
