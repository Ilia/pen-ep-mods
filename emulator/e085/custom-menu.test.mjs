// Apply the six-row probe to the emulator's flash before the guest
// copies MAIN. The only setting changes in this replay come from keys.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { STOCK } from '../check_e085_lv.mjs';
import { A, BASE, CALL, callAt, openLab, replayFor, runStart, startupChecks, stopAtIdle } from './lv.mjs';
import { jmpBytes } from './frames.mjs';
import { capture, display, plane, press } from './session.mjs';
import { checkLabel } from './overlay.mjs';
import { checkMeter } from './meter.mjs';
import { checkHandoff } from './af-handoff.mjs';
import { copyEnd, extension, resetCopy } from './reset-copy.mjs';
import { checkBootRun } from './boot-result.mjs';
import { filmBody, frameMeter, liveControls } from './film-text.mjs';
import { checkBattery } from './percentage.mjs';

const image = process.env.E085_MENU_IMAGE || process.env.E085_EXIF_IMAGE;
const probe = process.env.E085_MENU_OPS;
const switched = process.env.E085_SWITCHED;
const ids = [413, 7040, 7041, 7042, 7043, 7044, 7045];

// Inspected English LCD composites. Include neighbouring stock rows,
// disabled Eye-Fi and the highlighted choice, not just the new text.
const screens = {
  eyeFi: 'c0ac0d831487f0c371d1352bb9806e34a3c8ad64e220851f2376342d534a4c84',
  peaking: 'fe8e9f7320b45458561c677fe60e8abf5ea85ccc4ca9ffcbf057d8ce8d5b4a1e',
  help: 'a17a93e0a6fc678a480db5f36e32f7c33de2be7b002aaa9b6a5fa3c7198f58c9',
  colours: 'c5e9c3b8bbc348c46d39eb7bba3a975b79139f299650637f7b116eb4e0cd4a11',
  white: '3745b3ecb040b54212f98b8c989ed9187accfa79ff4a727bf012ebe2ed5a2bb1',
  sensitivity: 'dfd3c95f8ea2b3d3ff5c9131870a934c42dc793c452649831879d7d7f8a6914e',
  meter: '8f30bb21542e3c848b46ec3197495a94d76b3b7ee502733dce08e3f6c482183c',
  film: '4c5e6866dde208968b82d822b4f89c9b2c7e7c1372a292b986e06a0048492b84',
  battery: 'c688f51e3eeac6311013f4051b4ffd5deccf3fbd3cd7830d5f2a938efdb1ae89',
  zebra: 'a5c0b7117f7772bf848e8669187c00a30befc0b2e1207542690a9009ede58205',
  high: '667ecd37e50f88d50fd4b5b679f951bdc0e3103b4af59799ce923596a2e2d475',
};
const revised = {
  eyeFi: screens.eyeFi,
  peaking: 'ff927b24eb31c9069ad732c4215a62599e3ec7eb9c19bc0fdf278294ed692744',
  help: '569c51a8fccc7525e940d43f7d2dd8624c55b408f4fac1f6305dc4b9b62e7aff',
  colours: 'f4735c574700d862b15d4b0625c9ee1b8d91bc19fafb0619776c7f89d3599793',
  white: '22fbba576fdec9d0ebfb977287daad18aa8637543e736ca3bd0f78c13ca5b28b',
  sensitivity: '73c275a9ae25015fad3a0e11e6fabc4a0bcc4fece9631ad451e0fc79ccd6371e',
  meter: 'dc5cb7a751a60fd4ea31c2684a736e1229fe32d5093a634958e04d5e9a785984',
  film: 'a9babebec2c1e8c71435660b8c11b2d4117483e230da5fea77efef9925f6b2e2',
  battery: '00344530482be44acdacc879487fa0e74ec2fee4bee359ac8a7f467999b67c1c',
  zebra: 'd8c8bed24e9329bb7ebf610c7608c7cbaa5eda07ef449fed29b8a72141cf9893',
  high: '229dbb1e37a1f795cf35f01b9b3146564edf798d87efce891913e5deac3e5ee3',
};

