// #136 section 9.1 (R1-R6, R8, R9): the candidate's own menu code on the new Custom Menu rows, next to the stock OFF / ON row BULB
// FOCUSING (item 269) and to stock itself. Port of emulator/ep1/rows.mjs. Real: the value-record hash builder, value and index lookups,
// selection, next / previous, pop-up keys, info getter and setter, the nine hooks. Modelled: the saved settings (prm get / set), the
// "allowed" test (yes), ISO's conversion and the redraw request.
import assert from 'node:assert/strict';
import { BASE, call, core, load, services } from './machine.mjs';

const { R, D0, A0 } = core.cpu, { mem } = core;
const VALUE = 0x60700100;
export const MODEL = 269, OWN = [7040, 8, 4928];              // our ids 7040-7047 = array 0x85D4, entries 4928..
// [item, stored key, raw values in pop-up order]: first the OFF / ON rows, then the rows with more values (BATTERY % OFF / ON / RAW, #136)
export const ROWS = [[7041, '85d4:4929', [0, 1]], [7042, '85d4:4930', [0, 1]], [7040, '85d4:4928', [0, 1, 2]],
  [266, '9a21:0', [0, 1, 2, 3]], [401, '30c1:0', [1, 0, 2]], [30, '81f1:0', [0, 1, 2, 3]]];
const TWO = ROWS.filter(([, , raws]) => raws.length === 2);
export const FN = {
  link: [0x6f3c48bc, 0xb0, 12], find: [0x6f3c4f8c, 0, 0], kind: [0x6f3c4d65, 0, 4], shown: [0x6f3bcff0, 0xf0, 20], select: [0x6f3bd068, 0xe0, 16],
  next: [0x6f3c494e, 0xa0, 24], previous: [0x6f3c4913, 0xa0, 24], get: [0x6f373a3a, 0xc0, 12], set: [0x6f373a81, 0xe0, 16],
  wga: [0x6f3c3cdc, 0x80, 4], wsa: [0x6f3c3c74, 0, 0], wgb: [0x6f3c3dad, 0x80, 4], wsb: [0x6f3c3d45, 0, 0],
  open: [0x6f3bd43a, 0, 4], ok: [0x6f3bd428, 0x80, 8], grey: [0x6f3851be, 0xf0, 24], variant: [0x6f40be51, 0xc0, 12], cursor: [0x6f3bd72a, 0xc0, 16], down: [0x6f3bd44c, 0xf0, 92], up: [0x6f3bd521, 0xf0, 92],
};
export const HOOKS = [[0x6f373a3a, 5], [0x6f373a81, 5], [0x6f3c490a, 6], [0x6f3c3cdc, 5], [0x6f3c3c74, 5], [0x6f3c3dad, 5], [0x6f3c3d45, 5], [0x6f3c3af3, 7], [0x6f3c3b71, 7]];
const TABLE = 0x6f4d46d4, COUNT = 289, CELL = 0x604516d8, BEHIND = 0x604566b8 + 8 * COUNT, TAIL = [0x6f4ef77c, 0x6f4f8000], WORK = [0x6f342b00, 0x6f342c00];
export const hasRows = (main) => main[0x6f3c490a - BASE] === 0xdc || main.subarray(0x6f342800 - BASE, 0x6f342810 - BASE).some((b) => b !== 0xff);

// #135's known change of the getter (face detection off in MF): with its grey word in place, the info getter's read of FACE DETECT (364)
// first reads the AF mode (prm 0xC021) and then, outside MF, FACE DETECT itself with the stock answer. Only that read of only that id
// may differ from stock in R2.
export const FDMF = { slot: 0x6f411790, stock: 0x6f3855d7, id: 364, af: 'c021:0' };
export const hasFdmf = (main) => main.readUInt32LE(FDMF.slot - BASE) !== FDMF.stock;
export function fdRead(main, stockEntry) {
  if (!hasFdmf(main) || stockEntry[0] !== FDMF.id) return stockEntry;
  const [id, d0, ...log] = stockEntry;
  return [id, d0, ['get', FDMF.af, 0], ...log];
}

