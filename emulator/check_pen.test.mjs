// Local positive and negative controls. Requires stock blocks from tools/oe.py unpack.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

const driver = fileURLToPath(new URL('./check_pen.mjs', import.meta.url));
function check(code, input, pass) {
  const result = spawnSync(process.execPath, [driver, code], { input, timeout: 20000, encoding: 'utf8' });
  assert.ifError(result.error);
  if (pass) {
    assert.equal(result.status, 0, result.stderr);
    assert.match(result.stdout, new RegExp(`PASS E${code}:`));
  } else {
    assert.equal(result.status, 1);
    assert.match(result.stderr, /AssertionError/);
    assert.doesNotMatch(result.stdout, /PASS/);
  }
}

// Change one real guest input at a time, in memory only.
for (const [code, version, base, changes] of [
  ['070', '1302', 0x6f181420, [0x6f40e774 + 175 * 4, 0x6f40e774 + 401 * 4, 0x6f40e774 + 431 * 4, 0x6f5dee78]],
  ['085', '1600', 0x6e601420, [0x6e9b2b60 + 169 * 4, 0x6e9b2b60 + 392 * 4, 0x6e9b2b60 + 425 * 4, 0x6e9f7900]],
  ['108', '1800', 0x7e101020, [0x7edf7bdc + 6, 0x7e22a023, 0x7e22a067, 0x7e796d64, 0x7e796d72]],
]) {
  test(`E${code}: stock passes; altered guest data or dispatch fails`, () => {
    const main = readFileSync(new URL(`../build/OLY_E_${code}_${version}_0000_0000/b0.bin`, import.meta.url));
    check(code, main, true);
    for (const address of changes) {
      const damaged = Buffer.from(main);
      damaged[address - base] ^= 1;
      check(code, damaged, false);
    }
  });
}

test('unknown profiles and incomplete images are refused', () => {
  check('999', Buffer.alloc(16), false);
  check('085', Buffer.alloc(16), false);
});
