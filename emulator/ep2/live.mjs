// #176: the E-P2 (E070 1.3) start-up to live polling and the live-view services, in om-emu's boot lab (lab.mjs), as #175's
// emulator/e085/lv.mjs does for the E-P3. The image's own code runs from its reset vector on both cores; the camera sequencer, the
// frame path and the mov task run natively, so the live-view hook site 0x6F559FF4 is passed once per frame. Evidence and labels:
// docs/specs/issue-176-e-p2-emulator-full.md. Pure parts (tables, judging) are unit tested; the lab parts run through heavy.sh.
import { openBody, cardImage, BASE, RTC } from './lab.mjs';

export const A = {
  prmGet: 0x6F1C1124, prmSet: 0x6F1C1171, info: 0x6F373A3A, infoSet: 0x6F373A81,
  lvWaitCall: 0x6F559EB8, lvWaitRet: 0x6F559EBD,   // the mov task's loop (0x6F559EAD): `call 0x6F559FF4,[],12`
  lvWait: 0x6F559FF4, lvBack: 0x6F559FFD,          // the hook site and where its replay returns
  frameBit: 0x6F559F90,                            // sets bit 0 (a new frame) of the mov task's event flag 51 (0x6F1AC790)
  throughStart: 0x6F55A129, movTimeout: 0x60470930, // `mov d0,(cell)` with 30000 on live view's start
  battCheck: 0x6F1E2120, battLevel: 0x603F3C62, battClass: 0x603F3C64, battFlag: 0x60452C30, battMark: 0x6F3A5374, battIcon: 0x6F3A6721,
  // battIcon only picks the level's colours for the two paths that draw the live-view icon (ICON below); 255 there still draws it.
  // battMark is asked by the 0x6F404C54 widget only, never in the start
  startSite: 0x6F1BB2FB, startCallee: 0x6F54DB08,  // the start-up hook's site: `call 0x6F54DB08,[],4` in task uS2_2
  segEnd: 0x6F1BB2D4, segStart: 0x6F371000,        // the segment-A copy: end imm32 (stock 0x6F4EF77C), destination
  tailEnd: 0x6F4F8000,                             // the raised tail a 2.7 build may use (#127 0.2, #136 9.1)
  frames: 0x6F5CC004, frameIdx: 0x60470E64, displayBase: 0x9BE00028,
};
// The two paths that draw the stock battery icon, the twins of #42 "As built: the stock icon itself" (E-P1 0x6F461F9C -> 0x6F3634D3 and
// 0x6F37FEA4): entry 1 of the GUI op table 0x6F48F820 (cell 0x6F416C7C) draws it on the main plane, the icon bits (0x6F3A8248) on the
// second one. A build that hides the icon must take both, and hide it only while BATTERY % (7040 = array 0x85D4 entry 4928) is ON
export const ICON = { op: 0x6F48F824, opStock: 'b1b3386f', bits: 0x6F3A825C, bitsStock: 'cdc5e4c00c', rowTag: 0x85D4, rowIndex: 4928 };
export function iconPaths(main) {
  const at = (a, n) => Buffer.from(main.subarray(a - BASE, a - BASE + n)).toString('hex');
  return { op: at(ICON.op, 4) !== ICON.opStock, bits: at(ICON.bits, 5) !== ICON.bitsStock };
}
// drawn pixels in the icon's box (x 292-317, y 2-15) on the main (+0x38) and the second (+0x34) 4-bit plane
export function iconPixels(e) {
  return [0x38, 0x34].map((o) => {
    const at = e.store.get(0x9BE00000 + o) ?? 0, base = ((at & 0x3fffffff) | 0x40000000) >>> 0;
    let n = 0;
    if (!at) return 0;                                            // a run that never set the display up
    for (let y = 2; y < 16; y++) for (const b of e.rd(base + y * 480 + 146, 13)) n += ((b & 15) !== 0) + (b >> 4 !== 0);
    return n;
  });
}
// a start with the BATTERY % row stored ON (S-ROW: only the saved array's word is supplied)
export async function runBatteryOn(bin, { ms = 1200 } = {}) {
  const lab = await openLab(bin, { ms }), { e, cpu } = lab, prev = e.hooks.get(A.prmGet)?.fn;
  let asked = 0;
  e.hook(A.prmGet, 'S-ROW', (l, p) => { if ((cpu.R[0] & 0xffff) === ICON.rowTag && (cpu.R[1] & 0xffff) === ICON.rowIndex) { asked++; e.ret(1); return; } return prev?.(l, p); });
  const obs = runStart(lab);
  return { asked, stop: obs.stop, icon: iconPixels(e) };
}
export const batteryOnChecks = (r) => [['battery icon: with BATTERY % ON the start draws none, on either plane', r.stop === 'labtime' && r.asked > 0 && r.icon.every((n) => n === 0), `row read ${r.asked} times, pixels ${r.icon.join(' / ')}`]];

