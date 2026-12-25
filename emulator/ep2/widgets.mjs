// #136 (#17 film name, #41 focus meter, #42 battery percentage, #49 compositor, #51 clean view, BATTERY % RAW) on the E-P2, and the three
// paths of the stock battery icon (#177): the candidate's whole live-view hook (compositor, its real marks body, the replay) on
// synthetic frames, with the candidate's own English text table and the camera's own fonts. Port of emulator/ep1/widgets.mjs.
// Modelled: the stock services the chain calls (settings getter, plane clear / show / gate, display output; the battery element's
// draw routine, entered only to count) and the RAM cells. Real: everything of the candidate, the info getter, the GUI battery mark,
// the second battery level and its icon-bits caller. The battery's samples go in through the candidate's own capture stub at the
// stock battery check. A host check (no lab): `node emulator/check_e070_live.mjs` runs it on every build with the 2.7 widgets.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { BASE, core, load, services } from './machine.mjs';

const { cpu, it, mem } = core, { R, D0, A0, PC } = cpu;
const SPV = 0x60780000, STUB = 0x60700000;
export const W = {
  hook: 0x6F559FF4, back: 0x6F559FFD, plane: 0xAEDF0400, frame: 0xAE607400, idx: 0x60470E64, shown: 0x6046F5C6, timeout: 0x60470930,
  mf: 0x603F85E1, lv: 0x603F85EA, face: 0x6046D1C5, layout: 0x60453D24, guardA: 0x6046F5C4, guardB: 0x6046F5C5, gate: 0x6046F5BC,
  output: 0x60470A4D, palette: 0x604707AC, battLevel: 0x603F3C62, battClass: 0x603F3C64, battFlag: 0x60452C30,
  battCheck: 0x6F1E2120, battEq1: 0x6F1E2126, battNe1: 0x6F1E212E, mark: 0x6F3A5374, op: 0x6F48F824, battOp: 0x6F38B3B1,
  icn: 0x6F3A825C, icnBack: 0x6F3A8261, core: 0x6F340400,
};
// services: [entry, epilogue of its callers' form, name]
const SVC = { get: [0x6F1C1124, 'dfc00c'], clear: [0x6F5594CB, 'dff01c'], show: [0x6F54E2EF, 'dfe010'], gateFn: [0x6F54F803, 'df8008'],
  disp: [0x6F55E9CA, 'df8010'], battOp: [W.battOp, 'f0fc'] };
const PROMPT = 0x9A21, ZEBRA = 0x81F1, PKLVL = 0x30C1, MODE = 0xC011, PICTURE = 0x9481, STYLE = 0x8321, ROWS = 0x85D4;
const label = { x: 40, y: 6, w: 154, h: 12 }, meter = { x: 100, y: 192, w: 124, h: 14 }, caption = 26, batt = { x: 280, y: 6, w: 36, h: 12 };
const panel = { x: 8, y: 140, line: 16, chars: 25, scale: 2 };      // BATTERY % RAW (sdk/features/batt/diag.h)
const percent = ['oooo..oooo', 'o##o.oo##o', 'o##o.o##oo', 'o##ooo##o.', 'ooooo##oo.', '...o##oo..',
  '..oo##o...', '.oo##oooo.', '.o##oo##o.', 'oo##oo##o.', 'o##ooo##o.', 'oooo.oooo.'];
const stockMode = { x: 0, y: 0, w: 42, h: 40 }, nameLeft = 43;
export const NAMES = { 69: 'PRO-MIST', 70: 'LEICA M', 71: 'ORANGE & TEAL', 72: 'EVERYTHING', 73: 'CINE 800', 74: 'TRI-X 400' };
const PICTURE_FIRST = 8, BY_PICTURE = [70, 69, 71, 72, 74, 73];   // Picture Mode PICTURE_FIRST + i = BY_PICTURE[i] (film.c)
const TEXTS = 0xAFEBF29C, TEXT0 = 59, TEXT_OF = [0, 3, 2, 4, 1, 5], FILM_MAX = 15;   // English text table, the looks' texts (body.toml)
export const SD_LOADER = 0x6F1B300C;                              // the film looks' loader (#131): a build with it names its looks
// the name film.c must show for an ART code: the candidate's own English text, as the menus show it ('&' -> '+', capitals)
export function nameOf(block1, code) {
  const at = (a) => a - PACK, rec = block1.readUInt32LE(at(TEXTS + 16 * (TEXT0 + TEXT_OF[code - 69]))), n = block1.readUInt16LE(at(rec));
  return Array.from({ length: Math.min(n, FILM_MAX) }, (_, i) => block1.readUInt16LE(at(rec) + 4 + 2 * i))
    .map((c) => String.fromCharCode(c >= 0x61 && c <= 0x7a ? c - 32 : c >= 0x20 && c < 0x7f ? c : 0x3f)).join('');
}
export const BATT = { low: 584, full: 745 };                      // sdk/bodies/e070/body.toml (I)
export const pctOf = (raw) => raw >= BATT.full ? 100 : raw <= BATT.low ? 1 : 1 + Math.floor((raw - BATT.low) * 99 / (BATT.full - BATT.low));
const COMMON = 0xAFC84320, FONTS = 0xAFCB72A4, PACK = 0xAFBF4660, PACK_PART = [0x290000, 0x2D8000];