// The meter and switched probes share the MOV and DISPLAY jumps. Install
// the larger payload only in virtual flash, before the camera reads it.
function switchEdits(rom) {
  const code = readFileSync(switched), tick = 0x6ea6d000;
  const original = Buffer.from(rom.subarray(tick - BASE, tick - BASE + 1776));
  assert.equal(createHash('sha256').update(original).digest('hex'),
    '37fc8ae05db890e88442014b8ed78d0d84ec2b8450d7d4afc5368a0aa30a79f0');
  assert.ok(code.length > original.length && code.length <= 0x4000);
  const edits = [
    { at: tick, old: original.toString('hex') + 'ff'.repeat(code.length - original.length), new: code.toString('hex') },
    { at: 0x6ea7500c, old: 'ff'.repeat(20), new: '00'.repeat(20) },
  ];
  for (const [at, offset, old] of [[0x6e733dde, 128, 'f8ba08f1e3'], [0x6e734370, 176, '83cd5a0c0000'],
    [0x6ebc88c3, 224, '08dd5c2fcaff0004']]) {
    const jump = Buffer.alloc(old.length / 2, 0xcb);
    jump.set(jmpBytes(at, tick + offset));
    edits.push({ at, old, new: jump.toString('hex') });
  }
  return edits;
}

// Logical channel 4 maps to mask 1 (0x6e682cdc), not ADC register 4.
// Exercise the guest's own classification and low-power logic.
function batteryStart(lab, raw) {
  const { e } = lab;
  e.unhook(A.battCheck);
  e.adc[0] = raw;
  const obs = runStart(lab);
  const level = new Map([[745, 100], [649, 50], [512, 1]]).get(raw);
  assert.deepEqual([e.r16(A.battClass), e.r16(A.battLevel)], [512, level]);
  if (raw === 512) {
    checkBootRun(e, { why: obs.stop });
    assert.deepEqual([obs.stop, obs.denied, obs.liveStart, obs.frameWakes], ['labtime', 0, false, 0]);
    assert.deepEqual(obs.errors.filter(x => x !== 0x2a001001), [0x1d001009]);
  } else {
    assert.deepEqual(startupChecks(obs).filter(([, ok]) => !ok), [], 'battery startup');
  }
}

async function start(flashState, raw, file = image) {
  const lab = await openLab(file, { flashState });
  const { e, fw } = lab;
  const expected = Buffer.from(fw.rom.subarray(extension - BASE, copyEnd - BASE));
  if (probe) {
    const edits = JSON.parse(readFileSync(probe));
    assert.equal(edits.length, 58, 'incomplete menu probe');
    if (switched) edits.push(...switchEdits(fw.rom));
    for (const { at, old, new: hex } of edits) {
      const data = Buffer.from(hex, 'hex'), offset = at - BASE;
      assert.equal(Buffer.from(fw.rom.subarray(offset, offset + data.length)).toString('hex'), old);
      if (at >= extension && at < copyEnd) expected.set(data, at - extension);
      e.flash.write(fw.blocks[0].block.load + 32 + offset, data);
    }
  }
  // Check before the mode controller links its nodes into the copy.
  const copied = resetCopy(e, () => {
    if (raw) batteryStart(lab, raw);
    else assert.deepEqual(startupChecks(runStart(lab)).filter(([, ok]) => !ok), [], 'Custom Menu startup');
  });
  assert.ok(copied?.equals(expected), 'incomplete menu reset copy');
  if (raw) assert.equal(e.r16(0x6ea7500c), raw, 'guest ADC sample');
  if (raw === 512) return lab;
  if (!probe) assert.ok(['B', 'Z'].includes(filmBody(e)), 'expected a packed menu image');
  const marker = expected.toString('utf16le', 0x6ea7f000 - extension, 0x6ea7f00a - extension);
  const moved = ['%X.G\0', '%X.H\0', '%X.J\0', '%X.K\0', '%X.N\0', '%X.R\0', '%X.U\0', '%X.X\0', '2.7\0\0'].includes(marker);
  assert.deepEqual(Array.from({ length: 10 }, (_, i) => e.r16(0x60353688 + 2 * i)),
    moved ? [14, 6, 2, 19, 10, 2, 10, 7, 3, 6] : [14, 6, 2, 19, 9, 3, 10, 7, 3, 6]);
  return lab;
}

