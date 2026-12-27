// #175: the E-P3 (E085 1.6) counterparts of the E-P1 2.7 start-up and live-view checks, in om-emu's boot lab
// (emulator/e085/e085.mjs, the E-PM2 lab ported by emulator/gen_e085.py). The image's own code runs from its reset vector:
// the start to live polling with live view's start run natively (S-TAKEAPI faking nothing), then, at an idle stop of
// CPU 0, direct calls of the stock services the 2.7 features use (settings getter, info getter, GUI battery state, the
// live-view wait wrapper). Every address is E085 1.6's (block 0 at 0x6E601420); evidence in
// docs/specs/issue-175-e-p3-emulator-parity.md section 3.
// Pure parts (address table, expected results, judging) are exported for emulator/check_e085_lv.test.mjs; the lab parts
// need third_party/om-emu and are only run through .pen-heavy-tools/heavy.sh.

import { attachFrames, callBytes, jmpBytes } from './frames.mjs';
import { checkMachine } from './boot-result.mjs';
import { checkPreload } from './preload.mjs';
export { callBytes, jmpBytes };

export const BASE = 0x6E601420, ROM_LEN = 0xD7FFC0;
export const STOCK_SHA = 'cbb40cf70deebd5371cc11e52a011efe4738ab245f18634e4cface57070343de';

// the stock services and cells (V: disassembly of the stock block, see the spec)
export const A = {
  getter: 0x6E630D6B,        // settings getter (d0 tag, d1 index, a0 0) -> d0; callers `call ..,[d2,d3],12` (E-P1 0x6F1C0401)
  setter: 0x6E630DB8,        // settings setter (E-P1 0x6F1C044E)
  info: 0x6E85E1D8,          // info getter (d0 id) -> d0; callers `call ..,[d2,d3],16` (E-P1 0x6F34CA1E)
  idTag: 0x6E9B2B60,         // setting id -> prm tag, u32 per id (#138, #166)
  battState: 0x6EBC88C3,     // GUI battery state 0..4; one caller 0x6EB8BD4F `call ..,[d2],8` (E-PM2 0x7E9A040F)
  battModel: 0x6EB8BD4F,     // the GUI battery model update's call of battState
  classApi: 0x6E86B820,      // power source API -> 0x6E735001 movhu (0x6055F46C)
  levelApi: 0x6E86B83D,      // level API -> 0x6E734FDD movhu (0x6055F46A)
  battLevel: 0x6055F46A,     // u16 100 / 75 / 50 / 1 (E-PM2 0x60503A3A, E-P1 0x601F349E)
  battClass: 0x6055F46C,     // u16 0x100 AC, 0x200 / 0x400 battery (E-PM2 0x60503A3C, E-P1 0x601F34A0)
  movLoop: 0x6E89AD71,       // MOV_TASK (task 0x1f) loop (E-PM2 0x7E6C33B5, E-P1 0x6F52F9A3)
  lvWaitCall: 0x6E89AD7C,    // its only call of the wait wrapper: `call 0x6E89AF67,[],12`
  lvWaitRet: 0x6E89AD81,     // the instruction after that call
  lvWait: 0x6E89AF67,        // live-view wait wrapper = the 2.7 hook site (E-P1 0x6F52FB4E)
  lvBack: 0x6E89AF70,        // lvWait + 9: where a hook's replay returns (E-P1 LV_BACK 0x6F52FB57)
  movTimeout: 0x60605E70,    // wait time-out: -1 idle / after through end, 1000 in live view (E-P1 0x6025D328: 60)
  throughStart: 0x6E89B14D,  // `mov d0,(0x60605E70)` with d0 = 1000 on live view's start
  throughRun: 0x6E89C2B1,    // the other 1000 writer
  scam: 0x6E818246,          // S-CAM: the mechanism sequencer's requests (command 7 once per live-view frame)
  battCheck: 0x6E73440E,     // battery check (d0 raw, d1 mode) `[d2],8`, the #42 capture site (E-P1 0x6F1E0FA5); S-BATT in the lab
};
// live-view context cells (#147 sections 2.3-2.5, V addresses): read in the lab with live view running; compared with the
// control except the img shadows (a candidate's plane may own img3)
export const CELLS = {
  dispDev: [0x60604754, 1], gate: [0x60604755, 1], guiSuper: [0x607147A8, 1], guiState: [0x607147A9, 1], camtop: [0x605AED0D, 1],
  flipIdx: [0x6060650C, 4], img1: [0x6034CB10, 4], img2: [0x6034CB14, 4], img3: [0x6034CB18, 4], movTimeout: [0x60605E70, 4],
};
export const CELL_COMPARED = ['dispDev', 'gate', 'guiSuper', 'guiState', 'camtop', 'movTimeout'];
// the 9 entry bytes of the wait wrapper, whole instructions: clr d0; mov d0,(8,sp); mov (0x60605E70),d0
export const LV_ENTRY = '004208fca4705e6060';
// register lists of `call d32,[regs],frame` (the regs byte): [] 0x00, [d2] 0x80, [d2,d3] 0xc0
export const CALL = { getter: [0xc0, 12], info: [0xc0, 16], battState: [0x80, 8], lvWait: [0x00, 12], battCheck: [0x80, 8] };

