// #113: run the candidate's own art post-pass dispatcher, Soft Focus / Grainy / Pin Hole post-passes, the #113 gates, the v25
// vignette module (TA, P, SEL, VIG, TS, TG) and the stock map builder and apply, on a flat 4032 x 3024 YCbCr buffer, still after
// still, with the map key stored between stills as the camera does (0x6F56F408). Modelled: the hardware jobs (develop, resize,
// blend, grain texture; the ones that write the shared scratch 0xA33E4A60 fill it with junk, as the glow and the grain do), the
// heap, and the preview maker 0x6F56F682 (recorded with the buffer it would read). Not modelled: the D-cache, the encoder, the
// drive / burst machinery, timing. docs/specs/issue-113-art-2-5-vignette.md, "Emulator check".
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

const base = 0x6f191420, H = 0x60300000, SP = 0x60380000;
const CTX = 0x60320000, OBJ = 0x60330000, POOL = 0x60340000, CANCEL = 0x60350000, HEAP = 0x603c0000;
const DISPATCH = 0x6f56eb62, KEY_STORE = 0x6f56f408, KEY = 0x602682f0, PREVIEW = 0x6f56f682;
const BUILD = 0x6f1ed58f, APPLY = 0x6f1ed8fa, CLEAR = 0x6f1ed57e, DITHER = 0x6f1ed554, TEXTURE = 0x6f56fb20;
const IMAGE = 0xa1c0d260, W = 4032, HT = 3024, SCRATCH = 0xa33e4a60, MAP_BYTES = 3048200;
const SITE_S = 0x6f56f89a, SITE_G = 0x6f56fb15, TS = 0x6f1b3f7e, TG = 0x6f1b3f88, SF_RET = 0x6f56f89f, GR_RET = 0x6f56fb1a;
const RECTAB = 0x6f1b3e84, SENTINEL = [0x11111111, 0x22222222, 0x33333333, 0x44444444];   // d2 d3 a2 a3
export const ranges = [[0x6f1b3f92, 54], [SITE_S, 5], [SITE_G, 5]];                    // the #113 bytes

// Look tables, Q10, entry 24 = the crop corner. T1 is stock Pin Hole's (corner 47).
const T1 = [1024,1024,1024,1023,1012,994,967,931,888,840,786,729,668,605,540,474,409,347,288,233,184,140,102,71,47,31,20,15,12,11,10,9,8,8,7,7,6,6,5,5,5,4,4,4,3,3,3,3,2,2,2,2,2,2,1,1,1,1,1,1,1,1,1,1];
// flat to entry 2 (the centre keeps 1024), then a straight line to `corner` at entry 24
const linear = corner => Array.from({length:64}, (_, i) => i <= 2 ? 1024 : Math.max(0, Math.round(1024 - (i - 2) * (1024 - corner) / 22)));
export const tables = {2:T1, 5:linear(512), 6:linear(256)};
const slotOf = {69:2, 78:2, 74:5, 83:5, 73:6, 82:6};

// The stills, in order. `on`: the slot's enable word (0 = no vignette in the look). All at size 17 (4032 x 3024) and aspect 1 (no
// crop), so a Pin Hole map has the same header as the one VIG leaves: only the key (P) can make Pin Hole rebuild it after ART 2 / 5.
// The no-vignette stills come first, so a gate that does not take the stock path fails in seconds.
export const stills = [
  {id:'art2-none', code:69, on:0}, {id:'art5-none', code:74, on:0},
  {id:'art2', code:69, on:1}, {id:'art6-after-art2', code:73, on:1}, {id:'art6-cached', code:73, on:1},
  {id:'art5', code:74, on:1}, {id:'art5-again', code:74, on:1}, {id:'art6-after-art5', code:73, on:1},
  {id:'art2-78', code:78, on:1}, {id:'art5-83', code:83, on:0x8000},
];

