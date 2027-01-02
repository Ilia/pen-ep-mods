// The guest formatter changes timing. Run separately from the cadence test.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import test from 'node:test';
import { buildFat16 } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { liveMechanism } from './camtop.mjs';
import { A, CALL, callAt, replayFor, stopAtIdle } from './lv.mjs';
import { boot, capture, dialSample, press, selectEnglish } from './session.mjs';

const base = process.env.E085_SETTINGS_BASELINE, trial = process.env.E085_MIST_TRIAL;
const reader = (...args) => execFileSync('python3', ['-I', process.env.PEN_CAMERA, ...args]);

function snapshot(lab, path, mode, aspect = 1) {
  assert.equal(capture(lab).picture, mode);
  assert.ok(stopAtIdle(lab));
  for (let id = 7040; id <= 7045; id++) {
    const value = callAt(lab, A.info, CALL.info, { 0: id });
    assert.deepEqual([value.ok, value.d0], [true, 0], `${path} setting ${id}`);
  }
  const { e } = lab, start = e.console.length, writes = e.card.writes;
  const result = callAt(lab, 0x6e8568e5, [0xf0, 64], {}, 5_000_000);
  assert.ok(result.ok, result.why);
  assert.equal(e.card.writes, writes);
  writeFileSync(`${path}.txt`, e.console.slice(start));
  const data = reader('snapshot', 'e-p3', `${path}.txt`);
  const { settings } = JSON.parse(data);
  assert.deepEqual([settings[169][0], settings[392][0], settings[425][0]], [mode, aspect, 1]);
  writeFileSync(path, data);
}

function aperture(lab) {
  dialSample(lab.e, 'A');
  assert.equal(replayFor(lab.e, 5000).why, 'labtime');
}

function lookCard(slots = 10) {
  const entries = Array.from({ length: slots }, (_, i) => {
    const data = Buffer.alloc(722);
    data.write('LUT1');
    data[6] = 48; // settings and name, in addition to the mandatory curve
    for (let j = 0; j < 256; j++) data.writeUInt16LE(3 * j + i, 16 + 2 * j);
    data.set([i % 7 - 3, 3 - i % 7, -1], 702);
    data.write(`CUSTOM ${i + 1}`, 706);
    return { name: `ART${i + 1}.LUT`, data };
  });
  return buildFat16({ entries: [{ name: 'DCIM', dir: { entries: [] } }, { name: 'LOOKS', dir: { entries } }] }).img;
}

// Keep the dial at its boot position for this pair. Returning from A
// to the default position at boot can restore Natural instead of ART10.
async function compareFallback(file, prefix) {
  const first = await boot(file, { card: lookCard() });
  selectEnglish(first);
  for (const key of ['OK', 'UP', ...Array(14).fill('RIGHT'), 'OK', 'SHUTTER']) press(first, key);
  assert.equal(capture(first).picture, 109);
  const saved = await boot(file, { flashState: first.e.flashStateDoc() });
  assert.equal(capture(saved).picture, 109);
  const { flash } = saved.e.flashStateDoc();
  assert.ok(flash.length);
  for (const [slots, mask] of [[10, 1023], [9, 511]]) {
    const lab = await boot(file, { flashState: { flash: structuredClone(flash) }, card: lookCard(slots) });
    const { e } = lab;
    assert.deepEqual([0, 4, 8].map(i => e.r32(0xaea71900 + i)), [0xaea71b00, 1, mask]);
    const curves = [30, 31].map(i => e.r32(0xaea71b00 + i * 4));
    assert.deepEqual(curves, slots === 10 ? [0xaea76ab0, 0xaea76ab0] : [0x6e946064, 0x6e945e64]);
    snapshot(lab, `${prefix}-slots${slots}`, 109);
  }
  reader('check', `${prefix}-slots10`, `${prefix}-slots9`);
}

function checkReader({ e }, file) {
  if (file === base && !process.env.E085_TEN_BASELINE) assert.deepEqual([...e.rd(0x6ea78810, 3)], [0, 0, 0]);
  else assert.deepEqual([0, 4, 8].map(i => e.r32(0xaea71900 + i)), [0xaea71b00, 1, 1023]);
}

