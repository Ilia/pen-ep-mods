// #175 tests. The pure parts run without om-emu or camera files:
//   build/node/bin/node --test emulator/check_e085_lv.test.mjs
// The negative controls (stock passes, every deliberately broken image fails the check it targets) run the emulator:
//   E085_LV_INTEGRATION=1 .pen-heavy-tools/heavy.sh build/node/bin/node --test --test-concurrency=1 emulator/check_e085_lv.test.mjs
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import test from 'node:test';
import { A, BASE, LV_ENTRY, CALL, CELL_COMPARED, TAGS, IDS, BATT_CASES, stockBattState, callBytes, jmpBytes, coreStatus, runStart, startupChecks, probes, probeChecks, verdict } from './e085/lv.mjs';
import { rows } from './check_e085_lv.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

test('stock battery state follows the disassembled thresholds', () => {
  const table = BATT_CASES.map(([c, l]) => stockBattState(c, l));
  // classes 0x100, 0x200, 0x400, 0x300, 0 x levels 100, 76, 75, 51, 50, 2, 1, 0
  const on = [1, 1, 2, 2, 3, 3, 4, 4], off = [0, 0, 0, 0, 0, 0, 0, 0];
  assert.deepEqual(table, [...off, ...on, ...on, ...on, ...off]);
  assert.equal(stockBattState(0x200, 76), 1);
  assert.equal(stockBattState(0x200, 51), 2);
  assert.equal(stockBattState(0x200, 2), 3);
  assert.equal(stockBattState(0x200, 0x164), 1);        // only the low byte (extbu d0)
  assert.equal(stockBattState(0x800, 1), 0);
});

test('direct battery probes use the guest, then restore the supply before the next poll', () => {
  const cpu = { R: new Int32Array(32), SP: 8, PC: 9, PSW: 10 };
  const cells = new Map([[A.battClass, 0x100], [A.battLevel, 75], [A.movTimeout, 1000]]);
  const hooks = new Map(), reads = [];
  let target;
  const e = {
    m: { cores: { state: () => ({ parked: null }), problem: () => null } }, denied: [],
    hooks, hook: (pc, name, fn) => hooks.set(pc, { name, fn }), unhook: pc => hooks.delete(pc),
    r8: () => 0, r16: a => cells.get(a), r32: a => cells.get(a) ?? 0,
    w16: (a, v) => cells.set(a, v), w32: (a, v) => cells.set(a, v),
    wr(at, bytes) { target = at + Buffer.from(bytes).readInt32LE(1); },
    run({ maxInsns }) {
      if (target === A.battCheck) {
        reads.push([cpu.R[0], cpu.R[1], hooks.has(target), maxInsns]);
        cells.set(A.battClass, 0x200);
        cells.set(A.battLevel, 1);
        cpu.R[0] = 512;
      }
      return { why: 'hook:probe-done' };
    },
  };
  e.hook(A.battCheck, 'power supply', () => 0x100);
  const p = probes({ e, cpu });
  // The longer settings report allowance must not extend ordinary probes.
  assert.deepEqual(reads, [[700, 1, false, 2_000_000], [700, 0, false, 2_000_000]]);
  assert.ok(p.restored);
  assert.deepEqual([e.r16(A.battClass), e.r16(A.battLevel), e.r32(A.movTimeout)], [0x100, 75, 1000]);
  assert.equal(hooks.get(A.battCheck)?.fn?.(), 0x100);
});

test('call and jmp encodings', () => {
  // the E-P1 widgets replay's stub: `call 0x6F37CFD2,[],4` from 0x603F0000 (emulator/ep1/widgets.mjs mark())
  assert.deepEqual(callBytes(0x603f0000, 0x6f37cfd2, 0x00, 4), [0xdd, 0xd2, 0xcf, 0xf8, 0x0e, 0x00, 0x04]);
  // the stock call at 0x6E89AD7C is cd-form; the same target from there in dd form
  assert.deepEqual(callBytes(A.lvWaitCall, A.lvWait, ...CALL.lvWait), [0xdd, 0xeb, 0x01, 0x00, 0x00, 0x00, 0x0c]);
  assert.deepEqual(jmpBytes(0x00030109, A.lvBack), [0xdc, 0x67, 0xae, 0x86, 0x6e]);
  assert.deepEqual(jmpBytes(A.lvWait, 0x00030100).slice(1).reverse().map((x) => x.toString(16).padStart(2, '0')).join(''), ((0x00030100 - A.lvWait) >>> 0).toString(16).padStart(8, '0'));
  assert.equal(LV_ENTRY.length, 18);
  assert.equal(A.lvBack - A.lvWait, 9);
  assert.ok(A.lvWait > BASE && A.lvWait < BASE + 0xD7FFC0);
});

