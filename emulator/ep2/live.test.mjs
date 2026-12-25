// #176 tests. Pure parts always; the emulator controls with E070_LIVE_INTEGRATION=1, only through heavy.sh:
//   build/node/bin/node --test emulator/ep2/live.test.mjs
//   E070_LIVE_INTEGRATION=1 heavy.sh build/node/bin/node --test --test-concurrency=1 emulator/ep2/live.test.mjs
// The broken images are written to a temporary folder under build/ and removed.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { after, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import * as L from './live.mjs';
import * as K from './looks.mjs';
import * as M from './marks.mjs';
import { patch, unpack } from './oe.mjs';

const root = fileURLToPath(new URL('../..', import.meta.url));
const INTEGRATION = process.env.E070_LIVE_INTEGRATION === '1';

// --- pure
test('stock battery answers', () => {
  assert.equal(L.stockMark(256, 75, 0), 255);
  assert.deepEqual([100, 75, 50, 1, 76, 0].map((l) => L.stockMark(512, l, 1)), [100, 75, 50, 1, 255, 255]);
  assert.equal(L.stockMark(512, 100, 0), 255);
  assert.deepEqual([0, 1, 2].map((f) => L.stockIcon(512, 100, f)), [255, 100, 100]);
  assert.equal(L.stockIcon(0x300, 50, 0), 50);
  assert.equal(L.stockIcon(256, 50, 0), 255);
  assert.equal(L.MARK_CASES.length, 72);
});

test('call and jump encodings', () => {
  assert.deepEqual(L.callBytes(0x30000, 0x30010, 0xc0, 12), [0xdd, 0x10, 0, 0, 0, 0xc0, 12]);
  assert.deepEqual(L.jmpBytes(0x6f559ff4, 0x30100), [0xdc, ...Buffer.from(Int32Array.of(0x30100 - 0x6f559ff4).buffer)]);
});

test('changed ranges and what no load covers', () => {
  const a = Buffer.alloc(100), b = Buffer.from(a);
  b[3] = 1; b[10] = 1; b[50] = 1; b[99] = 1;
  assert.deepEqual(L.diffRanges(b, a, 1000), [[1003, 1011], [1050, 1051], [1099, 1100]]);
  assert.deepEqual(L.diffRanges(a, a), []);
  assert.deepEqual(L.notLoaded([[10, 20], [30, 40]], [[0, 12], [15, 35]]), [[12, 15], [35, 40]]);
  assert.deepEqual(L.notLoaded([[10, 20]], [[0, 100]]), []);
  assert.deepEqual(L.notLoaded([[10, 20]], []), [[10, 20]]);
});

test('EXIF names and TIFF descriptions', () => {
  assert.equal(L.exifName(70), 'LEICA M'.padEnd(31) + '\0');
  assert.equal(L.exifName(79), L.exifName(70));
  assert.equal(L.exifName(83), L.exifName(74));
  for (const c of [0, 84, 86, 88, 77]) assert.equal(L.exifName(c), L.MARKER);
  const t = Buffer.alloc(200); t.writeUInt32LE(0x002a4949, 0); t.writeUInt32LE(8, 4); t.writeUInt16LE(2, 8);
  t.writeUInt16LE(0x110, 10); t.writeUInt16LE(0x10e, 22); t.writeUInt16LE(2, 24); t.writeUInt32LE(4, 26); t.writeUInt32LE(100, 30); t.write('abc\0', 100, 'latin1');
  assert.deepEqual(L.descriptions(t), ['abc\0']);
  assert.deepEqual(L.descriptions(Buffer.alloc(16)), ['not a TIFF']);
});

