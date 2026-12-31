import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { start, checkLive } from '../../build/lab/emulator/e108/live.mjs';
import { press, panelPixels } from '../../build/lab/emulator/e108/menu.mjs';

// Inspected RGB crops: selected tile, unselected tile, right badge after OK.
// Keep the five stock controls so swapping two labels cannot pass.
const badges = {
  1: ['725aa9e56e79b294adedebbb', 'fb89a9ce1515d3c38d5d188f', '5cbccf56a687d842cbd32f06'],
  3: ['5bcaf1e189f87874df20b55a', 'f5a47d71f71754479cf78755', 'af2e4441014395ce7b80b813'],
  2: ['0ebb26e6bf45be50864f797f', 'f7d9f50e2d23c466999d790a', '1e8c91cd00e7b7982c295c46'],
  4: ['e251f55fa98ae45b2d769cb8', '3d57ab2dbb6525d6959dc046', '6588cf48125de85df3d1c8aa'],
  9: ['70e58937dc7d3201ba293ccb', '907ae4e85ee30da9464fcfdb', '26c8ef42e78b6624b431e6c3'],
  5: ['7deb1a103958cd1a9266d6ee', 'eff5bb9e90f1bd29c4372c48', '181e4ee7acb09b578723b9e6'],
  6: ['4f60f45eae6079b3d0ee1111', 'd888c5b1bd0c24754048806b', '5ee0e6b684f6813174c00c90'],
  8: ['02de3feebf366c105e385af0', 'd64b3a2e89a16aa55c9537d4', '8cab9ddcc2f207510167efde'],
  7: ['c9d08149a235e19a60910a91', '3d479fee7e716a2088469bc3', '2d4f8c681866c767a8f2b747'],
};
const revised = {
  ...badges,
  5: ['67bd0d02c20d8fd21c5f0a27', '611f477848446db4518d3e6b', 'e6598a4de66c4cd07594e99d'],
  6: ['0edc1d073a5dc58c957a7d7f', '6d1b06dd3f7ae99b6b4fc101', '840c93dc942d9434796ae0b6'],
  8: ['327b6096c246b81a2765b1ef', '5b0b51adbb26790585dd994a', 'e4fabf1b36465570f421ec83'],
  7: ['1b48c5e60c5c36683cde0669', 'f84b022c51294f427a2a2ed7', 'a6966af479265db8235a7b0f'],
};

function region(e, x, y, w, h) {
  const rgb = panelPixels(e);
  const hash = createHash('sha256');
  for (let row = y; row < y + h; row++) {
    const offset = 3 * (row * 720 + x);
    hash.update(rgb.subarray(offset, offset + 3 * w));
  }
  return hash.digest('hex').slice(0, 24);
}

test('E108: SCP tile, unfocused tile and direct OK badge follow Image Aspect', () => {
  const file = process.env.E108_ASPECT_IMAGE;
  const expected = process.env.E108_TYPE_TEST === '1' ? revised : badges;
  const lab = start({ file });
  checkLive(lab, true);
  const key = k => press(lab, k);
  // English, Custom D > Control Settings > P/A/S/M > Live SCP > On.
  for (const k of ('MENU UP RIGHT DOWN RIGHT DOWN OK MENU MENU DOWN DOWN DOWN RIGHT ' +
    'DOWN DOWN DOWN RIGHT DOWN DOWN RIGHT DOWN RIGHT DOWN RIGHT DOWN OK OK MENU MENU ' +
    'OK DOWN DOWN INFO').split(' ')) key(k);
  const ids = file ? [1, 7, 8, 6, 5, 9, 4, 2, 3] : [1, 9, 4, 2, 3];
  for (const id of ids) {
    const { e } = lab;
    assert.equal(e.r8(e.r32(0x603b9f2c + 8 * 0x308)), id);
    const focused = region(e, 335, 280, 90, 40);
    key('UP');
    const plain = region(e, 335, 280, 90, 40);
    key('DOWN');
    assert.equal(region(e, 335, 280, 90, 40), focused);
    key('OK');
    assert.deepEqual([focused, plain, region(e, 647, 250, 58, 50)], expected[id], `SCP aspect ${id}`);
    key('LEFT');
    key('OK');
    key('OK');
  }
  assert.equal(lab.e.r8(lab.e.r32(0x603b9f2c + 8 * 0x308)), 1);
});