const ret = {0x6f56f446:'dff01c', 0x6f5748be:'dfb00c', 0x6f1ecd84:'dfa00c', 0x6f572be0:'dff010', 0x6f5666e1:'dfa008',
  [TEXTURE]:'dff018', 0x6f56fb83:'dff010', 0x6f2001a6:'dfc018', 0x6f200224:'dfc00c', [PREVIEW]:'dff03c',
  0x6f1a0682:'df0004', 0x6f1a0691:'df8008'};

const rel32 = (at, to) => { const b = Buffer.alloc(4); b.writeInt32LE((to - at) | 0); return b.toString('hex'); };
const target = (main, at) => at + main.readInt32LE(at - base + 1);

export function setup({mem, cpu, it}, main) {
  mem.initMemory(40 << 20);
  it.resetInterp();
  for (const [addr, size, off] of [[0x60000000,0x400000,0], [0x6f190000,0x540000,0x400000],
    [0xa1c00000,0x1b00000,0xa00000], [0x61c00000,0x1b00000,0xa00000]])       // 0x61.. is the cached view of 0xa1..
    mem.addRegion({base:addr, size, kind:mem.K_RAM, off:mem.DRAM_OFF + off, name:'artvig'});
  mem.dbgWrite(base, main);
  for (const [pc, bytes] of Object.entries(ret)) mem.dbgWrite(Number(pc), Buffer.from(bytes, 'hex'));
  mem.dbgWrite(H, Buffer.from('dd' + rel32(H, DISPATCH) + 'a00c' + 'cb' + 'dd' + rel32(H + 8, KEY_STORE) + '0000', 'hex'));
  const flat = Buffer.alloc(W * HT * 2);
  for (let i = 0; i < flat.length; i += 4) { flat[i] = flat[i + 2] = 200; flat[i + 1] = flat[i + 3] = 128; }
  const junk = Buffer.alloc(MAP_BYTES - 8, 0x5a);
  for (const [slot, t] of Object.entries(tables)) t.forEach((g, i) => mem.st16(record(mem, slot) + 2 + 2 * i, g));
  mem.st32(OBJ + 4, CANCEL); mem.st32(OBJ + 76, CTX); mem.st16(OBJ + 114, 0); mem.st32(CANCEL, 0);
  let log;
  const services = {
    0x6f1ecd84: () => { mem.dbgWrite(IMAGE, flat); return 0; },                  // develop
    0x6f572be0: () => { if (mem.ld32(cpu.R[cpu.A0 + 1] + 8) >>> 0 === SCRATCH) scribble(); return 0; },  // resize: the glow
    [TEXTURE]: () => { log.texture++; scribble(); return 0; },                    // grain texture
    0x6f2001a6: () => HEAP,
    0x6f1a0682: () => { cpu.R[cpu.A0] = POOL; return POOL; },
    [PREVIEW]: () => { log.previews.push({a0:cpu.R[cpu.A0] >>> 0, ...sample(mem, ...(log.build ?? [W, HT]))}); return 0; },
    [DITHER]: () => { log.dither++; },
    [CLEAR]: () => { log.clears.push(log.dither); },
    [BUILD]: () => { const s = cpu.R[cpu.A0]; log.build = [8, 10, 12, 14].map(o => mem.ld16(s + o)); log.table = mem.ld32(0x6f1b3e80) >>> 0; },
    [APPLY]: () => { log.apply++; },
  };
  // The glow / grain over the map area, all but its 8-byte header: a map left there would pass the builder's header test, so only
  // a cleared header (VIG) or an invalidated key (P) can stop it being applied.
  const scribble = () => { log.scribbles++; mem.dbgWrite(SCRATCH + 8, junk); };
  // A modelled call returns 0 (done) unless its service says otherwise; a probe on real code changes nothing.
  const hook = pc => { const r = services[pc] ? services[pc]() : ret[pc] ? 0 : undefined; if (r !== undefined) cpu.R[cpu.D0] = r; };

  function call(pc, stop, a0) {
    cpu.resetCpu(1e9);
    it.setProbes([...Object.keys(services).map(Number), ...Object.keys(ret).map(Number)], hook);
    it.setBreakpoints([stop]);
    cpu.R[cpu.PC] = pc; cpu.R[cpu.SP] = SP; cpu.R[cpu.A0] = a0;
    [2, 3, cpu.A0 + 2, cpu.A0 + 3].forEach((r, i) => { cpu.R[r] = SENTINEL[i]; });
    const result = it.run(cpu.S.limit);
    assert.equal(result, it.RUN_BP, `stopped at 0x${(cpu.R[cpu.PC] >>> 0).toString(16)} ${cpu.S.fault ?? ''}`);
    assert.equal(cpu.R[cpu.PC] >>> 0, stop);
    assert.equal(cpu.R[cpu.SP], SP, 'stack pointer');
    assert.deepEqual([2, 3, cpu.A0 + 2, cpu.A0 + 3].map(r => cpu.R[r]), SENTINEL, 'callee-saved registers');
    return cpu.S.insns;
  }

  return {
    still({code, on, size = 17, aspect = 1}) {
      log = {code, previews:[], clears:[], dither:0, apply:0, texture:0, scribbles:0, build:null, table:null};
      mem.st16(record(mem, slotOf[code]), on);
      mem.st16(CTX + 28192, 0); mem.st16(CTX + 28216, code); mem.st16(CTX + 28220, size); mem.st8(CTX + 28274, aspect);
      log.insns = call(H, H + 7, OBJ);
      log.status = cpu.R[cpu.D0] & 0xffff;
      log.done = (mem.ld16(CTX + 28192) & 256) !== 0;
      log.after = sample(mem, ...(log.build ?? [W, HT]));
      call(H + 8, H + 15, CTX);
      log.key = [0, 2, 4].map(o => mem.ld16(KEY + o));
      log.state = digest(mem);
      return log;
    },
    gate(site, value) {                       // the gate alone: SS / GS entered from its site's jmp with each enable value
      const [rec, back, tail] = site === SITE_S ? [record(mem, 2), SF_RET, TS] : [record(mem, 5), GR_RET, TG];
      mem.st16(rec, value);
      log = {previews:[]};
      cpu.resetCpu(1000);
      it.setProbes([PREVIEW], hook);
      it.setBreakpoints([back, tail]);
      cpu.R[cpu.PC] = target(main, site); cpu.R[cpu.SP] = SP; cpu.R[cpu.A0] = OBJ;
      [2, 3, cpu.A0 + 2, cpu.A0 + 3].forEach((r, i) => { cpu.R[r] = SENTINEL[i]; });
      assert.equal(it.run(cpu.S.limit), it.RUN_BP);
      assert.equal(cpu.R[cpu.SP], SP);
      assert.deepEqual([2, 3, cpu.A0, cpu.A0 + 2, cpu.A0 + 3].map(r => cpu.R[r] >>> 0), [...SENTINEL.slice(0, 2), OBJ, ...SENTINEL.slice(2)].map(x => x >>> 0));
      return {pc:cpu.R[cpu.PC] >>> 0, previews:log.previews.length};
    },
  };
}