const goodObs = () => ({
  stop: 'labtime', cpu1Started: true, cpu1Parked: false, console: true, firmup: false, startSite: 1, startCallee: 1, startBack: 1,
  liveStart: true, liveFaked: false, throughStartMs: 500, cells: { movTimeout: 30000 },
  frameBits: Array.from({ length: 60 }, (_, i) => 510 + i), waitReturns: Array.from({ length: 60 }, (_, i) => ({ ms: 510 + i, d0: 1, ok: true })),
  waitEntries: Array(61).fill(1), backHits: 61, backBad: 0, displayBases: [1, 2, 3], frames: [1, 2, 3], eventTimes: Array(60).fill(600),
  battChecks: 2, battIcons: 3, battMarks: 0, icon: [274, 234], osdBitmaps: 132, osdUnknown: [], denied: 0, errors: [0x2a001001], missing: [], segEnd: 0x6f4ef77c, tailBytes: 10, tailChanged: 0,
});
test('start-up rows: a good run passes, each fault fails its row', () => {
  assert.ok(L.startupChecks(goodObs()).every(([, ok]) => ok));
  const faults = [
    ['stop', 'fault', 0], ['firmup', true, 0], ['startSite', 2, 1], ['liveFaked', true, 2], ['throughStartMs', undefined, 3], ['frameBits', [], 4],
    ['waitReturns', [{ ms: 600, d0: 0, ok: true }], 5], ['backHits', 3, 7], ['backBad', 1, 8], ['displayBases', [1, 9, 3], 9], ['eventTimes', [], 10],
    ['battIcons', 0, 11], ['icon', [274, 0], 12], ['osdUnknown', ['x'], 13], ['errors', [5], 14], ['missing', [[1, 2]], 15], ['tailChanged', 1, 16],
  ];
  for (const [k, v, row] of faults) {
    const r = L.startupChecks({ ...goodObs(), [k]: v });
    assert.equal(r[row][1], false, `${k} -> row ${row} ${r[row][0]}`);
  }
  assert.equal(L.startupChecks({ ...goodObs(), waitReturns: [{ ms: 600, d0: 1, ok: false }] })[6][1], false);
});

const goodProbes = () => ({
  tags: Object.fromEntries(L.TAGS.map((t) => [t, 1])), ids: Object.fromEntries(L.IDS.flatMap(([id, t]) => [[id, 1], [`tag${t}`, 1]])),
  cells: { ...L.LIVE }, wait: { ok: true }, check: { '700/1': { ok: true, d0: 512 } },
  marks: L.MARK_CASES.map(([c, l, f]) => [c, l, f, L.stockMark(c, l, f)]), icons: L.MARK_CASES.map(([c, l, f]) => [c, l, f, L.stockIcon(c, l, f)]),
  planeAddr: L.AIDS.plane, planeClear: true, planeBefore: true, palette: L.STOCK_PALETTE, fonts: 'ab', fontPtrs: Array(11).fill(0xafcb0000),
  exif: Object.fromEntries(L.EXIF_CODES.map((c) => [c, [L.MARKER]])), restored: true,
});
test('probe rows: control and candidate', () => {
  const ctl = goodProbes();
  assert.ok(L.probeChecks(ctl).every(([, ok]) => ok));
  assert.ok(L.probeChecks(goodProbes(), ctl).every(([, ok]) => ok));
  const film = goodProbes(); film.exif = Object.fromEntries(L.EXIF_CODES.map((c) => [c, [L.exifName(c)]]));
  assert.ok(L.probeChecks(film, ctl).every(([, ok]) => ok), 'film names');
  const fail = (change, name) => { const p = goodProbes(); change(p); assert.ok(L.probeChecks(p, ctl).some(([n, ok]) => !ok && n.includes(name)), name); };
  fail((p) => { p.tags[0x9481] = 2; }, 'prm get 0x9481');
  fail((p) => { p.ids[175] = 7; }, 'info 175');
  fail((p) => { p.cells.layout = 9; }, 'live cell layout');
  fail((p) => { p.wait.ok = false; }, 'wait wrapper');
  fail((p) => { p.check['700/1'].d0 = 256; }, 'battery check');
  fail((p) => { p.marks[3][3] = 7; }, 'GUI battery mark');
  fail((p) => { p.icons[3][3] = 7; }, 'live-view battery icon');
  fail((p) => { p.planeAddr = 1; }, 'plane id');
  fail((p) => { p.planeClear = false; }, 'plane clear');
  fail((p) => { p.palette = [...L.STOCK_PALETTE]; p.palette[2] = [0, 0, 0]; }, 'entries 1-3');
  fail((p) => { p.fonts = 'cd'; }, 'fonts');
  fail((p) => { p.exif[70] = ['x']; }, 'EXIF');
  fail((p) => { p.restored = false; }, 'restored');
  const p = goodProbes(); p.tags[0x30c1] = 0;
  assert.ok(L.probeChecks(p, ctl, L.ROWS_DEFAULTS).every(([, ok]) => ok), 'declared default');
  assert.ok(!L.probeChecks(p, ctl).every(([, ok]) => ok));
  const s = goodProbes(); s.cells.layout = 9; s.palette = [...L.STOCK_PALETTE]; s.palette[5] = [1, 1, 1]; s.planeBefore = false;
  assert.equal(L.probeChecks(s).filter(([, ok]) => !ok).length, 3, 'stock: live cells, free palette, empty plane');
  const v = L.verdict([['a', true, ''], ['b', false, 'x']]);
  assert.deepEqual(v, { lines: ['PASS  a', 'FAIL  b  (x)'], ok: false });
  assert.equal(L.verdict([]).ok, false);
});

