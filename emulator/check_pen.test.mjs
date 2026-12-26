// Local positive and negative controls. Requires stock blocks from tools/oe.py unpack.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

const driver = fileURLToPath(new URL('./check_pen.mjs', import.meta.url));
function check(code, input, pass, args = []) {
  const result = spawnSync(process.execPath, [driver, code, ...args], { input, timeout: 20000, encoding: 'utf8' });
  assert.ifError(result.error);
  if (pass) {
    assert.equal(result.status, 0, result.stderr);
    assert.match(result.stdout, new RegExp(`PASS E${code}:`));
  } else {
    assert.equal(result.status, 1);
    assert.match(result.stderr, /AssertionError/);
    assert.doesNotMatch(result.stdout, /PASS/);
  }
  return result;
}

// Change one real guest input at a time, in memory only.
for (const [code, version, base, changes] of [
  ['070', '1302', 0x6f181420, [0x6f40e774 + 175 * 4, 0x6f40e774 + 401 * 4, 0x6f40e774 + 431 * 4, 0x6f5dee78]],
  ['085', '1600', 0x6e601420, [0x6e9b2b60 + 169 * 4, 0x6e9b2b60 + 392 * 4, 0x6e9b2b60 + 425 * 4, 0x6e9f7900,
    0x6e7656ff + 2, 0x6e7632a7 + 1, 0x6e7632ab + 1, 0x6e7632fd + 2, 0x6e967854 + 31,
    0x6e950d39, 0x6e950d4b, 0x6e967bf0, 0x6e967c30, 0x6e967e54, 0x6ea15362]],
  ['108', '1800', 0x7e101020, [0x7edf7bdc + 6, 0x7e22a023, 0x7e22a067, 0x7e796d64, 0x7e796d72]],
]) {
  test(`E${code}: stock passes; altered guest data or dispatch fails`, () => {
    const main = readFileSync(new URL(`../build/OLY_E_${code}_${version}_0000_0000/b0.bin`, import.meta.url));
    check(code, main, true);
    if (code === '085') {
      const redirected = Buffer.from(main);
      const tone = 0x6e9677d4 - base;
      redirected.writeUInt32LE(main.readUInt32LE(tone + 4), tone);
      check(code, redirected, false);
    }
    for (const address of changes) {
      const damaged = Buffer.from(main);
      damaged[address - base] ^= 1;
      check(code, damaged, false);
    }
  });
}

test('E085: film contents distinguish misplaced 1.10 curves from corrected slots', () => {
  const stock = readFileSync(new URL('../build/OLY_E_085_1600_0000_0000/b0.bin', import.meta.url));
  const strict = ['--verify-looks'];
  assert.match(check('085', stock, true, strict).stdout, /table contents/);
  const main = Buffer.from(stock);
  const spec = JSON.parse(readFileSync(new URL('../builds/e-p3-no-ibis-films-v110.json', import.meta.url)));
  for (const op of spec.ops) if (op.block === 0) Buffer.from(op.new, 'hex').copy(main, Number(op.offset));
  const mismatch = /Y 71.*Y 80.*Y 73.*Y 82/s;
  assert.match(check('085', main, true).stderr, mismatch);
  assert.match(check('085', main, false, strict).stderr, mismatch);
  // Move the misplaced Pin Hole edit to Pale & Light in RAM only.
  const pale = 0x6e948e64 - 0x6e601420, pin = pale + 1024;
  main.copy(main, pale, pin, pin + 512);
  stock.copy(main, pin, pin, pin + 512);
  check('085', main, true, strict);
  main[0x6e944d30 - 0x6e601420 + 511] ^= 1;
  assert.match(check('085', main, false, strict).stderr, /RGB 85.*RGB 87/s);
});

const exifStub = process.env.E085_EXIF_STUB;
if (exifStub) test('E085: EXIF example changes only the selected CPU 0 descriptions', t => {
  const stock = readFileSync(new URL('../build/OLY_E_085_1600_0000_0000/b0.bin', import.meta.url));
  assert.match(check('085', stock, true, ['--exif-example', exifStub]).stdout, /28 full TIFF comparisons/);
  const dir = mkdtempSync(join(tmpdir(), 'ep3-exif-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const file = join(dir, 'stub.bin');
  for (const [offset, error] of [[0x08, /core guard/], [0x0d, /Picture Mode getter/],
    [0x4b, /core 0, mode 102/], [0x80, /core 0, mode 100/], [0xa0, /core 0, mode 102/],
    [0xf0, /core 0, mode 107/], [0x110, /core 0, mode 109/]]) {
    const stub = readFileSync(exifStub);
    stub[offset] ^= 1;
    writeFileSync(file, stub);
    assert.match(check('085', stock, false, ['--exif-example', file]).stderr, error);
  }
});

test('unknown profiles and incomplete images are refused', () => {
  check('999', Buffer.alloc(16), false);
  check('085', Buffer.alloc(16), false);
});