function record(mem, slot) {
  const code = Object.keys(slotOf).find(c => slotOf[c] === Number(slot));
  return mem.ld32(RECTAB + 4 * (code - 69)) >>> 0;
}

// Mean luma (bytes 0 and 2 of each word) of an 8 x 8 patch at the top-left and bottom-right corners and the centre of the
// w x h image at IMAGE (stride 2w); `chroma`: every chroma byte of the three patches is 128.
function sample(mem, w, h) {
  const patch = (x0, y0) => {
    let sum = 0, chroma = true;
    for (let y = y0; y < y0 + 8; y++) {
      const row = mem.dbgRead(IMAGE + y * 2 * w + 2 * x0, 16);
      for (let i = 0; i < 16; i += 2) { sum += row[i]; chroma &&= row[i + 1] === 128; }
    }
    return [sum / 64, chroma];
  };
  const [[tl, c1], [br, c2], [mid, c3]] = [patch(0, 0), patch(w - 8, h - 8), patch(w / 2 - 4, h / 2 - 4)];
  return {corner:(tl + br) / 2, centre:mid, chroma:c1 && c2 && c3};
}

function digest(mem) {                         // RAM and the image / preview / scratch area; the stack window left out
  const ram = Buffer.from(mem.dbgRead(0x60000000, 0x400000));
  ram.fill(0, SP - 0x1000 - 0x60000000, SP - 0x60000000);
  return createHash('sha256').update(ram).update(mem.dbgRead(0xa1c00000, 0x1b00000)).digest('hex');
}