const key = (events, cells = {}, more = {}) => ({ events, cells: { faceOwner: 1, layout: 5, movTimeout: 30000, ...cells }, aspect: 1, ...more });
const goodKeys = () => ({
  fnFace: key([L.KEY_EVENTS.fn], { faceOwner: 0 }), fnFaceOff: key([L.KEY_EVENTS.fn]), fnAspect: key([L.KEY_EVENTS.fn]), fnAspect2: key([L.KEY_EVENTS.fn]),
  fnMode: key([L.KEY_EVENTS.fn]), info: key([L.KEY_EVENTS.info]), ok: key([L.KEY_EVENTS.ok], { layout: 8 }, { desc: ['13/13'] }), okBack: key([L.KEY_EVENTS.ok]),
  menu: key([L.KEY_EVENTS.menu], { movTimeout: 0xffffffff }),
});
test('key rows: stock, a build with the Fn hook, faults', () => {
  assert.ok(L.keyChecks(goodKeys()).every(([, ok]) => ok));
  assert.ok(L.keyChecks(goodKeys(), {}).every(([, ok]) => ok), 'candidate as stock');
  const fn = goodKeys(); fn.fnAspect.aspect = 2; fn.fnAspect2.aspect = 3; fn.fnMode.events.push(L.KEY_EVENTS.ok);
  assert.ok(L.keyChecks(fn, {}).every(([, ok]) => ok), 'build with #133');
  assert.ok(!L.keyChecks(fn).every(([, ok]) => ok), 'stock must not step');
  const half = goodKeys(); half.fnAspect.aspect = 2; half.fnAspect2.aspect = 2;
  assert.ok(!L.keyChecks(half, {}).every(([, ok]) => ok), 'one step only');
  for (const [k, change] of [['fnFace', (r) => { r.cells.faceOwner = 1; }], ['ok', (r) => { r.cells.layout = 5; }], ['menu', (r) => { r.cells.movTimeout = 30000; }], ['info', (r) => { r.events = []; }]]) {
    const g = goodKeys(); change(g[k]); assert.ok(!L.keyChecks(g).every(([, ok]) => ok), k);
  }
  assert.ok(!L.keyChecks({ ...goodKeys(), error: 'x' }).every(([, ok]) => ok));
  // #133 as built: the OK press is posted in software (no key-decoder event); judged by the one-row screen and the stock OK screen
  const one = goodKeys(); one.fnAspect.aspect = 2; one.fnAspect2.aspect = 3; one.fnMode.desc = ['2/2']; one.fnMode.cells.layout = 8;
  assert.ok(L.keyChecks(one, {}).every(([, ok]) => ok), 'one-row screen on Fn');
  one.fnModeLeave = key([], { layout: 8 }); assert.ok(!L.keyChecks(one, {}).every(([, ok]) => ok), 'OK must leave the Fn screen');
  one.fnModeLeave = key([], { layout: 5 }); assert.ok(L.keyChecks(one, {}).every(([, ok]) => ok), 'OK left the Fn screen');
  const thirteen = goodKeys(); thirteen.fnAspect.aspect = 2; thirteen.fnAspect2.aspect = 3; thirteen.fnMode.desc = ['13/13']; thirteen.fnMode.cells.layout = 8;
  assert.ok(!L.keyChecks(thirteen, {}).every(([, ok]) => ok), 'the stock screen on Fn is not the feature');
  const okBad = goodKeys(); okBad.fnAspect.aspect = 2; okBad.fnAspect2.aspect = 3; okBad.fnMode.desc = ['2/2']; okBad.fnMode.cells.layout = 8; okBad.ok.desc = ['2/2'];
  assert.ok(!L.keyChecks(okBad, {}).every(([, ok]) => ok), 'OK must open the stock 13 states');
  const leak = goodKeys(); leak.fnMode.desc = ['2/2']; leak.fnMode.cells.layout = 8;
  assert.ok(!L.keyChecks(leak).every(([, ok]) => ok), 'stock never shows the one-row screen');
});

