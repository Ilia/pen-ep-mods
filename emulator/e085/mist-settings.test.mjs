// The guest formatter changes timing. Run separately from the cadence test.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import test from 'node:test';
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

async function scenario(file, prefix) {
  const lab = await liveMechanism(file);
  selectEnglish(lab);
  aperture(lab);
  snapshot(lab, `${prefix}-idle`, 2);
  snapshot(lab, `${prefix}-repeat`, 2);
  for (const [name, keys, mode] of [
    ['art1', 'OK UP RIGHT RIGHT RIGHT RIGHT RIGHT OK', 100],
    ['art2', 'OK RIGHT OK', 101],
    ['reverse', 'OK RIGHT LEFT OK', 101],
  ]) {
    for (const key of keys.split(' ')) press(lab, key);
    snapshot(lab, `${prefix}-${name}`, mode);
  }
  const { flash } = lab.e.flashStateDoc();
  assert.ok(flash.length);
  const restored = await boot(file, { flashState: { flash } });
  aperture(restored);
  snapshot(restored, `${prefix}-restart`, 2);
}

// All five columns, reviewed on 1.N. Flash alone restores Natural here.
const picture = (a, b) => ({ id: 169, name: 'Picture Mode', before: [a, a, 2, 2, 0], after: [b, b, 2, 2, 0] });
const cursors = [[383, 8], [426, 11]].map(([id, v]) =>
  ({ id, name: null, before: [v, v, v, v, 0], after: [169, 169, v, v, 0] }));
const variant = { id: 512, name: null, before: [0, 0, 0, 0, 0], after: [1, 1, 0, 0, 0] };
const undo = row => ({ ...row, before: row.after, after: row.before });
const transitions = [
  ['idle', 'repeat'],
  ['repeat', 'art1', [picture(2, 100), ...cursors, variant]],
  ['art1', 'art2', [picture(100, 101), undo(variant)]],
  ['art2', 'reverse'],
  ['reverse', 'restart', [picture(101, 2), ...cursors.map(undo),
    { id: 1012, name: null, before: [1, 0, 0, 0, 0], after: [0, 0, 0, 0, 0] }]],
];

if (base && trial) test('E085: PRO-MIST settings through selection, reversal and flash-only restart', async () => {
  assert.ok(process.env.PEN_CAMERA && base !== trial);
  const dir = mkdtempSync('build/mist-settings-');
  try {
    for (const [name, file] of [['base', base], ['trial', trial]]) {
      const prefix = `${dir}/${name}`;
      await scenario(file, prefix);
      for (const [before, after, expected = []] of transitions) {
        writeFileSync(`${dir}/expected.json`, JSON.stringify(expected));
        reader('check', `${prefix}-${before}`, `${prefix}-${after}`, '--expect', `${dir}/expected.json`);
      }
    }
    for (const point of ['idle', 'repeat', 'art1', 'art2', 'reverse', 'restart']) {
      reader('check', `${dir}/base-${point}`, `${dir}/trial-${point}`);
    }
  } finally {
    rmSync(dir, { recursive: true });
  }
});