// EXIF (#132): the serializer 0x6F59364C (`call ..,[d2,d3,a2,a3],36` at its 4 callers), a0 = the still context, a1 = the TIFF out;
// ImageDescription is ctx + 1384 (32 B), the art code u16 ctx + 28416. A film build names the look; stock keeps the description
export const EXIF = { fn: 0x6F59364C, call: [0xf0, 36], ctx: 0x00014000, out: 0x0001C000, desc: 1384, code: 28416 };
export const LOOK_NAMES = { 70: 'LEICA M', 69: 'PRO-MIST', 71: 'ORANGE & TEAL', 72: 'EVERYTHING', 74: 'TRI-X 400', 73: 'CINE 800' };
export const EXIF_CODES = [0, 69, 70, 71, 72, 73, 74, 78, 79, 80, 81, 82, 83, 84, 86, 88];
export const MARKER = 'PEN serializer fixture'.padEnd(31) + '\0';
// the name a film build writes for an art code: LV codes 69-74, still codes 78-83 (= LV + 9); others keep the description
export function exifName(code) {
  const lv = code >= 78 && code <= 83 ? code - 9 : code;
  return LOOK_NAMES[lv] ? LOOK_NAMES[lv].padEnd(31) + '\0' : MARKER;
}
export const namesFilms = (p) => Object.values(p.exif).some((d) => d[0] !== MARKER);
// the ImageDescription values of a TIFF (IFD0 tag 0x10E, ASCII, 32 B)
export function descriptions(tiff) {
  const b = Buffer.from(tiff), out = [];
  if (b.readUInt32LE(0) !== 0x002a4949) return ['not a TIFF'];
  const ifd = b.readUInt32LE(4);
  for (let i = 0; i < b.readUInt16LE(ifd); i++) {
    const pos = ifd + 2 + 12 * i;
    if (b.readUInt16LE(pos) === 0x10e) out.push(b.toString('latin1', b.readUInt32LE(pos + 8), b.readUInt32LE(pos + 8) + b.readUInt32LE(pos + 4)));
  }
  return out;
}
// live-view aids (#129 #130 #136): the marks plane, id 0x1F01 (buf_addr 0x6F2045D1, clear 0x6F5594CB), the palette 0x604707AC
// (8 x RGBx), the fixed live-view font table 0xAFCB72A4 (block 1 offset 0x32F84, 11 fonts), FRAMES 0x6F5CC004
export const AIDS = { bufAddr: 0x6F2045D1, clear: 0x6F5594CB, planeId: 0x1F01, plane: 0xAEDF0400, planeLen: 76800, palette: 0x604707AC,
  fonts: 0xAFCB72A4, fontsOff: 0x32F84, fontCount: 11 };
// the stock palette at start-up (0x6F557DFD): 1 white, 2 green, 3 orange (face frames), 4-7 free (D1: peaking 4, outline 5, zebra 6)
export const STOCK_PALETTE = [[0, 0, 0], [255, 255, 255], [0, 255, 0], [255, 75, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0]];
export const LV_ENTRY = '004208fca430094760';       // clr d0; mov d0,(8,sp); mov (0x60470930),d0
export const CALL = { get: [0xc0, 12], set: [0xe0, 16], info: [0xc0, 12], lvWait: [0x00, 12], battCheck: [0x80, 8], battMark: [0x00, 4], battIcon: [0xc0, 12] };
// the live-view cells the 2.7 features use: [address, bytes]
export const CELLS = {
  movTimeout: [0x60470930, 4], mf: [0x603F85E1, 1], focusLv: [0x603F85EA, 1], layout: [0x60453D24, 2], shownKind: [0x6046F5C6, 1],
  outA: [0x6046F5C4, 1], outB: [0x6046F5C5, 1], gate: [0x6046F5BC, 1], faceOwner: [0x6046D1C5, 1], output: [0x60470A4D, 1],
  pictureTop: [0x60470836, 2], pictureTopA: [0x60470830, 2], frameIdx: [0x60470E64, 4], takeFcsPtr: [0x603F85DC, 4],
};
// what the stock control must read in live view with a fresh settings bank and an empty card (S-AF, no EVF, plain live view); frameIdx turns with the frames
export const LIVE = { movTimeout: 30000, mf: 0, focusLv: 1, layout: 5, gate: 1, outA: 0, outB: 0, output: 1, takeFcsPtr: 0x603F85E0 };
export const COMPARED = ['movTimeout', 'mf', 'focusLv', 'layout', 'outA', 'outB', 'gate', 'output', 'pictureTop', 'pictureTopA', 'takeFcsPtr'];
// settings: [info id, prm tag] (#127 0.3)
export const ROWS_DEFAULTS = { [0x30C1]: 0 };
export const IDS = [[40, 0x8321], [71, 0x8612], [175, 0x9481], [398, 0x3081], [401, 0x30C1], [431, 0x3151]];
export const TAGS = [0x9481, 0x3081, 0x3151, 0x8321, 0x8612, 0x30C1, 0x9A21, 0xC011, 0x81F1];
// the error-log codes stock leaves in this lab: no adjustment data (2a001001), no sensor (0a012003, 25000502)
export const STOCK_ERRORS = [0x2a001001, 0x0a012003, 0x25000502];