export function menu(main) {
  load(main);
  const saved = new Map(), log = [], key = () => `${(R[D0] & 0xffff).toString(16)}:${R[1] & 0xffff}`;
  const svc = services([
    [0x6f1c1124, 'dfc00c', () => { const k = key(); log.push(['get', k, R[A0]]); return saved.get(k) ?? 0; }],
    [0x6f1c1171, 'dfe010', () => { const k = key(); log.push(['set', k, R[A0], R[A0 + 1] >>> 0]); saved.set(k, R[A0 + 1] >>> 0); return 0; }],
    [0x6f1bcacb, 'de0000', () => R[D0] + 1], [0x6f1bcacf, 'de0000', () => R[D0] + 2],
    [0x6f3bf88b, 'dfe010', () => 0], [0x6f3bf8f0, 'df8008', () => 0],
    [0x6f3c8ea5, 'df0004', () => { log.push(['redraw', R[D0]]); return 0; }],
  ]);
  const run = (name, d0 = 0, d1 = 0, a0 = 0) => call(...FN[name], { [D0]: d0, 1: d1, [A0]: a0 }, svc, 200_000);
  const step = (dir, item, from) => { mem.st32(VALUE, from); return run(dir, item, 0, VALUE).d0; };
  // the lookup is built at start-up while the raised end of segment A reads as cleared RAM (#89): it must need nothing there
  const link = () => {
    const kept = Buffer.from(mem.dbgRead(TAIL[0], TAIL[1] - TAIL[0]));
    mem.dbgWrite(TAIL[0], new Uint8Array(TAIL[1] - TAIL[0]));
    mem.st32(BEHIND, 0x5a5a5a5a); run('link');
    assert.equal(mem.ld32(BEHIND), 0x5a5a5a5a, 'R1: a write behind the nodes');
    mem.dbgWrite(TAIL[0], kept);
  };
  return { run, step, link, saved, log, svc };
}

const span = (a, b) => Array.from({ length: b - a + 1 }, (_, i) => a + i);
export const PROBE = [...span(0, 1099), ...span(5970, 6029), ...span(6900, 7199), 0xfff8, 0xffff, 0x10000 + 7041, 0x70000 + 7042, 0x30000 + 7040, 0x10000 + 266];
const RANGES = [...span(0, 452), ...span(999, 1027), ...span(2999, 3016), ...span(3999, 4020)];
const getAll = (m) => PROBE.map((id) => { mem.st16(CELL, 0x1234); m.log.length = 0; const { d0 } = m.run('get', id, 0x99, 0x55); return [id, d0, ...m.log.splice(0)]; });
const setAll = (m) => PROBE.map((id) => { mem.st16(CELL, 0); m.log.length = 0; m.run('set', id, 5, 0x55); return [id, mem.ld16(CELL), ...m.log.splice(0)]; });
function tables(m) {
  for (const id of RANGES) { m.run('wsa', id, 0x5a5a); m.run('wsb', id, 0xa5a5); }
  m.run('open');
  const out = RANGES.map((id) => [id, m.run('wga', 0x40000 | id).d0, m.run('wgb', id).d0]);
  for (const id of RANGES) {
    const a = m.run('wsa', 0x30000 | id, id * 3 + 1), b = m.run('wsb', 0x50000 | id, id * 5 + 2);
    out.push([id, a.d1, b.d1, m.run('wga', id).d0, m.run('wgb', id).d0]);
  }
  return out;
}
// what stock itself answers: the control of R1-R3 (also what the gate runs on a build without rows)
export function reference(main) {
  const m = menu(main);
  m.link();
  const ids = Array.from({ length: COUNT }, (_, i) => mem.ld16(TABLE + 20 * i)), filled = tables(m);
  return { ids, filled, found: ids.map((id) => m.run('find', id).a0), before: getAll(m), written: setAll(m) };
}

function session(m, item) {                                       // R4
  const out = [m.run('kind', item).d0, m.run('shown', item).d0];
  for (const dir of ['next', 'previous']) for (const from of [0, 1]) out.push(m.step(dir, item, from));
  for (const index of [1, 1, 0, 1]) { m.log.length = 0; m.run('select', item, index); out.push(m.run('shown', item).d0, m.log.filter((e) => e[0] === 'redraw').length); }
  return out;
}
function popup(m, item) {                                         // R5
  for (const v of [1, 0]) {
    m.run('select', item, v); m.run('wsa', item, 1 - v); m.run('wsb', item, 1 - v); m.run('open');
    assert.deepEqual([m.run('cursor', item).d0, m.run('wga', item).d0, m.run('wgb', item).d0], [v, v, v], `R5: open on ${v}: ${item}`);
  }
  const out = [];
  for (const key of ['down', 'up']) {
    m.run('open'); out.push(m.run('cursor', item).d0);
    m.run(key, item); out.push(m.run('cursor', item).d0);
    m.run('ok', item); out.push(m.run('shown', item).d0);
    m.run('open'); out.push(m.run('cursor', item).d0);
  }
  return out;
}

