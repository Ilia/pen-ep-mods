// Host tests of textlang.mjs on a fake core (no emulator): the record rules, the verdicts and both harnesses' failure paths.
//   node --test emulator/ep1/textlang.test.mjs
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { BACK, BY_PICTURE, CODE, DEFAULT, FIELD, LABEL, TABLE, TEXT_OF, boxOf, callStub, changed, checkCall, faultText,
  field, hex, liveRecord, records, screenCases, screenName, stubCases, stubField, wantBox } from './textlang.mjs';

class Fault { constructor(code, addr) { this.code = code; this.addr = addr >>> 0; } }

// guest memory: mapped spans only (others fault 2), misaligned 16/32-bit loads fault 3
function fakeMem(spans = [[0x60000000, 0x400000], [0xaee20000, 0x20000], [0xae630000, 0x100000], [0xafe80000, 0x20000], [0x6f190000, 0x540000]]) {
  const store = new Map();
  const ok = a => spans.some(([b, n]) => a >>> 0 >= b && a >>> 0 < b + n);
  const ld8 = a => { if (!ok(a)) throw new Fault(2, a); return store.get(a >>> 0) ?? 0; };
  const st8 = (a, v) => { if (!ok(a)) throw new Fault(2, a); store.set(a >>> 0, v & 255); };
  const al = (a, n) => { if (a % n) throw new Fault(3, a); };
  return {
    ld8, st8,
    ld16: a => (al(a, 2), ld8(a) | ld8(a + 1) << 8), st16: (a, v) => (al(a, 2), st8(a, v), st8(a + 1, v >> 8)),
    ld32: a => (al(a, 4), (ld8(a) | ld8(a + 1) << 8 | ld8(a + 2) << 16 | ld8(a + 3) << 24)),
    st32: (a, v) => { al(a, 4); for (let i = 0; i < 4; i++) st8(a + i, v >> 8 * i); },
    dbgRead: (a, n) => Uint8Array.from({length:n}, (_, i) => ld8(a + i)),
    dbgWrite: (a, b) => b.forEach((v, i) => st8(a + i, v)),
  };
}

function record(mem, at, text, entryOf) {
  mem.st16(at, text.length); mem.st16(at + 2, 1);
  [...text].forEach((c, i) => mem.st16(at + 4 + 2 * i, c.charCodeAt(0)));
  if (entryOf !== undefined) mem.st32(TABLE + 16 * entryOf, at);
}

// a core whose run() is `body(core)`: it returns the run code, sets S.fault on a fault
function fakeCore(mem, body) {
  const cpu = {R:new Int32Array(16), D0:0, A0:4, SP:8, PC:9, S:{fault:null, limit:0},
    resetCpu(l) { this.R.fill(0); this.S.fault = null; this.S.limit = l; }, setFetchGuard() {}};
  const it = {RUN_BP:1, RUN_FAULT:2, RUN_LIMIT:3, bps:[], probes:null,
    setBreakpoints(l) { this.bps = l; }, setProbes(l, f) { this.probes = f && l; this.fn = f; }, resetInterp() {},
    run() { try { return body(core); } catch (e) { if (e instanceof Fault) { cpu.S.fault = e; return 2; } throw e; } }};
  const core = {mem, cpu, it};
  return core;
}

// the stub's rule in JS, through the fake memory (faults as the halfword loads do)
function stubBody({mem, cpu}) {
  const {R} = cpu, ctx = R[4] >>> 0, code = mem.ld16(ctx + CODE);
  const k = code >= 78 && code <= 83 ? code - 9 : code, text = TEXT_OF[k];
  if (text !== undefined) {
    const rec = mem.ld32(mem.ld32(TABLE + 16 * text) >>> 0 === 0 ? TABLE : TABLE + 16 * text) >>> 0, n = mem.ld16(rec);
    if (n >= 1 && n <= 31) {
      const s = Array.from({length:n}, (_, i) => mem.ld16(rec + 4 + 2 * i)).map(c => c >= 0x20 && c <= 0x7e ? c : 0x3f);
      mem.dbgWrite(ctx + FIELD, field(String.fromCharCode(...s)));
    }
  }
  R[0] = 0x4949; R[9] = BACK;
  return 1;
}

test('faultText names om-emu faults and other errors', () => {
  assert.equal(faultText(new Fault(3, 0x13)), 'fault 3 at 0x00000013');
  assert.equal(faultText(Error('x')), 'x');
  assert.equal(faultText(null), null);
  assert.equal(hex(-1), '0xffffffff');
});

