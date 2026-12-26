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
  ['126', '1100', 0x7d971020, [0x7e10aff3, 0x7e0919f2, 0x7e0919f1, 0x7e10b02e,
    ...[0x42, 0x89, 0x1b7, 0x327bcc + 270 * 4, 0x5e1650 + 44 * 4, 0x19fa10 + 10, 0x5ec39c + 6*4,
      0x8c8187, 0x901474, 0x4c42dd].map(offset => 0x7d971020 + offset)]],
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

test('E085: the installed EXIF hook must use the seven intended slots and leave other modes alone', () => {
  const main = readFileSync(new URL('../build/OLY_E_085_1600_0000_0000/b0.bin', import.meta.url));
  const spec = JSON.parse(readFileSync(new URL('../builds/e-p3-v27-exif.json', import.meta.url)));
  for (const op of spec.ops) Buffer.from(op.new, 'hex').copy(main, Number(op.offset));
  assert.match(check('085', main, true).stdout, /28 full TIFF comparisons with the installed name hook/);
  assert.match(check('085', main, false, ['--exif-example', 'missing']).stderr, /cannot overlay/);
  for (const [at, reason] of [[0x6e9f7918 - 0x6e601420, /stock TIFF baseline/],
    [0x2d673e, /hook destination/], [0x2792e8, /core guard/],
    [0x2792ed, /Picture Mode getter/], [0x27932b, /core 0, mode 100/],
    ...Array.from({ length: 10 }, (_, i) => [0x279360 + 16 * i, new RegExp(`core 0, mode ${100 + i}`)])]) {
    const broken = Buffer.from(main);
    broken[at] ^= 1;
    assert.match(check('085', broken, false).stderr, reason);
  }
});

test('unknown profiles and incomplete images are refused', () => {
  check('999', Buffer.alloc(16), false);
  check('085', Buffer.alloc(16), false);
  check('126', Buffer.alloc(16), false);
});

test('E126 stock container reaches the SRAM copy and returns the reference settings and sizes', () => {
  const result = spawnSync(process.execPath, [driver,'126','--stock','--json'], {
    encoding:'utf8', timeout:20000,
  });
  assert.equal(result.status, 0, result.stderr);
  const data = JSON.parse(result.stdout);
  assert.equal(data.hash, '14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd');
  assert.equal(data.reset.stop, 0x7d9712a3);
  assert.equal(data.reset.instructions, 10192);
  assert.equal(data.reset.applicationStarted, false);
  assert.deepEqual(data.peaking, [{op:1,colour:1,mask:18},{op:2,colour:0,mask:2}]);
  assert.equal(data.defaults[270], 1);
  assert.deepEqual(data.crops[4].sizes[0], [4320,3456]);
  assert.deepEqual(data.crops[8].window, [252,288,3,4,98,0]);
  assert.equal(data.tones[0][3], 1763);
  assert.equal(data.exif[2].count, 24);
});
