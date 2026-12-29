// Compare both native UI readers with the saved on/off and eye settings.
// The display must never turn a temporary MF override into a saved choice.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { STOCK } from '../check_e085_lv.mjs';
import { liveControls } from './film-text.mjs';
import { A, CALL, callAt, openLab, runStart, startupChecks, stopAtIdle } from './lv.mjs';
import { display, plane, press } from './session.mjs';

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

// Inspected English LCD composites, including the right-eye icon on the
// shooting screen and the disabled choices in Live Control.
const screens = {
  automatic: '55bf781eacc8e9a392be85ca9a1f7e52e915211b84e59cdc647c105d157edeb4',
  right: '19e68c7a48a3709cac751f3aadf688dc2f813b47581109f181810b66b0423156',
  af: 'd30ec50de983b44647eafa0bb3e6c94685bf75e365b6836ea00606ccc071cae6',
  mf: '8b8dc8252b7b126a5013ac25dfa54a831877dcefeb29b9b88cdd397d50157517',
  strip: 'c58f257292af8c3d3b274b23135bfa8352ccacbd71c2761f317c2d8bff3f4790',
  disabled: '7954942454b645ba0309aa37bd4ce8b2b9645a92c1ebc5bfd71b545c21cd9c71',
  ael: '1315955637f3cd7fa603c88f2419fb013910807116742373d4ca8e239912166e',
  closed: 'ae2b49538c29af64e981639a734813cdb2cad4c6a3bb72fbee3dd4a8ff70b442',
  focus: 'c016916314e577fd755286ace9b8581816d4e0d11730c91852b2d637b56d424d',
  restored: 'f4dad486f2778bfb9559852f0d26d5368ad4631515a02759b240233736732423',
};

// Only the three sentence-case labels above Face Priority differ on Custom A.
const revisedScreens = {
  ...screens,
  automatic: '00878bb5ed542173de2716ec1141442baf69324ed50c98aa039168e2fa3de90f',
  right: '64a84b0fbc61fdbb154b4247eccebec3b612279ff58f5f5854e218cf796709e1',
  disabled: '784a6d7e15abbefabc53a2361826c21298e474a85b230aa38d0d5164fdde78b0',
};

function page(lab, sequence, screen, mode, eye = 2, cursor) {
  const { e } = lab;
  for (const key of sequence.split(' ')) press(lab, key);
  assert.ok(stopAtIdle(lab), screen);
  if (cursor) {
    assert.deepEqual([e.r8(0x607147a8), e.r8(0x607147a9), e.r16(0x603536a0), e.r16(0x603536a2)],
      [3, 4, ...cursor], `Custom Menu tab and row: ${screen}`);
  }
  const { rgb } = display(e, plane(e));
  // After leaving Custom A the native -3.0 readout can be in either
  // blink phase. These two inspected frames differ only at that readout.
  const refs = liveControls(e) ? revisedScreens : screens;
  const expected = screen === 'closed' ? [refs.closed, refs.mf] : [refs[screen]];
  const hash = createHash('sha256').update(rgb).digest('hex');
  assert.ok(expected.includes(hash), `Face Priority: ${screen} ${hash}`);
  assert.deepEqual([saved(lab, 35, 0xc021), saved(lab, 358, 0x9121), saved(lab, 571, 0x69f1)],
    [mode, 1, eye], `saved settings: ${screen}`);
}

function checkKeys(lab) {
  // Enable Custom Menu, select the right eye in A, then switch to MF.
  const setup = 'MENU DOWN DOWN DOWN RIGHT DOWN RIGHT DOWN OK DOWN DOWN DOWN RIGHT RIGHT DOWN OK MENU LEFT UP';
  page(lab, `${setup} RIGHT RIGHT${' DOWN'.repeat(13)}`, 'automatic', 0, 1, [0, 13]);
  page(lab, 'RIGHT DOWN OK', 'right', 0, 2, [0, 13]);
  page(lab, 'MENU MENU MENU MENU', 'af', 0);
  page(lab, `OK${' DOWN'.repeat(8)} RIGHT RIGHT OK`, 'mf', 1);
  page(lab, 'OK DOWN DOWN', 'strip', 1);
  page(lab, 'RIGHT', 'strip', 1);
  page(lab, 'OK', 'mf', 1);
  // The disabled last row of A is visible below AF Illuminat. DOWN
  // skips to B and UP skips back. RIGHT on B would edit AEL/AFL.
  const custom = 'MENU DOWN DOWN DOWN RIGHT RIGHT';
  page(lab, `${custom}${' DOWN'.repeat(12)}`, 'disabled', 1, 2, [0, 12]);
  page(lab, 'DOWN', 'ael', 1, 2, [1, 14]);
  page(lab, 'UP', 'disabled', 1, 2, [0, 12]);
  page(lab, 'MENU MENU MENU MENU', 'closed', 1);
  page(lab, 'OK UP UP', 'focus', 1);
  page(lab, 'LEFT LEFT OK', 'restored', 0);
  page(lab, `${custom}${' DOWN'.repeat(13)}`, 'right', 0, 2, [0, 13]);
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
  if (modified) checkKeys(lab);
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