function values(lab) {
  assert.ok(stopAtIdle(lab), 'no idle point for menu readback');
  return ids.map(id => {
    const result = callAt(lab, A.info, CALL.info, { 0: id });
    assert.ok(result.ok, `setting ${id}: ${result.why}`);
    return result.d0;
  });
}

function keys(lab, sequence) {
  for (const key of sequence.split(' ')) press(lab, key);
}

function cursor({ e }, tab, row, screen) {
  assert.deepEqual([e.r16(0x603536a0), e.r16(0x603536a2)], [tab, row], 'Custom Menu cursor');
  if (screen) {
    const { rgb } = display(e, plane(e));
    const refs = liveControls(e) ? revised : screens;
    assert.equal(createHash('sha256').update(rgb).digest('hex'), refs[screen], `Custom Menu LCD: ${screen}`);
  }
}

function choose(lab, expected, id, direction, value) {
  keys(lab, `${direction} OK`);
  expected[ids.indexOf(id)] = value;
  assert.deepEqual(values(lab), expected, `setting ${id} → ${value}`);
}

function toZebra(lab, expected, prefix) {
  // Setup: select English and enable the Custom Menu. Enter tab A.
  keys(lab, 'MENU DOWN DOWN DOWN RIGHT DOWN RIGHT DOWN OK DOWN DOWN DOWN RIGHT RIGHT DOWN OK MENU LEFT UP RIGHT RIGHT');
  cursor(lab, 0, 0);
  press(lab, 'UP');
  cursor(lab, 9, 77, 'eyeFi');
  press(lab, 'DOWN');
  cursor(lab, 0, 0);
  for (let i = 0; i < 8; i++) press(lab, 'DOWN');
  cursor(lab, 0, 8, 'peaking');
  press(lab, 'INFO');
  cursor(lab, 0, 8, 'help');
  press(lab, 'INFO');
  cursor(lab, 0, 8, 'peaking');
  press(lab, 'RIGHT');
  cursor(lab, 0, 8, 'colours');
  choose(lab, expected, 7043, 'UP', 3);
  cursor(lab, 0, 8, 'white');
  keys(lab, 'RIGHT DOWN MENU');
  cursor(lab, 0, 8, 'white');
  assert.deepEqual(values(lab), expected, 'MENU cancelled the pending colour');
  keys(lab, 'DOWN RIGHT');
  cursor(lab, 0, 9, 'sensitivity');
  choose(lab, expected, 7044, 'DOWN', 2);
  keys(lab, 'DOWN RIGHT');
  cursor(lab, 0, 10, 'meter');
  enableWidget(lab, expected, 7041, prefix);
  keys(lab, 'UP UP UP RIGHT');
  cursor(lab, 0, 7);
  choose(lab, expected, 413, 'DOWN', 1);
  keys(lab, 'LEFT DOWN DOWN DOWN RIGHT DOWN DOWN DOWN RIGHT');
  cursor(lab, 3, 25, 'film');
  choose(lab, expected, 7042, 'DOWN', 1);
  keys(lab, 'DOWN RIGHT');
  cursor(lab, 3, 26, 'battery');
  enableWidget(lab, expected, 7040, prefix);
  keys(lab, 'DOWN DOWN DOWN DOWN RIGHT');
  cursor(lab, 3, 30, 'zebra');
}

function enableWidget(lab, expected, id, prefix) {
  if (prefix) {
    snapshot(lab, expected, `${prefix}-${id}-off`);
    keys(lab, 'DOWN MENU');
    snapshot(lab, expected, `${prefix}-${id}-cancel`);
    press(lab, 'RIGHT');
  }
  choose(lab, expected, id, 'DOWN', 1);
  if (prefix) snapshot(lab, expected, `${prefix}-${id}-on`);
}

