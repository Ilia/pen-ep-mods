// #131 section 8: the candidate's own E-P2 art post-pass dispatcher, class predicate, Soft Focus / Grainy / Pin Hole post-passes, the
// vignette module (src/vig_ep2.S) and the stock map builder and apply, on a flat 4032 x 3024 YCbCr buffer, still after still, with the map
// key stored between stills by the stock code. Modelled: the hardware jobs (develop, resize, blend, grain texture), the heap, the kernel
// pool, the D-cache write-back (logged) and the preview maker (recorded with the buffer it would read). Not modelled: the D-cache, the
// encoder, the drive machinery, timing. Port of emulator/ep1/artvig.mjs (branch board/113) to the E-P2.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

export const base = 0x6f181420;
const H = 0x60500000, SP = 0x60580000, CTX = 0x60520000, OBJ = 0x60530000, POOL = 0x60540000, CANCEL = 0x60550000, HEAP = 0x605c0000;
const DISPATCH = 0x6f59beef, KEY_STORE = 0x6f59c736, KEY = 0x6047cbf4, CLASS = 0x6f59c70c, PREVIEW = 0x6f59c9a5;
const BUILD = 0x6f1ee578, APPLY = 0x6f1ee8e3, CLEAR = 0x6f1ee567, DITHER = 0x6f1ee53d, FLUSH = 0x6f2a3e45;
const DEVELOP = 0x6f1eddc0, RESIZE = 0x6f5a026d, BLEND = 0x6f592b9c, NOISE = 0x6f59d1dd, TEXTURE = 0x6f59d240;
const IMAGE = 0xa1e2d260, W = 4032, HT = 3024, SCRATCH = 0xa3604a60, MAP_BYTES = 3048200, JUNK = 0x5a;
const LOADER = 0x6f1b300c, LOADED = 0xaf1b3920, CARD = 0x60415cf8, RPC = 0x6f1bcbce, QUEUE = 0x6f1ac86c, TEXTS = 0xafebf29c;
const VPTR = 0x6f1b3e80, RECTAB = 0x6f1b3e84, SENTINEL = [0x11111111, 0x22222222, 0x33333333, 0x44444444];   // d2 d3 a2 a3
const CT = {code:28416, size:28420, aspect:28474, done:28392};

// Tables of the stills, Q10, entry 24 = the crop corner; flat to entry 2, then straight to `corner` at entry 24. A corner per slot.
const linear = corner => Array.from({length:64}, (_, i) => i <= 2 ? 1024 : Math.max(0, Math.round(1024 - (i - 2) * (1024 - corner) / 22)));
export const tables = {1:linear(700), 2:linear(47), 3:linear(600), 4:linear(400), 5:linear(512), 6:linear(256)};
export const slotOf = {69:2, 70:1, 71:3, 72:4, 73:6, 74:5, 78:2, 79:1, 80:3, 81:4, 82:6, 83:5};
const DIORAMA = new Set([86, 88]);
const always = new Set([69, 74, 78, 83]);        // stock buffers these; the look only adds the vignette

// The stills in order. `on` = the slot's enable word; `map` / `grain` = what must happen to the shared memory. ART 2 / 5 without a
// vignette come first (`extra` = instructions of the gates over the stock path): they are compared with the control's memory, and the control's ART 6 (stock Pin Hole) writes a map.
export const stills = [
  {id:'art2-off', code:69, on:0, extra:5}, {id:'art5-off', code:74, on:0, grain:1, extra:8}, {id:'art5-off-again', code:74, on:0, grain:0, extra:11},
  {id:'art1-off', code:70, on:0}, {id:'art6-off', code:73, on:0},
  {id:'art1', code:70, on:1, map:'new'}, {id:'art1-again', code:70, on:1, map:'kept'}, {id:'art1-16:9', code:70, on:1, aspect:3, map:'new'},
  {id:'art5', code:74, on:1, map:'new', grain:1}, {id:'art5-again', code:74, on:1, map:'new', grain:1},
  {id:'art6-after-art5', code:73, on:1, map:'new'}, {id:'art2', code:69, on:1, map:'new'}, {id:'art3-after-art2', code:71, on:1, map:'new'},
  {id:'art4', code:72, on:1, map:'new'}, {id:'art2-78', code:78, on:0x8000, map:'new'}, {id:'art5-83', code:83, on:1, map:'new', grain:1},
  {id:'art1-79', code:79, on:1, map:'new'}, {id:'art3-aspect9', code:71, on:1, aspect:9, map:'new'}, {id:'art2-aspect8', code:69, on:1, aspect:8, map:'new'},
];