test('look files: curves, records, rows', () => {
  assert.notDeepEqual(K.curveOf(1), K.curveOf(2));
  const f = K.files();
  assert.deepEqual(Object.keys(f), ['1', '2', '3', '5', '6']);
  assert.equal(f[5].readUInt16LE(16 + 400), 5, 'falling curve');
  assert.equal(K.record(null).readUInt16LE(0), 0);
  assert.equal(K.record([1024, 9]).readUInt16LE(4), 9);
  assert.deepEqual(K.find(Buffer.from('abcabc'), Buffer.from('bc')), [1, 4]);
  assert.equal(K.cardTree(f).entries[0].dir.entries[0].name, 'ART1.LUT');
  const rom = Buffer.alloc(0x51ffc0, 0xff); assert.equal(K.hasLoader(rom), false); rom[K.SD_BODY - 0x6f181420] = 1; assert.equal(K.hasLoader(rom), true);
  const obs = { waitReturns: Array(60).fill({ ok: true }), backHits: 60, denied: 0 };
  const curves = (good) => Object.fromEntries([1, 2, 3, 4, 5, 6].map((n) => [n, good(n) ? [1] : []]));
  const records = Object.fromEntries([1, 2, 3, 4, 5, 6].map((n) => [n, K.record(K.VIGNETTE.includes(n) ? K.files()[n] && null : null).toString('hex')]));
  const okRun = { loader: true, bodyHits: 60, passes: 60, obs, cardReads: 9, curves: curves((n) => K.VALID.includes(n)), records };
  const rows = K.looksChecks(okRun);
  assert.ok(rows.filter(([n]) => !n.includes('vignette')).every(([, ok]) => ok));
  assert.ok(!K.looksChecks({ ...okRun, bodyHits: 0 }).every(([, ok]) => ok));
  assert.ok(!K.looksChecks({ ...okRun, curves: curves((n) => n === 5) }).every(([, ok]) => ok));
  assert.ok(K.looksChecks({ loader: false, obs, passes: 60, cardReads: 1, curves: curves(() => false) }).every(([, ok]) => ok));
  assert.ok(!K.looksChecks({ loader: false, obs, passes: 60, cardReads: 1, curves: curves((n) => n === 1) }).every(([, ok]) => ok));
});

test('battery icon paths and the row-ON verdict', () => {
  const m = Buffer.alloc(0x51ffc0), put = (a, h) => Buffer.from(h, 'hex').copy(m, a - 0x6f181420);
  put(L.ICON.op, L.ICON.opStock); put(L.ICON.bits, L.ICON.bitsStock);
  assert.deepEqual(L.iconPaths(m), { op: false, bits: false });
  put(L.ICON.op, '0028346f'); assert.deepEqual(L.iconPaths(m), { op: true, bits: false });
  const ok = (r) => L.batteryOnChecks({ stop: 'labtime', asked: 3, icon: [0, 0], ...r })[0][1];
  assert.deepEqual([ok({}), ok({ icon: [0, 5] }), ok({ asked: 0 }), ok({ stop: 'fault' })], [true, false, false, false]);
});
test('Japanese film names are a note, never a verdict', () => {
  assert.match(L.japaneseNote({ 0: [L.MARKER], 70: ['fault'] }), /^KNOWN .*1 of 2 codes wrong, first 70/);
  assert.match(L.japaneseNote({ 0: [L.MARKER], 70: [L.exifName(70)] }), /make it a gate/);
});
test('a failing child run is refused', async () => {
  const { child } = await import('../check_e070_live.mjs');
  assert.throws(() => child('x.BIN', true, () => ({ status: 1, stderr: 'boom' })), /failed \(1\): boom/);
  assert.deepEqual(child('x.BIN', false, (_, a) => ({ status: 0, stdout: JSON.stringify(a.slice(1, 3)) })), ['--run', 'x.BIN']);
});