function firstPass(lab, expected) {
  toZebra(lab, expected);
  choose(lab, expected, 7045, 'UP', 3);
  cursor(lab, 3, 30, 'high');
}

// The native formatter ends at 1034. Read the six private rows through
// the guest's info getter as well, without adding them to the report.
function snapshot(lab, expected, path) {
  assert.deepEqual(values(lab), expected, path);
  const { e } = lab, offset = e.console.length, writes = e.card.writes;
  const result = callAt(lab, 0x6e8568e5, [0xf0, 64], {}, 5_000_000);
  assert.ok(result.ok, `${path}: ${result.why}`);
  assert.equal(e.card.writes, writes);
  writeFileSync(`${path}.txt`, e.console.slice(offset), { flag: 'wx' });
  const data = execFileSync('python3', ['-I', process.env.PEN_CAMERA, 'snapshot', 'e-p3', `${path}.txt`]);
  writeFileSync(path, data, { flag: 'wx' });
  const { settings } = JSON.parse(data);
  assert.deepEqual([169, 392, 413].map(id => settings[id][0]), [2, 1, expected[0]]);
}

async function zebraSettings(file, prefix) {
  let lab = await start(undefined, undefined, file);
  const expected = Array(7).fill(0);
  snapshot(lab, expected, `${prefix}-idle`);
  snapshot(lab, expected, `${prefix}-repeat`);
  toZebra(lab, expected, prefix);
  press(lab, 'MENU');
  snapshot(lab, expected, `${prefix}-off`);
  keys(lab, 'RIGHT UP MENU');
  snapshot(lab, expected, `${prefix}-cancel`);
  press(lab, 'RIGHT');
  choose(lab, expected, 7045, 'UP', 3);
  snapshot(lab, expected, `${prefix}-high`);
  cycle(lab, expected, 7045, [0, 1, 2, 3]);
  keys(lab, 'MENU MENU MENU MENU');
  assert.deepEqual(expected, [1, 1, 1, 1, 3, 2, 3]);
  snapshot(lab, expected, `${prefix}-live`);
  lab = await start(lab.e.flashStateDoc(), undefined, file);
  assert.deepEqual(values(lab), expected, 'committed settings');
  const { flash } = lab.e.flashStateDoc();
  assert.ok(flash.length);
  lab = await start({ flash }, undefined, file);
  snapshot(lab, expected, `${prefix}-restart`);
}

const baseline = process.env.E085_SETTINGS_BASELINE;
if (baseline) test('E085: Zebra settings match the baseline through cancellation and restart', async () => {
  assert.ok(image && image !== baseline && process.env.PEN_CAMERA && !probe && !switched);
  const dir = mkdtempSync('build/e085-settings-');
  const compare = (a, b, ...args) => execFileSync('python3', ['-I', process.env.PEN_CAMERA, 'check', a, b, ...args]);
  try {
    // Reviewed on 1.K before changing Zebra. The reader leaves these
    // IDs unnamed, so retain all five values including the bank fields.
    const setup = join(dir, 'setup.json');
    writeFileSync(setup, JSON.stringify([
      { id: 410, name: null, before: [0, 0, 0, 0, 0], after: [1, 1, 0, 0, 0] },
      { id: 413, name: null, before: [0, 0, 0, 0, 0], after: [1, 1, 0, 0, 0] },
      { id: 580, name: null, before: [1, 1, 1, 1, 0], after: [0, 0, 1, 1, 0] },
      { id: 1012, name: null, before: [0, 0, 0, 0, 0], after: [1, 0, 0, 0, 0] },
    ]));
    for (const [name, file] of [['base', baseline], ['trial', image]]) {
      const prefix = join(dir, name);
      await zebraSettings(file, prefix);
      compare(`${prefix}-idle`, `${prefix}-repeat`);
      for (const id of [7041, 7040]) {
        compare(`${prefix}-${id}-off`, `${prefix}-${id}-cancel`);
        compare(`${prefix}-${id}-off`, `${prefix}-${id}-on`);
        for (const point of ['off', 'cancel', 'on']) {
          if (name === 'trial') compare(join(dir, `base-${id}-${point}`), `${prefix}-${id}-${point}`);
        }
      }
      compare(`${prefix}-idle`, `${prefix}-off`, '--expect', setup);
      compare(`${prefix}-off`, `${prefix}-cancel`);
      compare(`${prefix}-off`, `${prefix}-high`);
      compare(`${prefix}-high`, `${prefix}-live`);
      compare(`${prefix}-live`, `${prefix}-restart`);
    }
    for (const point of ['idle', 'repeat', 'off', 'cancel', 'high', 'live', 'restart']) {
      compare(join(dir, `base-${point}`), join(dir, `trial-${point}`));
    }
  } finally {
    rmSync(dir, { recursive: true });
  }
});

