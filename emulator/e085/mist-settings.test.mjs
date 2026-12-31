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

function snapshot(lab, path, mode) {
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
  assert.deepEqual([settings[169][0], settings[392][0]], [mode, 1]);
  writeFileSync(path, data);
}

function aperture(lab) {
  dialSample(lab.e, 'A');
  assert.equal(replayFor(lab.e, 5000).why, 'labtime');
}

function lookCard() {
  const entries = Array.from({ length: 10 }, (_, i) => {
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
  } finally {
    rmSync(dir, { recursive: true });
  }
}

if (base && trial) test('E085: PRO-MIST settings through selection, reversal and flash-only restart', () => compare(trial, false));
const combined = process.env.E085_TEN_IMAGE;
if (base && combined) test('E085: all ten SD looks preserve stored settings through reversal and restart', () => compare(combined, true));
