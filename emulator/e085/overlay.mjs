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
  'LEICA M': [1804, '6c5026aca84fcc4f73334a31e01a6c0734a0fd7b4faa8a2cdf21afc2c87d664f'],
  'PRO-MIST': [2316, 'f6061074cead31e62bbfdca078233c3584ae8346f379134268e81db4827f2fbd'],
  'ORANGE & TEAL': [3532, 'a178eb1e0f0719c9a395a7fc30c7140e8dc9010cc442fba0ee39f7ba6e006a84'],
  'EVERYTHING': [3188, 'eca2b8d7f34a850f2dd73cbecf6c18ac696821937f106605a4ff8220aa0d77d6'],
  'TRI-X 400': [2220, '27a6ce96f113f29b07abb5d1523d08cdbd8677dd8399d5aeeeb8bcf136610ea2'],
  'CINE 800': [2224, 'c81c8d8a0eed2584cd665f33a5bc209724089160245babb0c21f8e72ba7fb054'],
  'PORTRA 400': [2836, '4b11871a55d1e608ea343eaaa85a6cb0541de50f4d36bb88e0f68198283ac96e'],
  'ABCDEFGHIJKLMNO': [4780, '408b63002960e988d9e26187d9e93ed8297ea4768f58651dbc0391d0bdc7e47c'],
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

export function checkFilmRow(rgb, name, small, fallback = false) {
  const width = small ? 300 : 24 * name.length + 8;
  const [left, first, height] = !small ? [(720 - width) / 2, 56, 36]
    : fallback ? [24, 88, 24] : [12, 378, 24];
  const [pixels, digest] = small ? outlined[name.toUpperCase()] : [width * 36, labels[name.toUpperCase()]];
  const hash = createHash('sha256');
  for (let y = first; y < first + height; y++) {
    const start = 3 * (y * 720 + left);
    const row = rgb.subarray(start, start + 3 * width);
    if (y === 111) {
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
  assert.equal(stats.img3, checkFilmRow(rgb, name, frameMeter(e), snap.guiState === 4), 'label area');
}
