import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { display } from './session.mjs';
import { liveControls } from './film-text.mjs';

// Inspected SCP tiles and one-row choices, in display order. Crop out
// blinking exposure and card indicators. Include the size/name and the
// highlighted cell: an accurate setting alone can hide a stale bitmap.
const codes = [1, 3, 2, 4, 9, 5, 6, 8, 7];
const tiles = [
  '33421f54282534540a4c00137530f35b8dfc1ca48235d73bf918b90254b4baea',
  '8c71eb40fc566606f83052a4608b43d9220bf43a21187bea0314c3258be23fff',
  'cd75e182e67072f3386f6f51d0494d665eec3ed6d350725fc25c38bda5dfa2c9',
  '937bc3e90175042f9b4d8c2c4ee298a1238b636b1122154a0a187ebc69b0fff4',
  '1c11601ecf7c3c0aca7a60bd296ab5fa2d1d6c584a55f7b146ee4054780cf453',
  '5192d0c9b755f41e8a44ef469c3516ab961ed416e44a5e5667f324728b2b8321',
  'a90ab0550c6ed4c794666dc191538c2421c43b03434777ea5fa8ff009fc60ed0',
  '0af2b83608697aaf3b691a947a7b7a61cdab1347d4e76418e2490a8db39d0f85',
  '6407c1393874d3145ce0cf4b9fb1ea4356137875d87716033c00c23fb9d0e5a7',
];
const aspects = [
  'c3b51c9e994e20b47efba7a695ef084384251f3b7d756e46617d56d42e538f25',
  'd22253d5f3c5b255e49c62bcb39fb167b14749f010962a8bc85883574819522b',
  '5d691de57196d690733adc75f2b6e754f164fbf05e6766676a1fa8c18d217380',
  '0c2cbbca8af1250660ef7f90985188c8f1f2467f5cdefe3920a249da242d5c0e',
  '18d36a3ad6b38280699d48f2ac333766d8b0e4b2fa78bcc3cc8e36894e69e1c3',
  '59a4f78cc7a0c9ea7e08239f3dd03c4553155d8036fca9bf3d8dc80c8adbafe2',
  'ed9357a5f0d5009feca2caa5c12ffa6b10f6c04c012f5afa85339af4db0531f9',
  '329eb4454b8ca6751e01ba233a5a39178a21bc9cfdf8edec4575f47ef1d0ee49',
  '87f8d4e1da48e9ccf943804f89f99b78ccea317ac288f54dd7deb722a3e5e8f6',
];
const pictures = {
  2: '484145e6d7297a3c62c2d218d7b72d5e5a5714a018d7fa5308472bbb4bfdf6c5',
  3: '236fc49347ee60577bbf3c51e86f67d688705be379217b30a415f22cba7ddfc1',
  100: '036fd16b43bf1753e6d3b14c4caae0cc6d159532e439741b48542022819118b5',
};

// Both controls trials use the 1.V lettering with four additional SCP masks.
const corrected = {
  tiles: [...tiles.slice(0, 5),
    '9d6368e4286bd22e1d6ca1df2d31032fb706fb18f906fd9c9b448a7119ae4626',
    '20949fe9403db8e5c3144aabb72c383af7e1d7fcd690c2b0df1316495fd8b667',
    '6d3cebe4bf1c203df2d7c6a31a516af71944e2fb0f780967fbb5c53c40587078',
    '1c467b79ca51e9a438c2196c68ac3e6d2b68ea4e03e56d919ed830142bfea8ae'],
  inactive: 'd76afd2ba6d56654d109daa60fd218b8e993000a2184b6272208b4823799825d',
  aspects: [...aspects.slice(0, 3),
    'cdf61e42a6bbe494664c8d975c58a44f839c39c07aa23b2c7bcb20ba3a926928',
    '7030a7532b02e039ce9991957689fe298d71c0884c86e59d764f4f0d967b7fea',
    '06d1072a8a95159ba736ddd23f0089addb17862aa5efd679e4f1d66b6f94f050',
    '054bbeb4cd7b85c4f47c1a5c804c97eeb72be5738f0139e8abe02d1af1d0a787',
    '260bc0931c492d132367e7a9cfeecd3c20992d12fcbbf44a4bf0944ac04477a4',
    '7502615f5849f1cd37177bdb5c490817024bfefa682118dd505e6dce0748c2d9'],
};

function references({ e }) {
  const marker = Buffer.from(e.rd(0x6ea7f000, 10)).toString('utf16le');
  return ['%X.G\0', '%X.H\0'].includes(marker) || (marker === '2.7\0\0' && liveControls(e)) ? corrected
    : { tiles, aspects, inactive: '5af8fda6f6c6c013b67683ccbb3826fc7fd43e44b1e51a899d2f28583b44f54d' };
}

function crop(lab, snap, left, top, right, bottom) {
  const { rgb, w } = display(lab.e, snap.pixels);
  const hash = createHash('sha256');
  for (let y = top; y < bottom; y++) hash.update(rgb.subarray(3 * (y * w + left), 3 * (y * w + right)));
  return hash.digest('hex');
}

export function checkGrid(lab, snap, code, picture, selected = true) {
  assert.deepEqual([snap.guiSuper, snap.guiState, snap.aspect, snap.picture], [4, 3, code, picture]);
  const ref = references(lab);
  const expected = selected ? ref.tiles[codes.indexOf(code)] : ref.inactive;
  assert.equal(crop(lab, snap, 290, 280, 390, 345), expected, `SCP tile ${code}`);
}

export function checkRow(lab, snap, code, picture) {
  assert.deepEqual([snap.guiSuper, snap.guiState, snap.aspect, snap.picture], [4, 5, code, picture ?? 2]);
  const expected = picture === undefined ? references(lab).aspects[codes.indexOf(code)] : pictures[picture];
  assert.equal(crop(lab, snap, 100, 360, 620, 480), expected, `choices ${code}/${picture}`);
}