// The camera's own glyphs, decoded from block 1 independently of sdk/rt/osd.c (the E-P1 model with the E-P2 font table).
export function camera(block1) {
  const u16 = (a) => block1.readUInt16LE(a - COMMON), u32 = (a) => block1.readUInt32LE(a - COMMON), u8 = (a) => block1[a - COMMON];
  return (text, font, adv, w, h) => {
    const d = u32(FONTS + 8 * font), crop = u16(d), out = new Uint8Array(w * h);
    let pen = 0;
    [...text].slice(0, 16).forEach((ch, i) => {
      const c = ch.charCodeAt(0), g = c > 0x20 && c < 0x7f && ch !== '`' ? u32(d + 4 + 4 * (c - 0x20)) : 0;
      if (!g || g === u32(d + 4) || u8(g + 3) !== 1) { pen += 5; return; }
      const cw = 1 + (u8(g + 1) >> 4) + 16 * u8(g + 2), chh = 1 + u8(g) + 256 * (u8(g + 1) & 15), px = [];
      for (let pos = 0, k = 0; pos < cw * chh; k++) {
        const run = u8(g + 4 + (k >> 1)) >> 4 * (k & 1) & 15;
        for (let n = (run & 3) + 1; n; n--, pos++) px.push(run >> 2);
      }
      const cols = px.map((v, j) => v & 1 && j % cw < crop ? j % cw : -1).filter((x) => x >= 0);
      const lo = cols.length ? Math.min(...cols) : 0, hi = cols.length ? Math.max(...cols) : 0;
      const at = adv ? i * adv : pen - lo;
      if (!adv) pen = at + hi;
      px.forEach((v, pos) => {
        const x = at + pos % cw, y = Math.floor(pos / cw);
        if (v && pos % cw < crop && x >= 0 && x < w && y < h) out[y * w + x] = v === 3 ? 1 : v === 1 ? 5 : out[y * w + x];   // outline: PAL_OUTLINE 5
      });
    });
    return out;
  };
}

// our 5 x 7 font (sdk/rt/font5x7.h with FONT_EXTRA), read from the source: the RAW panel's text, pixel by pixel
const ROOT = new URL('../../', import.meta.url);
export function font5x7(src = readFileSync(new URL('sdk/rt/font5x7.h', ROOT), 'utf8')) {
  const chars = /#ifdef FONT_EXTRA[^\n]*\n#define FONT_CHARS "([^"]*)"/.exec(src)[1];
  const rows = [...src.matchAll(/\{((?:0x[0-9A-Fa-f]{2},?){7})\}/g)].map((m) => m[1].split(',').map(Number));
  assert.ok(rows.length >= chars.length, 'font5x7.h: a row per character');
  return (s, scale) => {                                            // a line: 0 / 1 per pixel, every cell written (sdk_text_solid)
    const w = 6 * scale * s.length, h = 7 * scale, out = new Uint8Array(w * h);
    [...s].forEach((ch, i) => {
      const g = chars.indexOf(ch), bits = g < 0 ? null : rows[g];
      for (let y = 0; y < h; y++) for (let x = 0; x < 6 * scale; x++) out[y * w + 6 * scale * i + x] = bits ? (bits[Math.floor(y / scale)] << 1) >> (5 - Math.floor(x / scale)) & 1 : 0;
    });
    return out;
  };
}
// the panel's three lines (diag.c): what the candidate must show for these readings
export function panelLines(v) {
  const pair = (t, a, b) => `${t}${a}/${b} `;
  return [`${v.raw === 0xFFFF ? 'R-' : `R${v.raw}`} M${v.mode} S${v.seq} L${v.level} C${v.cls}`,
    `P${v.pct} ${pair('D', v.d, v.dMax)}${pair('O', v.o, v.oMax)}`, `${pair('A', v.a, v.aMax)}${pair('B', v.b, v.bMax)}${pair('G', v.g, v.gMin)}`].map((s) => s.padEnd(panel.chars));
}

// the percentage pct.c shows, as its spec says: the first sample at once, from the third the median of the last three, never up, at
// most 5 % while the stock level is 1 (the warning step)
export function pctModel() {
  const last = [0, 0, 0];
  let got = 0, pct = 0;
  const med = (a, b, c) => [a, b, c].sort((x, y) => x - y)[1];
  return {
    take(raw, level) {
      last.shift(); last.push(raw); if (got < 3) got++;
      if (got === 2) return;
      let v = pctOf(got === 1 ? raw : med(...last));
      if (level === 1 && v > 5) v = 5;
      if (!pct || v < pct) pct = v;
    },
    get pct() { return pct; },
  };
}