export function stockMark(cls, level, flag) {
  if (!(cls & 512)) return 255;
  if (level === 100) return flag === 1 ? 100 : 255;
  return [75, 50, 1].includes(level) ? level : 255;
}
// the live-view icon's answer (0x6F3A6721, d0 = 1, the live-view caller's): as the mark, but a full pack without the power-on flag
// also gives 255 and any other flag 100
export function stockIcon(cls, level, flag) {
  if (!(cls & 512)) return 255;
  if (level === 100) return flag & 255 ? 100 : 255;
  return [75, 50, 1].includes(level) ? level : 255;
}
export const MARK_CASES = [];
for (const flag of [0, 1, 2]) for (const cls of [512, 256, 0x300, 0]) for (const level of [100, 76, 75, 50, 1, 0]) MARK_CASES.push([cls, level, flag]);

const rel32 = (at, target) => { const r = (target - at) | 0; return [r & 255, (r >>> 8) & 255, (r >>> 16) & 255, (r >>> 24) & 255]; };
export const callBytes = (at, target, regs, frame) => [0xdd, ...rel32(at, target), regs, frame];
export const jmpBytes = (at, target) => [0xdc, ...rel32(at, target)];

// byte ranges of block 0 where the candidate differs from stock, as [start, end) addresses, gaps up to 16 bytes joined
export function diffRanges(rom, stock, base = BASE) {
  const out = [];
  for (let i = 0; i < rom.length; i++) {
    if (rom[i] === stock[i]) continue;
    const last = out.at(-1);
    if (last && base + i - last[1] <= 16) last[1] = base + i + 1; else out.push([base + i, base + i + 1]);
  }
  return out;
}
// the parts of `ranges` no load covers (loads: [start, end) run-time addresses the reset code and the loaders filled)
export function notLoaded(ranges, loads) {
  let rest = ranges.map((r) => [...r]);
  for (const [a, b] of loads) rest = rest.flatMap(([s, e]) => (b <= s || a >= e ? [[s, e]] : [[s, Math.min(e, a)], [Math.max(s, b), e]].filter(([x, y]) => x < y)));
  return rest;
}