// the settings the 2.7 features read, by prm tag (E-P1 widgets.mjs / fnar.mjs / rows.mjs tags; E085's table from #138)
export const TAGS = [0x9481, 0x3081, 0x3151, 0x30d1, 0x9a21, 0xc011, 0x8321, 0x81f1, 0x30c1];
// setting ids with their tags (#166 check_pen: the same three)
export const IDS = [[169, 0x9481], [392, 0x3081], [425, 0x3151]];

// The stock GUI battery state (0x6EBC88C3, disassembled): on battery power (bit 512 or 1024) 4 at level <= 1, 3 at <= 50,
// 2 at <= 75, else 1; any other power source 0
export function stockBattState(cls, level) {
  if (!(cls & 0x200) && !(cls & 0x400)) return 0;
  const l = level & 0xff;
  return l <= 1 ? 4 : l <= 50 ? 3 : l <= 75 ? 2 : 1;
}
export const BATT_CASES = [];
for (const cls of [0x100, 0x200, 0x400, 0x300, 0]) for (const level of [100, 76, 75, 51, 50, 2, 1, 0]) BATT_CASES.push([cls, level]);

export function coreStatus(cores) {
  const c1 = cores.state();
  return { cpu1Ran: c1.started && c1.insns > 0, cpu1Parked: Boolean(c1.parked), cpu1Problem: Boolean(cores.problem()) };
}