// R8 and R9: greying and the Custom Menu variant in ART and movie. ours: the rows build's answers (usable in ART); stock greys 266 / 401
// there and shows variant 2
const tagKey = (id) => `${(mem.ld32(0x6f40e774 + 4 * id) & 0xffff).toString(16)}:0`;
export function checkArt(m, ours) {
  const mode = (o) => { for (const [id, v] of Object.entries({ 169: 0, 410: 0, 35: 0, ...o })) m.saved.set(tagKey(id), v); };
  const grey = (id) => m.run('grey', id).d0, art = { 169: 1, 410: 1 }, movie = { 35: 78 };
  const row = (o) => { mode(o); return [266, 401, 30].map((id) => (grey(id) ? 1 : 0)); };
  assert.deepEqual([row({}), row(art), row(movie)], [[0, 0, 0], ours ? [0, 0, 0] : [1, 1, 1], [1, 1, 1]], 'R8: 266 / 401 / 30 grey in P, ART, movie');
  const variant = (o) => { mode(o); return m.run('variant', 2107, 8).d0; };
  assert.deepEqual([variant({}), variant(art), variant({ 169: 1, 410: 0 }), variant(movie)], [0, ours ? 0 : 2, 1, 2], 'R9: Custom Menu variant in P, ART, SCN, movie');
  mode({});
}

export function checkStockRow(main) {
  const m = menu(main); m.link();
  const reference = session(m, MODEL);
  assert.deepEqual(reference.slice(0, 2), [2, 0], 'stock row');
  assert.deepEqual(popup(m, MODEL), [0, 1, 1, 1, 1, 0, 0, 0], 'stock pop-up');
  checkArt(m, false);
  return reference;
}