test('marks rows: stock empty, a marks build at the edge, faults', () => {
  const f = M.frame(); assert.deepEqual([f[4 * 239], f[4 * 240]], [M.DARK, M.BRIGHT]);
  const p = new Uint8Array(76800); assert.deepEqual(M.survey(p), { counts: {}, lo: 320, hi: -1 });
  p[320 + 7] = 4; p[640 + 9] = 5; assert.deepEqual(M.survey(p), { counts: { 4: 1, 5: 1 }, lo: 7, hi: 9 });
  const m = Buffer.alloc(0x51ffc0, 0xff); assert.equal(M.hasMarks(m), false); m[0x6f354600 - 0x6f181420] = 0; assert.equal(M.hasMarks(m), true);
  const r = (o) => ({ mode: 'peak', passes: 3, samples: 9, changed: 0, why: 'limit', beside: true, counts: { 4: 240, 5: 40 }, lo: 159, hi: 161, ...o });
  const ok = (o, draws = true) => M.marksChecks(r(o), draws).every(([, k]) => k), none = { counts: {}, lo: 320, hi: -1 };
  assert.deepEqual([ok({}), ok({}, false), ok(none, false), ok(none), ok({ mode: 'off' }), ok({ mode: 'off', ...none })], [true, false, true, false, false, true]);
  assert.deepEqual([ok({ lo: 20 }), ok({ hi: 300 }), ok({ counts: { 4: 240, 2: 1 } }), ok({ changed: 1 }), ok({ beside: false }), ok({ passes: 1 }), ok({ why: 'fault' })], Array(7).fill(false));
  const z = { mode: 'zebra', counts: { 6: 9000 }, lo: 160, hi: 319 };
  assert.deepEqual([ok(z), ok({ ...z, lo: 100 }), ok({ ...z, counts: { 4: 9000 } })], [true, false, false]);
});

// --- emulator controls
const stockFile = join(root, 'firmware/OLY_E_070_1302_0000_0000.BIN');
const tmp = INTEGRATION ? mkdtempSync(join(root, 'build/e070-live-test-')) : null;
after(() => { if (tmp) rmSync(tmp, { recursive: true, force: true }); });
const run = (bin, mode = '--run', extra = []) => {
  const r = spawnSync(process.execPath, [join(root, 'emulator/check_e070_live.mjs'), mode, bin, '--ms', '1500', ...extra], { encoding: 'utf8', maxBuffer: 64 << 20 });
  assert.equal(r.status, 0, r.stderr);
  return JSON.parse(r.stdout);
};
const BASE = 0x6f181420;
const brokenFile = (name, edits, from = stockFile) => {
  let b = readFileSync(from);
  for (const [addr, bytes] of edits) b = patch(b, 0, addr - BASE, bytes);
  const f = join(tmp, `${name}.BIN`); writeFileSync(f, b); return f;
};
const failed = (rows) => rows.filter(([, ok]) => !ok).map(([n]) => n);

test('emulator: stock passes every row, as control and as candidate', { skip: !INTEGRATION }, async () => {
  const { rows } = await import('../check_e070_live.mjs');
  const ctl = { ...run(stockFile, '--run', ['--trampoline']), tag: 'stock' }, cand = { ...run(stockFile), tag: 'candidate' };
  assert.deepEqual(failed([...rows(ctl, null), ...rows(cand, ctl)]), []);
  globalThis.control = ctl;
});

// [name, edits, a word the failing row's name holds]
const BROKEN = [
  ['wait-frame', [[0x6f55a01d, [0xdf, 0x00, 0x08]]], 'start'],
  ['through-29999', [[0x6f55a126, [0x2c, 0x2f, 0x75]]], 'through start'],
  ['icon-76', [[0x6f3a6741, [0xa5, 0x4c]]], 'live-view battery icon'],
  ['palette-orange', [[0x6f557e42, [0x80, 0x4c]]], 'palette'],
  ['not-loaded', [[0x6f4f0000, [0x00]]], 'loaded by the camera'],
];
for (const [name, edits, word] of BROKEN) test(`emulator: broken image ${name} fails "${word}"`, { skip: !INTEGRATION }, async () => {
  const { rows } = await import('../check_e070_live.mjs');
  const f = failed(rows({ ...run(brokenFile(name, edits)), tag: 'candidate' }, globalThis.control));
  assert.ok(f.some((n) => n.includes(word)), `${name}: ${f.join('; ') || 'nothing failed'}`);
});