const box = (marks, r) => { const out = new Uint8Array(r.w * r.h); for (let y = 0; y < r.h; y++) for (let x = 0; x < r.w; x++) out[y * r.w + x] = marks[(r.y + y) * 320 + r.x + x]; return out; };
const boxIs = (marks, r, want) => Buffer.from(box(marks, r)).equals(Buffer.from(want));
const inside = (r) => (i) => { const x = i % 320, y = Math.floor(i / 320); return x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h; };
function bar(marks) {
  const row = marks.subarray((meter.y + 7) * 320 + meter.x + caption + 1, (meter.y + 7) * 320 + meter.x + caption + 97);
  const end = row.findIndex((p) => p !== 1), n = end < 0 ? 96 : end;
  assert.ok(row.subarray(n).every((p) => p === 0), 'meter: the bar is one run from its left end');
  return n;
}
// #41 corner marks round the measured window: a white line between outlines on its inner edge
const area = { x: 96, y: 72, w: 128, h: 96 }, arm = 14;
function cornerMark(x, y) {
  const dx = Math.min(x - area.x, area.x + area.w - 1 - x), dy = Math.min(y - area.y, area.y + area.h - 1 - y);
  if (dx < 0 || dy < 0 || dx >= arm || dy >= arm || Math.min(dx, dy) > 3) return undefined;
  if (Math.min(dx, dy) === 3) return 0;
  return Math.min(dx, dy) === 1 && Math.max(dx, dy) < arm - 1 ? 1 : 5;
}
const markPixels = Array.from({ length: 76800 }, (_, i) => [i, cornerMark(i % 320, Math.floor(i / 320))]).filter(([, v]) => v !== undefined);
const cornersAre = (marks) => markPixels.every(([i, v]) => marks[i] === v);

// a machine with the candidate's block 0, its English pack and the camera's common bank (fonts); `main` and `block1` are Buffers
function machine(main, block1) {
  const bank = 0xAFC80000;                                         // the 64 KiB page of COMMON
  load(main, [[0xAE600000, 0x100000], [0xAEDF0000, 0x20000], [bank, 0x60000], [0xAFE80000, 0x50000]]);
  mem.dbgWrite(COMMON, block1.subarray(0, bank + 0x60000 - COMMON));
  mem.dbgWrite(PACK + PACK_PART[0], block1.subarray(...PACK_PART).subarray(0, 0xAFED0000 - PACK - PACK_PART[0]));
}

// One call as the GUI makes it, `call entry,[],frame` from a stub, stopped behind it or at `stop`; the probes answer the services
function enter(pc, regs, svc, stop, limit = 2_000_000) {
  cpu.resetCpu(limit);
  it.setBreakpoints(stop);
  it.setProbes([...svc.keys()], (p) => { R[D0] = svc.get(p).fn(); });
  Object.assign(R, { 2: 22, 3: 33, [A0 + 2]: 66, [A0 + 3]: 77, [PC]: pc, [cpu.SP]: SPV }, regs);
  const rc = it.run(cpu.S.limit);
  assert.equal(rc, it.RUN_BP, `0x${pc.toString(16)} stopped at 0x${(R[PC] >>> 0).toString(16)}: ${cpu.S.fault}`);
  return R[D0] >>> 0;
}
function callStub(entry, frame, regs, svc) {
  const code = Buffer.from([0xdd, 0, 0, 0, 0, 0, frame]);
  code.writeInt32LE((entry - STUB) | 0, 1);
  mem.dbgWrite(STUB, code);
  const d0 = enter(STUB, regs, svc, [STUB + 7], 200_000);
  assert.deepEqual([R[cpu.SP], R[2], R[3]], [SPV, 22, 33], `0x${entry.toString(16)}: stack and saved registers`);
  return d0;
}