export function checkRows(main, stockMain, ref = reference(stockMain)) {
  for (const [at, n] of HOOKS) assert.ok(!main.subarray(at - BASE, at - BASE + n).equals(stockMain.subarray(at - BASE, at - BASE + n)), `no hook at 0x${at.toString(16)}`);
  const m = menu(main), own = (id) => (id & 0xffff) - OWN[0], mine = (id) => own(id) >= 0 && own(id) < OWN[1];
  m.link();
  // R1 every stock record as before, but 266, whose list grew; our records found
  ref.ids.forEach((id, i) => assert.equal(m.run('find', id).a0, ref.found[i], `R1: record of ${id}`));
  for (const [item] of ROWS) assert.notEqual(m.run('find', item).a0, 0, `R1: no record of ${item}`);
  // R3 working tables, R2 getter and setter
  assert.deepEqual(tables(m), ref.filled, 'R3: stock working tables');
  getAll(m).forEach((r, i) => assert.deepEqual(r, mine(r[0]) ? [r[0], 0, ['get', `85d4:${OWN[2] + own(r[0])}`, 0]] : fdRead(main, ref.before[i]), `R2: get ${r[0]}`));
  setAll(m).forEach((r, i) => assert.deepEqual(r, mine(r[0]) ? [r[0], 0, ['set', `85d4:${OWN[2] + own(r[0])}`, 0, 5]] : ref.written[i], `R2: set ${r[0]}`));
  m.saved.clear();
  // R4, R5: our OFF / ON rows against the stock one
  const sess = session(m, MODEL), pop = popup(m, MODEL);
  for (const [item, key] of TWO) {
    const keys = new Set(m.saved.keys());
    assert.deepEqual(session(m, item), sess, `R4: row ${item}`);
    assert.deepEqual([...m.saved.keys()].filter((k) => !keys.has(k)), [key], `R4: row ${item} writes only its entry`);
    for (const junk of [2, 0xffffffff, 0x101]) { m.saved.set(key, junk); assert.equal(m.run('get', item).d0, 0, 'R2: junk reads OFF'); }
    m.saved.set(key, 0);
    assert.deepEqual(popup(m, item), pop, `R5: pop-up of ${item}`);
  }
  // R6: the rows with 3 and 4 values: the cursor walks every line and wraps, OK stores the line's raw value, shown gives the line back
  for (const [item, key, raws] of ROWS.filter((r) => !TWO.includes(r))) {
    if (key.startsWith('85d4')) {                                  // our storage: a value outside the row's list reads OFF
      for (const junk of [raws.length, 0xffffffff, 0x101]) { m.saved.set(key, junk); assert.equal(m.run('get', item).d0, 0, `R2: junk ${junk} of ${item} reads OFF`); }
      for (const raw of raws) { m.saved.set(key, raw); assert.equal(m.run('get', item).d0, raw, `R2: ${item} reads its stored ${raw}`); }
    }
    m.saved.set(key, raws[0]); m.run('open');
    const lines = [];
    for (let i = 0; i <= raws.length; i++) { lines.push(m.run('cursor', item).d0); m.run('down', item); }
    assert.deepEqual(lines, [...raws, raws[0]], `R6: ${item} down`);              // the cursor is the line's raw value
    m.run('open'); m.run('up', item);
    assert.equal(m.run('cursor', item).d0, raws.at(-1), `R6: ${item} up wraps`);
    raws.forEach((raw, line) => {                                 // select, shown and the working tables hold raw values
      m.run('select', item, raw);
      assert.equal(m.saved.get(key), raw, `R6: ${item} line ${line} stores`);
      assert.equal(m.run('shown', item).d0, raw, `R6: ${item} line ${line} shown`);
      m.run('open'); m.run('down', item); m.run('ok', item);
      assert.equal(m.saved.get(key), raws[(line + 1) % raws.length], `R6: ${item} pop-up from line ${line}`);
    });
  }
  checkArt(m, true);
  // our working tables: eight ids apart, their edges, dirty upper halves, nothing else written
  const eight = span(0, OWN[1] - 1), at = (k) => OWN[0] + k;
  for (const k of eight) { assert.equal(m.run('wsa', 0x10000 | at(k), 0x55 + k).d1, 0x55 + k); assert.equal(m.run('wsb', 0x70000 | at(k), 0x77 + k).d1, 0x77 + k); }
  const read = () => eight.map((k) => [m.run('wga', at(k)).d0, m.run('wgb', 0x20000 | at(k)).d0]), want = eight.map((k) => [0x55 + k, 0x77 + k]);
  assert.deepEqual(read(), want, 'R3: our working tables');
  const work = Buffer.from(mem.dbgRead(WORK[0], WORK[1] - WORK[0]));
  for (const edge of [7039, 7048, 7055, 0xffff]) { m.run('wsa', edge, 9); m.run('wsb', edge, 9); assert.deepEqual([m.run('wga', edge).d0, m.run('wgb', edge).d0], [0, 0], `R3: id ${edge} is not ours`); }
  assert.ok(Buffer.from(mem.dbgRead(WORK[0], WORK[1] - WORK[0])).equals(work), 'R3: a write beside our tables');
  assert.deepEqual(read(), want, 'R3: edges wrote nothing of ours');
  return { probed: PROBE.length, tables: RANGES.length, rows: ROWS.length };
}

// R11: broken images, each with the check that must refuse it
export const BROKEN = {
  'a hook back to stock': (b, stock) => { stock.copy(b, 0x6f373a3a - BASE, 0x6f373a3a - BASE, 0x6f373a3a - BASE + 5); },
  'the link hook back to stock': (b, stock) => { stock.copy(b, 0x6f3c490a - BASE, 0x6f3c490a - BASE, 0x6f3c490a - BASE + 6); },
  'count 288': (b) => { const at = b.indexOf(Buffer.from('fac92101', 'hex'), 0x6f342800 - BASE); assert.ok(at > 0, 'cmp 289'); b[at + 2] = 0x20; },
};
export function selfTest(main, stockMain, ref = reference(stockMain)) {
  for (const [name, change] of Object.entries(BROKEN)) {
    const b = Buffer.from(main); change(b, stockMain);
    assert.throws(() => checkRows(b, stockMain, ref), { name: 'AssertionError' }, `accepted: ${name}`);
  }
  return Object.keys(BROKEN).length;
}