const good = () => ({
  frames: { requests: 1, replies: 1, starts: 1 }, frameAgeMs: 100,
  stop: 'labtime', cpu1Ran: true, cpu1Parked: false, cpu1Problem: false, usr13: true, prompt: true, firmup: false, liveStart: true, liveFaked: false, completed: true, shooting: true, frameWakes: 100,
  throughStartMs: 271, timeoutAfter: 1000, waitEntries: [20.7, 300, 1300, 2300, 3300, 4300], backHits: 6,
  waitReturns: [1, 2, 3, 4].map((ms) => ({ ms, ok: true })), frameCmds: 815, eventTimes: Array.from({ length: 20 }, (_, i) => 300 + i),
  battModel: 4, getterCalls: 5000, infoCalls: 2000, osdRuns: 24, osdBitmaps: 1, denied: 0, errors: [0x2a001001], trampHits: 6,
});

test('startup rejects recovered restarts and a stalled MOV loop even with enough early frames', () => {
  const cpu = { R: new Int32Array(16), SP: 8 };
  function observe(requests, replies, starts, last) {
    const hooks = new Map();
    let now = 0;
    const e = {
      hook: (at, _, fn) => hooks.set(at, fn), labMs: () => now,
      m: { cores: { state: () => ({ started: true, insns: 1 }), problem: () => null } },
      console: '', osd: {}, evLog: [], denied: [], errLog: [], takeLog: ['queue 113 cmd 19 '],
      r8: a => a === 0x607147a8 ? 2 : 3, r32: () => 1,
      run({ maxInsns, maxLabMs, maxMs, clock }) {
        assert.deepEqual([maxInsns, maxLabMs, maxMs], [1250020000, 5000, 120000]);
        assert.ok(Number.isFinite(clock()));
        for (now = 1; now <= 100; now++) {
          cpu.R[0] = 1;
          hooks.get(A.lvWaitRet)();
        }
        now = last;
        hooks.get(A.lvWaitRet)();
        // A late non-frame return must not rescue a stalled stream.
        now = 5000;
        cpu.R[0] = 2;
        hooks.get(A.lvWaitRet)();
        return { why: 'labtime' };
      },
    };
    return runStart({ e, cpu, ms: 5000, frames: { commands: 813, requests, replies, starts } });
  }
  const ok = observe(1, 1, 1, 4900);
  assert.deepEqual([ok.stop, ok.frameWakes, ok.frameAgeMs], ['labtime', 101, 100], ok.message);
  for (const i of [1, 6]) assert.equal(startupChecks(ok)[i][1], true);
  for (const counts of [[2, 2, 2], [2, 1, 1], [1, 2, 1], [1, 1, 2], [0, 1, 1], [1, 0, 1], [1, 1, 0]]) {
    assert.equal(startupChecks(observe(...counts, 4999))[1][1], false);
  }
  assert.equal(startupChecks(observe(1, 1, 1, 4899.9))[6][1], false);
});

test('live start requires actual CPU 1 execution and permits normal idle', () => {
  for (const [started, insns, parked, fault, ok] of [
    [true, 1, null, null, true], [false, 1, null, null, false], [true, 0, null, null, false],
    [true, 1, 'fault', null, false], [true, 1, null, new Error(), false],
  ]) {
    const cores = { state: () => ({ started, insns, parked, halted: true }), problem: () => fault };
    assert.equal(startupChecks({ ...good(), ...coreStatus(cores) })[0][1], ok);
  }
});

