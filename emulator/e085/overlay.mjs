import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { display } from './screen.mjs';
import { labelStyle } from './film-text.mjs';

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

// Fixed 172 × 28 crop. A misplaced name, missing end or extra panel
// changes the composite even if the private buffer is still published.
const count = {
  'LEICA M': [1944, '64df441c5ef6889ae3f46bb58dcb59b058801a94f3f7d6c199678600b51a6650'],
  'PRO-MIST': [2372, '777e553da5b1d5af2fcf8621b060c71ab50b11610705172c3a1d979c6857e2a3'],
  'ORANGE & TEAL': [3740, 'c1a688e4a00e8cd990a81d00f65391cb928008e290650ff0ab365a98aae5d143'],
  'EVERYTHING': [3276, '2fafee02ae595e237b3047c6c7573f2b1ddc692771f4f3c4bccae050c1b18503'],
  'TRI-X 400': [2224, 'cb42aaca797e78056762d4c78fa2898810bb3c129d7652240df5d12a5a67281c'],
  'CINE 800': [2256, '1eda113c053781ca7ff23f26ee5dc145f38a251faee7c3949af67c01a1740baa'],
  'DIORAMA': [2396, 'ee27b8fbca7f1e82b37e7c790386e18eacafda6c7b81053bf6b39a2a66aa8287'],
  'PORTRA 400': [3020, '99aadf0356cc1f473e3e1574020786313832e38dac4c7566e1726eb7506f6e93'],
  'GENTLE SEPIA': [3512, '7301d5604c602c0256812064cfbd612b35c8145cd939797755a0033ebda3b886'],
  'DRAMATIC TONE': [4000, '7c43eec3ee45e51865127fadbd57304226b0c9e4f543b5e1555c2a2cf705d7f5'],
  'CUSTOM 1': [2368, '966fee7a66a58aa6508fb86f9839df35132b53cd8fb5d02a407c8f4d7d884bbe'],
  'CUSTOM 2': [2476, 'd9c238103bad88292c8d46dabfcd94c93ab6b2e991d4685c1e152fc534a6c093'],
  'CUSTOM 3': [2468, '1fcdba8baa8eae2c77ba9c3d3b2f2d70ec2c275ac044a936535582a690ca0784'],
  'CUSTOM 4': [2420, 'a06563f0c2e05d75480e95aad9a7e610e0556ffc1268ac1e59939babd3ed8ea0'],
  'CUSTOM 5': [2504, '3ebf237d497fad69cd6ad2b47dbc631d8ecb562e361fe9744bba69ded2431ae5'],
  'CUSTOM 6': [2488, '0fd080bc61d56d14794281e07a52d3b50853921875c22af417c30798ee7aaa02'],
  'CUSTOM 7': [2404, '9cff55702da2df716105c47433ef67f6583ab6e39b573a0ee3d75872fd1d12f5'],
  'CUSTOM 8': [2520, 'b2632e0a8a11ba8838fd0cb26c5c2f8c023418c707ba7cd1f97ee55cb4ecc4b1'],
  'CUSTOM 9': [2488, '1040fef7ce0fbcaad33cc3da8475ce310b55b0a044fa7a5b83e777701d505f10'],
  'CUSTOM 10': [2688, 'fd89386fbadff38b0adde7cbbce5724f3ce34af7ad1f1d6a2be8f76090c7c608'],
};

// The native text is on the 720-wide OSD. Its contribution to the
// separate 360-wide img3 footprint is zero, including with all aids on.
const native = {
  'LEICA M': [0, '7a4e6a963a399d5479a6b05d55cabebe91ce9f7feee7e078bf17871ea96eb05c'],
  'PRO-MIST': [0, '01983ba0a826c3fab910dff5313c2bd8fefc38b9ceb768f31deade24c572c935'],
  'ORANGE & TEAL': [0, '6b6c1ca3cf1a3be8f289ee54c34967332c60b851235250907c2823f531c126c6'],
  'EVERYTHING': [0, '9548d291e5a4cbd11b4fcdc5fef68d652b3c700cc9f2d8be1f5b6091ccc2b316'],
  'TRI-X 400': [0, '1f398926a271d2fbc4035c25ca2eb9bac6c386d8d186135c7362c66622152702'],
  'CINE 800': [0, '92d1f8e95cfdd56046e82a9cb310e2aa2137e440cbb21e6398f045796072d599'],
  DIORAMA: [0, '58da7f5e73829ae69098ef2bb94c7159c68d3ff1ff0c1b489500a7dd5fbc46f0'],
  'PORTRA 400': [0, '35f448c1e2a6eeed5a95a5487697735b4fc91a251c4f8b6026c345981465a3ce'],
  'GENTLE SEPIA': [0, 'd7070ad9c327e952ecf0880325eb3435f9d206f4c1d4b04a7d13fac7142374a9'],
  'DRAMATIC TONE': [0, 'fb9b6d5bae7bedf87c5259014bafcb95435e4ff2d6fdce05c2766df077fb2b2a'],
  'CUSTOM 1': [0, 'eb8ca33496b90831b66c9aa8655a15400b626683e2fe1c880c3a5475b85cc014'],
  'CUSTOM 2': [0, 'c40671295740d76e7ef767171bad85f37bd60ca29b1a9d71ec3ef31d3d75349f'],
  'CUSTOM 3': [0, 'e98b9cdf676bc99d5174f0ab85fc88806131802c85db7508cfb07d678af4e214'],
  'CUSTOM 4': [0, '2c68b723464583d9683ebc33f5336ea305acdc8857b472c08159c9ab689a4b89'],
  'CUSTOM 5': [0, 'f536c67a764c45c7ae099a9f49711b95a8abb6d027b826a33f6111b02dca0b93'],
  'CUSTOM 6': [0, 'd904fd563316674f5cbee67727e122bd5196390e4b0547076b71cbd8102cfcfb'],
  'CUSTOM 7': [0, 'f1fe3ade398e0c18701a38881088307d5de76aa35a74d06044703acaadbf8606'],
  'CUSTOM 8': [0, '447738ba7b217001b39bb8c670f25c8945704cb04714ea42481f78c2e6348a05'],
  'CUSTOM 9': [0, '2cb05e035dd7d2a4dd03adc3924988a26c57cae2cc7dc092dca79c4928cd10c9'],
  'CUSTOM 10': [0, '22e9e8220ee3b4cc5fae50a40157a0b30d948e9730b8c0a6f21246cfcc6ed395'],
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

export function checkFilmRow(rgb, name, style, histogram = false) {
  const box = 24 * name.length + 8;
  const [left, first, width, height, reference] = {
    native: [12, 377, 172, 28, native],
    count: [12, 378, 172, 28, count],
    outlined: histogram ? [24, 88, 300, 24, outlined] : [12, 378, 300, 24, outlined],
    boxed: [(720 - box) / 2, 56, box, 36, null],
  }[style];
  const key = name.toUpperCase();
  const [pixels, digest] = reference ? reference[key] : [width * height, labels[key]];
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
    if (labelStyle(e) === 'native')
      assert.ok(!snap.pixels.some(v => v >= 248 && v <= 253), 'stale native label');
    return;
  }
  assert.ok(buffers.includes(active), `no plane for ${name}`);
  assert.equal(address, active, 'LCD is not showing the published plane');
  assert.equal(stats.img3, checkFilmRow(rgb, name, labelStyle(e), snap.guiState === 4), 'label area');
}
