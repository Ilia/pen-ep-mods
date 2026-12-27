import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { stock } from './boot.mjs';
import { start, checkLive } from './live.mjs';
import { press } from './menu.mjs';

const image = process.env.E108_RESIDENCY_IMAGE;
const original = 0x7ed9d326, marker = 0x7e128010;
const setup = 'cfe7fb059f39694f6a1ebace8ee5e925c5c31fc62e5a3633229a8f3aa7852b70';

function checkMemory(e, probe) {
  const formats = [0x7eac86fe, 0x7eac874d, 0x7eac879e, 0x7eac87ef];
  assert.deepEqual(formats.map(p => e.r32(p)), [probe ? marker : original, original, original, original]);
  assert.equal(Buffer.from(e.rd(original, 12)).toString('utf16le'), '%X.%X\0');
  const expected = Buffer.alloc(0x7ff0, 255);
  if (probe) expected.write('1.R\0', 0, 'utf16le');
  assert.ok(Buffer.from(e.rd(marker, expected.length)).equals(expected), 'reset gap changed');
}

function screen(file, probe, expected) {
  const lab = start({ file });
  checkLive(lab, true);
  checkMemory(lab.e, probe);
  for (const key of ['MENU', 'UP', 'RIGHT']) press(lab, key);
  assert.equal(press(lab, 'UP'), setup);
  assert.equal(press(lab, 'RIGHT'), expected, 'Firmware screen');
  assert.equal(press(lab, 'OK'), setup);
  checkMemory(lab.e, probe);
}

if (image) test('E108: reset copies the BODY marker and only the probe displays 1.R', () => {
  assert.equal(createHash('sha256').update(readFileSync(image)).digest('hex'),
    'c393800615473b4b5802650812455a772efef807e12f33f01260383b44dc82f3');
  screen(stock, false, '05e15b939c937f06977aa59ad1607f44d89694d6e02803f4243e48458dd9512e');
  screen(image, true, '45eebabbc80fd2e10de8487a62998f75c77d1a59cead9864461f998bab5f7e28');
});