async function scenario(file, prefix, ten) {
  const lab = await liveMechanism(file, { card: ten ? lookCard() : undefined });
  if (ten) checkReader(lab, file);
  selectEnglish(lab);
  aperture(lab);
  snapshot(lab, `${prefix}-idle`, 2);
  snapshot(lab, `${prefix}-repeat`, 2);
  for (const [name, keys, mode] of [
    ['art1', 'OK UP RIGHT RIGHT RIGHT RIGHT RIGHT OK', 100],
    ['art2', 'OK RIGHT OK', 101],
  ]) {
    for (const key of keys.split(' ')) press(lab, key);
    snapshot(lab, `${prefix}-${name}`, mode);
  }
  if (ten) {
    for (let slot = 3; slot <= 10; slot++) {
      for (const key of ['OK', 'RIGHT', 'OK']) press(lab, key);
      snapshot(lab, `${prefix}-art${slot}`, 99 + slot);
    }
  }
  for (const key of (ten ? 'OK LEFT RIGHT OK' : 'OK RIGHT LEFT OK').split(' ')) press(lab, key);
  snapshot(lab, `${prefix}-reverse`, ten ? 109 : 101);
  const { flash } = lab.e.flashStateDoc();
  assert.ok(flash.length);
  const restored = await boot(file, { flashState: { flash }, card: ten ? lookCard() : undefined });
  if (ten) checkReader(restored, file);
  aperture(restored);
  snapshot(restored, `${prefix}-restart`, 2);
  if (ten && process.env.E085_TEN_BASELINE) await compareFallback(file, prefix);
}

// All five columns, reviewed on 1.N. Flash alone restores Natural here.
const picture = (a, b) => ({ id: 169, name: 'Picture Mode', before: [a, a, 2, 2, 0], after: [b, b, 2, 2, 0] });
const cursors = [[383, 8], [426, 11]].map(([id, v]) =>
  ({ id, name: null, before: [v, v, v, v, 0], after: [169, 169, v, v, 0] }));
const variant = { id: 512, name: null, before: [0, 0, 0, 0, 0], after: [1, 1, 0, 0, 0] };
const undo = row => ({ ...row, before: row.after, after: row.before });
function transitions(ten) {
  const steps = [
    ['idle', 'repeat'],
    ['repeat', 'art1', [picture(2, 100), ...cursors, variant]],
    ['art1', 'art2', [picture(100, 101), undo(variant)]],
  ];
  const last = ten ? 10 : 2;
  const diorama = { id: 153, name: null, before: [1, 1, 1, 1, 0], after: [0, 1, 1, 1, 0] };
  for (let slot = 3; slot <= last; slot++) {
    const changes = [picture(98 + slot, 99 + slot)];
    if (slot === 3 || slot === 5) changes.push(variant);
    if (slot === 4 || slot === 7) changes.push(undo(variant));
    if (slot === 7) changes.unshift(diorama);
    if (slot === 8) changes.unshift(undo(diorama));
    steps.push([`art${slot - 1}`, `art${slot}`, changes]);
  }
  steps.push([`art${last}`, 'reverse'], ['reverse', 'restart', [picture(99 + last, 2), ...cursors.map(undo),
    { id: 1012, name: null, before: [1, 0, 0, 0, 0], after: [0, 0, 0, 0, 0] }]]);
  return steps;
}

async function compare(candidate, ten) {
  assert.ok(process.env.PEN_CAMERA && base !== candidate);
  const steps = transitions(ten);
  const dir = mkdtempSync('build/mist-settings-');
  try {
    for (const [name, file] of [['base', base], ['trial', candidate]]) {
      const prefix = `${dir}/${name}`;
      await scenario(file, prefix, ten);
      for (const [before, after, expected = []] of steps) {
        writeFileSync(`${dir}/expected.json`, JSON.stringify(expected));
        reader('check', `${prefix}-${before}`, `${prefix}-${after}`, '--expect', `${dir}/expected.json`);
      }
    }
    for (const point of ['idle', ...steps.map(([, after]) => after)]) {
      reader('check', `${dir}/base-${point}`, `${dir}/trial-${point}`);
    }
    if (ten && process.env.E085_TEN_BASELINE) {
      for (const slots of [10, 9]) reader('check', `${dir}/base-slots${slots}`, `${dir}/trial-slots${slots}`);
    }
  } finally {
    rmSync(dir, { recursive: true });
  }
}