// --- judging (pure): obs is what a run observed (the lab parts below fill it)
// Start-up to live polling: each [name, ok, detail]
export function startupChecks(obs) {
  const after = (list, t) => list.filter((x) => x > t).length;
  const t0 = obs.throughStartMs ?? Infinity;
  const balanced = obs.waitReturns.length > 0 && obs.waitReturns.every((r) => r.ok);
  return [
    ['start: kernels, Usr1_3, prompt, no fault', obs.stop === 'labtime' && obs.cpu1Ran && !obs.cpu1Parked && !obs.cpu1Problem && obs.usr13 && obs.prompt && !obs.firmup,
      `stop ${obs.stop}, CPU 1 ran: ${obs.cpu1Ran}, parked: ${obs.cpu1Parked}, problem: ${obs.cpu1Problem}`],
    ['live view started natively (TAKE_FUNC 0x19, not faked)', obs.liveStart && !obs.liveFaked && obs.completed && obs.shooting,
      `requests: ${obs.frames.requests}, replies: ${obs.frames.replies}, streams: ${obs.frames.starts}, shooting display: ${obs.shooting}`],
    ['through start: wait time-out 1000', Number.isFinite(t0) && obs.timeoutAfter === 1000, `at ${t0} ms, cell ${obs.timeoutAfter}`],
    ['MOV_TASK passes the wait wrapper in live view', after(obs.waitEntries, t0) >= 5, `${after(obs.waitEntries, t0)} passes after through start`],
    ['every wait returns to the loop with sp and d2/d3/a2/a3 kept', balanced && obs.waitReturns.length >= 4, `${obs.waitReturns.length} returns`],
    ['hook site reached and replay returns (lvWait -> lvBack)', obs.waitEntries.length > 0 && obs.backHits === obs.waitEntries.length, `${obs.waitEntries.length} entries, ${obs.backHits} at lvBack`],
    ['live-view requests and MOV frame wakes', obs.frameCmds >= 100 && obs.frameWakes >= 100 && obs.frameAgeMs <= 100,
      `${obs.frameCmds} requests, ${obs.frameWakes} frame wakes, last wake ${obs.frameAgeMs} ms ago`],
    ['GUI keeps polling in live view (events after through start)', after(obs.eventTimes, t0) >= 10, `${after(obs.eventTimes, t0)} events`],
    ['GUI battery model computed', obs.battModel >= 1, `${obs.battModel}`],
    ['settings and info getters in use', obs.getterCalls > 1000 && obs.infoCalls > 1000, `${obs.getterCalls} / ${obs.infoCalls}`],
    ['OSD engine draws', obs.osdRuns > 0 && obs.osdBitmaps > 0, `${obs.osdRuns} runs, ${obs.osdBitmaps} bitmaps`],
    ['no refused access, no new error-log entry', obs.denied === 0 && obs.errors.every((x) => x === 0x2a001001), `${obs.denied} refused, errors ${obs.errors.map((x) => x.toString(16)).join(',')}`],
  ];
}
// Direct calls at the idle stop, against the stock control's values
export function probeChecks(p, control) {
  const out = [];
  for (const tag of TAGS) {
    const v = p.tags[tag];
    out.push([`getter tag 0x${tag.toString(16)} = ${v}`, Number.isInteger(v) && (!control || control.tags[tag] === v), control ? `stock ${control.tags[tag]}` : 'control']);
  }
  for (const [id, tag] of IDS) out.push([`info id ${id} = getter tag 0x${tag.toString(16)}`, p.ids[id] === p.tags[tag], `${p.ids[id]} vs ${p.tags[tag]}`]);
  const bad = p.batt.filter(([cls, level, got], i) => cls !== BATT_CASES[i]?.[0] || level !== BATT_CASES[i]?.[1] || got !== stockBattState(cls, level));
  out.push([`GUI battery state, ${p.batt.length} cases`, p.batt.length === BATT_CASES.length && bad.length === 0, bad.length ? `first wrong ${JSON.stringify(bad[0])}` : 'all as stock']);
  out.push(['wait wrapper called directly (time-out 0): returns 0, stack kept', p.wait.ok && p.wait.d0 === 0, JSON.stringify(p.wait)]);
  for (const mode of [0, 1]) {
    const r = p.check[mode];
    out.push([`battery check (raw 700, mode ${mode}) returns ${r?.d0}`, r?.ok && r.d0 === (control ? control.check[mode]?.d0 : 512), control ? `stock ${control.check[mode]?.d0}` : 'control']);
  }
  for (const k of CELL_COMPARED) out.push([`context ${k} = ${p.cells[k]}`, p.cells[k] !== undefined && (!control || control.cells[k] === p.cells[k]), control ? `stock ${control.cells[k]}` : 'control']);
  out.push([`take_focus +5 (MF) = ${p.cells.mf}`, p.cells.mf !== undefined && (!control || control.cells.mf === p.cells.mf), control ? `stock ${control.cells.mf}` : 'control']);
  out.push(['cells restored after the calls', p.restored, '']);
  return out;
}
export function verdict(rows) {
  return { lines: rows.map(([n, ok, d]) => `${ok ? 'PASS' : 'FAIL'}  ${n}${d ? `  (${d})` : ''}`), ok: rows.length > 0 && rows.every(([, ok]) => ok) };
}