// --- judging (pure)
export function startupChecks(o) {
  const t0 = o.throughStartMs ?? Infinity, after = (l) => l.filter((x) => x > t0).length;
  const frameRets = o.waitReturns.filter((r) => r.ms > t0 && r.d0 & 1).length;
  return [
    ['start: both kernels, Usr1_1, Pr2, prompt, no updater, no fault', o.stop === 'labtime' && o.cpu1Started && !o.cpu1Parked && o.console && !o.firmup, `stop ${o.stop}`],
    ['start-up site 0x6F1BB2FB passed once, its callee returns', o.startSite === 1 && o.startCallee === 1 && o.startBack === 1, `${o.startSite} / ${o.startCallee} / ${o.startBack}`],
    ['live view started natively (TAKE_FUNC 0x19)', o.liveStart && !o.liveFaked, o.liveStart ? 'issued' : 'not issued'],
    ['through start: wait time-out 30000', Number.isFinite(t0) && o.cells.movTimeout === 30000, `at ${o.throughStartMs} ms, cell ${o.cells.movTimeout}`],
    ['frames set the mov task\'s event flag', after(o.frameBits) >= 50, `${after(o.frameBits)}`],
    ['the wait wrapper returns with the frame bit', frameRets >= 50, `${frameRets} of ${o.waitReturns.length} returns`],
    ['every return keeps sp, d2, d3, a2, a3', o.waitReturns.length > 0 && o.waitReturns.every((r) => r.ok), `${o.waitReturns.filter((r) => !r.ok).length} wrong`],
    ['hook site reached and replay returns (0x6F559FF4 -> 0x6F559FFD)', o.waitEntries.length > 0 && o.backHits === o.waitEntries.length, `${o.waitEntries.length} entries, ${o.backHits} returns`],
    ['replay leaves (8,sp) = 0 and d0 = the time-out', o.backBad === 0, `${o.backBad} wrong`],
    ['displayed buffers are the FRAMES table', o.displayBases.length === 3 && o.displayBases.every((b) => o.frames.includes(b)), o.displayBases.map((b) => b.toString(16)).join(' ')],
    ['GUI keeps polling in live view', after(o.eventTimes) >= 50, `${after(o.eventTimes)} events`],
    ['battery check and live-view icon routine run', o.battChecks >= 1 && o.battIcons >= 1, `${o.battChecks} / ${o.battIcons}; mark 0x6F3A5374 ${o.battMarks}`],
    ['the stock battery icon is drawn on both planes', o.icon.every((n) => n >= 200), `${o.icon.join(' / ')} pixels`],
    ['OSD draws, every command known', o.osdBitmaps >= 100 && o.osdUnknown.length === 0, `${o.osdBitmaps} bitmaps ${o.osdUnknown.slice(0, 2).join('; ')}`],
    ['no refused access, no new error-log code', o.denied === 0 && o.errors.every((x) => STOCK_ERRORS.includes(x)), `${o.denied} refused; ${[...new Set(o.errors)].map((x) => x.toString(16)).join(' ')}`],
    ['every changed byte is loaded by the camera\'s own copies', o.missing.length === 0, o.missing.slice(0, 3).map(([a, b]) => `${a.toString(16)}-${b.toString(16)}`).join(' ')],
    ['the copy tail survives (menu canary)', o.tailChanged === 0, `${o.tailBytes} bytes, ${o.tailChanged} changed, copy end ${o.segEnd.toString(16)}`],
  ];
}
// expect: {tag: value} defaults a build declares (rows: PEAKING LVL 401 = tag 0x30C1 stored 1 -> 0, #136 6.1)
export function probeChecks(p, control = null, expect = {}) {
  const out = [], vs = (v) => (control ? `stock ${v}` : 'control');
  for (const [tag, v] of Object.entries(p.tags)) out.push([`prm get 0x${Number(tag).toString(16)} = ${v}`, Number.isInteger(v) && (!control || (tag in expect ? expect[tag] === v : control.tags[tag] === v)), tag in expect ? `declared ${expect[tag]}` : vs(control?.tags[tag])]);
  for (const [id, tag] of IDS) out.push([`info ${id} = prm 0x${tag.toString(16)}`, Number.isInteger(p.ids[id]) && p.ids[id] === p.ids[`tag${tag}`], `${p.ids[id]}`]);
  if (!control) for (const [k, v] of Object.entries(LIVE)) out.push([`live cell ${k} = ${v}`, p.cells[k] === v, `${p.cells[k]}`]);
  if (control) for (const k of COMPARED) out.push([`live cell ${k}`, p.cells[k] === control.cells[k], `${p.cells[k]}, stock ${control.cells[k]}`]);
  out.push(['wait wrapper called directly (poll): returns, stack kept', p.wait.ok, JSON.stringify(p.wait)]);
  for (const k of Object.keys(p.check)) out.push([`battery check raw/mode ${k}`, p.check[k].ok && (!control || control.check[k].d0 === p.check[k].d0), `${p.check[k].d0}, ${vs(control?.check[k].d0)}`]);
  const bad = p.marks.filter(([c, l, f, got]) => got !== stockMark(c, l, f));
  out.push([`GUI battery mark, ${p.marks.length} cases as stock`, p.marks.length === MARK_CASES.length && bad.length === 0, bad.length ? `first wrong ${JSON.stringify(bad[0])}` : '']);
  const badIcon = p.icons.filter(([c, l, f, got]) => got !== stockIcon(c, l, f));
  out.push([`live-view battery icon, ${p.icons.length} cases as stock`, p.icons.length === MARK_CASES.length && badIcon.length === 0, badIcon.length ? `first wrong ${JSON.stringify(badIcon[0])}` : '']);
  if (p.planeAddr !== undefined) {
    out.push([`plane id 0x1F01 is at 0x${p.planeAddr.toString(16)}`, p.planeAddr === AIDS.plane, '']);
    out.push(['plane clear 0x6F5594CB clears exactly 76,800 B there', p.planeClear, '']);
    if (!control) out.push(['stock leaves the plane empty in live view', p.planeBefore, '']);
    out.push(['palette: entries 1-3 (white, face green / orange) as stock', JSON.stringify(p.palette.slice(1, 4)) === JSON.stringify(STOCK_PALETTE.slice(1, 4)), JSON.stringify(p.palette)]);
    if (!control) out.push(['palette: entries 4-7 free in stock', p.palette.slice(4).every((c) => c.every((v) => v === 0)), '']);
    out.push([`live-view fonts at 0x${AIDS.fonts.toString(16)}: 11 pointers into block 1`, p.fontPtrs.every((a) => a >= 0xAFBF4660 && a < 0xAFF00000) && (!control || control.fonts === p.fonts), p.fontPtrs.map((a) => a.toString(16)).join(' ')]);
  }
  if (p.exif) {
    const film = namesFilms(p);
    const bad = Object.entries(p.exif).filter(([c, d]) => d.length !== 1 || d[0] !== (film ? exifName(Number(c)) : MARKER));
    out.push([`EXIF ImageDescription for ${EXIF_CODES.length} art codes (${film ? 'film names' : 'stock text kept'})`, bad.length === 0 && (!control || control.exif[0][0] === MARKER), bad.length ? `code ${bad[0][0]}: ${JSON.stringify(bad[0][1])}` : '']);
  }
  out.push(['cells restored after the calls', p.restored, '']);
  return out;
}
export const verdict = (rows) => ({ lines: rows.map(([n, ok, d]) => `${ok ? 'PASS' : 'FAIL'}  ${n}${d ? `  (${d})` : ''}`), ok: rows.length > 0 && rows.every(([, ok]) => ok) });

// --- the lab
const STUB = 0x00030000, STACK = 0x0003F000, TRAMP = 0x00030100, TAIL_FILL = 0xA5;