test('liveRecord: a record, its length limits, misaligned and unmapped pointers, byte reads', () => {
  const mem = fakeMem();
  record(mem, 0xafe8b9bc, 'PRO-MIST', 58);
  assert.deepEqual(liveRecord(mem, 58).chars.length, 8);
  mem.st32(TABLE + 16 * 59, 0xafe8b001);                      // odd: the stub's halfword load faults, bytes do not
  assert.match(liveRecord(mem, 59).fault, /fault 3/);
  assert.equal(liveRecord(mem, 59, true).n, 0);
  mem.st32(TABLE + 16 * 60, 0x76777f52);
  assert.match(liveRecord(mem, 60).fault, /fault 2 at 0x76777f52/);
  mem.st16(0xafe8c000, 40); mem.st32(TABLE + 16 * 61, 0xafe8c000);
  assert.deepEqual(liveRecord(mem, 61).chars, []);
  mem.st16(0xafe9fffc, 5); mem.st32(TABLE + 16 * 62, 0xafe9fffc);   // n fits, the characters run off the map
  assert.match(liveRecord(mem, 62).fault, /fault 2/);
});

test('stubField and screenName follow desc.s and film.c', () => {
  assert.equal(stubField({fault:'x'}), null);
  assert.equal(screenName({fault:'x'}), null);
  for (const n of [0, 32, undefined]) {
    assert.ok(stubField({n, chars:[]}).equals(field(DEFAULT)));
    assert.equal(screenName({n, chars:[]}), '');
  }
  const chars = [...'Ab&\u00e9~ '].map(c => c.charCodeAt(0)).concat(0x1f);
  assert.equal(stubField({n:chars.length, chars}).toString('latin1'), 'Ab&?~ ?'.padEnd(31) + '\0');
  assert.equal(screenName({n:chars.length, chars}), 'AB+?~ ?');
  assert.equal(screenName({n:20, chars:Array(20).fill(0x41)}).length, 16);
  assert.equal(field('X').length, 32);
});

test('changed lists the byte runs that differ, to the end', () => {
  assert.deepEqual(changed(Buffer.from('abcdef'), Buffer.from('aXYdeZ')), [[1, 3], [5, 6]]);
  assert.deepEqual(changed(Buffer.from('ab'), Buffer.from('ab')), []);
});

test('checkCall rejects a fault, a wrong return, a stray write, the convention and a wrong field', () => {
  const good = {rc:'bp', pc:BACK, writes:[[FIELD, FIELD + 8]], convention:true, field:field('PRO-MIST')};
  checkCall(good, field('PRO-MIST'));
  assert.throws(() => checkCall({...good, rc:'fault'}, field('PRO-MIST')), /did not return/);
  assert.throws(() => checkCall({...good, pc:1}, field('PRO-MIST')), /returned to/);
  assert.throws(() => checkCall({...good, writes:[[FIELD - 1, FIELD]]}, field('PRO-MIST')), /outside/);
  assert.throws(() => checkCall({...good, writes:[[FIELD + 30, FIELD + 33]]}, field('PRO-MIST')), /outside/);
  assert.throws(() => checkCall({...good, convention:false}, field('PRO-MIST')), /convention/);
  assert.throws(() => checkCall(good, null), /faults/);
  assert.throws(() => checkCall(good, field('LEICA M')), /rule gives/);
});

test('callStub and stubCases: English passes, a bad entry fails, a stray write and a limit are caught', () => {
  const mem = fakeMem();
  for (const [code, text] of Object.entries(TEXT_OF)) record(mem, 0xafe8b000 + 0x40 * text, 'LOOK' + code, text);
  const pass = stubCases(fakeCore(mem, stubBody), 0x60200000);
  assert.deepEqual(pass.failures, []);
  assert.equal(pass.rows.length, 22);
  assert.equal(pass.rows.find(r => r.code === 78).field, 'LOOK69');
  assert.equal(pass.rows.find(r => r.code === 3).field, DEFAULT);
  mem.st32(TABLE + 16 * 61, 0x30000000);                                       // code 70 (and 79): an unmapped record
  const bad = stubCases(fakeCore(mem, stubBody), 0x60200000);
  assert.deepEqual(bad.failures.map(f => f.split(':')[0]), ['code 70', 'code 79']);
  assert.equal(bad.rows.find(r => r.code === 70).rc, 'fault');
  const stray = callStub(fakeCore(mem, c => { c.mem.st8(c.cpu.R[4] + FIELD + 32, 1); return stubBody(c); }), 69, 0x60200000);
  assert.throws(() => checkCall(stray, field('LOOK69')), /outside/);
  assert.equal(callStub(fakeCore(mem, () => 3), 69, 0x60200000).rc, 'limit');
  assert.equal(callStub(fakeCore(mem, () => 7), 69, 0x60200000).rc, '7');
});

