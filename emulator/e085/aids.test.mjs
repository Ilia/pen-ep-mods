// Supply only video samples and key contacts. The E085 MOV and DISPLAY
// tasks must draw the correct marks in the final LCD composite.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { A, BASE, CALL, callAt, openLab, replayFor, runStart, startupChecks } from './lv.mjs';
import { boot, capture, display, enableAid, keyEvent, press, selectEnglish } from './session.mjs';
import { checkFilmRow, checkLabel } from './overlay.mjs';
import { filmBody, frameMeter, labelStyle, lcdMarks, smoothMeter } from './film-text.mjs';
import { checkBattery } from './percentage.mjs';
import { liveMechanism } from './camtop.mjs';
import { checkMeter } from './meter.mjs';

const image = process.env.E085_AIDS_IMAGE || process.env.E085_EXIF_IMAGE;
const live = process.env.E085_LIVE_CONTROLS;

// Normally the lab posts sensor completion on the LCD interrupt. Offset
// just the sensor so the real DISPLAY task can pre-empt a MOV redraw.
function refreshes({ e }, expected) {
  const frame = e.onFrame, stores = [], errors = e.errLog.length;
  let drawing = false, overlaps = 0, missing = 0;
  setProbes([0x6ea6d000, 0x6ea6d00a, 0x6e8904c9], pc => {
    if (pc === 0x6ea6d000) { drawing = true; return; }
    if (pc === 0x6ea6d00a) { drawing = false; return; }
    if (drawing) overlaps++;
    const shown = e.store.get(0x9a900040) >>> 0;
    stores.push(shown);
    if (shown === (e.r32(0x6034cb18) >>> 0)) {
      assert.ok(e.rd(shown, expected.length).every(v => !v), 'unexpected native AF');
      missing++;
      return;
    }
    assert.ok([0xaea80000, 0xaea9a400].includes(shown), 'unknown display plane');
    assert.equal(e.store.get(0x9a900398), 0xead469, 'Zebra palette');
    assert.ok(expected.equals(e.rd(shown, expected.length)), 'incomplete Zebra plane');
  });
  try {
    for (const delay of [5, 10, 12, 13, 14, 15, 16]) {
      e.onFrame = () => e.at(e.labMs() + delay, frame);
      assert.equal(replayFor(e, 500).why, 'labtime');
    }
    // MOV can settle into drawing just after each LCD update. Miss
    // occasional sensor wakes to exercise the opposite phase as well.
    for (const delay of [14, 15, 16]) {
      let tick = 0;
      e.onFrame = () => { if (++tick % 11) e.at(e.labMs() + delay, frame); };
      assert.equal(replayFor(e, 500).why, 'labtime');
    }
  } finally {
    setProbes([], null);
    e.onFrame = frame;
  }
  console.log('Zebra DISPLAY stores', stores.length, 'during MOV', overlaps, 'blank', missing);
  assert.deepEqual(e.errLog.slice(errors), []);
  assert.ok(stores.length >= 145 && overlaps > 0, 'must interrupt MOV during live view');
  assert.equal(missing, 0, 'blank DISPLAY commits during steady Zebra');
  assert.deepEqual([...new Set(stores)].sort(), [0xaea80000, 0xaea9a400], 'both planes must refresh');
}

const steady = process.env.E085_REFRESH_IMAGE;
if (steady) test('E085: Zebra stays visible when DISPLAY interrupts a MOV redraw', async () => {
  const lab = await liveMechanism(steady);
  const { e } = lab;
  enableAid(lab, 7045);
  const frames = [0xada76300, 0xadb66300, 0xad986300];
  for (const address of frames) e.wr(address, Buffer.alloc(1600 * 480, 255));
  assert.equal(replayFor(e, 400).why, 'labtime');
  assert.equal(e.r32(0x6ea75020), 0x104, '4:3 Zebra alone');
  const row = Buffer.alloc(448).fill(6, 20, 340);
  refreshes(lab, Buffer.alloc(240 * 448, row));
  // A frozen last good frame would also hide a blink.
  for (const address of frames) e.wr(address, Buffer.alloc(1600 * 480, 128));
  assert.equal(replayFor(e, 200).why, 'labtime');
  assert.equal(display(e, capture(lab).pixels).stats.img3, 0, 'grey scene must clear Zebra');
});