const ret = {0x6f59c774:'dff01c', 0x6f5a23bc:'dfb00c', [DEVELOP]:'dfa00c', [RESIZE]:'dff010', [BLEND]:'dfa008', [NOISE]:'dff018',
  [TEXTURE]:'dff010', [RPC]:'dff04c', 0x6f204720:'dfc018', 0x6f204784:'df8008', [PREVIEW]:'dff03c', [FLUSH]:'df8008', 0x6f1bd4f3:'df0004', 0x6f1bd503:'df0004'};

const rel32 = (at, to) => { const b = Buffer.alloc(4); b.writeInt32LE((to - at) | 0); return b.toString('hex'); };
const callee = cpu => [2, 3, cpu.A0 + 2, cpu.A0 + 3];

export function setup({mem, cpu, it}, main) {
  mem.initMemory(48 << 20);
  it.resetInterp();
  for (const [addr, size, off] of [[0x60000000, 0x600000, 0], [0x6f180000, 0x540000, 0x600000],
    [0xaf180000, 0x540000, 0x600000], [0xafeb0000, 0x20000, 0x2700000],
    [0xa1e00000, 0x1b00000, 0xc00000], [0x61e00000, 0x1b00000, 0xc00000]])       // cached and uncached names of the same memory
    mem.addRegion({base:addr, size, kind:mem.K_RAM, off:mem.DRAM_OFF + off, name:'artvig'});
  mem.dbgWrite(base, main);
  for (const [pc, bytes] of Object.entries(ret)) mem.dbgWrite(Number(pc), Buffer.from(bytes, 'hex'));
  // H: call dispatcher,[d2,a2],12 ; nop ; call key store,[],0 ; nop ; call class,[],0 ; nop
  mem.dbgWrite(H, Buffer.from('dd' + rel32(H, DISPATCH) + 'a00ccb' + 'dd' + rel32(H + 8, KEY_STORE) + '0000cb'
    + 'dd' + rel32(H + 16, CLASS) + '0000cb', 'hex'));
  const flat = Buffer.alloc(W * HT * 2);
  for (let i = 0; i < flat.length; i += 4) { flat[i] = flat[i + 2] = 200; flat[i + 1] = flat[i + 3] = 128; }
  const junk = Buffer.alloc(MAP_BYTES - 8, JUNK);
  for (const [slot, t] of Object.entries(tables)) t.forEach((g, i) => mem.st16(record(mem, slot) + 2 + 2 * i, g));
  mem.st32(OBJ + 4, CANCEL); mem.st32(OBJ + 76, CTX); mem.st16(OBJ + 114, 0); mem.st32(CANCEL, 0);
  let log;
  // The glow / grain over the map area, all but its 8-byte header: a map left there would pass the builder's header test, so only a
  // cleared header (vig) or a changed key (pk) can stop it being applied.
  const scribble = () => mem.dbgWrite(SCRATCH + 8, junk);
  const services = {
    [DEVELOP]: () => { mem.dbgWrite(IMAGE, flat); log.order.push('develop'); return 0; },
    [RESIZE]: () => { if (mem.ld32(cpu.R[cpu.A0 + 1] + 8) >>> 0 === SCRATCH) scribble(); return 0; },
    [TEXTURE]: () => { log.texture++; scribble(); return 0; },
    [BLEND]: () => { log.blendSaw.push(mem.dbgRead(SCRATCH + 8, 64).every(x => x === JUNK) && mem.dbgRead(SCRATCH + 1524096, 64).every(x => x === JUNK)); return 0; },
    0x6f204720: () => HEAP,
    0x6f1bd4f3: () => { cpu.R[cpu.A0] = POOL; return POOL; },
    [PREVIEW]: () => { log.order.push('preview'); log.previews.push({a0:cpu.R[cpu.A0] >>> 0, ...sample(mem, log.build ?? [W, HT, W, HT])}); return 0; },
    [DITHER]: () => { log.dither++; },
    [CLEAR]: () => { log.order.push('clear'); },
    [BUILD]: () => { const s = cpu.R[cpu.A0]; log.order.push('build'); log.build = [8, 10, 12, 14].map(o => mem.ld16(s + o)); log.table = mem.ld32(VPTR) >>> 0; },
    [APPLY]: () => { log.order.push('apply'); log.image = mem.ld32(cpu.R[cpu.A0] + 4) >>> 0; },
    [FLUSH]: () => { log.order.push('write-back'); return 0; },
  };
  const hook = pc => { const r = services[pc] ? services[pc]() : ret[pc] ? 0 : undefined; if (r !== undefined) cpu.R[cpu.D0] = r; };

  function call(pc, stop, a0, regs = []) {
    cpu.resetCpu(1e9);
    it.setProbes([...new Set([...Object.keys(services), ...Object.keys(ret)].map(Number))], hook);
    it.setBreakpoints([stop]);
    cpu.R[cpu.PC] = pc; cpu.R[cpu.SP] = SP; cpu.R[cpu.A0] = a0;
    callee(cpu).forEach((r, i) => { cpu.R[r] = SENTINEL[i]; });
    for (const [r, v] of regs) cpu.R[r] = v;
    const result = it.run(cpu.S.limit);
    assert.equal(result, it.RUN_BP, `stopped at 0x${(cpu.R[cpu.PC] >>> 0).toString(16)} ${cpu.S.fault ?? ''}`);
    assert.equal(cpu.R[cpu.PC] >>> 0, stop);
    assert.equal(cpu.R[cpu.SP], SP, 'stack pointer');
    assert.deepEqual(callee(cpu).map(r => cpu.R[r]), SENTINEL, 'callee-saved registers');
    return cpu.S.insns;
  }
  // The SD loader on a card holding `files` {n: Buffer}: LOOKS/ARTn.LUT through the modelled file service. Returns the slot records.
  const loader = files => {
    const read = at => { const b = mem.dbgRead(at, 16); return Buffer.from(b).toString('latin1').split('\0')[0]; };
    const asked = [];
    services[RPC] = () => {
      const r = cpu.R[cpu.A0], [dir, name, buf] = [12, 16, 20].map(o => mem.ld32(r + o) >>> 0);
      asked.push([read(dir), read(name), cpu.R[cpu.D0], cpu.R[1], mem.ld16(r + 4)].join(' '));
      const f = files[Number(/^ART(\d)/.exec(read(name))[1])];
      if (!f) return 1;
      mem.dbgWrite(buf, f); mem.st32(r + 28, f.length);
      return 0;
    };
    mem.st8(LOADED, 0xff); mem.st16(CARD, 1); mem.st16(QUEUE, 0x1234);
    for (let slot = 1; slot <= 6; slot++) mem.dbgWrite(record(mem, slot), Buffer.alloc(130));
    mem.dbgWrite(H + 24, Buffer.from('dd' + rel32(H + 24, LOADER) + 'f014cb', 'hex'));
    call(H + 24, H + 31, 0);
    call(H + 24, H + 31, 0);                     // the hook calls it on every pass: it must read the card once
    delete services[RPC];
    return {asked, records:[1, 2, 3, 4, 5, 6].map(slot => [0, 0x40000000].map(alias => Buffer.from(mem.dbgRead(record(mem, slot) + alias, 130))))};
  };
  const enable = (code, on) => { if (slotOf[code]) mem.st16(record(mem, slotOf[code]), on); };

  return {
    loader,
    still({code, on, size = 17, aspect = 1}) {
      log = {code, previews:[], order:[], dither:0, texture:0, blendSaw:[], build:null, table:null, image:null};
      if (on !== undefined) enable(code, on);       // undefined: the record as the loader left it
      mem.st16(CTX + CT.done, 0); mem.st16(CTX + CT.code, code); mem.st16(CTX + CT.size, size); mem.st8(CTX + CT.aspect, aspect);
      log.tableFor = record(mem, slotOf[code]) + 2;
      log.insns = call(H, H + 7, OBJ);
      log.status = cpu.R[cpu.D0] & 0xffff;
      log.done = (mem.ld16(CTX + CT.done) & 256) !== 0;
      log.after = sample(mem, log.build ?? [W, HT, W, HT]);
      call(H + 8, H + 15, CTX);
      log.key = [0, 2, 4].map(o => mem.ld16(KEY + o));
      log.state = digest(mem);
      return log;
    },
    classOf(code, on) {                         // the class predicate: 0 no art, 1 light, 2 buffered at record size, 3 always 4032 x 3024
      enable(code, on);
      mem.st16(CTX + CT.code, code);
      const marks = [[1, 0x55], [cpu.A0 + 1, 0x12345678]];
      call(H + 16, H + 23, CTX, marks);
      for (const [r, v] of marks) assert.equal(cpu.R[r], v, 'class predicate changed d1 or a1');
      return cpu.R[cpu.D0];
    },
    branch(site, exits, code, on) {             // a UI test entered at its first compare, d0 = code: which exit
      enable(code, on);
      cpu.resetCpu(1000);
      it.setProbes([], hook); it.setBreakpoints(exits);
      cpu.R[cpu.PC] = site; cpu.R[cpu.SP] = SP; cpu.R[cpu.D0] = code;
      callee(cpu).forEach((r, i) => { cpu.R[r] = SENTINEL[i]; });
      assert.equal(it.run(cpu.S.limit), it.RUN_BP);
      assert.deepEqual([cpu.R[cpu.SP], ...callee(cpu).map(r => cpu.R[r])], [SP, ...SENTINEL]);
      return cpu.R[cpu.PC] >>> 0;
    },
    gate(site, slot, value, exits, d0) {        // a gate alone, entered from its site: exit and preview calls
      mem.st16(record(mem, slot), value);
      log = {previews:[], order:[]};
      cpu.resetCpu(1000);
      it.setProbes([PREVIEW], hook); it.setBreakpoints(exits);
      cpu.R[cpu.PC] = site; cpu.R[cpu.SP] = SP; cpu.R[cpu.A0] = OBJ; cpu.R[cpu.D0] = d0;
      callee(cpu).forEach((r, i) => { cpu.R[r] = SENTINEL[i]; });
      assert.equal(it.run(cpu.S.limit), it.RUN_BP);
      assert.deepEqual([cpu.R[cpu.SP], cpu.R[cpu.A0] >>> 0, ...callee(cpu).map(r => cpu.R[r])], [SP, OBJ, ...SENTINEL]);
      return [cpu.R[cpu.PC] >>> 0, log.previews.length];
    },
  };
}