export async function openLab(bin, { ms = 1500, trampoline = false, options = {}, stockRom = null, card = { entries: [] }, language = 1 } = {}) {
  const loads = [[BASE, 0x6F190000]];
  const log = (s) => { const m = /flashread0 vol 0 \S+ -> 0x(\w+) n=0x(\w+)/.exec(s); if (m) { const a = ((parseInt(m[1], 16) & 0x3fffffff) | 0x40000000) >>> 0; loads.push([a, a + parseInt(m[2], 16)]); } };
  const lab = await openBody(bin, { log, rtc: RTC, card: await cardImage(card), ...options }, (rom) => {
    if (!trampoline) return;
    const o = A.lvWait - BASE;
    if (Buffer.from(rom.subarray(o, o + 9)).toString('hex') !== LV_ENTRY) throw new Error('trampoline: the site is not stock');
    rom.set([...jmpBytes(A.lvWait, TRAMP), 0xcb, 0xcb, 0xcb, 0xcb], o);
  });
  // S-LANGUAGE (language: the camera's id, 1 = English): the language setting (prm 0x85E1) reads that id; the camera then loads and
  // uses that pack itself. Without it a fresh settings bank starts in Japanese (id 0)
  if (language !== null) { const prev = lab.e.hooks.get(A.prmGet)?.fn; lab.e.hook(A.prmGet, 'S-LANGUAGE', (l, p) => { if ((lab.cpu.R[0] & 0xffff) === 0x85e1) { lab.e.ret(language); return; } return prev?.(l, p); }); }
  if (trampoline) lab.e.wr(TRAMP, [...Buffer.from(LV_ENTRY, 'hex'), ...jmpBytes(TRAMP + 9, A.lvBack)]);
  return { ...lab, ms, trampoline, loads, diff: stockRom ? diffRanges(lab.fw.rom, stockRom) : [] };
}

export function runStart(lab) {
  const { e, cpu, ms } = lab, { R, SP } = cpu, now = () => Number(e.labMs().toFixed(2));
  const o = { waitEntries: [], waitReturns: [], frameBits: [], displayBases: [], backHits: 0, backBad: 0, trampHits: 0, battMarks: 0, battIcons: 0, battChecks: 0, prmCalls: 0, startSite: 0, startCallee: 0, startBack: 0 };
  let pending = null, live = true;
  const on = (pc, name, f) => { const prev = e.hooks.get(pc)?.fn; e.hook(pc, name, (l, p) => { if (live) f(); return prev?.(l, p); }); };
  const keep = () => [R[SP], R[2], R[3], R[6], R[7]];
  on(A.lvWaitCall, 'lv-call', () => { pending = keep(); });
  on(A.lvWait, 'lv-wait', () => { o.waitEntries.push(now()); });
  on(A.lvBack, 'lv-back', () => { o.backHits++; if (e.r32((R[SP] >>> 0) + 8) !== 0 || R[0] !== (e.r32(A.movTimeout) | 0)) o.backBad++; });
  on(A.lvWaitRet, 'lv-ret', () => { const k = keep(); o.waitReturns.push({ ms: now(), d0: R[0] | 0, ok: pending !== null && k.every((v, i) => v === pending[i]) }); pending = null; });
  on(A.frameBit, 'frame-bit', () => { o.frameBits.push(now()); });
  on(A.throughStart, 'through-start', () => { o.throughStartMs ??= now(); });
  on(A.battMark, 'batt-mark', () => { o.battMarks++; });
  on(A.battIcon, 'batt-icon', () => { o.battIcons++; });
  on(A.battCheck, 'batt-check', () => { o.battChecks++; });
  on(A.startCallee, 'start-callee', () => { o.startCallee++; });
  on(A.startSite + 7, 'start-back', () => { o.startBack++; });
  if (lab.trampoline) on(TRAMP, 'lv-tramp', () => { o.trampHits++; });
  // the start-up site runs after the segment copies: the tail behind the copy end gets the canary there
  let tail = null;
  on(A.startSite, 'start-site', () => {
    if (o.startSite++) return;
    const end = Math.min(e.r32(A.segEnd), A.tailEnd);
    o.segEnd = e.r32(A.segEnd);
    const plain = (end + 3) & ~3;
    if (A.tailEnd > plain) e.wr(plain, new Uint8Array(A.tailEnd - plain).fill(TAIL_FILL));
    tail = e.rd(0x6F4EF780, A.tailEnd - 0x6F4EF780).slice();
  });
  e.wHooks.set(A.displayBase, (v) => { const p = (v | 0x80000000) >>> 0; if (!o.displayBases.includes(p) && o.throughStartMs) o.displayBases.push(p); });
  let r;
  try { r = e.run({ maxLabMs: ms, maxMs: 2 * 3600 * 1000 }); } catch (x) { r = { why: 'exception', message: String(x.message) }; }
  live = false;
  const c1 = e.m.cores.state(), t19 = e.takeLog.filter((l) => /queue 111 cmd 19 /.test(l + ' '));
  const nowTail = tail ? e.rd(0x6F4EF780, tail.length) : [];
  Object.assign(o, {
    stop: r.why, message: r.message, cpu1Started: c1.started, cpu1Parked: Boolean(c1.parked), console: ['Usr1_1', 'Pr2', ':-)'].every((t) => e.console.includes(t)), firmup: e.console.includes('[usr]firmup'),
    liveStart: t19.length > 0, liveFaked: t19.some((l) => l.includes('FAKED')), eventTimes: e.evLog.map((x) => x[0]),
    osdBitmaps: e.osd.bitmaps, osdUnknown: e.osd.log.slice(0, 8), denied: e.denied.length,
    errors: e.errLog.map((l) => parseInt(/0x[0-9a-f]+/.exec(l)[0], 16)), cells: readCells(e), icon: iconPixels(e), frames: [0, 4, 8].map((k) => e.r32(A.frames + k)),
    missing: notLoaded(lab.diff, lab.loads), segEnd: o.segEnd ?? 0,
    tailBytes: tail?.length ?? 0, tailChanged: tail ? tail.reduce((n, b, i) => n + (b !== nowTail[i]), 0) : -1,
  });
  return o;
}

