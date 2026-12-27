import assert from 'node:assert/strict';
import test from 'node:test';
import { stock } from './boot.mjs';
import { checkLive, start } from './live.mjs';
import { panel, press } from './menu.mjs';

const image = process.env.E108_PICKER_IMAGE;
const shooting = 'd5b2e7d8e9aaf240bfe74d176bbe25611f56dc1af31b057db2b4a4c0bfc0de45';
const openings = [
  ['FN', 'd675ab36ecc0bb69ac6ebeda6421362eb21304b66ea81dfa7b854f0f24731ece'],
  ['MAGNIFY', 'ca7463782d1c79f6d5fb12d5c9180abb1b66b6a5e5597e7a5b803cc32dedb54d'],
  ['OK', 'a2678b2697b63742bb69c542d0f4c51d999cc0a5ef62f6e8ffc01c7cf7e2cf14'],
];

function defaults(file) {
  for (const [key, hash] of openings) {
    const lab = start({ file });
    checkLive(lab, true);
    const { e } = lab;
    const values = () => [0x6042bb98, 0x6042bb9a, 0x6042bb9c].map(p => e.r16(p));
    assert.deepEqual(values(), [15132, 44, 2268]);
    assert.equal(panel(e), shooting);
    assert.equal(press(lab, key), hash, `${key} opening panel`);
    assert.deepEqual(values(), [15132, 44, 2268]);
  }
}

test('E108: stock Fn, Magnify and OK open three distinct panels', () => defaults(stock));
if (image) test('E108: unchanged button assignments retain their stock panels', () => defaults(image));