if (base && trial) test('E085: PRO-MIST settings through selection, reversal and flash-only restart', () => compare(trial, false));
const combined = process.env.E085_TEN_IMAGE;
if (base && combined) test('E085: all ten SD looks preserve stored settings through reversal and restart', () => compare(combined, true));

// Confirm the setting through Live Control. A bare setter only changes
// the first column and loses that temporary value on a dial change.
function moviePoint(lab, path, programme, mode, aspect) {
  const movie = programme !== 4;
  const { guiSuper, guiState } = capture(lab);
  assert.deepEqual([guiSuper, guiState], [2, movie ? 15 : 3]);
  assert.ok(stopAtIdle(lab));
  const index = callAt(lab, 0x6e89f620, [0x80, 8]);
  assert.deepEqual([index.ok, index.d0], [true, movie ? 2 : aspect - 1]);
  const p = callAt(lab, A.info, CALL.info, { 0: 36 });
  assert.deepEqual([p.ok, p.d0], [true, programme]);
  for (const [tag, expected] of [[0x3081, aspect], [0x9481, mode], [0x3151, 1], [0x8561, 5]]) {
    const stored = callAt(lab, A.getter, CALL.getter, { 0: tag, 1: 0, 4: 0 });
    assert.deepEqual([stored.ok, stored.d0], [true, expected], `${path} ${tag.toString(16)}`);
  }
  snapshot(lab, path, mode, aspect);
}

async function movieSettings(file, prefix, aspect) {
  const lab = await liveMechanism(file);
  selectEnglish(lab);
  aperture(lab);
  const keys = (...names) => names.forEach(name => press(lab, name));
  // The extended strip starts with 4:3, 16:9, 3:2. 21:9 is eighth.
  keys('OK', 'DOWN', 'DOWN', ...Array(aspect === 2 ? 2 : 7).fill('RIGHT'), 'OK');
  moviePoint(lab, `${prefix}-still`, 4, 2, aspect);
  dialSample(lab.e, 'MOVIE');
  assert.equal(replayFor(lab.e, 5200).why, 'labtime');
  moviePoint(lab, `${prefix}-natural`, 76, 2, aspect);
  keys('OK');
  for (let n = 0; n < 12; n++) {
    // Movie updates cursor 426, not still cursor 383.
    const row = callAt(lab, A.getter, CALL.getter, { 0: 0x3162, 1: 0, 4: 0 });
    assert.ok(row.ok);
    if (row.d0 === 252) break;
    assert.ok(n < 11, `Movie programme row not found: ${row.d0}`);
    keys('UP');
  }
  keys(...Array(8).fill('RIGHT'), 'OK');
  moviePoint(lab, `${prefix}-art`, 83, 104, aspect);
  keys('OK', 'RIGHT', 'LEFT', 'OK');
  moviePoint(lab, `${prefix}-reverse`, 83, 104, aspect);
  keys('OK', ...Array(8).fill('LEFT'), 'OK');
  moviePoint(lab, `${prefix}-back`, 76, 2, aspect);
  aperture(lab);
  moviePoint(lab, `${prefix}-return`, 4, 2, aspect);
  const { flash } = lab.e.flashStateDoc();
  assert.ok(flash.length);
  const restarted = await boot(file, { flashState: { flash } });
  aperture(restarted);
  moviePoint(restarted, `${prefix}-restart`, 4, 2, 1);
}

const movie = process.env.E085_MOVIE_SETTINGS;
if (base && movie) test('E085: Movie ART5 preserves the confirmed still crop and unrelated settings', async () => {
  assert.ok(process.env.PEN_CAMERA && movie !== base);
  const dir = mkdtempSync('build/movie-settings-');
  try {
    for (const aspect of [8, 2]) {
      await movieSettings(base, `${dir}/base`, aspect);
      await movieSettings(movie, `${dir}/trial`, aspect);
      for (const name of ['still', 'natural', 'art', 'reverse', 'back', 'return', 'restart']) {
        reader('check', `${dir}/base-${name}`, `${dir}/trial-${name}`);
      }
    }
  } finally {
    rmSync(dir, { recursive: true });
  }
});
