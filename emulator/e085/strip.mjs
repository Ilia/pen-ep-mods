// RGB references from the inspected E085 shooting icons and Live Control
// pages. The first three pages are identical to the stock five-cell strip.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { A, CALL, callAt } from './lv.mjs';
import { capture, display, press } from './session.mjs';

const stockPages = {
  1: 'ae90e4d0839956ec56779c1c939659a616adbca6523d7a326fc6e623f56cab2f',
  3: 'e400aa98c37c5d151fffee783285a8a047b5c804fc7447aa9b58c68d99ac114a',
  2: '294113e04992eae3178c412196090a1bbc69399a7af3ec029bc88598fdaf7020',
  4: 'aa1373be0d76a6020f56d691fe36afbe1dfcd7e0444be5fde719c6b117513e63',
  9: 'a7791951b723e3cabc23c2b9871caaff569cab076587bd1feb891ad8fce8cbbf',
};
const windowPages = {
  ...stockPages,
  4: 'd50881b15dbc3b29ae2d69d9b71ee8f750c0b1b18da751074bd6d7f9d85ddedf',
  9: '0500372df09d1dd48a5e9a17e7cf0111871fefadb262d6e00f31bb4cabbfc707',
  5: '19a0d113e62b75a33bd97d5c84b3f3df9d548c4f637b54c630751d30ae388f4c',
  6: '9a7bd653b34de49c749ff0a4bc7667fd68416f5a1205bdc00e06f17bef2fad0d',
  8: '7456a2910af74ea201b148bb951f911bba65ce310894c5165207feaae68cfcb4',
  7: 'd44f10cb53ad25e76988673280bb80159b2fae9a3bef1b7180ae65418314ac7e',
};
const icons = {
  1: 'e3b99b0e4707c49663707fe61d3c4106b548b0fa721cfe90e6461c5874839dca',
  3: '41b251141b29cc6f0598a09a7a093a975a1a01b3a97b269c597cc34549978a9e',
  2: '016bac44ec8135ce9447d51ab67a128f10d1d67f7c5045fe993b4ecaa6e5e3c1',
  4: 'd1ec9beef5d48c8b72026926fa5c66bff42a2fb45b01c5c656ce8f93b22e661e',
  9: '294d6bf38663600dcbe103795975921df8d3cdfadcef0c35dc5f8fe6fa79dc26',
  5: '25fa85fc7448c6222ba16e405cb0ff74b1705f8976cd4b88bac06d710d27f8ad',
  6: '3304708b912e901537b0993108475abdba7dd1122e0c8045686247aef30c6a71',
  8: '2f59ebef58ebf9c244556be6ae2c5891c2475971b347bec2d8f687e3e8fcc43d',
  7: '5d3c5b3e1f05e9d2e59d90dff4190c3da751a56f7c323284df2090acf256efd3',
};

// The original and corrected BODY 1.V have the same display version.
// Select exactly one set of RGB references from the packed icon bank.
const correctedPages = {
  ...stockPages,
  4: 'aff0146f6f6524dc183f288a0149029c880f04bf8141fb44d1213f4eec11b5f2',
  9: 'f59ea1cf3db2cff70ecdbe164242f62f9ca46b0514540852ea85df0153f9516d',
  5: '6997d9dca57561009e0030b01b2c45be0e7cf7f7b9e77d60c545b1593545167f',
  6: 'af1d7303bb17df9a3fd7309c46bc7eec154c4d996d301dc3ac841fd73f11165f',
  8: '0eab634237851c9483453c49ce0cd0fa204ffbef292489449a622e1dfc349bd1',
  7: '0dada55cf912ad187b3375a8c71d423b822bc71b42c8f8c1e479b945d164b155',
};
const correctedIcons = {
  ...icons,
  5: 'adc9a63cb02424f267048014635a299ad04270d0f0add8f2626dcbf1793aaaab',
  6: '581522bae12595f5da9b73a19dfffa8a4319c598fb33a43dd17dd31b8be6ba9b',
  8: '4fd52ef06b57e431aec1aceb897cbaf44b0171ff3bc0cde356c8838b49aef1bd',
  7: '01f9a3c70188f2c500bb40e9d331aa013caf01fd5881cc78a1f8590778297a4f',
};

function corrected({ fw }) {
  const data = fw.rom.subarray(0x46cbe0, 0x46e768);
  return createHash('sha256').update(data).digest('hex') === 'cdabf7bcb93963ea6774fa12cbd01ac50b8f1993ec780e80a53248d96a2fe3f2';
}

export function checkShootingIcon(lab, code, compact = false, state = 3, snap = capture(lab)) {
  assert.deepEqual([snap.guiSuper, snap.guiState, snap.aspect], [2, state, code]);
  // Histogram and image-only hide the column. The compact shooting
  // layout omits 4:3, but Live Control restores the full layout.
  const hidden = state !== 3 || (compact && code === 1);
  const item = [0, 2, 4, 3, 5, 7, 8, 9, 10, 6][code];
  assert.equal(lab.e.r8(0x60681aad), hidden ? 0 : item, `shooting item ${code}`);
  // Isolate the side icon from blinking status and exposure indicators.
  const { rgb, w } = display(lab.e, snap.pixels);
  const hash = createHash('sha256');
  for (let y = 256; y < 295; y++) {
    hash.update(rgb.subarray((y * w + 566) * 3, (y * w + 626) * 3));
  }
  const blank = '4e4f73d944e5f67c24cb9d71777533645b22d1c6f0498a7566e43bbb00f16ceb';
  const expected = corrected(lab) ? correctedIcons : icons;
  assert.equal(hash.digest('hex'), hidden ? blank : expected[code], `shooting icon ${code}`);
}

export function checkAspectStrip(lab, code, extended = false) {
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState, snap.aspect], [4, 2, code]);
  for (const tag of [0x3162, 0x92b2]) {
    const row = callAt(lab, A.getter, CALL.getter, { 0: tag, 1: 0, 4: 0 });
    assert.deepEqual([row.ok, row.d0], [true, 392]);
  }
  const alias = { 5: 1, 6: 3, 7: 3, 8: 3 }[code] ?? code;
  const pages = corrected(lab) ? correctedPages : windowPages;
  const expected = extended ? pages[code] : stockPages[alias];
  const rgb = display(lab.e, snap.pixels).rgb;
  assert.equal(createHash('sha256').update(rgb).digest('hex'), expected, `strip ${code}`);
}

export function checkWindow(lab) {
  for (const key of ['OK', 'DOWN', 'DOWN']) press(lab, key);
  checkAspectStrip(lab, 1, true);
  for (const code of [3, 2, 4, 9, 5, 6, 8, 7, 1]) {
    press(lab, 'RIGHT');
    checkAspectStrip(lab, code, true);
  }
  for (const code of [7, 8, 6, 5, 9, 4, 2, 3, 1]) {
    press(lab, 'LEFT');
    checkAspectStrip(lab, code, true);
    press(lab, 'OK');
    checkShootingIcon(lab, code);
    // Opening directly on Image Aspect has a separate highlighted
    // column lookup. A correct bottom strip can still show 16:9 there.
    press(lab, 'OK');
    checkAspectStrip(lab, code, true);
  }
  press(lab, 'OK');
  checkShootingIcon(lab, 1);
}