function record(mem, slot) {
  const code = Object.keys(slotOf).find(c => slotOf[c] === Number(slot));
  return mem.ld32(RECTAB + 4 * (code - 69)) >>> 0;
}

// Mean luma of 8 x 8 patches at two opposite corners of the centred cw x ch crop and at the centre of the w x h image at IMAGE.
function sample(mem, [w, h, cw, ch]) {
  const patch = (x0, y0) => {
    let sum = 0, chroma = true;
    for (let y = y0; y < y0 + 8; y++) {
      const row = mem.dbgRead(IMAGE + y * 2 * w + 2 * x0, 16);
      for (let i = 0; i < 16; i += 2) { sum += row[i]; chroma &&= row[i + 1] === 128; }
    }
    return [sum / 64, chroma];
  };
  const x = (w - cw) >> 1 & ~1, y = (h - ch) >> 1;
  const [[tl, c1], [br, c2], [mid, c3]] = [patch(x, y), patch(x + cw - 8, y + ch - 8), patch(w / 2 - 4, h / 2 - 4)];
  return {corner:(tl + br) / 2, centre:mid, chroma:c1 && c2 && c3};
}

function digest(mem) {                         // RAM without the stack window and VPTR's page, and the image / scratch area
  const ram = Buffer.from(mem.dbgRead(0x60000000, 0x600000));
  ram.fill(0, SP - 0x1000 - 0x60000000, SP - 0x60000000);
  return createHash('sha256').update(ram).update(mem.dbgRead(0xa1e00000, 0x1b00000)).digest('hex');
}