export function replayWidgets(main, block1, { steady = true } = {}) {
  machine(main, block1);
  const settings = new Map(), count = { clear: 0, show: 0, battOp: 0 }, out = { disp: 0 }, cap = { raw: 0xFFFF, mode: 0, seq: 0, model: pctModel() };
  const key = () => `${(R[D0] & 0xffff).toString(16)}:${R[1] & 0xffff}`;
  const svc = services([
    [...SVC.get, () => { const k = key(); assert.ok(settings.has(k), `setting ${k}`); return settings.get(k); }],
    [...SVC.clear, () => { count.clear++; mem.dbgWrite(W.plane, new Uint8Array(76800)); return 0; }],
    [...SVC.show, () => { count.show++; mem.st8(W.shown, R[D0]); return 0; }],
    [...SVC.gateFn, () => 0], [...SVC.disp, () => out.disp], [...SVC.battOp, () => { count.battOp++; return 0x77; }],
  ]);
  const set = (tag, v, idx = 0) => settings.set(`${tag.toString(16)}:${idx}`, v);
  const rowsTo = (m, f, b = 0) => { set(ROWS, b, 4928); set(ROWS, m, 4929); set(ROWS, f, 4930); };
  const live = () => { mem.st32(W.timeout, 30000); mem.st8(W.face, 1); mem.st8(W.lv, 1); mem.st16(W.layout, 5); mem.st8(W.guardA, 0); mem.st8(W.guardB, 0); mem.st8(W.gate, 1); mem.st8(W.output, 1); out.disp = 0; };
  live(); mem.st32(W.idx, 1);                                    // the displayed buffer: FRAMES[(1 + 2) % 3] = 0xAE607400
  mem.dbgWrite(W.plane + 76800, Buffer.alloc(64, 123)); mem.dbgWrite(W.plane - 64, Buffer.alloc(64, 123));
  const stockPal = [0, 0, 0, 0, 255, 255, 255, 0, 0, 255, 0, 0, 255, 75, 0, 0];      // entries 0-3 as the camera sets them
  mem.dbgWrite(W.palette, Buffer.from(stockPal));
  for (const t of [ZEBRA, PKLVL]) set(t, 0);
  set(STYLE, 1); rowsTo(0, 0, 0);
  mem.st16(W.battLevel, 100); mem.st16(W.battClass, 512);

  const picture = (contrast) => { const d = Buffer.alloc(3840 * 240, 90); if (contrast) for (let i = 0; i < d.length; i += 12) d[i] = 90 + contrast; mem.dbgWrite(W.frame, d); };
  const partly = (f) => { const d = Buffer.alloc(3840 * 240, 90); for (let y = 0; y < 240; y++) for (let x = 0; x < 320; x += 2) if (f(x, y)) d[y * 3840 + 6 * x] = 130; mem.dbgWrite(W.frame, d); };
  let most = 0;
  const pass = (n = 1, look) => {
    for (let i = 0; i < n; i++) {
      cpu.resetCpu(4_000_000);
      it.setBreakpoints([W.back]);
      it.setProbes([...svc.keys()], (p) => { R[D0] = svc.get(p).fn(); });
      Object.assign(R, { [PC]: W.hook, [cpu.SP]: SPV, 2: 22, 3: 33, [A0 + 3]: 77 });
      mem.st32(SPV + 8, 0x5a5a5a5a);
      let end;
      do end = it.run(look ? 300 : cpu.S.limit, end !== undefined);
      while (look && end === it.RUN_LIMIT && cpu.S.insns < cpu.S.limit && (look(), true));
      assert.equal(end, it.RUN_BP, `live-view hook: ${JSON.stringify(cpu.S.fault)} pc 0x${(R[PC] >>> 0).toString(16)} a0 0x${(R[A0] >>> 0).toString(16)} d0 0x${(R[D0] >>> 0).toString(16)}`);
      assert.deepEqual([R[cpu.SP], R[2], R[3], R[A0 + 3], R[D0] >>> 0, mem.ld32(SPV + 8)], [SPV, 22, 33, 77, mem.ld32(W.timeout) >>> 0, 0], 'the hook returns as the wrapper would');
      most = Math.max(most, cpu.S.insns);
    }
    assert.ok(mem.dbgRead(W.plane + 76800, 64).every((v) => v === 123) && mem.dbgRead(W.plane - 64, 64).every((v) => v === 123), 'a write beside the plane');
    return mem.dbgRead(W.plane, 76800);
  };
  const state = (mf, peaking, mode, look = 1) => { mem.st8(W.mf, mf); set(PROMPT, peaking); set(MODE, mode); set(PICTURE, look); };
  const draw = camera(block1), text5 = font5x7(), cost = {};
  const measure = (k, f) => { most = 0; const r = f(); cost[k] = most; return r; };
  const show = (a, w) => Array.from({ length: a.length / w }, (_, y) => [...a.subarray(y * w, y * w + w)].map((v) => '.#?????'[v] ?? v).join('')).join('\n');
  if (process.env.WIDGETS_DEBUG) globalThis.dumpName = (marks, text) => console.error(show(box(marks, label), label.w) + '\n--\n' + show(draw(text.replaceAll('&', '+'), 9, 0, label.w - 2, label.h), label.w - 2));
  const nameIs = (marks, text) => (globalThis.dumpName?.(marks, text), true) && boxIs(marks, { ...label, w: 2 }, new Uint8Array(2 * label.h)) &&
    boxIs(marks, { ...label, x: label.x + 2, w: label.w - 2 }, draw(text.replaceAll('&', '+'), 9, 0, label.w - 2, label.h));
  const looks = main[SD_LOADER - BASE] !== 0xff, names = Object.fromEntries(Object.keys(NAMES).map((c) => [c, nameOf(block1, +c)]));
  if (looks) assert.deepEqual(names, NAMES, 'a build with the film looks: the texts are the looks\' names');
  const rel = draw('REL', 9, 8, caption, meter.h - 1);
  const captionIs = (marks) => boxIs(marks, { x: meter.x, y: meter.y + 1, w: caption, h: meter.h - 1 }, rel) &&
    marks.subarray(meter.y * 320 + meter.x, meter.y * 320 + meter.x + caption).every((v) => v === 0);
  const only = (marks, ...rs) => marks.every((v, i) => !v || rs.some((r) => inside(r)(i)));

  // ---- the rows switch the widgets (#50), nothing without them
  picture(0); state(0, 0, 3);
  assert.equal(measure('nothing', () => pass(3)).some(Boolean), false, 'all rows OFF: nothing');
  assert.deepEqual([count.clear, count.show], [0, 0], 'all rows OFF: the plane untouched');
  rowsTo(1, 1);
  // ---- #17: the film name in ART and in P, the camera's font 9, right of the mode icon
  for (const [code, text] of Object.entries(names)) {
    state(0, 0, +code); assert.ok(nameIs(pass(3), text), `name ${text} in ART`);
    state(0, 0, 3, BY_PICTURE.indexOf(+code) + PICTURE_FIRST); assert.ok(nameIs(pass(3), text), `name ${text} in P`);
  }
  state(0, 0, 70); {
    const marks = pass(3), rows = Array.from({ length: label.h }, (_, y) => marks.subarray((label.y + y) * 320, (label.y + y + 1) * 320));
    assert.equal(Math.min(...rows.map((r) => r.indexOf(1)).filter((x) => x >= 0)), nameLeft, 'name right of the mode icon');
    assert.equal(marks.findIndex((v, i) => v && inside(stockMode)(i)), -1, 'ours under the stock mode icon');
    assert.ok(only(marks, label), 'the name alone in AF');
  }
  state(0, 0, 3, 1); pass(2); assert.equal(mem.ld8(W.shown), 4, 'a stock Picture Mode hides the plane');
  rowsTo(1, 0); state(0, 0, 70); pass(2); assert.equal(mem.ld8(W.shown), 4, 'FILM NAME OFF');
  // ---- #41: the focus meter in MF, REL, the bar, the corner marks that tell the truth
  rowsTo(1, 1); state(1, 0, 71);
  const flat = bar(measure('meter', () => pass(4)));
  picture(40); const sharpMarks = pass(4), sharp = bar(sharpMarks);
  assert.ok(captionIs(sharpMarks), 'REL in the camera font');
  assert.ok(cornersAre(sharpMarks), 'corner marks');
  const near = (x, y) => x >= area.x - 2 && x < area.x + area.w + 2 && y >= area.y - 2 && y < area.y + area.h + 2;
  const within = (x, y) => x >= area.x && x < area.x + area.w && y >= area.y && y < area.y + area.h;
  state(0, 0, 3); pass(2); state(1, 0, 71);
  partly((x, y) => !near(x, y)); assert.equal(bar(pass(4)), 0, 'detail outside the marks');
  partly(within); assert.equal(bar(pass(4)), 96, 'detail inside the marks');
  picture(10); state(0, 0, 3); pass(2); picture(40); state(1, 0, 71); pass(4);
  picture(10); const soft = bar(pass(4));
  assert.equal(flat, 0, 'meter: flat picture'); assert.equal(sharp, 96, 'meter: sharp picture'); assert.ok(soft > 10 && soft < 48, `meter: soft ${soft}`);
  count.clear = count.show = 0; pass(6); assert.deepEqual([count.clear, count.show], [0, 0], 'a steady meter: no clear, no show');
  state(0, 0, 71); { const af = pass(4); assert.ok(nameIs(af, names[71]) && markPixels.every(([i]) => af[i] === 0), 'AF: the meter and its marks go, the name stays'); }
  // ---- peaking (index 4) with the widgets: their cells left out, nothing of ours changes during a pass
  picture(60); state(1, 2, 71);
  const both = measure('peaking', () => pass(8));
  assert.ok(nameIs(both, names[71]) && captionIs(both) && bar(both) === 96 && cornersAre(both), 'name and meter over peaking');
  assert.ok(both.filter((v) => v === 4).length > 10000, 'peaking marks in index 4');
  assert.ok(!both.some((v) => v === 2 || v === 3), 'no mark in the face frames\' colours 2 / 3');
  if (steady) {
    const ours = [...both.keys()].filter((i) => inside(label)(i) || inside(meter)(i) || cornerMark(i % 320, Math.floor(i / 320)) !== undefined);
    let slices = 0;
    for (let n = 0; n < 3; n++) pass(1, () => {
      const now = mem.dbgRead(W.plane, 76800), bad = ours.find((i) => now[i] !== both[i]);
      assert.equal(bad, undefined, `flicker: pixel ${bad % 320},${Math.floor(bad / 320)} during a pass`);
      slices++;
    });
    assert.ok(slices > 500, `${slices} looks at the plane`);
  }
  // ---- #51: the picture-only INFO style hides all of ours, marks included; Live Control the widgets, peaking stays
  for (const [mf, pk] of [[1, 2], [1, 0], [0, 0]]) {
    state(mf, pk, 71); const before = Buffer.from(pass(6)); assert.equal(mem.ld8(W.shown), 2);
    set(STYLE, 0); pass(2); assert.equal(mem.ld8(W.shown), 4, `picture-only style, MF ${mf}, peaking ${pk}`);
    const shows = count.show; pass(3); assert.equal(count.show, shows, 'hidden once');
    set(STYLE, 1); assert.ok(Buffer.from(pass(6)).equals(before), 'the INFO style brings the overlays back');
    mem.st16(W.layout, 8); const lc = pass(6);
    assert.equal(mem.ld8(W.shown) === 2, Boolean(pk), 'Live Control');
    if (pk) assert.ok([label, meter].every((r) => box(lc, r).every((v) => v === 0 || v === 4)), 'name or meter in Live Control');
    mem.st16(W.layout, 5); assert.ok(Buffer.from(pass(6)).equals(before), 'back from Live Control');
  }
  // ---- the plane's contexts: EVF / HDMI, a guard byte, the gate, the face task, live view off
  state(0, 0, 71); pass(3);
  for (const [what, f] of [['not the LCD', () => { out.disp = 3; }], ['guard byte 0x6046F5C4', () => mem.st8(W.guardA, 1)], ['guard byte 0x6046F5C5', () => mem.st8(W.guardB, 1)],
    ['the face task holds the plane', () => mem.st8(W.face, 0)], ['live view not running', () => mem.st32(W.timeout, 0xffffffff)]]) {
    f(); const n = count.show; pass(2);
    assert.ok(mem.ld8(W.shown) !== 2 || what.startsWith('the face'), `${what}: hidden`);
    if (what.startsWith('the face')) assert.equal(count.show, n, 'the face task\'s plane is left alone');
    live(); mem.st8(W.shown, 4); pass(2); assert.equal(mem.ld8(W.shown), 2, `back from: ${what}`);
  }
  // ---- #42: the percentage, the stock icon's three paths (the mark, the battery element, the icon bits)
  Object.assign(cost, replayBattery());
  // ---- BATTERY % RAW (#136): the readings of the dropped probe, on the LCD, never with the percentage
  Object.assign(cost, replayRaw());
  const pal = mem.dbgRead(W.palette, 16);
  assert.deepEqual([...pal], stockPal, 'palette entries 0-3 (white, face green / orange) untouched');
  return { names: Object.values(names), looks, bars: { flat, soft, sharp }, instructions: cost };

  // a stock battery sample through the build's capture stub (d0 raw, d1 mode); stops where the check goes on
  function sample(raw, mode = 1) {
    Object.assign(cap, { raw, mode, seq: (cap.seq + 1) & 255 }); cap.model.take(raw, mem.ld16(W.battLevel) & 0xff);
    const d0 = enter(W.battCheck, { [D0]: raw, 1: mode }, new Map(), [W.battEq1, W.battNe1], 10_000);
    assert.deepEqual([R[PC] >>> 0, R[2] & 0xffff, R[cpu.SP]], [mode === 1 ? W.battEq1 : W.battNe1, raw, SPV], 'the replayed battery check');
    return d0;
  }
  function battBox(digits) {
    const o = draw(digits.padStart(3, ' '), 9, 8, batt.w, batt.h);
    for (let y = 0; y < 12; y++) for (let x = 0; x < 10; x++) { const c = percent[y][x]; if (c !== '.') o[y * batt.w + 24 + x] = c === '#' ? 1 : 5; }
    return o;
  }
  // the three answers the stock icon's paths get: the GUI mark (`call ..,[],4`), the icon bits' level (entered at the hooked call,
  // stopped behind it), and whether the battery element's draw routine is entered (its table entry called as `calls` does)
  function icon() {
    const mark = callStub(W.mark, 4, { [D0]: 0x5a5a }, svc) & 0xff;
    const bits = enter(W.icn, { [D0]: 0 }, svc, [W.icnBack], 20_000) & 0xff;
    const n = count.battOp, opd = mem.ld32(W.op) >>> 0;
    const back = callStub(opd, 0, { [D0]: 5, [A0]: 0x60600000 }, svc);
    return { mark, bits, op: count.battOp > n ? 'drawn' : back === 0 ? 'hidden' : `?${back}` };
  }
  function replayBattery() {
    const res = {};
    picture(0); state(0, 0, 3); rowsTo(0, 0, 1); mem.st16(W.battLevel, 100); mem.st16(W.battClass, 512);
    pass(3); assert.equal(mem.ld8(W.shown), 4, 'no sample yet: nothing');
    mem.st32(W.battFlag, 1);
    assert.deepEqual(icon(), { mark: 255, bits: 255, op: 'hidden' }, 'BATTERY % ON: no stock icon on any path, before the first reading');
    sample(740); const first = pass(3), p1 = pctOf(740);
    assert.equal(mem.ld8(W.shown), 2); assert.ok(boxIs(first, batt, battBox(String(p1))), `battery ${p1}%`); assert.ok(only(first, batt), 'the battery alone');
    sample(600); assert.ok(boxIs(pass(1), batt, battBox(String(p1))), 'the second sample waits');
    sample(738); const p3 = pctOf(738); assert.ok(boxIs(pass(1), batt, battBox(String(p3))), 'the median of three');
    sample(760); count.clear = count.show = 0;
    assert.ok(boxIs(pass(4), batt, battBox(String(p3))), 'never up'); assert.deepEqual([count.clear, count.show], [0, 0], 'no clear or show for a steady number');
    rowsTo(0, 0, 0); pass(2); assert.equal(mem.ld8(W.shown), 4, 'BATTERY % OFF');
    assert.deepEqual(icon(), { ...STOCK_ICON(100, 512, 1), op: 'drawn' }, 'BATTERY % OFF: the stock icon on every path');
    rowsTo(0, 0, 1); mem.st16(W.battClass, 256); pass(2); assert.equal(mem.ld8(W.shown), 4, 'not on battery power');
    mem.st16(W.battClass, 512); assert.ok(boxIs(pass(3), batt, battBox(String(p3))), 'back on battery power');
    mem.st16(W.layout, 8); pass(2); assert.equal(mem.ld8(W.shown), 4, 'Live Control'); mem.st16(W.layout, 5);
    set(STYLE, 0); pass(2); assert.equal(mem.ld8(W.shown), 4, 'picture-only style'); set(STYLE, 1);
    picture(60); state(1, 2, 71); rowsTo(1, 1, 1);
    const all = (most = 0, pass(8)); res['peaking+battery'] = most;
    assert.ok(boxIs(all, batt, battBox(String(p3))) && nameIs(all, names[71]) && captionIs(all), 'three widgets over peaking');
    mem.st16(W.layout, 8); pass(6); mem.st16(W.layout, 5);
    assert.ok(Buffer.from(pass(6)).equals(Buffer.from(all)), 'back from Live Control with all three widgets');
    mem.st16(W.battLevel, 1); sample(700); const warn = pass(2);
    assert.equal(box(warn, batt).filter((v) => v === 1 || v === 5).length, 0, 'the warning band: the number gives way');
    assert.deepEqual(icon(), { ...STOCK_ICON(1, 512, 1), op: 'drawn' }, 'the warning band: the stock blinking icon on every path');
    mem.st16(W.battLevel, 100);
    res.icon = iconCases();
    rowsTo(0, 0, 0); state(0, 0, 3); pass(2);
    return res;
  }
  // every row value x level x class x power-on flag: each path answers as stock (stockIcons, the same cases run on the stock file),
  // except 255 / hidden while BATTERY % is ON and the level is not the warning step
  function iconCases() {
    let n = 0;
    for (const row of [0, 1, 2]) for (const level of [100, 75, 50, 1, 0]) for (const cls of [512, 256, 0]) for (const flag of [0, 1]) {
      rowsTo(0, 0, row); mem.st16(W.battLevel, level); mem.st16(W.battClass, cls); mem.st32(W.battFlag, flag);
      const got = icon(), ref = STOCK_ICON(level, cls, flag), hide = row === 1 && level !== 1;
      assert.deepEqual(got, hide ? { mark: 255, bits: 255, op: 'hidden' } : { ...ref, op: 'drawn' }, `icon: BATTERY % ${row}, level ${level}, class ${cls}, flag ${flag}`);
      n++;
    }
    mem.st16(W.battLevel, 100); mem.st16(W.battClass, 512); mem.st32(W.battFlag, 0);
    return n;
  }
  function replayRaw() {
    const res = {}, readings = () => ({ raw: cap.raw, mode: cap.mode, seq: cap.seq, level: mem.ld16(W.battLevel) & 0xff,
      cls: mem.ld16(W.battClass), pct: [256, 512].includes(mem.ld16(W.battClass)) ? cap.model.pct : 0, d: out.disp, o: mem.ld8(W.output), a: mem.ld8(W.guardA), b: mem.ld8(W.guardB), g: mem.ld8(W.gate) });
    const panelIs = (marks, v) => panelLines(v).every((s, k) => boxIs(marks, { x: panel.x, y: panel.y + panel.line * k, w: 6 * panel.scale * panel.chars, h: 7 * panel.scale }, text5(s, panel.scale)));
    const rect = { x: panel.x, y: panel.y, w: 6 * panel.scale * panel.chars, h: panel.line * 2 + 7 * panel.scale };
    picture(60); state(1, 2, 70); rowsTo(0, 0, 2); live();
    const m0 = pass(3);
    assert.equal(mem.ld8(W.shown), 2, 'RAW: the panel is shown');
    assert.ok(only(m0, rect), 'RAW: the panel alone: no percentage, no marks');
    const maxima = { dMax: 0, oMax: 1, aMax: 0, bMax: 0, gMin: 1 };
    assert.ok(panelIs(m0, { ...readings(), ...maxima }), `RAW: the panel reads ${JSON.stringify(panelLines({ ...readings(), ...maxima }))}`);
    assert.deepEqual(icon(), { ...STOCK_ICON(100, 512, mem.ld32(W.battFlag)), op: 'drawn' }, 'RAW: the stock icon stays on every path');
    sample(705); const m1 = pass(2);
    assert.ok(panelIs(m1, { ...readings(), ...maxima }), 'RAW: a new sample is drawn');
    // what the EVF, HDMI and the guard bytes do is not drawn while it happens: the panel keeps the most and the least it saw
    out.disp = 3; mem.st8(W.output, 4); pass(2); assert.notEqual(mem.ld8(W.shown), 2, 'RAW: nothing off the LCD');
    live(); mem.st8(W.guardA, 1); pass(1); mem.st8(W.guardA, 0); mem.st8(W.guardB, 1); pass(1); live(); mem.st8(W.gate, 0); pass(1); live();
    const m2 = pass(3);
    assert.ok(panelIs(m2, { ...readings(), dMax: 3, oMax: 4, aMax: 1, bMax: 1, gMin: 0 }), 'RAW: the maxima of the EVF, the output byte and the guards, the gate\'s minimum');
    rowsTo(0, 0, 1); const m3 = pass(3);
    assert.ok(box(m3, rect).every((v) => v === 0 || v === 4), 'BATTERY % ON after RAW: the panel is gone');
    res.raw = most;
    rowsTo(0, 0, 0); state(0, 0, 3); pass(2);
    return res;
  }
}

