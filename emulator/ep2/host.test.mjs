// #176: the host-only checks (menu rows, aspect case blocks) on real images: stock, the rows dry runs (rows_e070.py) and the #127 porter
// builds, with broken images. The images come from research_notes/E-P2 emulator/image.py into build/ep2-specs (absent: skipped).
//   build/node/bin/node --test emulator/ep2/host.test.mjs        (seconds: no booted lab; through calm.sh)
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { unpack } from './oe.mjs';
import { checkAspect, heights, MOVED } from './aspect.mjs';
import { checkStabiliser, hasIs, rule } from './stab.mjs';
import { checkRows, checkStockRow, hasRows, reference, selfTest } from './rows.mjs';

const root = fileURLToPath(new URL('../..', import.meta.url)), BASE = 0x6f181420;
const main = (f) => Buffer.from(unpack(readFileSync(join(root, f))).blocks[0]);
const stock = main('firmware/OLY_E_070_1302_0000_0000.BIN');
const have = (f) => existsSync(join(root, f));

test('aspect: stock answers itself; the aspect build re-points 6 / 8 / 9 only', { skip: !have('build/ep2-specs/aspect.BIN') }, () => {
  assert.ok(checkAspect(stock, stock).every(([n, ok]) => ok && n.includes('as stock')));
  const a = main('build/ep2-specs/aspect.BIN'), rows = checkAspect(a, stock);
  assert.ok(rows.every(([n, ok]) => ok && n.includes('re-pointed')), JSON.stringify(rows));
  for (const list of Object.values(heights(a))) assert.deepEqual([list[5], list[7], list[8]], [MOVED[6], MOVED[8], MOVED[9]]);
  // broken: code 9's stub back to stock in chain 1 (its case block 0x6F59C07D)
  const b = Buffer.from(a); stock.copy(b, 0x6f59c07d - BASE, 0x6f59c07d - BASE, 0x6f59c07d - BASE + 7);
  assert.ok(checkAspect(b, stock).some(([, ok]) => !ok));
  const c = Buffer.from(a); c[0x6f59c033 - BASE + 4] = 8;          // 16:9 now 9 / 8: a stock code changed
  assert.ok(checkAspect(c, stock).some(([, ok]) => !ok));
});

test('menu rows: stock row, the rows over stock / film / core, three broken images each', { skip: !have('build/ep2-specs/rows-stock.BIN') }, () => {
  assert.deepEqual(checkStockRow(stock), [2, 0, 1, 0, 1, 0, 1, 1, 1, 1, 0, 1, 1, 1]);
  assert.equal(hasRows(stock), false);
  const ref = reference(stock);
  for (const f of ['rows-stock', 'rows-film', 'rows-core'].filter((n) => have(`build/ep2-specs/${n}.BIN`))) {
    const m = main(`build/ep2-specs/${f}.BIN`);
    assert.equal(hasRows(m), true);
    assert.deepEqual(checkRows(m, stock, ref), { probed: 1466, tables: 522, rows: 6 });
    assert.equal(selfTest(m, stock, ref), 3);
  }
  assert.throws(() => checkRows(stock, stock, ref), /no hook/);
});

test('hostRows: every host row of stock and of the rows over the core base passes', { skip: !have('build/ep2-specs/rows-core.BIN') }, async () => {
  const { hostRows } = await import('../check_e070_live.mjs');
  for (const f of ['firmware/OLY_E_070_1302_0000_0000.BIN', 'build/ep2-specs/rows-core.BIN']) {
    const r = hostRows(main(f), stock);
    assert.deepEqual(r.filter(([, ok]) => !ok), []); assert.equal(r.length, 10);
  }
  const b = main('build/ep2-specs/rows-core.BIN'); stock.copy(b, 0x6f373a3a - BASE, 0x6f373a3a - BASE, 0x6f373a3a - BASE + 5);
  assert.ok(hostRows(b, stock).some(([n, ok]) => !ok && n.includes('menu rows')));
});

test('stabiliser: stock ignores the setting, the core build follows it, a stub reading another setting is refused', { skip: !have('build/ep2-specs/core.BIN') }, () => {
  assert.equal(hasIs(stock), false); assert.equal(checkStabiliser(stock, stock)[0][1], true);
  const c = main('build/ep2-specs/core.BIN'); assert.equal(hasIs(c), true); assert.deepEqual(checkStabiliser(c, stock)[0].slice(1), [true, '']);
  const b = Buffer.from(c); b[0x6f1b4801 - BASE] ^= 1; assert.equal(checkStabiliser(b, stock)[0][1], false, 'start stub');
  const d = Buffer.from(c); d[0x6f1b4849 - BASE] ^= 1; assert.equal(checkStabiliser(d, stock)[0][1], false, 'UI stub');
  assert.deepEqual([rule([0, 0x8001, 1], 0x8001), rule([1, 0x4001, 0], 0x4001), rule([1, 1, 0], 1)], [{ init: 0, ui: 1 }, { init: 0, ui: 0x4001 }, { init: 0, ui: 0x8001 }]);
});
