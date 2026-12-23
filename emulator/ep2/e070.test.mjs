// #174 integration: every E070 check passes on the stock image (control) and fails on a deliberately broken one.
// Emulator runs: only through heavy.sh, e.g.
//   heavy.sh build/node/bin/node --test --test-concurrency=1 emulator/ep2/e070.test.mjs
// Needs firmware/OLY_E_070_1302_0000_0000.BIN, build/ep1-lab and third_party/om-emu. Broken images are written to a
// temporary folder under build/ and removed.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { after, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { unpack, patch } from './oe.mjs';
import { load } from './machine.mjs';
import { replayLiveView, checkWrapper, checkInfo, checkMark, checkBattery, checkSites, TAGS } from './liveview.mjs';
import { runStartup, checkStartup } from './startup.mjs';

const root = fileURLToPath(new URL('../..', import.meta.url));
const stockFile = join(root, 'firmware/OLY_E_070_1302_0000_0000.BIN');
const stock = readFileSync(stockFile);
const main = unpack(stock).blocks[0];
const BASE = 0x6f181420;
const tmp = mkdtempSync(join(root, 'build/e070-test-'));
after(() => rmSync(tmp, { recursive: true, force: true }));

const broken = (addr, bytes) => { const b = Buffer.from(main); Buffer.from(bytes).copy(b, addr - BASE); return b; };

test('live view: the stock image passes every check', () => {
  const r = replayLiveView(main);
  assert.deepEqual(r, { wrapper: { queue: 51, calls: 4 }, tags: TAGS, marks: 72, battery: ['eq1', 'ne1', 'ne1', 'eq1'] });
});

// [what, address, new bytes, the check that must notice]
const cases = [
  ['wrapper reads another time-out cell', 0x6f559ffa, [0x0a], checkWrapper],
  ['wrapper passes another receive mode', 0x6f55a00b, [0x04], checkWrapper],
  ['wrapper returns another word', 0x6f55a019, [0x0c], checkWrapper],
  ['PICTURE MODE tag changed', 0x6f40e774 + 175 * 4, [0x82], checkInfo],
  ['id 6000 cell moved', 0x6f373a4b, [0xda], checkInfo],
  ['mark tests class bit 256', 0x6f3a5381, [0x00, 0x01], checkMark],
  ['mark level 76 for 75', 0x6f3a5392, [0x4c], checkMark],
  ['battery check compares mode 2', 0x6f1e2123, [0x02], checkBattery],
];
for (const [what, addr, bytes, check] of cases) {
  test(`live view: broken image fails (${what})`, () => {
    const image = broken(addr, bytes);
    load(image);
    assert.throws(() => check(), assert.AssertionError);
    assert.throws(() => replayLiveView(image), assert.AssertionError);
  });
}

test('live view: changed hook-site bytes are refused', () => {
  for (const addr of [0x6f559eb8, 0x6f559ff4, 0x6f3a5374, 0x6f1e2120]) {
    assert.throws(() => checkSites(broken(addr, [0xcb])), assert.AssertionError, `0x${addr.toString(16)}`);
  }
});

test('start-up: stock reaches the E070 kernel and stops in its interrupt-control poll', () => {
  const r = checkStartup(runStartup(stockFile));
  console.log('stock start-up:', r.summary);
});

for (const [what, addr, bytes] of [
  ['loader reads one page less', 0x6f181596, [0x1d]],
  ['handler register moved to an unmodelled one', 0x6f181629, [0x44]],
]) {
  test(`start-up: broken image fails (${what})`, () => {
    const file = join(tmp, `broken-${addr.toString(16)}.BIN`);
    writeFileSync(file, patch(stock, 0, addr - BASE, bytes));
    assert.throws(() => checkStartup(runStartup(file)), assert.AssertionError);
  });
}

test('check_e070.mjs: stock passes, a broken candidate is refused', () => {
  const cli = join(root, 'emulator/check_e070.mjs');
  const ok = spawnSync(process.execPath, [cli, stockFile], { encoding: 'utf8', timeout: 600_000 });
  assert.equal(ok.status, 0, ok.stderr);
  assert.match(ok.stdout, /PASS E070 live view: .*\nPASS E070 start-up: reset > flash-init-return/);
  const file = join(tmp, 'broken-mark.BIN');
  writeFileSync(file, patch(stock, 0, 0x6f3a5381 - BASE, [0x00, 0x01]));
  const bad = spawnSync(process.execPath, [cli, file], { encoding: 'utf8', timeout: 600_000 });
  assert.notEqual(bad.status, 0);
  assert.doesNotMatch(bad.stdout, /PASS E070 live view/);
  const e85 = spawnSync(process.execPath, [cli, join(root, 'firmware/OLY_E_085_1600_0000_0000.BIN')], { encoding: 'utf8' });
  assert.notEqual(e85.status, 0, 'another body is refused');
});