export function readCells(e) {
  return Object.fromEntries(Object.entries(CELLS).map(([k, [a, n]]) => [k, n === 1 ? e.r8(a) : n === 2 ? e.r16(a) : e.r32(a)]));
}

// call fn at an idle stop of CPU 0 from a RAM stub (`call fn,[regs],frame`), interrupts off, a private stack, every register
// restored; set: {0: d0, 1: d1, 4: a0, 5: a1}
export function callAt({ e, cpu }, fn, [regs, frame], set = {}, maxInsns = 5_000_000) {
  const { R, SP, PC, PSW } = cpu, saved = R.slice(), at = { ok: false };
  e.wr(STUB, callBytes(STUB, fn, regs, frame));
  e.hook(STUB + 7, 'probe-done', () => 'stop');
  R[PC] = STUB; R[SP] = STACK; R[PSW] &= ~0x800;
  const want = { 2: 0x1234567, 3: 0x2345678, 6: 0x3456789, 7: 0x456789A };        // d2, d3, a2, a3: callee saved
  for (const [k, v] of Object.entries({ ...want, ...set })) R[Number(k)] = v | 0;
  let r;
  try { r = e.run({ maxInsns, maxMs: 3600_000 }); } catch (x) { r = { why: `exception: ${x.message}` }; }
  at.why = r.why === 'fault' ? `fault ${r.code} at ${(r.pc >>> 0).toString(16)}` : r.why; at.d0 = R[0] | 0; at.a0 = R[4] >>> 0;
  at.ok = r.why === 'hook:probe-done' && (R[SP] >>> 0) === STACK && Object.entries(want).every(([k, v]) => k in set || !(regs & 0xf0) || R[Number(k)] === v);
  e.unhook(STUB + 7);
  R.set(saved);
  return at;
}
export function stopAtIdle({ e }) {
  e.onIdle = () => 'stop';
  try { return e.run({ maxLabMs: 200, maxMs: 3600_000 }).why === 'hook:idle'; } finally { e.onIdle = null; }
}

export function probes(lab) {
  const { e } = lab, p = { tags: {}, ids: {}, marks: [], icons: [], check: {}, cells: readCells(e) };
  const val = (r) => (r.ok ? r.d0 : `fault ${r.why}`);
  for (const t of TAGS) p.tags[t] = val(callAt(lab, A.prmGet, CALL.get, { 0: t, 1: 0, 4: 0 }));
  for (const [id, t] of IDS) { p.ids[id] = val(callAt(lab, A.info, CALL.info, { 0: id })); p.ids[`tag${t}`] = val(callAt(lab, A.prmGet, CALL.get, { 0: t, 1: 0, 4: 0 })); }
  const cells = [[A.battLevel, 2], [A.battClass, 2], [A.battFlag, 4], [A.movTimeout, 4]], keep = cells.map(([a, n]) => e.rd(a, n).slice());
  for (const [c, l, f] of MARK_CASES) { e.w16(A.battClass, c); e.w16(A.battLevel, l); e.w32(A.battFlag, f); p.marks.push([c, l, f, val(callAt(lab, A.battMark, CALL.battMark))]); p.icons.push([c, l, f, val(callAt(lab, A.battIcon, CALL.battIcon, { 0: 1 }))]); }
  e.w32(A.movTimeout, 0);
  p.wait = callAt(lab, A.lvWait, CALL.lvWait);
  for (const raw of [900, 700, 560]) for (const mode of [1, 0]) p.check[`${raw}/${mode}`] = callAt(lab, A.battCheck, CALL.battCheck, { 0: raw, 1: mode });
  cells.forEach(([a], i) => e.wr(a, keep[i]));
  // the plane: where the camera's buffer table puts id 0x1F01, and what its clear (draw with 0 boxes) clears
  const pl = AIDS.plane, guard = [e.rd(pl - 64, 64).slice(), e.rd(pl + AIDS.planeLen, 64).slice()], keepPlane = e.rd(pl, AIDS.planeLen).slice();
  p.planeAddr = callAt(lab, AIDS.bufAddr, [0xc0, 20], { 0: AIDS.planeId }).d0 >>> 0;
  p.planeBefore = Buffer.from(keepPlane).every((b) => b === 0);
  e.wr(pl, new Uint8Array(AIDS.planeLen).fill(0x55));
  const cl = callAt(lab, AIDS.clear, [0xf0, 28], { 0: AIDS.planeId, 1: 0, 4: 0, 5: 0 });
  p.planeClear = cl.ok && Buffer.from(e.rd(pl, AIDS.planeLen)).every((b) => b === 0) && Buffer.from(e.rd(pl - 64, 64)).equals(Buffer.from(guard[0])) && Buffer.from(e.rd(pl + AIDS.planeLen, 64)).equals(Buffer.from(guard[1]));
  e.wr(pl, keepPlane);
  p.palette = Array.from({ length: 8 }, (_, i) => [0, 1, 2].map((k) => e.r8(AIDS.palette + 4 * i + k)));
  p.fonts = Buffer.from(e.rd(AIDS.fonts, 4 * AIDS.fontCount)).toString('hex');
  p.fontPtrs = Array.from({ length: AIDS.fontCount }, (_, i) => e.r32(AIDS.fonts + 4 * i));
  p.exif = exifNames(lab);
  p.restored = cells.every(([a, n], i) => Buffer.from(e.rd(a, n)).equals(Buffer.from(keep[i])));
  return p;
}