// --- the lab (impure): om-emu and the generated body
const OM = new URL('../../third_party/om-emu/emu/', import.meta.url);
const STUB = 0x00030000, STACK = 0x0003F000, TRAMP = 0x00030100;

export async function openLab(binFile, { ms = 5000, trampoline = false, card, flashState = null } = {}) {
  const { MODELS } = await import(new URL('src/fw/models.mjs', OM).href);
  const { FACTS, PORTS } = await import(new URL('src/fw/ports.mjs', OM).href);
  MODELS.E085 = { ...MODELS.E101, name: 'E-P3', bin: 'OLY_E_085_1600_0000_0000.BIN', image_base: BASE, rom_len: ROM_LEN, rom_sha256: STOCK_SHA };
  FACTS.E085 = structuredClone(FACTS.E101); FACTS.E085.board.vector_page = 0x6E610000; PORTS.E085 = {};
  process.env.OM_EMU_MODEL = 'E085';
  const host = await import(new URL('host/boot.mjs', OM).href);
  if (card === undefined) {
    const { buildFat16 } = await import(new URL('src/boot/e101card.mjs', OM).href);
    card = buildFat16({ entries: [{ name: 'DCIM', dir: { entries: [] } }] }, { label: 'E085EMU' }).img;
  }
  const { createE085 } = await import('./e085.mjs');
  const cpu = await import(new URL('src/core/cpu.mjs', OM).href);
  const fw = host.readBin(binFile, 'E085');
  checkPreload(fw.rom);
  // the live-view hook replay skeleton: the stock site turned into `jmp TRAMP`, TRAMP replays the 9 bytes and jumps back to
  // lvBack, as a 2.7 build's hook does (a candidate brings its own jmp: trampoline false)
  if (trampoline) {
    const o = A.lvWait - BASE;
    if (Buffer.from(fw.rom.subarray(o, o + 9)).toString('hex') !== LV_ENTRY) throw new Error('trampoline: the site is not stock');
    fw.rom.set([...jmpBytes(A.lvWait, TRAMP), 0xcb, 0xcb, 0xcb, 0xcb], o);
  }
  const e = createE085({ rom: fw.rom, blocks: fw.blocks, takeFake: [], card, flashState });
  // E101 attachCard pulls GIO 0xbe low. E085 reads it in the lens
  // driver (6e7308fb), so restore it high after attaching. UI_IN key 0x121c
  // on port 4 must also be high for the stock no-lens check at 6e720d8d.
  e.pins.set(0xbe, 1);
  e.ports |= 16;
  // SD checks UI_IN key 0x1506 (port 2) at 6e7be0f8.
  if (card) e.ports |= 4;
  else e.ports &= ~4;
  // E085 uses system port 1 and GIO 0xa0 for the two active-low shutter
  // contacts. Both must be released when UI_IN takes its initial samples.
  e.ports |= 2;
  e.pins.set(0xa0, 1);
  // Group 10: the record and CUSTOM2 switches are released at reset.
  e.pins.set(0x05000005, 1);
  e.pins.set(0x0500000b, 1);
  // Bit 2 (key 0x1215): internal flash folded down. A raised,
  // uncharged flash blocks the shutter at 6eca5e24.
  e.pins.set(0x05000011, 1);
  for (const b of [0x99100000, 0x98A00000, 0x9A800000, 0x9AC00000]) e.block(b, '? (boot-e085.mjs E085_BLOCKS)');
  for (const p of [0x2, 0x3]) e.pins.set(p, 1);
  if (trampoline) e.wr(TRAMP, [...Buffer.from(LV_ENTRY, 'hex'), ...jmpBytes(TRAMP + 9, A.lvBack)]);
  return { e, fw, cpu, ms, trampoline, frames: attachFrames(e, cpu), restored: Boolean(flashState) };
}

// A clean boot must show the basic display. The settings banks can also
// restore the stock INFO cycle's histogram or image-only display.
export function shootingDisplay(group, state, image, restored) {
  return group === 2 && image !== 0 && (state === 3 || (restored && (state === 4 || state === 9)));
}