const ratio = r => r.corner / r.centre;
const near = (got, want, what) => assert.ok(Math.abs(got - want) < 0.02, `${what}: corner / centre ${got.toFixed(3)}, want ${want.toFixed(3)}`);

// A still whose look has a vignette: the slot's own table on the photo and on the preview, luma only.
export function checkVignette(r, slot) {
  const want = tables[slot][24] / 1024;
  assert.ok(r.apply === 1 && r.build !== null, `ART ${slot} (code ${r.code}): vignette not applied`);
  assert.equal(r.table, r.tableFor, `ART ${slot}: the map is not built from the slot's table`);
  assert.equal(r.status, 0);
  assert.ok(r.done, 'post-pass done flag');
  assert.equal(r.after.centre, 200, 'centre changed');
  assert.ok(r.after.chroma, 'chroma changed');
  near(ratio(r.after), want, `ART ${slot} photo`);
  assert.equal(r.previews.length, 1, 'one preview');
  assert.equal(r.previews[0].a0, OBJ, 'preview object');
  near(ratio(r.previews[0]), want, `ART ${slot} preview (made after the vignette)`);
}

// Map rebuilt (header cleared, then built with the dither running) or reused (no clear, no dither).
const rebuilt = r => r.clears.length > 0 && r.dither > 1000;

// Every still of `cand` against the same still of `ctl` (overlays14, the build before #113).
export function checkStill(s, cand, ctl) {
  assert.deepEqual(cand.key, [s.code, 17, 1], 'map key after the still');
  if (!s.on) {
    // The look has no vignette: the stock call. Same memory and preview as before #113; five instructions more (jmp, movhu, cmp,
    // bne, jmp back), the stock call itself unchanged.
    assert.equal(cand.apply, 0, `ART ${slotOf[s.code]} without a vignette: the vignette code ran`);
    assert.deepEqual(cand.previews, ctl.previews, 'preview');
    assert.equal(cand.state, ctl.state, 'memory after the still differs from the build before #113');
    assert.equal(cand.insns - ctl.insns, 5, `ART ${slotOf[s.code]} without a vignette: not the stock path plus the gate`);
    return;
  }
  checkVignette(cand, slotOf[s.code]);
  if (slotOf[s.code] === 6) {
    // Pin Hole path: the map is reused only after a Pin Hole still with the same key; a map left by ART 2 / ART 5 never is.
    assert.equal(rebuilt(cand), s.id !== 'art6-cached', `${s.id}: map ${rebuilt(cand) ? 'rebuilt' : 'reused'}`);
  } else {
    // VIG clears the header first: always rebuilt, over whatever the glow or the grain left in the scratch
    assert.ok(rebuilt(cand) && cand.clears[0] === 0, `${s.id}: map not rebuilt from a cleared header`);
    assert.deepEqual(cand.build, [W, HT, W, HT], `${s.id}: not the 4032 x 3024 buffer`);
    if (slotOf[s.code] === 5) assert.equal(cand.texture, 1, 'grain texture made every still');
  }
}

export function runStills(core, main, check = () => {}) {
  const run = setup(core, main), out = [];
  for (const s of stills) {
    const r = run.still(s);
    r.tableFor = record(core.mem, slotOf[s.code]) + 2;
    check(s, r, out.length);
    out.push(r);
  }
  return out;
}