export function exifNames(lab) {
  const { e } = lab, names = {};
  for (const code of EXIF_CODES) {
    e.wr(EXIF.ctx, new Uint8Array(0x8000)); e.wr(EXIF.out, new Uint8Array(0x10000));
    e.wr(EXIF.ctx + EXIF.desc, Buffer.from(MARKER, 'latin1')); e.w32(EXIF.ctx + 48, 20000); e.w16(EXIF.ctx + EXIF.code, code);
    const r = callAt(lab, EXIF.fn, EXIF.call, { 4: EXIF.ctx, 5: EXIF.out });
    names[code] = r.ok ? descriptions(e.rd(EXIF.out, 0x10000)) : [`fault ${r.why}`];
  }
  return names;
}

// The film names with the Japanese pack (language 0): a KNOWN failing case, not a gate (owner, 2026-12-24, #132 #136: E-P2 2.7 stays
// identical to E-P1 2.7; the fix for every body is #178, 2.8). Reported only
export async function runJapanese(bin) {
  const lab = await openLab(bin, { ms: 1200, language: 0 });
  runStart(lab);
  return stopAtIdle(lab) ? exifNames(lab) : { 0: ['no idle stop'] };
}
export function japaneseNote(names) {
  const bad = Object.entries(names).filter(([c, d]) => d.length !== 1 || ![exifName(Number(c)), MARKER].includes(d[0]));
  return bad.length ? `KNOWN  film names with the Japanese pack: ${bad.length} of ${Object.keys(names).length} codes wrong, first ${bad[0][0]}: ${JSON.stringify(bad[0][1])} (#178, not a gate)`
    : 'KNOWN  film names with the Japanese pack: no fault any more (#178): make it a gate';
}