const ratio = r => r.corner / r.centre;
const near = (got, want, what) => assert.ok(Math.abs(got - want) < 0.02, `${what}: corner / centre ${got.toFixed(3)}, want ${want.toFixed(3)}`);
const kept = r => !r.order.includes('clear') && r.dither === 0;

export function checkVignette(s, r) {
  const slot = slotOf[s.code], want = tables[slot][24] / 1024;
  assert.ok(r.order.includes('apply'), `${s.id}: vignette not applied`);
  assert.equal(r.table, r.tableFor, `${s.id}: the map is not built from the slot's table`);
  assert.deepEqual([r.status, r.done], [0, true], `${s.id}: status, done flag`);
  assert.equal(r.image, IMAGE - 0x40000000, `${s.id}: apply not through the cached alias`);
  assert.deepEqual(r.order.slice(-4), ['build', 'apply', 'write-back', 'preview'], `${s.id}: order`);
  assert.equal(r.after.centre, 200, `${s.id}: centre changed`);
  assert.ok(r.after.chroma, `${s.id}: chroma changed`);
  near(ratio(r.after), want, `${s.id} photo`);
  assert.deepEqual([r.previews.length, r.previews[0].a0], [1, OBJ], `${s.id}: one preview of the still`);
  near(ratio(r.previews[0]), want, `${s.id} preview`);
  if (always.has(s.code)) assert.deepEqual(r.build.slice(0, 2), [W, HT], `${s.id}: not the 4032 x 3024 buffer`);
  assert.equal(kept(r) ? 'kept' : 'new', s.map, `${s.id}: map`);
}