// BootLab advances by four nanoseconds per instruction, in slices of at
// most 20,000. Allow the last slice to cross the lab deadline. A stalled
// lab clock must still stop, and a suspended host must not use CPU time.
function runFor(e, maxLabMs, maxMs) {
  const maxInsns = Math.ceil(maxLabMs * 250000) + 20000;
  return e.run({ maxLabMs, maxInsns, maxMs, clock: cpuMs });
}

export function runStart({ e, cpu, ms, trampoline, frames, restored }) {
  const { R, SP } = cpu, ms0 = () => Number(e.labMs().toFixed(1));
  const obs = { waitEntries: [], waitReturns: [], eventTimes: [], backHits: 0, battModel: 0, getterCalls: 0, infoCalls: 0, trampHits: 0, frameWakes: 0 };
  let pending = null, live = true, lastFrame = -Infinity;
  const on = (f) => () => { if (live) f(); };
  e.hook(A.lvWaitCall, 'lv-call', on(() => { if (!e.onCpu1) pending = [R[SP], R[2], R[3], R[6], R[7]]; }));
  e.hook(A.lvWait, 'lv-wait', on(() => { obs.waitEntries.push(ms0()); }));
  if (trampoline) e.hook(TRAMP, 'lv-tramp', on(() => { obs.trampHits++; }));
  e.hook(A.lvBack, 'lv-back', on(() => { obs.backHits++; }));
  e.hook(A.lvWaitRet, 'lv-ret', on(() => {
    if (R[0] & 1) {
      obs.frameWakes++;
      lastFrame = e.labMs();
    }
    const now = [R[SP], R[2], R[3], R[6], R[7]];
    obs.waitReturns.push({ ms: ms0(), ok: pending !== null && now.every((v, i) => v === pending[i]) });
    pending = null;
  }));
  e.hook(A.throughStart, 'through-start', on(() => { obs.throughStartMs ??= ms0(); }));
  e.hook(A.battModel, 'batt-model', on(() => { obs.battModel++; }));
  e.hook(A.getter, 'getter', on(() => { obs.getterCalls++; }));
  e.hook(A.info, 'info', on(() => { obs.infoCalls++; }));
  let r;
  try { r = runFor(e, ms, 120000); } catch (x) { r = { why: 'exception', message: String(x.message) }; }
  live = false;
  Object.assign(obs, {
    stop: r.why, message: r.message, ...coreStatus(e.m.cores), usr13: /Usr1_3/.test(e.console), prompt: e.console.includes(':-)'),
    firmup: e.console.includes('[usr]firmup'), liveStart: e.takeLog.some((l) => /queue 113 cmd 19 /.test(l + ' ')),
    liveFaked: e.takeLog.some((l) => /queue 113 cmd 19 .*FAKED/.test(l)), timeoutAfter: e.r32(A.movTimeout) | 0,
    // A second successful start can mask a restart loop. No key or
    // dial input is sent during this interval. Count the stream too.
    completed: frames.requests === 1 && frames.replies === 1 && frames.starts === 1, frames: { ...frames },
    frameAgeMs: Math.ceil(e.labMs() - lastFrame),
    shooting: shootingDisplay(e.r8(CELLS.guiSuper[0]), e.r8(CELLS.guiState[0]), e.r32(CELLS.img1[0]), restored),
    frameCmds: frames.commands, eventTimes: e.evLog.map((x) => x[0]), osdRuns: e.osd.runs, osdBitmaps: e.osd.bitmaps,
    denied: e.denied.length, errors: e.errLog.map((l) => parseInt(l.split(' ').find((w) => w.startsWith('0x')), 16)),
  });
  return obs;
}

// heavy.sh suspends the entire process under load. Charge the
// watchdog for host CPU time only. The guest's clock and IRQs use lab time.
function cpuMs() {
  const { user, system } = process.cpuUsage();
  return (user + system) / 1000;
}

