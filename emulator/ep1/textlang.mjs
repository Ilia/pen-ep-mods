// #164 release check: the 2.7 code that reads the camera's text table at a fixed address, run in each camera language the lab
// can load through the camera's own loader (applicationProbe with `language`). Two readers (research_notes/E-P1 film name
// EXIF/README.md, sdk/features/film/film.c): the 2.6 film-name EXIF stub 0x6F33A000 (entered from the serialiser 0x6F567151,
// returns to 0x6F567156) and #17's film_name() on the live-view plane. Both read word 0 of entry 0xAFE8F234 + 16 * text
// (texts 58..63) as a record {u16 n, u16 1, n x UTF-16}. In English that is the English table; in another language the
// camera loads that language's pack over the same RAM (0xAFE5F100 on), so the same address holds whatever that pack has there.
// What this checks: no CPU fault, the stub returns to the serialiser with its calling convention, it writes only the 32 bytes
// of ImageDescription (ctx+1384) and exactly what its rule gives for the live record; and the live-view hook with FILM NAME ON
// returns cleanly, writes nothing past the plane and draws a name exactly when film_name()'s rule finds a record.
import assert from 'node:assert/strict';

export const TABLE = 0xafe8f234, BANK = 0xafe5f100;
export const DESC = 0x6f33a000, SERIAL = 0x6f567151, BACK = 0x6f567156, B0 = 0x6f191420;
// stub codes (69..74 ART codes, also Picture Mode 7..12 through the mode getter; 78..83 movie) -> text, desc.s / film.c
export const TEXT_OF = {69:58, 70:61, 71:60, 72:62, 73:59, 74:63};
export const CODES = [69, 70, 71, 72, 73, 74, 78, 79, 80, 81, 82, 83];
export const OTHER = [3, 4, 5, 6, 68, 75, 77, 84, 0, 0xffff];        // codes the stub must leave alone
const textOf = code => TEXT_OF[code >= 78 ? code - 9 : code];
export const FIELD = 1384, CODE = 28216, DEFAULT = 'OLYMPUS DIGITAL CAMERA';
export const field = text => Buffer.from(text.padEnd(31, ' ') + '\0', 'latin1');

// om-emu's Fault {code, addr}: 2 bus error (unmapped), 3 misaligned
export const faultText = f => f && f.addr !== undefined ? `fault ${f.code} at ${hex(f.addr)}` : f ? String(f.message ?? f) : null;

// a word of guest memory, or the fault it raises (a misaligned or unmapped read: what the stub's loads would hit)
function safe(read, a) {
  try { return {value:read(a)}; } catch (e) { return {fault:faultText(e)}; }
}

// The live record of one text: entry word, n, characters, or the fault a load raises. The stub reads halfwords (movhu: a
// misaligned record faults); film.c reads bytes (half(): RB | RB << 8), so `bytes` reads it as the screen code does.
export function liveRecord(mem, text, bytes = false) {
  const entry = TABLE + 16 * text, record = mem.ld32(entry) >>> 0;
  const ld16 = bytes ? a => mem.ld8(a) | mem.ld8(a + 1) << 8 : a => mem.ld16(a);
  const head = safe(ld16, record);
  if (head.fault) return {text, entry, record, fault:head.fault};
  const n = head.value, chars = [];
  if (n >= 1 && n <= 31) for (let i = 0; i < n; i++) {
    const c = safe(ld16, record + 4 + 2 * i);
    if (c.fault) return {text, entry, record, n, fault:c.fault};
    chars.push(c.value);
  }
  return {text, entry, record, n, chars};
}

// What the stub must leave in the 32 bytes for a live record: n 1..31 -> the characters (not printable ASCII -> '?'), spaces,
// NUL at 31; anything else -> the stock text untouched. null: the record faults, so no field is right.
export function stubField(rec) {
  if (rec.fault) return null;
  if (!(rec.n >= 1 && rec.n <= 31)) return field(DEFAULT);
  return field(String.fromCharCode(...rec.chars.map(c => c >= 0x20 && c <= 0x7e ? c : 0x3f)));
}

// What #17 draws for a live record (film.c film_name: at most `max` characters, '&' -> '+', a..z capitals, other non-ASCII
// '?'); '' = no name. null: the record faults.
export function screenName(rec, max = 16) {
  if (rec.fault) return null;
  if (!(rec.n >= 1 && rec.n <= 31)) return '';
  return String.fromCharCode(...rec.chars.slice(0, max).map(c =>
    c === 0x26 ? 0x2b : c >= 0x61 && c <= 0x7a ? c - 32 : c >= 0x20 && c < 0x7f ? c : 0x3f));
}

// Byte ranges where `after` differs from `before`, as [start, end) offsets
export function changed(before, after) {
  const out = [];
  for (let i = 0; i < before.length; i++) {
    if (before[i] === after[i]) continue;
    const start = i;
    while (i < before.length && before[i] !== after[i]) i++;
    out.push([start, i]);
  }
  return out;
}