const film = join(root, 'build/ep2-specs/film.BIN'), exifBin = join(root, 'build/ep2-specs/exif.BIN');
test('emulator: the film build loads the look files; with its hook back to stock it does not', { skip: !INTEGRATION || !existsSync(film) }, () => {
  assert.deepEqual(failed(run(film, '--looks').rows), []);
  const f = failed(run(brokenFile('film-nohook', [[0x6f559ff4, Buffer.from(L.LV_ENTRY, 'hex')]], film), '--looks').rows);
  assert.ok(f.some((n) => n.includes('loader body')), f.join('; '));
});
test('emulator: the EXIF build names the looks; with the code offset by one it fails', { skip: !INTEGRATION || !existsSync(exifBin) }, async () => {
  const { rows } = await import('../check_e070_live.mjs');
  assert.deepEqual(failed(rows({ ...run(exifBin), tag: 'candidate' }, globalThis.control)), []);
  assert.match(run(exifBin, '--japanese').note, /^KNOWN .*codes wrong.*#178, not a gate/);
  const f = failed(rows({ ...run(brokenFile('exif-off', [[0x6f33dd06, [0x2a, 0xba]]], exifBin)), tag: 'candidate' }, globalThis.control));
  assert.ok(f.some((n) => n.includes('EXIF')), f.join('; '));
});

// hides the icon always: op entry 1 -> `clr d0; rets`, the icon bits get 255. With the row ON that is right; with it OFF the icon is missing
const HIDE_OP = [[L.ICON.op, [0x00, 0x28, 0x34, 0x6f]], [0x6f342800, [0x00, 0xf0, 0xfc]]], HIDE_BITS = [[L.ICON.bits, [0x2c, 0xff, 0x00, 0xcb, 0xcb]]];
test('emulator: battery icon: hiding both paths clears both planes, but is refused with the row OFF or never read; one path is refused', { skip: !INTEGRATION }, async () => {
  const { rows, hostRows } = await import('../check_e070_live.mjs');
  const both = brokenFile('icon-both', [...HIDE_OP, ...HIDE_BITS]), one = brokenFile('icon-bits', HIDE_BITS), stock = unpack(readFileSync(stockFile)).blocks[0];
  const batt = (f) => iconRow(L.iconPaths(unpack(readFileSync(f)).blocks[0]));
  assert.deepEqual([batt(both), batt(one)], ['true/true', 'false/true']);
  assert.ok(failed(rows({ ...run(both), tag: 'candidate' }, globalThis.control)).some((n) => n.includes('battery icon is drawn')));
  assert.ok(failed(hostRows(unpack(readFileSync(one)).blocks[0], stock)).some((n) => n.includes('battery icon')));
  const [[, ok, detail]] = run(both, '--battery').rows;
  assert.deepEqual([ok, detail], [false, 'row read 0 times, pixels 0 / 0']);
  assert.match(run(stockFile, '--battery').rows[0][2], /pixels [1-9]\d* \/ [1-9]/);
});
const iconRow = ({ op, bits }) => `${op}/${bits}`;

test('emulator: the command: usage, a passing build with its known note, a refused one', { skip: !INTEGRATION || !existsSync(exifBin) }, () => {
  const cli = (...a) => spawnSync(process.execPath, [join(root, 'emulator/check_e070_live.mjs'), ...a], { encoding: 'utf8', maxBuffer: 64 << 20 });
  assert.equal(cli().status, 2);
  const json = join(tmp, 'out.json'), good = cli(exifBin, '--json', json);
  assert.equal(good.status, 0, good.stdout.split('\n').filter((l) => l.startsWith('FAIL')).join('\n') + good.stderr);
  assert.match(good.stdout, /KNOWN .*Japanese/); assert.ok(JSON.parse(readFileSync(json)).candidate.obs);
  const bad = cli(brokenFile('icon-both-cli', [...HIDE_OP, ...HIDE_BITS]));
  assert.equal(bad.status, 1); assert.match(bad.stdout, /FAIL {2}candidate: battery icon: with BATTERY % ON/);
});

// a hook that replays the site correctly but also writes one plane pixel each pass: every row of the start passes, the marks rows must not
test('emulator: stock keeps the plane empty; a hook that writes one pixel of it is refused', { skip: !INTEGRATION }, () => {
  const code = [0x80, 0x04, 0xfc, 0x82, 0x10, 0x04, 0xdf, 0xae, ...Buffer.from(L.LV_ENTRY, 'hex')];
  code.push(...L.jmpBytes(0x6f342800 + code.length, L.A.lvBack));
  const f = brokenFile('pixel', [[L.A.lvWait, [...L.jmpBytes(L.A.lvWait, 0x6f342800), 0xcb, 0xcb, 0xcb, 0xcb]], [0x6f342800, code]]);
  assert.ok(M.marksChecks(run(stockFile, '--marks-peak'), false).every(([, ok]) => ok));
  const r = run(f, '--marks-peak');
  assert.deepEqual([r.counts, r.lo], [{ 4: 1 }, 16]);
  assert.ok(M.marksChecks(r, false).some(([, ok]) => !ok)); assert.ok(M.marksChecks(r, true).some(([, ok]) => !ok));
});