export function replayFor(e, maxLabMs) {
  const result = runFor(e, maxLabMs, 60000);
  if (result.why === 'labtime' || result.why === 'hook:idle') checkMachine(e);
  return result;
}

// call fn natively at an idle stop of CPU 0: interrupts off, a private stack, `call fn,[regs],frame` from a RAM stub,
// stopped behind it; every register restored afterwards. set: {d0, d1, a0, ...} by register index
export function callAt({ e, cpu }, fn, [regs, frame], set = {}) {
  const { R, SP, PC, PSW } = cpu;
  const saved = R.slice();
  e.wr(STUB, callBytes(STUB, fn, regs, frame));
  e.hook(STUB + 7, 'probe-done', () => 'stop');
  R[PC] = STUB; R[SP] = STACK; R[PSW] &= ~0x800;
  for (const [k, v] of Object.entries(set)) R[Number(k)] = v | 0;
  let r;
  try { r = e.run({ maxInsns: 2_000_000, maxMs: 60000, clock: cpuMs }); } catch (x) { r = { why: 'exception: ' + x.message }; }
  const out = { ok: r.why === 'hook:probe-done' && (R[SP] >>> 0) === STACK, d0: R[0] | 0, why: r.why };
  e.unhook(STUB + 7);
  R.set(saved);
  if (out.ok) checkMachine(e);
  return out;
}

export function stopAtIdle({ e }) {
  e.onIdle = () => 'stop';
  let r;
  try { r = replayFor(e, 200); } finally { e.onIdle = null; }
  return r.why === 'hook:idle';
}

export function readCells(e) {
  const c = {};
  for (const [k, [a, n]] of Object.entries(CELLS)) c[k] = n === 1 ? e.r8(a) : e.r32(a) | 0;
  const tf = e.r32(0x60575E04);
  c.mf = tf ? e.r8(tf + 5) : undefined;           // take_focus pointer, u8 at +5: 1 = MF (#147 2.5)
  return c;
}

export function probes(lab) {
  const { e } = lab, p = { tags: {}, ids: {}, batt: [], wait: null, restored: false, cells: readCells(e), check: {} };
  for (const tag of TAGS) { const r = callAt(lab, A.getter, CALL.getter, { 0: tag, 1: 0, 4: 0 }); p.tags[tag] = r.ok ? r.d0 : `fault ${r.why}`; }
  for (const [id] of IDS) { const r = callAt(lab, A.info, CALL.info, { 0: id }); p.ids[id] = r.ok ? r.d0 : `fault ${r.why}`; }
  const keep = [e.r16(A.battLevel), e.r16(A.battClass), e.r32(A.movTimeout)];
  for (const [cls, level] of BATT_CASES) {
    e.w16(A.battClass, cls); e.w16(A.battLevel, level);
    const r = callAt(lab, A.battState, CALL.battState);
    p.batt.push([cls, level, r.ok ? r.d0 : `fault ${r.why}`]);
  }
  e.w16(A.battLevel, keep[0]); e.w16(A.battClass, keep[1]);
  e.w32(A.movTimeout, 0);                          // TMO_POL: the wait returns at once
  p.wait = callAt(lab, A.lvWait, CALL.lvWait);
  e.w32(A.movTimeout, keep[2]);
  // Exercise the guest classifier directly, then restore the lab power
  // supply. Without calibration data the next poll reports a flat battery.
  const supply = e.hooks.get(A.battCheck);
  e.unhook(A.battCheck);
  try {
    for (const mode of [1, 0]) p.check[mode] = callAt(lab, A.battCheck, CALL.battCheck, { 0: 700, 1: mode });
  } finally {
    e.hook(A.battCheck, supply.name, supply.fn);
    e.w16(A.battLevel, keep[0]); e.w16(A.battClass, keep[1]);
  }
  p.restored = e.r16(A.battLevel) === keep[0] && e.r16(A.battClass) === keep[1] && e.r32(A.movTimeout) === keep[2];
  return p;
}
