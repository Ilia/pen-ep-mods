// Compare both native UI readers with the saved on/off and eye settings.
// The display must never turn a temporary MF override into a saved choice.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { STOCK } from '../check_e085_lv.mjs';
import { A, CALL, callAt, openLab, runStart, startupChecks, stopAtIdle } from './lv.mjs';

const image = process.env.E085_FACE_IMAGE || process.env.E085_EXIF_IMAGE;
const probe = process.env.E085_FACE_DISPLAY;

function service(lab, entry, form, id, value = 0) {
  const result = callAt(lab, entry, form, { 0: id, 1: value, 4: 0 });
  assert.ok(result.ok, `setting ${id} at ${entry.toString(16)}: ${result.why}`);
  return result.d0;
}

function saved(lab, id, tag) {
  assert.equal(lab.e.r32(A.idTag + 4 * id), tag);
  const value = service(lab, A.getter, CALL.getter, tag);
  assert.equal(service(lab, A.info, CALL.info, id), value);
  return value;
}

// Read the actual return buffer of the unmodified composite service used
// by editors. It must still contain the saved pair even when the two UI
// consumers below map that same pair to OFF.
function editPair(lab) {
  const { e, cpu } = lab;
  let pair;
  setProbes([0x6e8cdb58], () => {
    const ptr = cpu.R[4];
    pair = [e.r32(ptr), e.r32(ptr + 4)];
  });
  try {
    service(lab, 0x6e8cdb00, [0xf0, 88], 358);
    return pair;
  } finally {
    setProbes([], null);
  }
}

function checkChoice(lab, modified, choice, mode) {
  const { e } = lab;
  const on = Number(choice > 0), eye = Math.max(0, choice - 1);
  const expected = modified && mode === 1 ? 0 : choice;
  assert.equal(service(lab, 0x6e8cd80a, [0xf0, 20], 358), expected, 'GUI value');
  assert.equal(service(lab, 0x6e8cda04, [0xf0, 20], 358), expected, 'GUI index');
  assert.equal(saved(lab, 35, 0xc021), mode);
  assert.equal(saved(lab, 358, 0x9121), on);
  assert.equal(saved(lab, 571, 0x69f1), eye);
  assert.deepEqual(editPair(lab), [on, eye], 'native editing pair');
  assert.deepEqual([e.r32(0x6ea14dd8), e.r32(0x6ea14ddc)], [0, 0], 'OFF record');
}

function install({ fw, e }) {
  const edits = JSON.parse(readFileSync(probe));
  assert.equal(edits.length, 8);
  for (const edit of edits) {
    assert.equal(edit.block, 0);
    const offset = Number(edit.offset), data = Buffer.from(edit.new, 'hex');
    const old = Buffer.from(fw.rom.subarray(offset, offset + data.length));
    if (edit.expect) assert.equal(old.toString('hex'), edit.expect);
    else assert.equal(createHash('sha256').update(old).digest('hex'), edit.expect_sha256);
    e.flash.write(fw.blocks[0].block.load + 32 + offset, data);
  }
}

async function replay(file, modified) {
  const lab = await openLab(file);
  if (modified && probe) install(lab);
  assert.deepEqual(startupChecks(runStart(lab)).filter(([, ok]) => !ok), []);
  assert.ok(stopAtIdle(lab));
  const { e } = lab;
  // Neither the cached save/restore path nor either editor may be redirected.
  for (const [at, bytes] of [[0x6e707b3a, 'dd9e661500c010'], [0x6e707cad, 'dd7d651500e014'],
    [0x6e708468, 'ddc25d1500e014'], [0x6e8cd5c5, 'cd3b05f0584308'], [0x6e8cd715, 'cdeb03f0584308']]) {
    assert.equal(Buffer.from(e.rd(at, 7)).toString('hex'), bytes);
  }
  const write = (id, value) => service(lab, 0x6e85e22a, [0xe0, 20], id, value);
  for (const choice of [0, 1, 2, 3, 4]) {
    write(358, Number(choice > 0));
    write(571, Math.max(0, choice - 1));
    for (const mode of [0, 1, 2, 1, 0]) {
      write(35, mode);
      checkChoice(lab, modified, choice, mode);
    }
  }
  assert.deepEqual(e.denied, []);
  assert.ok(e.errLog.every(line => line.includes('0x2a001001')));
}

if (image) test('E085: MF displays OFF and restores all five Face Priority choices in AF', async () => {
  await replay(STOCK, false);
  await replay(image, true);
});
