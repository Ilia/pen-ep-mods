// Watch the stock formatter and the actual GUI text submission. A marker
// in flash alone cannot establish which component the user sees change.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { STOCK } from '../check_e085_lv.mjs';
import { boot, display, plane, press } from './session.mjs';

const revised = process.env.E085_REVISED_IMAGE;
const trial = process.env.E085_CONTROLS_IMAGE;
const displayTrial = process.env.E085_DISPLAY_IMAGE;
const zebraTrial = process.env.E085_ZEBRA_TRIAL;
const steadyTrial = process.env.E085_STEADY_TRIAL;
const mistTrial = process.env.E085_MIST_TRIAL;
const countTrial = process.env.E085_COUNT_TRIAL;
const smoothTrial = countTrial || process.env.E085_SMOOTH_TRIAL;
const frameTrial = smoothTrial || process.env.E085_FRAME_TRIAL;
const previewTrial = frameTrial || process.env.E085_PREVIEW_TRIAL;
const image = previewTrial || mistTrial || steadyTrial || zebraTrial || displayTrial || revised || trial || process.env.E085_EXIF_IMAGE;
const format = 0x6f0584cd, draw = 0x6f058515;

async function firmwareScreen(file, version) {
  const modified = version !== '1.6';
  const lab = await boot(file);
  const { e, cpu } = lab;
  const main = lab.fw.blocks.find(b => b.block.typ === 'OE' && b.block.flags === 0x100);
  assert.equal(main.block.ver, 0x1600, 'updater identity');
  assert.deepEqual(Buffer.from(e.rd(0x6e601400, 32)), Buffer.from(main.head), 'first-stage MAIN header');
  for (const at of [0x6f0583a6, 0x6f05842a, 0x6f0584ae]) {
    assert.equal(e.r32(at), 0x6f188808, 'other component version format');
  }
  const body = modified ? 0x6ea7f000 : 0x6f188808;
  assert.equal(e.r32(0x6f058326), body);
  const calls = [];
  setProbes([format, draw], pc => {
    // The stock pointer is shared. Component zero is BODY even if
    // an attached accessory happens to have the same version string.
    if (cpu.R[3] !== 0) return;
    const sp = cpu.R[cpu.SP];
    const ptr = pc === format ? e.r32(sp + 4) : cpu.R[5];
    if (pc === format) {
      const text = Buffer.from(e.rd(ptr, 12)).toString('utf16le').split('\0')[0];
      // The BODY label is display-only. Its two native inputs must
      // still describe the original firmware, even on the 2.7 screen.
      assert.equal(cpu.R[4], cpu.R[2] + 928, 'native Firmware text buffer');
      calls.push([pc, ptr, text, cpu.R[4], e.r32(sp + 8), e.r32(sp + 12)]);
    } else {
      // The 936-byte object ends eight bytes after the destination.
      // Include the terminator, without reading the following object.
      calls.push([pc, ptr, Buffer.from(e.rd(ptr, 8)).toString('utf16le')]);
    }
  });
  try {
    for (const key of 'MENU DOWN DOWN DOWN RIGHT DOWN RIGHT DOWN OK DOWN DOWN DOWN DOWN RIGHT'.split(' ')) {
      press(lab, key);
    }
  } finally {
    setProbes([], null);
  }
  assert.ok(calls.length > 0, 'BODY version format call');
  for (let i = 0; i < calls.length; i += 2) {
    const dest = calls[i][3];
    const fmt = { '1.6': '%X.%X', '2.7': '2.7' }[version] ?? `%X.${version.slice(2)}`;
    assert.deepEqual(calls[i], [format, body, fmt, dest, 1, 6]);
    assert.deepEqual(calls[i + 1], [draw, dest, `${version}\0`]);
  }
  return createHash('sha256').update(display(e, plane(e)).rgb).digest('hex');
}

const [version, digest] = countTrial
  ? ['1.Q', 'd7da5ba521e3544fa8c976d203b4b5cc2be5d8d0c736210a1d93bf537ee6a90f']
  : smoothTrial
  ? ['1.D', '32570296c886f89ab108debee4240c4ed68cb323db963c813f2c3ec25390a9a6']
  : frameTrial
  ? ['1.X', '4593e39ceec8e793dec401127c147a33c3c909510f3d2f89ab813fef3044287a']
  : previewTrial
  ? ['1.U', '53642dead89779bf72ba97b23890cc41141acda088b207c183d63da226898c6a']
  : mistTrial
  ? ['1.R', '532efd08c2f34a02549f2b9ffa4d90c7bb80a461c1533df952bc8980e410eb8b']
  : steadyTrial
  ? ['1.N', '5b9375c03e993afc598e79afc6edd25537c301204cc5e07c04cc682fdd553620']
  : zebraTrial
  ? ['1.K', '1608a3167f0be4adeee0a41b88ddd81373d7542380af298b4033f4c047eec489']
  : displayTrial
  ? ['1.J', 'e54b0a07afecd52a685af81ebaa974110add3d4d95500e2614aca6f7c9c00825']
  : revised
  ? ['1.H', '33f40b060f555f5cb405301a8832dcfdf8ef26b4f31ef90d524e04f858082c5f']
  : trial
  ? ['1.G', '86141f352b5b810b6e962ebfe1d5f04360fd48328e38667e240bc4f860a90f20']
  : ['2.7', '068bcdcb95507dd2948710ff6c8a0a0ac62287150c4098859a458c71d578088b'];
if (image) test(`E085: Setup shows BODY ${version} and preserves the other component formats`, async () => {
  const stock = await firmwareScreen(STOCK, '1.6');
  const candidate = await firmwareScreen(image, version);
  // Inspected no-lens English Firmware screens. A blank value also
  // changes the frame, so require both complete LCD composites.
  assert.equal(stock, '2b0df41cbf950114b241bf6ad418f21650b9f73d34debaed3c30e0214de88aff', 'BODY 1.6 LCD');
  assert.equal(candidate, digest, `BODY ${version} LCD`);
});