// Keys in live view (#133 #134 #51): real key presses (the OK switch and the key ladder, e070dev.mjs) on the running camera. Fn with the
// stock assignment (setting 71 = 364, FACE DETECT) turns face detection on; Fn = 398 (IMAGE ASPECT) and 175 (PICTURE MODE): stock does
// nothing (no function code), a build with #133's Fn hook steps the aspect / opens the picture mode strip (it posts OK, 0x02000004);
// OK opens Live Control (layout 8); INFO changes the style; MENU (key 0x85) leaves live view (time-out -1).
export const KEY_EVENTS = { fn: 0x200000d, ok: 0x2000004, info: 0x2000083, menu: 0x2000085 };
export function runKeys(lab) {
  const { e, cpu } = lab, ev = [], out = {};
  e.hook(0x6F1C2CA7, 'key-post', () => { ev.push(cpu.R[0] >>> 0); });
  // #133: the state counts of Live Control descriptors 41 / 42 each time the stock OK handler's body runs (2 = the one-row PICTURE MODE
  // screen a Fn build swaps in, 13 = stock). 0x6F3F0452 is after the handler's 5-byte entry, which a Fn build replays in its stub
  const desc = [];
  { const prev = e.hooks.get(0x6F3F0452)?.fn; e.hook(0x6F3F0452, 'ok-body', (l, p) => { desc.push(`${e.r32(0x6F4A6334)}/${e.r32(0x6F4A634C)}`); return prev?.(l, p); }); }
  const settle = (ms) => { const t = e.labMs(); try { e.run({ maxLabMs: ms, maxMs: 3600_000 }); } catch (x) { out.error = String(x.message); } return e.labMs() - t; };
  const press = (key, name) => {
    ev.length = 0; desc.length = 0;
    e.at(e.labMs() + 1, () => e.press(key)); e.at(e.labMs() + 60, () => e.release(key));
    settle(400);
    out[name] = { events: [...ev], cells: readCells(e), aspect: callAt(lab, A.info, CALL.info, { 0: 398 }).d0, mode: callAt(lab, A.info, CALL.info, { 0: 175 }).d0, fn: callAt(lab, A.info, CALL.info, { 0: 71 }).d0, desc: [...desc] };
  };
  settle(1100);
  press('fn', 'fnFace'); press('fn', 'fnFaceOff');
  callAt(lab, A.infoSet, CALL.set, { 0: 71, 1: 398 }); press('fn', 'fnAspect'); press('fn', 'fnAspect2');
  callAt(lab, A.infoSet, CALL.set, { 0: 71, 1: 175 }); press('fn', 'fnMode');
  if (out.fnMode.cells.layout === 8) press('ok', 'fnModeLeave');          // a screen opened by Fn: OK picks and leaves it (#133 C-N2)
  callAt(lab, A.infoSet, CALL.set, { 0: 71, 1: 364 });
  press('info', 'info'); press('ok', 'ok'); press('ok', 'okBack'); press('k85', 'menu');
  return out;
}
const hasEvent = (r, ev) => r.events.includes(ev);
export function keyChecks(k, control = null) {
  const rows = [
    ['keys: Fn (stock FACE DETECT) turns face detection on, again off', hasEvent(k.fnFace, KEY_EVENTS.fn) && k.fnFace.cells.faceOwner === 0 && k.fnFaceOff.cells.faceOwner === 1, `owner ${k.fnFace.cells.faceOwner} / ${k.fnFaceOff.cells.faceOwner}`],
    ['keys: INFO in live view', hasEvent(k.info, KEY_EVENTS.info) && k.info.cells.movTimeout === 30000, `layout ${k.info.cells.layout}`],
    ['keys: OK opens Live Control (layout 8), OK again leaves it', hasEvent(k.ok, KEY_EVENTS.ok) && k.ok.cells.layout === 8 && k.okBack.cells.layout !== 8, `${k.ok.cells.layout} / ${k.okBack.cells.layout}`],
    ['keys: MENU leaves live view', hasEvent(k.menu, KEY_EVENTS.menu) && k.menu.cells.movTimeout === -1 >>> 0, `${k.menu.cells.movTimeout}`],
    ['keys: no fault', !k.error, k.error ?? ''],
  ];
  const stepped = k.fnAspect.aspect !== k.fnFaceOff.aspect;
  if (!control) {
    rows.push(['keys (stock): Fn = IMAGE ASPECT does nothing', !stepped && k.fnAspect2.aspect === k.fnFaceOff.aspect, `aspect ${k.fnFaceOff.aspect} -> ${k.fnAspect.aspect}`]);
    rows.push(['keys (stock): Fn = PICTURE MODE opens nothing', !hasEvent(k.fnMode, KEY_EVENTS.ok) && k.fnMode.cells.layout === k.fnAspect2.cells.layout, `events ${k.fnMode.events.map((x) => x.toString(16)).join(' ')}`]);
  } else {
    const fnBuild = stepped || hasEvent(k.fnMode, KEY_EVENTS.ok) || (k.fnMode.desc ?? []).includes('2/2');
    rows.push([`keys: Fn = IMAGE ASPECT ${fnBuild ? 'steps the aspect' : 'as stock'}`, fnBuild ? stepped && k.fnAspect2.aspect !== k.fnAspect.aspect : !stepped, `aspect ${k.fnFaceOff.aspect} -> ${k.fnAspect.aspect} -> ${k.fnAspect2.aspect}`]);
    // a Fn build posts the OK press itself (not through the key decoder 0x6F1C2CA7): judged by what opens, the one-row screen (both
    // descriptors at 2 states while the OK body runs), then Live Control (layout 8); the plain OK press must still open the stock 13 states
    const oneRow = (r) => (r.desc ?? []).includes('2/2') && r.cells.layout === 8;
    const stockOk = (k.ok.desc ?? []).length > 0 && k.ok.desc.every((d) => d === '13/13') && (!k.fnModeLeave || k.fnModeLeave.cells.layout !== 8);
    const fnMode = (fnBuild || oneRow(k.fnMode)) ? (hasEvent(k.fnMode, KEY_EVENTS.ok) || oneRow(k.fnMode)) && stockOk : !hasEvent(k.fnMode, KEY_EVENTS.ok) && !oneRow(k.fnMode);
    rows.push([`keys: Fn = PICTURE MODE ${fnBuild || oneRow(k.fnMode) ? 'opens the one-row PICTURE MODE screen, OK the stock Live Control' : 'as stock'}`, fnMode,
      `events ${k.fnMode.events.map((x) => x.toString(16)).join(' ')}; descriptors ${(k.fnMode.desc ?? []).join(' ')}, layout ${k.fnMode.cells.layout}${k.fnModeLeave ? `, after OK ${k.fnModeLeave.cells.layout}` : ''}; OK ${(k.ok.desc ?? []).join(' ')}`]);
  }
  return rows;
}