// For the virtual trial only, replace 1.B's existing overlay in flash.
// MOV and DISPLAY must reach it through the installed jumps after reset.
function install(lab, file) {
  const { e, fw } = lab;
  const code = readFileSync(file);
  const offset = 0x6ea6d000 - BASE, state = 0x6ea75020 - BASE;
  const original = fw.rom.subarray(offset, offset + 2410);
  assert.equal(createHash('sha256').update(original).digest('hex'),
    'e69e6ed32ef0862e6bec3d3960495c62244dd3cc0cd3b3f3c4549b212bc34acf');
  assert.ok(code.length > original.length && code.length <= 0x4000);
  assert.ok(fw.rom.subarray(offset + original.length, offset + code.length).every(v => v === 255));
  assert.ok(fw.rom.subarray(state, state + 8).every(v => v === 255));
  const base = fw.blocks[0].block.load + 32;
  e.flash.write(base + offset, code);
  e.flash.write(base + state, Buffer.alloc(8));
}

function chart({ e }, shift = 0) {
  const data = Buffer.alloc(1600 * 480, 255);
  for (let i = 0; i < data.length; i += 2) data[i] = 80;
  // Place features in the source frame. Expected LCD positions stay
  // fixed even when the firmware scales 640 video columns to 720.
  const scale = lcdMarks(e) ? 640 / 720 : 1;
  const clip = Math.floor((300 + shift) * scale);
  const edge = Math.floor((400 + shift) * scale);
  data[240 * 1600 + 2 * clip] = 250; // clipped and also an edge
  data[240 * 1600 + 2 * (edge + 1)] = 120; // edge of exactly 40
  const frames = [0, 1, 2].map(i => e.r32(0x606065b0 + 16 * i) >>> 0);
  assert.deepEqual(frames, [0xada76300, 0xadb66300, 0xad986300]);
  for (const frame of frames) e.wr(frame, data);
  assert.equal(replayFor(e, 200).why, 'labtime');
}

function checkScreen(lab, state, focus, shift = 0) {
  const { e } = lab;
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState, snap.aspect], [2, state, 1]);
  const mode = callAt(lab, A.info, CALL.info, { 0: 35 });
  assert.deepEqual([mode.ok, mode.d0], [true, focus]);
  if (state === 9) return checkLabel(e, snap, null);
  const { rgb, stats } = display(e, snap.pixels);
  assert.equal(stats.img3, focus === 1 ? 32 : 16, 'one 4×4 LCD cell per mark');
  for (const [left, colour] of [[300, [253, 0, 253]], [400, [254, 0, 0]]]) {
    if (left === 400 && focus !== 1) continue;
    for (let y = 240; y < 244; y++) {
      for (let x = left + shift; x < left + shift + 4; x++) {
        const i = 3 * (720 * y + x);
        assert.deepEqual([...rgb.subarray(i, i + 3)], colour, `LCD ${x},${y}`);
      }
    }
  }
}

async function restartMF(flashState) {
  // The first boot commits the banks. The second must initialise img3
  // without inheriting a palette or an AF frame from a previous session.
  const saved = await boot(image, { flashState });
  const { flash } = saved.e.flashStateDoc();
  const lab = await boot(image, { flashState: { flash } });
  const { e } = lab;
  for (const shift of [32, -32, 0]) {
    chart(lab, shift);
    checkScreen(lab, 3, 1, shift);
    assert.equal(e.r8(0x606051f0), 2, 'MOV frame task');
    assert.equal(e.r16(0x6067c59a), 360, 'native frame width');
    assert.ok(e.store.get(0x9a900030) & 8, 'img3 enabled');
  }
  for (const id of [358, 7043, 7045]) {
    const value = callAt(lab, A.info, CALL.info, { 0: id });
    assert.deepEqual([value.ok, value.d0], [true, 1], `restored setting ${id}`);
  }
}