// the stock answers of the three icon paths, from a run of the same harness on the stock file (set by stockIcons)
let STOCK_ICON = () => { throw new Error('stockIcons() first'); };
export function stockIcons(stockMain, block1) {
  machine(stockMain, block1);
  const table = new Map(), count = { op: 0 };
  const svc = services([[...SVC.battOp, () => { count.op++; return 0x77; }], [...SVC.get, () => 0]]);
  for (const level of [100, 75, 50, 1, 0]) for (const cls of [512, 256, 0]) for (const flag of [0, 1]) {
    mem.st16(W.battLevel, level); mem.st16(W.battClass, cls); mem.st32(W.battFlag, flag);
    const mark = callStub(W.mark, 4, { [D0]: 0x5a5a }, svc) & 0xff, bits = enter(W.icn, { [D0]: 0 }, svc, [W.icnBack], 20_000) & 0xff;
    table.set(`${level}:${cls}:${flag}`, { mark, bits });
  }
  const n = count.op; callStub(stockMain.readUInt32LE(W.op - BASE), 0, { [D0]: 5, [A0]: 0x60600000 }, svc);
  assert.equal(count.op, n + 1, 'stock: the battery element\'s routine is entered');
  STOCK_ICON = (level, cls, flag) => table.get(`${level}:${cls}:${flag}`);
  return table.size;
}
export function checkWidgets(main, block1, stockMain) {
  stockIcons(stockMain, block1);
  return replayWidgets(main, block1);
}
// the build has the 2.7 widgets: the shared C image in its region and both stock icon paths hooked
export const hasWidgets = (main) => main[W.core - BASE] !== 0xff && main.readUInt32LE(W.op - BASE) !== 0x6f38b3b1;