test('start-up: a good run passes every row, each fault fails its own row', () => {
  assert.ok(startupChecks(good()).every(([, ok]) => ok));
  const breaks = [
    [{ completed: false }, 1], [{ shooting: false }, 1], [{ frameWakes: 99 }, 6],
    [{ cpu1Ran: false }, 0], [{ cpu1Problem: true }, 0],
    [{ stop: 'fault' }, 0], [{ cpu1Parked: true }, 0], [{ usr13: false }, 0], [{ prompt: false }, 0], [{ firmup: true }, 0],
    [{ liveStart: false }, 1], [{ liveFaked: true }, 1], [{ throughStartMs: undefined }, [2, 3, 7]], [{ timeoutAfter: 999 }, 2],
    [{ waitEntries: [20.7, 300, 1300, 2300, 3300], backHits: 5 }, 3], [{ waitReturns: [1, 2, 3].map((ms) => ({ ms, ok: true })) }, 4],
    [{ waitReturns: [1, 2, 3, 4].map((ms) => ({ ms, ok: ms !== 3 })) }, 4], [{ waitReturns: [] }, 4], [{ backHits: 5 }, 5],
    [{ waitEntries: [], backHits: 0 }, [3, 5]], [{ frameCmds: 99 }, 6], [{ eventTimes: [1, 2, 3] }, 7], [{ battModel: 0 }, 8],
    [{ getterCalls: 1000 }, 9], [{ infoCalls: 10 }, 9], [{ osdRuns: 0 }, 10], [{ osdBitmaps: 0 }, 10], [{ denied: 1 }, 11],
    [{ errors: [0x2a001001, 0x12010002] }, 11],
  ];
  for (const [change, row] of breaks) {
    const r = startupChecks({ ...good(), ...change }), want = [row].flat();
    assert.deepEqual(r.flatMap(([, ok], i) => (ok ? [] : [i])), want, Object.keys(change).join());
  }
  // events before the through start do not count as live polling
  assert.equal(startupChecks({ ...good(), eventTimes: Array.from({ length: 20 }, (_, i) => i) })[7][1], false);
  assert.equal(startupChecks({ ...good(), waitEntries: [1, 2, 3, 4, 5, 300], backHits: 6 })[3][1], false);
});

const probe = () => ({
  tags: Object.fromEntries(TAGS.map((t, i) => [t, i])), ids: Object.fromEntries(IDS.map(([id, tag]) => [id, TAGS.indexOf(tag)])),
  batt: BATT_CASES.map(([c, l]) => [c, l, stockBattState(c, l)]), wait: { ok: true, d0: 0 }, restored: true,
  check: { 1: { ok: true, d0: 0x200 }, 0: { ok: true, d0: 0x200 } },
  cells: { ...Object.fromEntries(CELL_COMPARED.map((k, i) => [k, i])), img3: 5, mf: 0 },
});

test('direct calls: equal to the control passes; any difference fails its row', () => {
  const ok = probeChecks(probe(), probe());
  assert.ok(ok.every(([, v]) => v));
  assert.equal(ok.length, TAGS.length + IDS.length + 3 + 2 + CELL_COMPARED.length + 1);
  assert.ok(probeChecks(probe(), null).every(([, v]) => v), 'the control itself');
  const fails = (p, c = probe()) => probeChecks(p, c).filter(([, v]) => !v).map(([n]) => n);
  const t = probe(); t.tags[0x3151] = 9; assert.deepEqual(fails(t), ['getter tag 0x3151 = 9', 'info id 425 = getter tag 0x3151']);
  const i = probe(); i.ids[392] = 7; assert.deepEqual(fails(i), ['info id 392 = getter tag 0x3081']);
  const b = probe(); b.batt[10][2] = 1; assert.equal(fails(b).length, 1);
  const short = probe(); short.batt.pop(); assert.equal(fails(short).length, 1);
  const duplicate = probe(); duplicate.batt[1] = duplicate.batt[0]; assert.equal(fails(duplicate).length, 1);
  const missing = probe(); delete missing.check[0]; delete missing.tags[0x30d1]; assert.equal(fails(missing).length, 2);
  const fault = probe(); fault.tags[0x30d1] = 'fault'; assert.equal(fails(fault, null).length, 1);
  const w = probe(); w.wait = { ok: false, d0: 0 }; assert.equal(fails(w).length, 1);
  const w2 = probe(); w2.wait = { ok: true, d0: 4 }; assert.equal(fails(w2).length, 1);
  const r = probe(); r.restored = false; assert.deepEqual(fails(r), ['cells restored after the calls']);
  const c = probe(); c.check[0] = { ok: true, d0: 0x100 }; assert.deepEqual(fails(c), ['battery check (raw 700, mode 0) returns 256']);
  const c2 = probe(); c2.check[1] = { ok: false, d0: 0x200 }; assert.equal(fails(c2, null).length, 1);
  const g = probe(); g.cells.guiState = 9; assert.deepEqual(fails(g), ['context guiState = 9']);
  const g2 = probe(); g2.cells.img3 = 77; assert.deepEqual(fails(g2), [], 'img3 is not compared');
  const g3 = probe(); g3.cells.mf = 1; assert.deepEqual(fails(g3), ['take_focus +5 (MF) = 1']);
  const g4 = probe(); delete g4.cells.mf; delete g4.cells.gate; assert.equal(fails(g4, null).length, 2);
});