function cycle(lab, expected, id, order) {
  for (const value of order) {
    press(lab, 'RIGHT');
    choose(lab, expected, id, 'DOWN', value);
  }
}

// High zebra keeps MOV swapping buffers even over an unchanging dark
// frame. The current LCD and pending plane must carry the same pixels,
// and DISPLAY must actually select the pending plane on its next store.
function checkRefresh(lab, film) {
  const { e } = lab;
  const pending = () => e.r32(0x6ea75000) >>> 0;
  const shown = () => e.store.get(0x9a900040) >>> 0;
  const next = pending(), current = shown();
  const buffers = [0xaea80000, 0xaea9a400];
  assert.equal(e.r32(0x6ea75020), 0x10c, 'S-AF, 4:3, High zebra');
  assert.ok(buffers.includes(current) && buffers.includes(next), 'invalid marks buffer');
  const read = addr => Buffer.from(e.rd((addr & 0x3fffffff) | 0x40000000, 448 * 240));
  const initial = read(current);
  assert.ok(initial.equals(read(next)), 'stale LCD before zebra refresh');
  const stores = [];
  setProbes([0x6e8904c9], () => {
    stores.push(shown());
    assert.equal(shown(), pending(), 'DISPLAY did not select the published plane');
    assert.ok(initial.equals(read(shown())), 'label changed during zebra refresh');
    if (stores.length === 1) checkLabel(e, film, 'LEICA M');
  });
  try {
    assert.equal(replayFor(e, 150).why, 'labtime');
    assert.ok(stopAtIdle(lab), 'no idle point after zebra refresh');
  } finally {
    setProbes([], null);
  }
  assert.equal(stores[0], next, 'missed first pending plane');
  assert.deepEqual([...new Set(stores)].sort(), buffers, 'both marks buffers must reach the LCD');
}

function shootingAids(lab, enabled) {
  const { e } = lab;
  // Start in Natural and S-AF. Select ART 1 and then change focus
  // through Live Control, leaving Picture Mode selected between visits.
  keys(lab, 'OK UP RIGHT RIGHT RIGHT RIGHT RIGHT OK');
  const film = capture(lab);
  assert.deepEqual([film.guiSuper, film.guiState, film.picture], [2, 3, 100]);
  if (enabled && !probe && filmBody(e) === 'Z') checkRefresh(lab, film);
  else checkLabel(e, film, enabled ? 'LEICA M' : null);
  if (enabled) checkHandoff(lab, film);
  const before = display(e, film.pixels);
  for (const frame of [0xada76300, 0xadb66300, 0xad986300]) e.wr(frame, Buffer.alloc(1600 * 480));
  press(lab, 'OK');
  for (let i = 0; i < 9; i++) press(lab, 'DOWN');
  keys(lab, 'RIGHT RIGHT OK');
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState, snap.picture], [2, 3, 100]);
  const focus = callAt(lab, A.info, CALL.info, { 0: 35 });
  assert.deepEqual([focus.ok, focus.d0], [true, 1]);
  if (!enabled) return checkLabel(e, snap, null);
  const lcd = display(e, snap.pixels);
  checkMeter(lcd, 0, before.stats.img3, frameMeter(e));
  for (let y = 56; y < 92; y++) {
    const offset = (y * 720 + 272) * 3;
    assert.deepEqual(lcd.rgb.subarray(offset, offset + 176 * 3),
      before.rgb.subarray(offset, offset + 176 * 3), `film name under MF, row ${y}`);
  }
}

