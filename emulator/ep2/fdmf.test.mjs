// #135: the face-detection host check on stock, on builds/e-p2-v27-fdmf.json applied to stock block 0, and on broken images.
//   build/node/bin/node --test emulator/ep2/fdmf.test.mjs        (seconds: no booted lab; through calm.sh)
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { unpack } from './oe.mjs';
import { answers, checkFdmf, hasFdmf, rule, ruleFacts, tablesAsStock, rowsArtRecord, CASES, F, ROWS_ART } from './fdmf.mjs';
import { checkRows, fdRead, hasRows, reference } from './rows.mjs';

const root = fileURLToPath(new URL('../..', import.meta.url)), BASE = 0x6f181420;
const stock = Buffer.from(unpack(readFileSync(join(root, 'firmware/OLY_E_070_1302_0000_0000.BIN'))).blocks[0]);
export function applied(spec, main = stock) {
  const b = Buffer.from(main);
  for (const o of JSON.parse(readFileSync(join(root, spec), 'utf8')).ops.filter((x) => x.block === 0)) {
    const bytes = o.new ? Buffer.from(o.new, 'hex') : Buffer.concat(o.parts.map((q) => (q.hex !== undefined ? Buffer.from(q.hex, 'hex')
      : stock.subarray(parseInt(q.copy, 16), parseInt(q.copy, 16) + q.length))));
    bytes.copy(b, parseInt(o.offset, 16));
  }
  return b;
}
const fdmf = applied('builds/e-p2-v27-fdmf.json');
const ok = (rows) => rows.every(([, pass]) => pass);

test('stock answers itself: FACE DETECT follows the stored value in every AF mode, never greyed by MF', () => {
  assert.equal(hasFdmf(stock), false);
  const rows = checkFdmf(stock, stock);
  assert.ok(ok(rows) && rows[0][0].includes('as stock'), JSON.stringify(rows));
  const a = answers(stock);
  CASES.forEach(([fd, , m35], i) => {
    assert.deepEqual([a[i].info, a[i].engine, a[i].asked], [fd, [fd, fd, fd, fd], 5], `case ${CASES[i]}`);
    assert.equal(a[i].grey, m35 === 67 ? 1 : 0, `stock grey ${CASES[i]}`);
  });
  assert.deepEqual(ruleFacts(stock).users, [364]);
  assert.ok(ruleFacts(stock).top >= 19);
});

test('the build: 0 and grey in MF without asking for 0x9111, stock otherwise, grey tables as stock but condition 19', () => {
  assert.equal(hasFdmf(fdmf), true);
  const rows = checkFdmf(fdmf, stock);
  assert.ok(ok(rows) && rows[0][0].includes('off and greyed in MF'), JSON.stringify(rows));
  const a = answers(fdmf);
  CASES.forEach(([fd, af, m35], i) => assert.deepEqual([a[i].info, a[i].grey], [af === 1 ? 0 : fd, af === 1 || m35 === 67 ? 1 : 0]));
  assert.deepEqual(tablesAsStock(fdmf, stock), []);
});

test('broken images are refused', () => {
  const broken = {
    'the condition word left stock': (b) => { stock.copy(b, F.slot - BASE, F.slot - BASE, F.slot - BASE + 4); b[F.slot - BASE] ^= 0; return true; },
    'one engine site left stock': (b) => { stock.copy(b, 0x6f220728 - BASE, 0x6f220728 - BASE, 0x6f220728 - BASE + 7); return true; },
    'the info site left stock': (b) => { stock.copy(b, 0x6f373f0a - BASE, 0x6f373f0a - BASE, 0x6f373f0a - BASE + 7); return true; },
    'cnd16 greys in C-AF (cmp 2)': (b) => { b[0x6f363b2a + 12 - BASE + 1] = 2; return true; },
    'fdget2 off in C-AF (cmp 2)': (b) => { b[0x6f363b00 + 20 - BASE + 1] = 2; return true; },
    'another condition word changed': (b) => { b.writeUInt32LE(0x6f363b2a, F.table + 4 * 4 - BASE); return true; },
    'condition 19 listed by a second item': (b) => { const r = F.rules[0][0] - BASE, lst = b.readUInt32LE(r + 4) - BASE; b[lst] = 19; return true; },
  };
  for (const [name, change] of Object.entries(broken)) {
    const b = Buffer.from(fdmf); change(b);
    assert.ok(!b.equals(fdmf), name);
    assert.ok(!ok(checkFdmf(b, stock)), `accepted: ${name}`);
  }
});