// Broken images, each with the check that must refuse it (block-0 patches, found by their bytes so a rebuild moves them with the code)
const find = (main, hex, from, to) => { const at = main.subarray(from - BASE, to - BASE).indexOf(Buffer.from(hex, 'hex')); assert.ok(at >= 0, `no ${hex}`); return from - BASE + at; };
const stockBytes = (b, stock, a, n) => stock.copy(b, a - BASE, a - BASE, a - BASE + n);
export const BROKEN = {
  'the film name one row lower': (b) => { b[find(b, '280006009a000c0010', W.core, W.core + 0x1e00) + 2] = 7; },
  'the meter one row lower': (b) => { b[find(b, '6400c0007c000e0008', W.core, W.core + 0x1e00) + 2] = 0xc1; },
  'the battery capture hook back to stock': (b, stock) => stockBytes(b, stock, W.battCheck, 6),
  'the icon bits path back to stock': (b, stock) => stockBytes(b, stock, W.icn, 5),
  'BATTERY % RAW read as OFF (the getter asks for 7041)': (b) => { b[find(b, 'facb801b', 0x6F342800, 0x6F342B00) + 2] = 0x81; },
  'peaking in palette 2, the face frames\' green': (b) => { const at = find(b, 'fae20404', 0x6F354600, 0x6F354E00); b[at + 2] = b[at + 3] = 2; },
};
export function selfTest(main, block1, stockMain) {
  const out = [];
  for (const [name, change] of Object.entries(BROKEN)) {
    const b = Buffer.from(main); change(b, stockMain);
    assert.throws(() => checkWidgets(b, block1, stockMain), { name: 'AssertionError' }, `accepted: ${name}`);
    out.push(name);
  }
  return out;
}