export function checkStill(s, cand, ctl) {
  assert.deepEqual(cand.key, [s.code, 17, s.aspect ?? 1], `${s.id}: key after the still`);
  if (s.grain !== undefined) {
    assert.equal(cand.texture, s.grain, `${s.id}: grain textures made`);
    assert.deepEqual(cand.blendSaw, [true], `${s.id}: the grain blend did not read the grain texture`);
  }
  if (s.on) return checkVignette(s, cand);
  assert.ok(!cand.order.includes('apply'), `${s.id}: the vignette code ran`);
  if (always.has(s.code)) {                    // stock: same memory, same preview as the build without the module
    assert.deepEqual(cand.previews, ctl.previews, `${s.id}: preview`);
    assert.equal(cand.state, ctl.state, `${s.id}: memory differs from the build without the vignette`);
    assert.equal(cand.insns - ctl.insns, s.extra, `${s.id}: not the stock path plus the gates`);
  } else assert.deepEqual([cand.order, cand.status, cand.done], [[], 0, true], `${s.id}: not the direct path`);
}

export function runStills(core, main, check = () => {}) {
  const run = setup(core, main), out = [];
  for (const s of stills) { const r = run.still(s); check(s, r, out.length); out.push(r); }
  return out;
}

// A look file (docs/look-files.md): a straight curve, and what the options ask for.
export function lookFile({vignette, name}) {
  const b = Buffer.alloc(722);
  b.write('LUT1'); b.writeUInt16LE((vignette ? 8 : 0) | (name ? 32 : 0), 6);
  for (let i = 0; i < 256; i++) b.writeUInt16LE(Math.round(i * 1023 / 255), 16 + 2 * i);
  vignette?.forEach((g, i) => b.writeUInt16LE(g, 574 + 2 * i));
  b.write(name ?? '', 706, 'latin1');
  return b;
}

// Look files to photo: the loader fills the records its files ask for and no other, then the stills follow them.
export function checkLoader(core, main) {
  const run = setup(core, main), t = [700, 47, 600, 400, 512, 256].map(linear);
  const files = {1:lookFile({vignette:t[0], name:'VIG ONE'}), 2:lookFile({vignette:t[1]}), 3:lookFile({name:'PLAIN'}),
    5:lookFile({vignette:t[4].map((g, i) => i === 63 ? 1025 : g)}), 6:lookFile({vignette:t[5]})};       // 4: no file; 5: a gain over 1024
  const {asked, records} = run.loader(files);
  assert.deepEqual(asked, [1, 2, 3, 4, 5, 6].map(n => `LOOKS       ART${n}    LUT ${0x1234} 114 1`), 'file requests');
  records.forEach((views, i) => {
    const on = [1, 2, 6].includes(i + 1), want = Buffer.alloc(130);
    if (on) { want.writeUInt16LE(1); t[i].forEach((g, k) => want.writeUInt16LE(g, 2 + 2 * k)); }
    for (const v of views) assert.ok(v.equals(want), `ART ${i + 1}: record not as its file asks`);
  });
  const ratios = [[69, 47], [70, 700], [74, 1024]].map(([code, corner]) => {
    const r = run.still({code});
    near(ratio(r.after), corner / 1024, `code ${code} from the loaded look`);
    return +ratio(r.after).toFixed(3);
  });
  return {records:'1 2 6 on', ratios};
}