test('rule: stock answers outside MF, 0 / grey / no 0x9111 read in MF', () => {
  const s = { info: 1, engine: [1, 1, 1, 1], asked: 5, grey: 0 };
  assert.deepEqual(rule([1, 0, 0], s), s);
  assert.deepEqual(rule([1, 1, 0], s), { info: 0, engine: [0, 0, 0, 0], asked: 0, grey: 1 });
});

// the final E-P2 2.7 combine (classic + SDK halves): #136's rows records and #135's getter, each check accepting exactly the other's change
const combined = applied('builds/e-p2-v27.json');
const rec = (item) => { for (const [t, n] of F.rules) for (let k = 0; k < n; k++) if (combined.readUInt16LE(t + 12 * k - BASE) === item) return t + 12 * k - BASE; return -1; };

test('combined build: face detection passes with #136 rows records accepted; a wrong rows change is refused', () => {
  const acc = [], rows = checkFdmf(combined, stock);
  assert.ok(ok(rows), JSON.stringify(rows));
  assert.deepEqual(tablesAsStock(combined, stock, acc), []); assert.deepEqual(acc.sort(), [...ROWS_ART.items].sort());
  assert.ok(rowsArtRecord(combined, stock, rec(266)) && !rowsArtRecord(combined, stock, rec(364)));
  const broken = {
    'a rows list that drops condition 4, not ART': (b) => { const l = b.readUInt32LE(rec(266) + 4) - BASE; b[l] = 10; },
    'a rows list that lists condition 19': (b) => { const l = b.readUInt32LE(rec(401) + 4) - BASE; b[l] = 19; },
    'FACE DETECT\'s own record shortened': (b) => { b.writeUInt32LE(b.readUInt32LE(rec(364) + 8) - 1, rec(364) + 8); },
    'another item repointed to a rows list': (b) => { b.writeUInt32LE(combined.readUInt32LE(rec(266) + 4), rec(36) + 4); },
    'another condition word changed': (b) => { b.writeUInt32LE(0x6f363b2a, F.table + 4 * 4 - BASE); },
  };
  for (const [name, change] of Object.entries(broken)) { const b = Buffer.from(combined); change(b); assert.ok(!ok(checkFdmf(b, stock)), `accepted: ${name}`); }
});

test('combined build: menu rows R2 accepts #135\'s AF-mode read before FACE DETECT only; broken face detection is refused', () => {
  assert.ok(hasRows(combined));
  const ref = reference(stock);
  assert.deepEqual(checkRows(combined, stock, ref), { probed: 1466, tables: 522, rows: 6 });
  assert.deepEqual(fdRead(stock, [364, 0, ['get', '9111:0', 0]]), [364, 0, ['get', '9111:0', 0]]);
  assert.deepEqual(fdRead(combined, [364, 0, ['get', '9111:0', 0]]), [364, 0, ['get', 'c021:0', 0], ['get', '9111:0', 0]]);
  assert.deepEqual(fdRead(combined, [36, 0, ['get', 'c021:0', 0]]), [36, 0, ['get', 'c021:0', 0]]);
  const broken = {
    'fdget2 treats S-AF as MF (cmp 1 -> cmp 0): FACE DETECT is never read': (b) => { b[0x6f363b00 + 21 - BASE] = 0; },
    'the info site back to stock (no AF-mode read)': (b) => { stock.copy(b, 0x6f373f0a - BASE, 0x6f373f0a - BASE, 0x6f373f0a - BASE + 7); },
  };
  for (const [name, change] of Object.entries(broken)) {
    const b = Buffer.from(combined); change(b);
    assert.throws(() => checkRows(b, stock, ref), /R2: get 364/, `accepted: ${name}`);
  }
});