test('records reports both readers for the six looks', () => {
  const mem = fakeMem();
  for (const text of Object.values(TEXT_OF)) record(mem, 0xafe8b000 + 0x40 * text, 'ORANGE & TEAL', text);
  mem.st32(TABLE + 16 * 63, 0xff515cff);
  const r = records(mem);
  assert.equal(r.length, 6);
  assert.deepEqual([r[0].exif, r[0].screen], ['ORANGE & TEAL', 'ORANGE + TEAL']);
  assert.deepEqual([r[5].exif, r[5].screen, r[5].utf16], [null, null, undefined]);
});

test('boxOf and wantBox: two clear columns, then the text', () => {
  const marks = new Uint8Array(76800); marks[(LABEL.y + 1) * 320 + LABEL.x + 3] = 1;
  const box = boxOf(marks, LABEL);
  assert.equal(box[LABEL.w + 3], 1);
  assert.ok(wantBox(() => assert.fail(), '').every(v => v === 0));
  const want = wantBox((t, font, adv, w, h) => { const o = new Uint8Array(w * h); o[w + 1] = 1; return o; }, 'X');
  assert.ok(Buffer.from(want).equals(Buffer.from(box)));
});

// the live-view hook as a fake: draws the name film.c would draw, with knobs for each failure the harness must catch
function hookBody(draw, how = {}) {
  return ({mem, cpu, it}) => {
    const {R} = cpu;
    R[0] = 0xc011; it.fn(0x6f1c0401); const mode = R[0];
    R[0] = 0x9481; it.fn(0x6f1c0401); const look = R[0];
    R[0] = 0x85d4; R[1] = 4930; it.fn(0x6f1c0401);
    it.fn(0x6f520f17);
    const code = mode === 3 ? BY_PICTURE[look - 7] : mode;
    if (how.fault?.(code)) throw new Fault(2, 0x76777f52);
    const name = screenName(liveRecord(mem, TEXT_OF[code], true));
    mem.dbgWrite(0xaee20000, new Uint8Array(76800));
    if (name) {
      const box = wantBox(draw, how.wrong ? name + 'X' : name);
      for (let y = 0; y < LABEL.h; y++) mem.dbgWrite(0xaee20000 + (LABEL.y + y) * 320 + LABEL.x, box.subarray(y * LABEL.w, (y + 1) * LABEL.w));
    }
    if (how.past) mem.st8(0xaee20000 + 76800, 0);
    if (how.regs) R[2] = 0;
    R[9] = 0x6f52fb57;
    return 1;
  };
}

test('screenCases: names drawn, no name, and each failure the harness must catch', () => {
  const draw = (t, font, adv, w, h) => { const o = new Uint8Array(w * h); [...t].forEach((c, i) => { o[i] = c.charCodeAt(0) & 7 || 1; }); return o; };
  const mem = fakeMem();
  for (const [code, text] of Object.entries(TEXT_OF)) record(mem, 0xafe8b000 + 0x40 * text, 'LOOK' + code, text);
  mem.st16(0xafe8b000 + 0x40 * 59, 0);                                        // code 73: n 0, no name
  const ok = screenCases(fakeCore(mem, hookBody(draw)), draw, 0x60380000);
  assert.deepEqual(ok.failures, []);
  assert.equal(ok.rows.length, 12);
  assert.deepEqual(ok.rows.filter(r => r.name === '').map(r => [r.mode, r.look]), [[73, 1], [3, 12]]);
  assert.equal(ok.plane.length, 76800);
  const fails = how => screenCases(fakeCore(mem, hookBody(draw, how)), draw, 0x60380000).failures;
  assert.match(fails({fault:c => c === 70}).join(), /mode 70 look 1: hook .*fault 2/);
  assert.equal(fails({wrong:true}).length, 10);
  assert.equal(fails({past:true}).length, 12);
  assert.match(fails({regs:true})[0], /changed/);
  mem.st32(TABLE + 16 * 61, 0x30000000);                                       // the record faults even when the hook does not
  assert.deepEqual(fails({}).filter(f => /record faults/.test(f)).length, 2);
  assert.throws(() => screenCases(fakeCore(mem, c => { c.cpu.R[0] = 0x1234; c.it.fn(0x6f1c0401); return 1; }), draw, 0x60380000), /setting 4660/);
  const svc = fakeCore(mem, c => { c.it.fn(0x6f52f2c5); c.it.fn(0x6f1b300c); c.it.fn(0x6f5220cb); c.it.fn(0x6f5342ad); c.cpu.R[9] = 0x6f52fb57; return 1; });
  assert.equal(screenCases(svc, draw, 0x60380000).rows.length, 12);
});