test('verdict and rows', () => {
  assert.deepEqual(verdict([['a', true, ''], ['b', false, 'x']]), { lines: ['PASS  a', 'FAIL  b  (x)'], ok: false });
  assert.equal(verdict([]).ok, false);
  const pages = [[1, 'a'], [3, 'b'], [2, 'c'], [4, 'd'], [9, 'e']];
  const run = { tag: 'stock', trampoline: true, idle: true, obs: good(), probes: probe(), pages };
  const rs = rows(run, null);
  assert.ok(rs.every(([, ok]) => ok));
  assert.equal(rs.length, 12 + 1 + 1 + TAGS.length + IDS.length + 3 + 2 + CELL_COMPARED.length + 2);
  assert.equal(rows({ ...run, obs: { ...good(), trampHits: 5 } }, null).filter(([, ok]) => !ok).length, 1);
  assert.equal(rows({ ...run, obs: { ...good(), trampHits: 0, waitEntries: [], backHits: 0 } }, null).filter(([, ok]) => !ok).length, 3);
  const candidate = { ...run, tag: 'candidate', trampoline: false };
  const cand = rows({ ...candidate, idle: false, probes: null, pages: undefined }, run);
  assert.equal(cand.length, 12 + 2);
  assert.deepEqual(cand.filter(([, ok]) => !ok).map(([n]) => n), ['candidate: idle stop for direct calls',
    'candidate: Image Aspect pages, both wraps and portrait EXIF']);
  const extended = [...pages, [5, 'f'], [6, 'g'], [8, 'h'], [7, 'i']];
  const valid = (pages, control = run) => verdict(rows({ ...candidate, pages }, control)).ok;
  assert.ok(valid(pages));
  assert.ok(valid(extended));
  assert.ok(!valid(extended, null));
  assert.ok(!valid(pages.slice(0, 4)));
  assert.ok(!valid(pages.with(4, [9, 'changed'])));
  assert.ok(!valid(extended.with(8, [7, 'a'])));
  assert.ok(!valid(extended.with(8, [9, 'i'])));
  const failed = rows({ ...candidate, pages: undefined, replayError: 'EXIF width' }, run);
  assert.deepEqual(failed.at(-1).slice(1), [false, 'EXIF width']);
});

