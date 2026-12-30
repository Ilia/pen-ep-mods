import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { display } from './screen.mjs';
import { frameMeter } from './film-text.mjs';

// Independent raster of the SDK 5x7 glyphs at 4x LCD scale. Check the
// final composite: an intact img3 can be covered by a higher stock layer.
const labels = {
  'LEICA M': '328cded386ae6c0074e15895a788fe78d68498d361aef9927839d145e8a250c4',
  'PRO-MIST': '8f1d538d377678963cf28b0c667f7b3ddb51ddc603037fbfdd09a312ed7aab52',
  'ORANGE & TEAL': '13bc2f07a64a9eb0abeddec872755444a4b1a991c03bf4f4e70d5f3a9a138304',
  'EVERYTHING': 'e8909d98e1cf887aa9d04223f2f33297033ea3a8f8bf2c38dd025c2d224e2db5',
  'TRI-X 400': '6d02d81af0e95ad6877a31ac3daf2a78beedad7dcf8c3a65cbfbc196e0cad0ca',
  'CINE 800': '9347013061dc946e7eba66e285f40cbada02729aeb3d51891af093943e7a12c1',
  'PORTRA 400': '2dd24b63c925b70736c4b66ec1b81346c3121cb6de711e6f71aea3a60523f6e4',
  'CUSTOM 1': 'b9db6b5ed1cdad3f72600eb05488fb0bbd1ea65ee4c647f3f2821ab443c8aa6e',
  'CUSTOM 2': '3e69fcb3c434ee57fa0f845016b95740175669e20a948066d8d87330a3e5cef0',
  'CUSTOM 3': 'e88fa28b487bd5619cf34a63347a66bc35c81358cf11bf5d5f48fbf50f6dc8b9',
  'CUSTOM 4': '19680957c52e4bd1303dc519fb206115573791266665d0e3008761b5d953a51b',
  'CUSTOM 5': 'c358bdc3f30c9fb636691b0eceb873fc43c9acbbca3fbebbf36f43064067a457',
  'CUSTOM 6': '2d66a96f52f1d94ae779212d6d31a7b656c942f3b53bcf13193fa89188ecd070',
};

// Independently rasterised on neutral video. Include the spaces and
// transparent surround to catch a panel or a higher stock layer.
const outlined = {
  'LEICA M': [1688, 'f45630cc1e90961e6335e2211304809c2d888f682c1a41b9be8f7d360a531338'],
  'PRO-MIST': [2176, '6b0469a7c8bca2d82935b31f69fcc5ed0f76bf06e98869d779dbffc33b0f4772'],
  'ORANGE & TEAL': [3376, 'dbd88d680ebf74d0746816b8679c3e2def7303c8edecb6f304446185df87cffa'],
  'EVERYTHING': [2980, '6a433ff49098f1d8803c9aeae5113db82dea0f09073a260984b3f0cb3fc0d65f'],
  'TRI-X 400': [1916, '7784e15ffaa7f4b201e1c8cc078c977c2bfd9dc9273a0fd7cd514e4e6e04849b'],
  'CINE 800': [2016, '767bd9a9db0f9c4f2000cfa3539af22e1bbf1199b309df35b865bd71355b5a82'],
  'PORTRA 400': [2640, 'a90a4b2ac4512b190c38756e7f4c6beb0ab8aaf2f8e1d249974f756676933867'],
  'ABCDEFGHIJKLMNO': [4628, '04f632ae52494377f54a349775973af97f5c825c778df7bedf5f369fdaafcb71'],
};

// The stock AF icon starts on the last row of the doubled black outline.
// Its two anti-aliased corners darken the scene but never cover white ink.
function filmBottom(top, bottom) {
  if (bottom.equals(top)) return bottom;
  const icon = Buffer.from(top);
  icon.fill(0, 3 * 2, 3 * 38);
  for (const x of [1, 38]) {
    const i = 3 * x;
    icon.fill(top[i] === 0 ? 0 : 18, i, i + 3);
  }
  assert.ok(bottom.equals(icon), 'unexpected AF icon over film name on LCD');
  return top;
}

export function checkFilmRow(rgb, name, small) {
  const width = small ? 360 : 24 * name.length + 8;
  const left = small ? 24 : (720 - width) / 2;
  const [pixels, digest] = small ? outlined[name.toUpperCase()] : [width * 36, labels[name.toUpperCase()]];
  const hash = createHash('sha256');
  for (let y = small ? 88 : 56; y < (small ? 112 : 92); y++) {
    const start = 3 * (y * 720 + left);
    const row = rgb.subarray(start, start + 3 * width);
    if (small && y === 111) {
      const above = start - 3 * 720;
      hash.update(filmBottom(rgb.subarray(above, above + 3 * width), Buffer.from(row)));
    } else hash.update(row);
  }
  assert.equal(hash.digest('hex'), digest, `${name} on LCD`);
  return pixels;
}

export function checkLabel(e, snap, name) {
  const active = e.r32(0x6ea75000) >>> 0;
  const address = e.store.get(0x9a900040) >>> 0;
  const buffers = [0xaea80000, 0xaea9a400];
  assert.ok(!buffers.includes(e.r32(0x6034cb18) >>> 0), 'native AF shadow replaced');
  const { rgb, stats } = display(e, snap.pixels);
  if (!name) {
    assert.equal(active, 0, 'label still published');
    assert.ok(!(e.store.get(0x9a900030) & 8) || !buffers.includes(address), 'stale label');
    return;
  }
  assert.ok(buffers.includes(active), `no plane for ${name}`);
  assert.equal(address, active, 'LCD is not showing the published plane');
  assert.equal(stats.img3, checkFilmRow(rgb, name, frameMeter(e)), 'label area');
}