export function checkGates(core, main) {
  const run = setup(core, main);
  const seen = {};
  for (const [site, back, tail] of [[SITE_S, SF_RET, TS], [SITE_G, GR_RET, TG]]) {
    for (let v = 0; v < 0x10000; v++) {
      const {pc, previews} = run.gate(site, v);
      assert.deepEqual([pc, previews], v ? [tail, 0] : [back, 1], `gate ${site.toString(16)} enable ${v}`);
    }
    seen[site.toString(16)] = 0x10000;
  }
  return seen;
}

// The control of a later build: the candidate itself with the #113 bytes as they were in `before` (the build without #113), so it
// differs by #113 only whatever else the candidate adds. `passed` is the image whose #113 bytes passed on the camera (overlays15):
// the candidate must carry exactly those.
export function controlFor(cand, before, passed) {
  const out = Buffer.from(cand);
  for (const [a, n] of ranges) {
    const i = a - base;
    assert.ok(cand.subarray(i, i + n).equals(passed.subarray(i, i + n)), `the #113 bytes at 0x${a.toString(16)} are not the camera-passed ones`);
    before.copy(out, i, i, i + n);
  }
  return out;
}

// Static: the candidate differs from the build before #113 in `main` only inside `ranges`.
export function checkBytes(cand, ctl) {
  assert.equal(cand.length, ctl.length);
  const inside = i => ranges.some(([a, n]) => i >= a - base && i < a - base + n);
  let n = 0;
  for (let i = 0; i < cand.length; i++) if (cand[i] !== ctl[i]) { assert.ok(inside(i), `byte 0x${(i + base).toString(16)} changed`); n++; }
  assert.ok(n > 0, 'no #113 bytes');
  return n;
}

// Deliberately broken candidates: the gate's bne flipped (a slot without a vignette enters VIG, one with it does not), and the
// plain jmp TS at S of 2.3 rc1-rc3 (no gate).
const broken = {gate:[0x6f1b3f9a, 'c8'], plain:[SITE_S, 'dc' + rel32(SITE_S, TS)]};
export function breakImage(main, kind) {
  const [at, bytes] = broken[kind], bad = Buffer.from(main);
  assert.equal(main[0x6f1b3f9a - base], 0xc9, 'not a #113 gate');
  Buffer.from(bytes, 'hex').copy(bad, at - base);
  return bad;
}

export function replayArtVig(core, cand, ctl, selfTest = true) {
  const bytes = checkBytes(cand, ctl);
  const before = runStills(core, ctl);
  // The build before #113: ART 2 and ART 5 ignore the look's vignette; ART 6 shows the harness sees one.
  for (const [i, s] of stills.entries()) {
    if (s.on && slotOf[s.code] !== 6) {
      assert.equal(before[i].apply, 0);
      near(ratio(before[i].after), 1, `${s.id} before #113`);
      assert.throws(() => checkVignette(before[i], slotOf[s.code]), /vignette not applied/);
    }
    if (slotOf[s.code] === 6) checkVignette(before[i], 6);
  }
  const after = runStills(core, cand, (s, r, i) => checkStill(s, r, before[i]));
  const gates = checkGates(core, cand);
  const rejected = [];
  if (selfTest) {
    // The check must notice a gate that does not keep a slot without a vignette stock, and the plain jmp of 2.3 rc1-rc3.
    for (const kind of Object.keys(broken)) {
      assert.throws(() => runStills(core, breakImage(cand, kind), (s, r, i) => checkStill(s, r, before[i])), kind);
      rejected.push(kind);
    }
  }
  const summary = r => ({id:r.id, code:r.code, ratio:+ratio(r.after).toFixed(3), apply:r.apply, rebuilt:rebuilt(r), insns:r.insns, key:r.key});
  return {bytes, gates, rejected, stills:stills.map((s, i) => ({...summary({...after[i], id:s.id}), before:summary({...before[i], id:s.id})}))};
}