// The verdict on one stub call: throws on a fault, a wrong return, a write outside the field, or a field its rule does not give
export function checkCall(call, want) {
  assert.equal(call.rc, 'bp', `stub did not return to the serialiser (${call.rc}, pc ${call.pc}, fault ${call.fault})`);
  assert.equal(call.pc, BACK, `stub returned to ${call.pc}`);
  for (const [s, e] of call.writes)
    assert.ok(s >= FIELD && e <= FIELD + 32, `write outside ImageDescription: ctx+${s}..${e}`);
  assert.ok(call.convention, 'calling convention changed (d0 0x4949, d1, a0, a1, sp)');
  assert.ok(want, 'the live record faults: no field is right');
  assert.ok(Buffer.from(call.field).equals(want),
    `field ${JSON.stringify(Buffer.from(call.field).toString('latin1'))}, rule gives ${JSON.stringify(want.toString('latin1'))}`);
}

// One direct call of the stub as the serialiser's jmp enters it: a0 = ctx (filled with a guard byte), stop at its jmp back.
// `scratch` is a free span of guest RAM for the context and stack (terminal probe: the start-up state is not resumed after it).
export function callStub({mem, cpu, it}, code, scratch, limit = 100_000) {
  const ctx = scratch, sp = scratch + 0x10000, size = 0x8000;
  cpu.setFetchGuard?.(null);
  cpu.resetCpu(limit);
  it.setProbes([], null);
  const {R, A0, PC, SP} = cpu;
  mem.dbgWrite(ctx, Buffer.alloc(size, 0xee));
  mem.dbgWrite(ctx + FIELD, field(DEFAULT));
  mem.st16(ctx + CODE, code);
  const before = Buffer.from(mem.dbgRead(ctx, size));
  R[0] = 0x55aa; R[1] = 0x1234; R[2] = 0x33333333; R[3] = 0x44444444;
  R[A0] = ctx; R[A0 + 1] = 0x60310000; R[SP] = sp; R[PC] = DESC;
  it.setBreakpoints([BACK]);
  let rc;
  try { rc = it.run(limit); } finally { it.setBreakpoints([]); }
  const after = Buffer.from(mem.dbgRead(ctx, size));
  const pc = R[PC] >>> 0;
  return {
    code, rc:rc === it.RUN_BP ? 'bp' : rc === it.RUN_FAULT ? 'fault' : rc === it.RUN_LIMIT ? 'limit' : String(rc),
    pc, fault:faultText(cpu.S.fault),
    writes:changed(before, after), field:after.subarray(FIELD, FIELD + 32),
    convention:(R[0] & 0xffff) === 0x4949 && R[1] === 0x1234 && R[A0] === ctx && R[A0 + 1] === 0x60310000 && R[SP] === sp,
  };
}

// All stub calls for one language: every look code and the codes it must leave alone. Returns rows and failures.
export function stubCases(core, scratch) {
  const rows = [], failures = [];
  for (const code of [...CODES, ...OTHER]) {
    const text = textOf(code);
    const rec = text === undefined ? null : liveRecord(core.mem, text);
    const want = rec ? stubField(rec) : field(DEFAULT);
    const call = callStub(core, code, scratch);
    const row = {code, text, record:rec && {entry:hex(rec.entry), pointer:hex(rec.record), n:rec.n, fault:rec.fault},
      rc:call.rc, fault:call.fault, writes:call.writes, field:Buffer.from(call.field).toString('latin1').replace(/\0+$/, '').trimEnd()};
    try { checkCall(call, want); } catch (e) { const m = e.message.split("\n")[0]; failures.push(`code ${code}: ${m}`); row.failed = m; }
    rows.push(row);
  }
  return {rows, failures};
}

export const hex = v => '0x' + (v >>> 0).toString(16).padStart(8, '0');

// The six records in one language, with what each reader gives
export function records(mem) {
  return Object.entries(TEXT_OF).map(([code, text]) => {
    const rec = liveRecord(mem, text);
    const f = stubField(rec);
    return {code:+code, text, entry:hex(rec.entry), pointer:hex(rec.record), n:rec.n, fault:rec.fault,
      utf16:rec.chars && String.fromCharCode(...rec.chars), exif:f && f.toString('latin1').replace(/\0+$/, '').trimEnd(),
      screen:screenName(liveRecord(mem, text, true))};
  });
}

// #17 on the screen, in the same start-up memory (after the stub cases: it replaces stock services with stand-ins, as
// widgets.mjs does). The build's whole live-view hook runs with FILM NAME ON (meter and battery OFF), a flat frame, in each ART
// code and in P with each look Picture Mode; it must return with its registers, write nothing past the plane, and draw in
// the name's box exactly `draw(name)` (the camera's font 9 as widgets.mjs decodes it) or nothing where the rule finds none.
const plane = 0xaee20000, frame = 0xae637000, shown = 0x6025b909, hook = 0x6f52fb4e, back = 0x6f52fb57;
export const LABEL = {x:40, y:6, w:154, h:12};
export const BY_PICTURE = [70, 69, 71, 72, 74, 73];          // Picture Mode 7..12 -> code (0x6F1B2260)