if (live) test('E085: menu-enabled MF meter, peaking and zebra with the native live mechanism state', async () => {
  const lab = await liveMechanism(live);
  const keys = s => { for (const key of s.split(' ')) press(lab, key); };
  keys('OK DOWN DOWN DOWN DOWN DOWN DOWN DOWN DOWN RIGHT RIGHT OK');
  keys('MENU DOWN DOWN DOWN RIGHT DOWN RIGHT DOWN OK DOWN DOWN DOWN RIGHT RIGHT DOWN OK MENU LEFT UP RIGHT RIGHT');
  keys('DOWN DOWN DOWN DOWN DOWN DOWN DOWN DOWN RIGHT DOWN OK DOWN DOWN RIGHT DOWN OK');
  keys('LEFT DOWN DOWN DOWN RIGHT DOWN DOWN DOWN DOWN DOWN DOWN DOWN DOWN RIGHT UP OK HALF');
  chart(lab);
  const snap = capture(lab);
  for (const [id, value] of [[35, 1], [7041, 1], [7043, 1], [7045, 3]]) {
    const read = callAt(lab, A.info, CALL.info, { 0: id });
    assert.deepEqual([read.ok, read.d0], [true, value], `menu setting ${id}`);
  }
  assert.equal(lab.e.r8(0x605aed0d), 4);
  const lcd = display(lab.e, snap.pixels);
  checkMeter(lcd, 0, 32, frameMeter(lab.e));
  for (const [x, colour] of [[300, [253, 0, 253]], [400, [254, 0, 0]]]) {
    const at = 3 * (720 * 240 + x);
    assert.deepEqual([...lcd.rgb.subarray(at, at + 3)], colour);
  }
});

function checkWidgets(lab, shift) {
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState, snap.picture, snap.aspect], [2, 3, 100, 1]);
  const lcd = display(lab.e, snap.pixels);
  const frame = frameMeter(lab.e);
  const style = labelStyle(lab.e);
  const battery = checkBattery(lcd.rgb, 100, style);
  const film = checkFilmRow(lcd.rgb, 'LEICA M', style);
  checkMeter(lcd, 0, battery + film + 32, frame);
  for (const [x, colour] of [[300, [253, 0, 253]], [400, [254, 0, 0]]]) {
    const at = 3 * (720 * 240 + x + shift);
    assert.deepEqual([...lcd.rgb.subarray(at, at + 3)], colour);
  }
}

// The stock palette can change during HALF even when the frame stays
// enabled. Check each commit, then move the targets under the held key.
function heldWidgets(lab) {
  const { e } = lab;
  let commits = 0, withdrawn = 0;
  setProbes([0x6e89056b], () => {
    commits++;
    if (!e.r32(0x6034cb18) && e.r8(0x60551932) === 1) withdrawn++;
    const shown = e.store.get(0x9a900040) >>> 0;
    assert.ok(e.store.get(0x9a900030) & 8, 'held MF layer disabled');
    assert.ok([0xaea80000, 0xaea9a400].includes(shown), 'missing private plane');
    for (const y of [73, 166]) for (const x of [117, 242])
      assert.equal(e.r8(shown + 448 * y + x), 1, 'missing white corner');
    assert.equal(e.store.get(0x9a900394), 0xff544c, 'held red peaking');
    assert.equal(e.store.get(0x9a900398), 0xead469, 'held magenta Zebra');
  });
  try {
    for (const delay of [22, 0, 4]) {
      if (delay) assert.equal(replayFor(e, delay).why, 'labtime');
      keyEvent(e, 'HALF', false);
      assert.equal(replayFor(e, 200).why, 'labtime');
      assert.equal(e.r8(0x60551932), 1, 'HALF must be held');
      checkWidgets(lab, -32);
      chart(lab, 32);
      checkWidgets(lab, 32);
      keyEvent(e, 'HALF', true);
      assert.equal(replayFor(e, 650).why, 'labtime');
      assert.equal(e.r8(0x60551932), 0, 'HALF must be released');
      chart(lab, -32);
      checkWidgets(lab, -32);
    }
  } finally {
    setProbes([], null);
  }
  console.log('Five aids HALF commits', commits, 'without native buffer', withdrawn);
  assert.ok(commits >= 110 && withdrawn > 0, 'exercise native frame withdrawal');
}