// Crops of the unobstructed 100% and 50% glyphs. A stock icon can
// outlive its getter's return value and sit above the private plane.
function checkPercentage(lab, group, state, value, icon) {
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState], [group, state]);
  const { rgb, stats } = display(lab.e, snap.pixels);
  const result = callAt(lab, A.battState, CALL.battState);
  assert.deepEqual([result.ok, result.d0], [true, icon], 'native battery icon');
  assert.equal(lab.e.r8(0x6ea7501c), Number(Boolean(value)));
  assert.equal(stats.img3, value ? checkBattery(rgb, value, frameMeter(lab.e)) : 0, 'battery footprint');
}

async function batteryReplay(flash) {
  for (const [raw, value, icon] of [[745, 100, 1], [649, 50, 3]]) {
    const stock = await openLab(STOCK);
    batteryStart(stock, raw);
    checkPercentage(stock, 2, 3, 0, icon);
    const disabled = await start(null, raw);
    checkPercentage(disabled, 2, 3, 0, icon);
    if (raw === 745) shootingAids(disabled, false);
    const lab = await start({ flash }, raw);
    checkPercentage(lab, 2, 3, value, 0);
    for (const [key, group, state, visible] of [
      ['INFO', 2, 4, true], ['INFO', 2, 9, false], ['INFO', 2, 3, true],
      ['MENU', 3, 2, false], ['MENU', 2, 3, true],
    ]) {
      press(lab, key);
      checkPercentage(lab, group, state, visible ? value : 0, visible ? 0 : icon);
    }
  }
  batteryStart(await openLab(STOCK), 512);
  const low = await start({ flash }, 512);
  assert.equal(low.e.r8(0x6ea7501c), 0);
}

if (image) test('E085: six Custom Menu rows, stock MF Assist, wrap, cancel and flash-only restart', async () => {
  let lab = await start();
  const expected = Array(7).fill(0);
  assert.deepEqual(values(lab), expected);
  firstPass(lab, expected);
  cycle(lab, expected, 7045, [0, 1, 2, 3]);
  keys(lab, 'UP UP UP UP');
  cycle(lab, expected, 7040, [0, 1]);
  press(lab, 'UP');
  cycle(lab, expected, 7042, [0, 1]);
  keys(lab, 'LEFT UP UP UP RIGHT');
  const row = () => lab.e.r16(0x603536a2);
  for (let j = 0; j < 14 && row() !== 8; j++) press(lab, row() < 8 ? 'DOWN' : 'UP');
  cursor(lab, 0, 8);
  cycle(lab, expected, 7043, [0, 1, 2, 3]);
  press(lab, 'DOWN');
  cycle(lab, expected, 7044, [1, 0, 2]);
  press(lab, 'DOWN');
  cycle(lab, expected, 7041, [0, 1]);
  keys(lab, 'MENU MENU MENU MENU');
  const saved = capture(lab);
  assert.deepEqual([saved.guiSuper, saved.guiState], [2, 3]);
  assert.deepEqual(expected, [1, 1, 1, 1, 3, 2, 3]);
  assert.deepEqual(values(lab), expected);
  lab = await start(lab.e.flashStateDoc());
  assert.deepEqual(values(lab), expected, 'committed bank');
  const { flash } = lab.e.flashStateDoc();
  assert.ok(flash.length);
  lab = await start({ flash });
  assert.deepEqual(values(lab), expected, 'flash only');
  if (!probe || switched) {
    shootingAids(lab, true);
    await batteryReplay(flash);
  }
});
