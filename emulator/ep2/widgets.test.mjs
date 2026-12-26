// #136 / #179: the E-P2 widget and version checks. The models alone always; with E070_SDK_BIN=<a 2.7 SDK image (research_notes/E-P2
// emulator/image.py)> also the whole replay and every broken image of BROKEN, which must be refused. An emulator job: heavy.sh.
import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { unpack } from './oe.mjs';
import * as w from './widgets.mjs';
import * as v from './version.mjs';
import { checkRows, menu } from './rows.mjs';
import { hostRows } from '../check_e070_live.mjs';

const STOCK = new URL('../../firmware/OLY_E_070_1302_0000_0000.BIN', import.meta.url), BIN = process.env.E070_SDK_BIN;
const stock = existsSync(STOCK) ? unpack(readFileSync(STOCK)).blocks.map((b) => Buffer.from(b)) : null;
const beta = new URL('../../build/e-p2-v27-beta1/card/DCOLYMP/E0709999.BIN', import.meta.url);

test('the percentage model: first sample, the second waits, the median of three, never up, 5 % in the warning step', () => {
  const m = w.pctModel();
  assert.equal(w.pctOf(745), 100); assert.equal(w.pctOf(584), 1); assert.equal(w.pctOf(740), 96); assert.equal(w.pctOf(9999), 100); assert.equal(w.pctOf(0), 1);
  m.take(740, 100); assert.equal(m.pct, 96);
  m.take(600, 100); assert.equal(m.pct, 96);
  m.take(738, 100); assert.equal(m.pct, 95);
  m.take(760, 100); assert.equal(m.pct, 95);
  m.take(745, 1); m.take(745, 1); assert.equal(m.pct, 5);
});

test('the RAW panel\'s lines: no sample, fields, padding to 25', () => {
  const l = w.panelLines({ raw: 0xFFFF, mode: 0, seq: 0, level: 100, cls: 512, pct: 0, d: 0, dMax: 3, o: 1, oMax: 4, a: 0, aMax: 1, b: 0, bMax: 0, g: 1, gMin: 0 });
  assert.deepEqual(l, ['R- M0 S0 L100 C512'.padEnd(25), 'P0 D0/3 O1/4'.padEnd(25), 'A0/1 B0/0 G1/0'.padEnd(25)]);
  assert.equal(w.panelLines({ raw: 712 })[0].startsWith('R712 '), true);
});

test('our 5 x 7 font from the source: cells written whole, the gap column clear, an unknown character blank', () => {
  const f = w.font5x7(), one = f('1', 1), wide = f('1', 2), none = f('a', 1);
  assert.equal(one.length, 42); assert.equal(wide.length, 168);
  assert.deepEqual([...one.subarray(0, 6)], [0, 0, 1, 0, 0, 0]);        // 0x04: the middle column
  assert.ok([...Array(7).keys()].every((y) => one[y * 6 + 5] === 0));     // the gap column
  assert.ok(none.every((x) => x === 0));
  assert.throws(() => w.font5x7('#ifdef FONT_EXTRA\n#define FONT_CHARS "AB"\n{0x00,0x00,0x00,0x00,0x00,0x00,0x00}'), /a row per character/);
});

test('the film name model reads the candidate\'s own texts (stock: the ART filters)', { skip: !stock }, () => {
  assert.equal(w.nameOf(stock[1], 70), 'POP ART');
  assert.equal(w.nameOf(stock[1], 71), 'PALE&LIGHT COLO');      // 15 characters (FILM_MAX)
  assert.equal(w.hasWidgets(stock[0]), false);
});

test('stock: no start-up stub to run, so no version check passes', { skip: !stock }, () => {
  assert.throws(() => v.replayVersion(stock[0]), /stopped at 0x6f1b1a00/);   // no start-up stub in stock: its 0xFF faults
  assert.equal(v.computes(stock[0]), false);
  assert.throws(() => v.checkVersion(stock[0], '26'), { name: 'AssertionError' });
});

test('E-P2 beta: saved RAW opens on OFF and toggles directly between OFF and ON', { skip: !stock || !existsSync(beta) }, () => {
  const [main, pack] = unpack(readFileSync(beta)).blocks.map((b) => Buffer.from(b));
  const rows = hostRows(main, stock[0], pack, '2.7');
  assert.ok(rows.some(([name, ok]) => name.includes('widgets (#136)') && ok));
  assert.deepEqual(rows.filter(([, ok]) => !ok), []);
  assert.equal(checkRows(main, stock[0]).rows, 6);
  const m = menu(main);
  m.link();
  m.saved.set('85d4:4928', 2);
  m.run('open');
  for (const expected of [0, 1, 0]) {
    assert.equal(m.run('cursor', 7040).d0, expected);
    m.run('down', 7040);
  }
});

test('a 2.7 SDK image: the widgets, the version, and every broken image refused', { skip: !(stock && BIN) }, () => {
  const c = unpack(readFileSync(BIN)).blocks.map((b) => Buffer.from(b));
  const r = w.checkWidgets(c[0], c[1], stock[0]);
  assert.deepEqual(r.bars, { flat: 0, soft: 25, sharp: 96 });
  assert.equal(w.selfTest(c[0], c[1], stock[0]).length, Object.keys(w.BROKEN).length);
  const ver = v.checkVersion(c[0], '26');
  assert.deepEqual([ver.idle, ver.body, ver.again], ['2.5', '2.6', '2.?']);
  assert.equal(v.selfTest(c[0], stock[0], '26').length, Object.keys(v.BROKEN).length);
});
