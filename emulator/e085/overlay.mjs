import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { display } from './screen.mjs';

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
  'CUSTOM 7': 'c2123a84934d8cc9f6831d00163dc8358a5f1fb63215543de4e910aed17d80d7',
  'CUSTOM 8': 'd5685402a10b128b35f20f133c08b60655a00e13307ff5a1f19143bd6f61d560',
  'CUSTOM 9': '6c7fd2b17e946fe64fba68e64bf95368234e2a71b01a2f51f05a1939ddcb4229',
  'CUSTOM 10': '2c544979da336a63f8ef141f2b5de6a6bf50af09562c303a62174f25b11ae922',
};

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
  const width = 24 * name.length + 8, left = (720 - width) / 2;
  assert.equal(stats.img3, width * 36, 'label area');
  const hash = createHash('sha256');
  for (let y = 56; y < 92; y++) {
    const start = 3 * (y * 720 + left);
    hash.update(rgb.subarray(start, start + 3 * width));
  }
  assert.equal(hash.digest('hex'), labels[name.toUpperCase()], `${name} on LCD`);
}
