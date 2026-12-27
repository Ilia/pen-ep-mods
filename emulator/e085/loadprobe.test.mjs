// P1 has no injected routine. Check the reset read before the GUI can
// change RAM, then follow the real Firmware screen to its BODY draw.
import assert from 'node:assert/strict';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { BASE, openLab, runStart, startupChecks } from './lv.mjs';
import { press } from './session.mjs';
import { checkBootRun } from './boot-result.mjs';

const start = 0x6ea6c974, end = 0x6ea80000, marker = 0x6ea7f000;
const image = process.env.E085_LOAD_IMAGE;

function reset(lab) {
  const { e, fw } = lab;
  const expected = Buffer.from(fw.rom.subarray(start - BASE, end - BASE));
  assert.equal(expected.length, 79500);
  assert.deepEqual(expected.subarray(marker - start, marker - start + 10), Buffer.from('%X.P\0', 'utf16le'));
  assert.equal(e.r32(0x6e60190c), end);
  assert.equal(e.r32(marker), 0, 'marker must not be preloaded');
  let copied;
  setProbes([0x6e60191b], () => {
    assert.equal(copied, undefined, 'unexpected repeat reset');
    copied = Buffer.from(e.rd(start, end - start));
  });
  try {
    const obs = runStart(lab);
    checkBootRun(e, { why: obs.stop });
    assert.deepEqual(startupChecks(obs).filter(([, ok]) => !ok), []);
  } finally {
    setProbes([], null);
  }
  assert.ok(copied?.equals(expected), 'extended bytes at reset');
  assert.ok(Buffer.from(e.rd(start, end - start)).equals(expected), 'extended bytes at live view');
}

function firmware(lab) {
  const { e, cpu } = lab;
  const calls = [];
  assert.equal(e.r32(0x6f058326), marker);
  setProbes([0x6f0584cd, 0x6f058515], pc => {
    const { R, SP } = cpu;
    if (R[3] !== 0) return;
    if (pc === 0x6f0584cd) {
      assert.equal(R[4], R[2] + 928);
      calls.push([pc, R[4], e.r32(R[SP] + 4), e.r32(R[SP] + 8), e.r32(R[SP] + 12)]);
    } else {
      calls.push([pc, R[5], Buffer.from(e.rd(R[5], 8)).toString('utf16le')]);
    }
  });
  try {
    for (const key of 'MENU DOWN DOWN DOWN RIGHT DOWN RIGHT DOWN OK DOWN DOWN DOWN DOWN RIGHT'.split(' ')) {
      press(lab, key);
    }
  } finally {
    setProbes([], null);
  }
  assert.ok(calls.length, 'missing Firmware screen');
  for (let i = 0; i < calls.length; i += 2) {
    const dest = calls[i][1];
    assert.deepEqual(calls[i], [0x6f0584cd, dest, marker, 1, 6]);
    assert.deepEqual(calls[i + 1], [0x6f058515, dest, '1.P\0']);
  }
}

if (image) test('E085: extended reset copy reaches the native BODY 1.P draw', async () => {
  const lab = await openLab(image);
  reset(lab);
  firmware(lab);
});