const widgets = process.env.E085_WIDGETS_IMAGE;
if (widgets) test('E085: five shooting aids with display bus address readback', async () => {
  const lab = await liveMechanism(widgets, { battery: true });
  const { e } = lab;
  const keys = s => { for (const key of s.split(' ')) press(lab, key); };
  keys('OK UP RIGHT RIGHT RIGHT RIGHT RIGHT OK');
  keys('OK DOWN DOWN DOWN DOWN DOWN DOWN DOWN DOWN DOWN RIGHT RIGHT OK');
  keys('MENU DOWN DOWN DOWN RIGHT DOWN RIGHT DOWN OK DOWN DOWN DOWN RIGHT RIGHT DOWN OK MENU LEFT UP RIGHT RIGHT');
  keys('DOWN DOWN DOWN DOWN DOWN DOWN DOWN DOWN RIGHT DOWN OK DOWN DOWN RIGHT DOWN OK');
  keys('LEFT DOWN DOWN DOWN RIGHT DOWN DOWN DOWN RIGHT DOWN OK DOWN RIGHT DOWN OK DOWN DOWN DOWN DOWN RIGHT UP OK HALF');
  chart(lab);
  for (const [id, value] of [[35, 1], [7040, 1], [7041, 1], [7042, 1], [7043, 1], [7045, 3]]) {
    const read = callAt(lab, A.info, CALL.info, { 0: id });
    assert.deepEqual([read.ok, read.d0], [true, value], `menu setting ${id}`);
  }
  assert.deepEqual([e.r16(A.battClass), e.r16(A.battLevel), e.r8(0x605aed0d)], [512, 100, 4]);
  checkWidgets(lab, 0);
  // Stress the difference between a CPU alias and the bus address of
  // the same pixels. Only MMIO reads change; keep every guest store.
  const dev = e.blocks.get(0x9a9).dev, read = dev.read;
  dev.read = (a, w, dbg) => {
    if (a === 0x9a900038 || a === 0x9a900040) return e.store.get(a) & 0x3fffffff;
    return read(a, w, dbg);
  };
  try {
    chart(lab, 32);
    checkWidgets(lab, 32);
    keys('INFO INFO');
    checkLabel(e, capture(lab), null);
    keys('INFO');
    chart(lab, -32);
    checkWidgets(lab, -32);
    if (smoothMeter(e)) heldWidgets(lab);
  } finally {
    dev.read = read;
  }
});

if (image) test('E085: shooting LCD zebra and MF peaking through Live Control and clean INFO', async () => {
  const lab = await openLab(image);
  if (process.env.E085_SCREEN_AIDS) install(lab, process.env.E085_SCREEN_AIDS);
  const obs = runStart(lab);
  assert.deepEqual(startupChecks(obs).filter(([, ok]) => !ok), [], 'screen aid startup');
  if (!process.env.E085_SCREEN_AIDS) assert.equal(filmBody(lab.e), 'Z');
  selectEnglish(lab);
  enableAid(lab, 7043);
  enableAid(lab, 7045);
  chart(lab);
  checkScreen(lab, 3, 0);
  press(lab, 'OK');
  for (let i = 0; i < 8; i++) press(lab, 'DOWN');
  for (const key of ['RIGHT', 'RIGHT', 'OK']) press(lab, key);
  checkScreen(lab, 3, 1);
  for (const state of [4, 9, 3]) {
    press(lab, 'INFO');
    checkScreen(lab, state, 1);
  }
  const mf = lab.e.r32(0x6ee88388) === 0x6e87a923 && lab.e.flashStateDoc();
  for (const key of ['OK', 'LEFT', 'OK']) press(lab, key);
  checkScreen(lab, 3, 2);
  assert.deepEqual(lab.e.denied, []);
  assert.ok(lab.e.errLog.every(line => line.includes('0x2a001001')));
  if (mf) await restartMF(mf);
});