const stockClass = {69:3, 70:1, 71:1, 72:1, 73:2, 74:3, 78:3, 79:1, 80:1, 81:1, 82:2, 83:3, 85:1, 86:3, 87:1, 88:3};
const UI = [[0x6f3fbe9d, [0x6f3fbebd, 0x6f3fbf30], 'setting 37 (1)'], [0x6f4099f8, [0x6f409a08, 0x6f409a2c], 'setting 37 (2)'],
  [0x6f3e784b, [0x6f3e785b, 0x6f3e787f], 'setting 412']];

// Class predicate and the UI tests for every code 60-95, look vignette off and on.
export function checkCodes(core, main) {
  const run = setup(core, main);
  for (const on of [0, 1]) for (let code = 60; code < 96; code++) {
    const light = [1, 3, 4, 6].includes(slotOf[code]);
    assert.equal(run.classOf(code, on), light ? 1 + on : stockClass[code] ?? 0, `class of code ${code}, enable ${on}`);
    const heavy = always.has(code) || DIORAMA.has(code) || (light && on === 1);
    for (const [site, exits, what] of UI) assert.equal(run.branch(site, exits, code, on), exits[heavy ? 0 : 1], `${what}: code ${code}, enable ${on}`);
  }
  return 72;
}

// The three gates for every enable value.
export function checkGates(core, main) {
  const run = setup(core, main), sites = {s:0x6f59cbae, g:0x6f59d1d2, gk:0x6f59d0cd};
  const at = (site, k) => site + main.readInt32LE(site - base + 1) + k;             // where the site's jmp goes, + k
  const ts = at(sites.s, -20), tg = at(sites.g, -32);                             // ts / tg sit before ss / gs (src/vig_ep2.S)
  for (const t of [ts, tg]) assert.equal(main[t - base], 0xcd, 'ts / tg not where the source puts them');
  for (let v = 0; v < 0x10000; v++) {
    assert.deepEqual(run.gate(sites.s, 2, v, [0x6f59cbb3, ts], 0), v ? [ts, 0] : [0x6f59cbb3, 1], `Soft Focus gate, enable ${v}`);
    assert.deepEqual(run.gate(sites.g, 5, v, [0x6f59d1d7, tg], 0), v ? [tg, 0] : [0x6f59d1d7, 1], `Grainy gate, enable ${v}`);
    for (const last of [74, 83, 0, 70]) {
      const make = v !== 0 || (last !== 74 && last !== 83);
      assert.deepEqual(run.gate(sites.gk, 5, v, [0x6f59d0d5, 0x6f59d0e1], last), [make ? 0x6f59d0d5 : 0x6f59d0e1, 0], `texture gate, last ${last}, enable ${v}`);
    }
  }
  return 0x10000;
}

// Broken candidates: no texture gate (the E-P1 design as it stands), Soft Focus without its gate, the map kept after another slot.
const pk = main => 0x6f59cf50 + main.readInt32LE(0x6f59cf50 - base + 1);
export const broken = {
  texture: () => [[0x6f59d0cd, 'a04ac812a053c80e']],
  plain: main => [[0x6f59cbae, 'dc' + rel32(0x6f59cbae, 0x6f59cbae + main.readInt32LE(0x6f59cbae - base + 1) - 20)]],
  key: main => [[pk(main) + 9, 'ca']],         // beq -> bra: always "same code"
};
export function breakImage(main, kind) {
  const bad = Buffer.from(main);
  for (const [at, bytes] of broken[kind](main)) {
    const b = Buffer.from(bytes, 'hex');
    assert.notDeepEqual(bad.subarray(at - base, at - base + b.length), b, `${kind}: already broken`);
    b.copy(bad, at - base);
  }
  return bad;
}
export const ratioOf = ratio;
