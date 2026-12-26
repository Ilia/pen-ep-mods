import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const boot = fileURLToPath(new URL('./boot.mjs', import.meta.url));
const stock = new URL('../../firmware/OLY_E_126_1100_0000_0000.BIN', import.meta.url);

function run(t, args, input = '') {
  const dir = mkdtempSync(join(tmpdir(), 'e126-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const png = join(dir, 'screen.png');
  const result = spawnSync(process.execPath, [boot, png, ...args], {
    input, encoding: 'utf8', timeout: 90000,
  });
  assert.ifError(result.error);
  return { ...result, png };
}

test('E126 rejects unknown keys before creating a frame', t => {
  const result = run(t, ['UNKNOWN']);
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /Unknown key: UNKNOWN/);
  assert.equal(existsSync(result.png), false);
});

test('E126 shooting display, menu tabs, selection and return', { skip: !existsSync(stock) }, t => {
  const result = run(t, ['--interactive', 'MENU'], 'bad\ndown\nOK\nMENU\nQUIT\nUP\n');
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stderr, /Unknown key: BAD/);
  const frames = result.stdout.trim().split('\n').map(line => JSON.parse(line));
  assert.deepEqual(frames.map(f => f.key), ['START', 'MENU', 'DOWN', 'OK', 'MENU']);
  // A missing release can leave the same pixels as a complete press.
  assert.deepEqual(frames.slice(1).map(f => f.keyEvents), [
    [0x02000089, 0x02010089],
    [0x02000006, 0x02010006],
    [0x02000004, 0x02010004],
    [0x02000089, 0x02010089],
  ]);
  // Raw RGB of visually checked frames: shooting, Shooting Menu 1, Shooting
  // Menu 2, first row selected, shooting with the exposure indicator updated.
  assert.deepEqual(frames.map(f => f.sha256), [
    'e9b7bd548e3aa32bbab8965a29a19dd94a1d2bc7f98619361cb7d62d1177010b',
    '7f5927618d5e93f09824e8eb51a332194c23a3dec562289c44d6d36a03da610c',
    '2506c96dc61ea1c867ac725efa1b2db65e595b06a0c74bf2e58abc6195a12150',
    '43e395a0e4a45f88b9aefad1e63e4de13211c5a58db310f4250dc775b0b240ba',
    '9d275a5fe13883d8d363a066b69edc36bdab35a37ae4dc26ff582dba540c9b1d',
  ]);
  assert.deepEqual(frames.map(f => f.paletteBank), [0xa00, 0x800, 0x800, 0x800, 0xa00]);
  const png = readFileSync(result.png);
  assert.equal(png.subarray(1, 4).toString(), 'PNG');
  assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [720, 480]);
});