// ---- the emulator: stock passes, each broken image fails the row it targets (emulator/e085/broken.py)
const runLab = (bin, trampoline) => {
  const r = spawnSync(process.execPath, [path.join(ROOT, 'emulator/check_e085_lv.mjs'), '--run', bin, ...(trampoline ? ['--trampoline'] : [])],
    { encoding: 'utf8', maxBuffer: 64 << 20, timeout: 3 * 3600 * 1000 });
  assert.equal(r.status, 0, r.stderr);
  return JSON.parse(r.stdout);
};
test('negative controls in the emulator', { skip: process.env.E085_LV_INTEGRATION !== '1' }, () => {
  const control = { ...runLab(path.join(ROOT, 'firmware/OLY_E_085_1600_0000_0000.BIN'), true), tag: 'stock' };
  assert.deepEqual(rows(control, null).filter(([, ok]) => !ok), [], 'stock control');
  const dir = mkdtempSync(path.join(ROOT, 'build', 'e085-broken-'));
  try {
    const made = spawnSync('python3', ['-I', path.join(ROOT, 'emulator/e085/broken.py'), dir], { encoding: 'utf8' });
    assert.equal(made.status, 0, made.stderr);
    const want = { 'battery-75': /GUI battery state/, 'id-425-tag': /info id 425/, 'wait-frame': /returns to the loop|start:|idle stop/,
      'through-1000': /through start/, 'portrait-wrap': /Image Aspect pages/ };
    for (const [name, re] of Object.entries(want)) {
      const cand = { ...runLab(path.join(dir, `${name}.BIN`), false), tag: 'candidate' };
      const failed = rows(cand, control).filter(([, ok]) => !ok).map(([n]) => n);
      console.log(name, 'fails:', failed.join(' | '));
      assert.ok(failed.some((n) => re.test(n)), `${name}: ${failed.join(' | ') || 'nothing failed'}`);
      if (name === 'portrait-wrap') {
        assert.equal(failed.length, 1);
        assert.match(cand.replayError, /Image Aspect wrap/);
      }
    }
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

const cli = (...a) => spawnSync(process.execPath, [path.join(ROOT, 'emulator/check_e085_lv.mjs'), ...a], { encoding: 'utf8', maxBuffer: 64 << 20, timeout: 3 * 3600 * 1000 });
test('the command without a candidate is a usage error', () => {
  const r = cli('--ms', '100');
  assert.equal(r.status, 2);
  assert.match(r.stderr, /usage: check_e085_lv.mjs CANDIDATE.BIN/);
});
test('the command on the stock file: every check of control and candidate passes, JSON written', { skip: process.env.E085_LV_INTEGRATION !== '1' }, () => {
  const dir = mkdtempSync(path.join(ROOT, 'build', 'e085-lv-json-'));
  try {
    const out = path.join(dir, 'lv.json');
    const r = cli(path.join(ROOT, 'firmware/OLY_E_085_1600_0000_0000.BIN'), '--json', out);
    assert.equal(r.status, 0, r.stdout.slice(-2000) + r.stderr);
    assert.match(r.stdout, /^(\d+)\/\1 passed/m);
    assert.doesNotMatch(r.stdout, /^FAIL/m);
    const j = JSON.parse(readFileSync(out, 'utf8'));
    assert.deepEqual([j.control.trampoline, j.candidate.trampoline, j.control.stock], [true, false, true]);
    // A broken renderer can affect both runs in the same way. These are
    // the full 720×480 RGB frames from stock, not just the 8-bit plane.
    assert.deepEqual(j.control.pages, [
      [1, 'c3d46995de74cecf47f9b97aba839655082722ef4a89a3a285d561305d7c7296'],
      [3, 'c93735432c910d8a1e0f48e5ebef1941a2f22aff8d32ebc381d079540e297c23'],
      [2, 'a0ccb40446480f3ba0788283930935f90af83780e09d0e469dca3cd57a708a3e'],
      [4, '7a36df4e45b7b1b8a9d27ffe797ee8639668419e07681e35d71cb6218017646b'],
      [9, '707e97d1abc0ac4a3be03ab4c8fc1b2f3cac868ed43f741d9ed1b446dceec605'],
    ]);
    assert.deepEqual(j.candidate.pages, j.control.pages);
  } finally { rmSync(dir, { recursive: true, force: true }); }
});
test('a failing child run is refused with its status', { skip: process.env.E085_LV_INTEGRATION !== '1' }, () => {
  const r = cli(path.join(ROOT, 'firmware/OLY_E_070_1302_0000_0000.BIN'));
  assert.equal(r.status, 1);
  assert.match(r.stderr, /run of .*OLY_E_070_1302_0000_0000.BIN failed/);
});