export function boxOf(marks, r) {
  const out = new Uint8Array(r.w * r.h);
  for (let y = 0; y < r.h; y++) out.set(marks.subarray((r.y + y) * 320 + r.x, (r.y + y) * 320 + r.x + r.w), y * r.w);
  return out;
}

// what the name box must hold: two clear columns, then the text in font 9 (empty text: all clear)
export function wantBox(draw, name) {
  const out = new Uint8Array(LABEL.w * LABEL.h);
  if (!name) return out;
  const text = draw(name, 9, 0, LABEL.w - 2, LABEL.h);
  for (let y = 0; y < LABEL.h; y++) out.set(text.subarray(y * (LABEL.w - 2), (y + 1) * (LABEL.w - 2)), y * LABEL.w + 2);
  return out;
}

export function screenCases({mem, cpu, it}, draw, sp) {
  it.resetInterp();
  cpu.setFetchGuard?.(null);
  const {R, D0, PC, SP} = cpu, settings = new Map([[0x81f1, 0], [0x30c1, 0], [0x8321, 1], [0x9a21, 0],
    ['row4928', 0], ['row4929', 0], ['row4930', 1]]);
  const services = new Map([
    [0x6f1b300c, ['dff014', () => 0]],
    [0x6f1c0401, ['dfc00c', () => {
      const key = R[D0] === 0x85d4 ? `row${R[1]}` : R[D0];
      if (!settings.has(key)) throw Error(`setting ${key}`);
      return settings.get(key);
    }]],
    [0x6f52f2c5, ['dff044', () => { mem.dbgWrite(plane, new Uint8Array(76800)); return 0; }]],
    [0x6f520f17, ['dfe010', () => { mem.st8(shown, R[D0]); return 0; }]],
    [0x6f5220cb, ['df8008', () => 0]], [0x6f5342ad, ['de0000', () => 0]],
  ]);
  for (const [pc, [ret]] of services) mem.dbgWrite(pc, Buffer.from(ret, 'hex'));
  mem.st32(0x6025d328, 60); mem.st8(0x60266769, 1); mem.st8(0x601f79ad, 1); mem.st32(0x6025d664, 1);
  mem.st8(0x601f79a5, 0); mem.st16(0x60240464, 5);
  mem.dbgWrite(frame, Buffer.alloc(3840 * 240, 90));
  mem.dbgWrite(plane + 76800, Buffer.alloc(64, 123));
  const pass = () => {
    cpu.resetCpu(4_000_000);
    it.setProbes([...services.keys()], pc => { R[D0] = services.get(pc)[1](); });
    it.setBreakpoints([back]);
    R[PC] = hook; R[SP] = sp; R[2] = 22; R[3] = 33; R[7] = 77;
    let rc;
    try { rc = it.run(cpu.S.limit); } finally { it.setBreakpoints([]); it.setProbes([], null); }
    if (rc !== it.RUN_BP || (R[PC] >>> 0) !== back) return {rc, pc:hex(R[PC]), fault:faultText(cpu.S.fault)};
    if (R[SP] !== sp || R[2] !== 22 || R[3] !== 33 || R[7] !== 77) return {rc, regs:'changed'};
    return {rc:'bp'};
  };
  const rows = [], failures = [];
  const cases = [...BY_PICTURE.map(code => ({mode:code, look:1, code})).sort((a, b) => a.code - b.code),
    ...BY_PICTURE.map((code, i) => ({mode:3, look:7 + i, code}))];
  for (const c of cases) {
    settings.set(0xc011, c.mode); settings.set(0x9481, c.look);
    let run;
    for (let n = 0; n < 3; n++) if ((run = pass()).rc !== 'bp') break;
    const name = screenName(liveRecord(mem, TEXT_OF[c.code], true));
    const marks = mem.dbgRead(plane, 76800), box = boxOf(marks, LABEL);
    const row = {mode:c.mode, look:c.look, code:c.code, run, name, ink:box.filter(Boolean).length, shown:mem.ld8(shown)};
    const fail = run.rc !== 'bp' ? `hook ${JSON.stringify(run)}` :
      !mem.dbgRead(plane + 76800, 64).every(v => v === 123) ? 'write past the plane' :
      name === null ? 'the live record faults' :
      !Buffer.from(box).equals(Buffer.from(wantBox(draw, name))) ? `name box is not ${JSON.stringify(name)}` : null;
    if (fail) { failures.push(`mode ${c.mode} look ${c.look}: ${fail}`); row.failed = fail; }
    rows.push(row);
  }
  return {rows, failures, plane:Buffer.from(mem.dbgRead(plane, 76800))};
}
