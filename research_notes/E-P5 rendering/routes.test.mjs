import assert from 'node:assert/strict';
import test from 'node:test';
import { stock } from '../../build/lab/emulator/e108/boot.mjs';
import { readBin } from '../../build/lab/third_party/om-emu/emu/host/boot.mjs';
import { R, S, PC, SP, MDR } from '../../build/lab/third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../build/lab/third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st8, st16, st32, ld16 } from '../../build/lab/third_party/om-emu/emu/src/core/mem.mjs';

const base = 0x7e101020, ram = 0x60200000, stack = ram+0x5000;
const sites = [[0x7e3a8909,6], [0x7e3a247c,6], [0x7e39f749,5],
  [0x7e3a1e36,10], [0x7e3a22bc,6], [0x7e2713f4,6], [0x7e3ca366,6]];
const live = 0x605ea1e0;
const art = new Set([100,101,102,103,104,105,106,107,108,109,119,120]);
const blank = Buffer.alloc(0x6000,0x55);
const original = readBin(stock,'E108').rom;
const candidate = readBin(process.env.E108_NEUTRAL,'E108').rom;

function execute(index, mode, variant, dest, clean = false) {
  const [site,size] = sites[index];
  R.fill(0);
  R[PC] = site;
  R[SP] = stack;
  R[0] = variant;
  R[2] = index === 5 ? ram : mode;
  R[3] = 6;
  R[4] = index === 4 ? ram+3 : ram;
  R[6] = ram+64;
  R[7] = index === 0 ? dest : ram;
  dbgWrite(ram,blank);
  st8(ram+3, mode);
  st8(ram+5, variant);
  st8(ram+17471, mode);
  dbgWrite(live,blank.subarray(0,12));
  st8(live+3,mode);
  st8(live+5,variant);
  if (clean) {
    if (index === 5) dbgWrite(ram+18139,Buffer.alloc(6));
    if (index === 6) {
      st8(live+4,0);
      dbgWrite(live+6,Buffer.alloc(4));
    }
  }
  S.insns = 0;
  S.limit = 50;
  S.fault = null;
  setBreakpoints([site+size]);
  assert.equal(run(50),RUN_BP);
  assert.equal(R[PC],site+size);
  assert.equal(R[SP],stack);
  return [...R.slice(0,8), ...dbgRead(ram+64,96), ...dbgRead(stack+20,4),
    ...dbgRead(stack+426,2), ...dbgRead(ram+18138,11), ...dbgRead(live+4,8), ...dbgRead(ram+17470,3)];
}

function compare(i, mode, variant, dest = ram+64) {
  const [pc,n] = sites[i];
  dbgWrite(pc,original.slice(pc-base,pc-base+n));
  const mist = mode === 101 && [0,1,5].includes(i);
  const expected = execute(i, art.has(mode) && !mist ? 2 : mode, art.has(mode) && [3,5].includes(i) ? 0 : variant, dest, art.has(mode));
  dbgWrite(pc,candidate.slice(pc-base,pc-base+n));
  const result = execute(i,mode,variant,dest);
  // Only the shot copy is rewritten. The live structures retain the selection.
  if (i !== 5) expected[expected.length-2] = mode;
  if (i === 3 || i === 5) expected[expected.length-10] = variant;
  // d2 is unrelated scratch except for the preview selector and shot pointer.
  if (i !== 0 && i !== 5) expected[2] = mode;
  if (i === 3) expected[0] = variant;
  if (i === 5 && art.has(mode)) {
    expected[expected.length-15] = mode;
    expected[expected.length-14] = 0xb5;
  }
  assert.deepEqual(result,expected,`site ${i}, mode ${mode}, variant ${variant}`);
}

test('all seven packed branches match the stock continuation for every mode byte', () => {
  initMemory(32 << 20);
  resetInterp();
  addRegion({base,size:candidate.length,kind:K_RAM,off:DRAM_OFF,name:'MAIN'});
  addRegion({base:ram,size:blank.length,kind:K_RAM,off:DRAM_OFF+0x1000000,name:'fixture'});
  addRegion({base:0x605e8000,size:0x3000,kind:K_RAM,off:DRAM_OFF+0x1010000,name:'live'});
  addRegion({base:0xa087a000,size:0x2000,kind:K_RAM,off:DRAM_OFF+0x1020000,name:'copy'});
  addRegion({base:shot,size:0x6000,kind:K_RAM,off:DRAM_OFF+0x1030000,name:'shot'});
  dbgWrite(base,candidate);
  for (let mode = 0; mode <= 255; mode++) {
    for (const variant of [0,1,2,3,255]) {
      for (let i = 0; i < sites.length; i++) compare(i,mode,variant);
      compare(0,mode,variant,0);
    }
  }
  // Change each of the four bounds and the replacement independently.
  let killed = 0;
  for (const [i,offset] of [0,6,3,3,2,10,6].entries()) {
    if (i===5) continue;
    for (const [pos,mode] of [[1,100],[5,109],[9,119],[13,120],[i === 6 ? 21 : 17,100]]) {
      const at = 0x7e12fe00 + i*64 + offset + pos;
      const byte = dbgRead(at,1)[0];
      st8(at,byte + ([5,13].includes(pos) ? -1 : 1));
      assert.throws(() => compare(i,mode,3), /site /);
      st8(at,byte);
      killed++;
    }
  }
  assert.equal(killed,30);
});

const shot = 0xbda5c800, video = 0x605e8c18, copy = 0xa087ac8c;
const row = mode => 0x7e121000 + [...art].indexOf(mode)*576;
function enter(pc) {
  R.fill(0);
  R[SP]=stack;
  R[PC]=pc;
  S.insns=0;
  S.limit=500;
  S.fault=null;
}
function stop(...targets) {
  setBreakpoints(targets);
  assert.equal(run(500),RUN_BP,`stopped at ${R[PC].toString(16)}`);
  assert.equal(R[SP],stack);
  return R[PC];
}
function tag(mode, variant=3) {
  enter(0x7e2713f4);
  R[2]=shot;
  R[0]=variant;
  st8(shot+17471,mode);
  stop(0x7e2713fa);
  assert.equal(Buffer.from(dbgRead(shot+18145,2)).readUInt16LE(),art.has(mode)?0xb500+mode:0);
  assert.equal(dbgRead(shot+17471,1)[0],art.has(mode)&&mode!==101 ? 2 : mode);
}
function preview(mode) {
  enter(0x7e3a242e);
  st32(stack+8,video);
  st8(live+3,mode);
  stop(0x7e3a2434);
  assert.equal(ld16(video+110),art.has(mode)?0xb500+mode:0);
  dbgWrite(copy,dbgRead(video,112));
}
function matrix(ctx, mode, flags=0, selector=3) {
  enter(0x7e2304cf);
  R[7]=ctx;
  R[3]=ram+256;
  st32(ctx+20,flags);
  st8(ctx+87,selector);
  const film=art.has(mode) && !(flags&0x30000) && [3,4,5,6,69].includes(selector);
  const target=stop(0x7e2305a8,0x7e2305af);
  // Other selectors can legitimately request a native multiplication.
  if (selector===70) {
    assert.deepEqual([target,R[5]],[0x7e2305a8,0x7e456eda]);
    return;
  }
  assert.equal(target, film ? 0x7e2305a8 : 0x7e2305af,`matrix mode ${mode} selector ${selector}`);
  if (film) assert.deepEqual([R[4],R[5]],[ram+256,row(mode)+544]);
}
function checkCache(ctx, mode) {
  const film=art.has(mode);
  for (const [pc,n,miss] of [[0x7e232b00,44,0x7e232ba4],[0x7e231069,4,0x7e2310d1],[0x7e231c56,16,0x7e231cab]]) {
    enter(pc);
    R[4]=R[6]=R[7]=ram+512;
    st32(stack+n,ctx);
    assert.equal(stop(pc+7,miss),film?miss:pc+7);
  }
  enter(0x7e22e3cb);
  R[3]=ctx;
  R[7]=ram+512;
  R[0]=3;
  stop(0x7e22e3d1);
  assert.equal(dbgRead(ram+682,1)[0],film?255:3);
}
function curve(ctx,mode) {
  for (const stock of [0x7e4488c0,0x7e448ac0,0x7e44b6c0,0x7e4482c0]) {
    // Resume at the native selector's return with each relevant table.
    enter(0x7e1202df);
    st32(stack+44,ctx);
    R[4]=stock;
    stop(0x7e232c1c);
    assert.equal(R[4],art.has(mode) && stock!==0x7e4482c0 ? row(mode) : stock);
  }
}
function colours(ctx, mode) {
  const film=art.has(mode);
  enter(0x7e2310ec);
  st32(stack+4,ctx);
  assert.equal(stop(0x7e2310f1,0x7e23171c),film ? 0x7e23171c : 0x7e2310f1);
  if (film) assert.deepEqual([R[7],R[6]],[row(mode)+512,row(mode)+524]);
  enter(0x7e231ab5);
  R[MDR]=0x7e231d1f;
  st32(stack+32,ctx);
  stop(0x7e231bbd,0x7e231abb);
  assert.equal(R[7],film ? row(mode)+536 : 0x7e457612);
  for (const caller of [0x7e3ef813,0x7e3f8b4e,0x7e3fb668]) {
    enter(0x7e23f6e8);
    R[4]=ram;
    R[6]=shot;
    R[MDR]=caller;
    stop(0x7e23f767,0x7e23f6ed);
    assert.equal(R[4],film ? row(mode)+540 : ram);
  }
}
function blend(type,selector) {
  enter(0x7e402924);
  st32(stack+16,ram+128);
  st16(ram+128,type);
  st16(ram+134,selector);
  stop(0x7e40292b);
  assert.equal(R[0], [1,2].includes(type) && selector===69 ? 218 : 150);
}
function switches() {
  st32(ram,shot);
  for (const mode of [...art,2,99,110,118,121]) {
    tag(mode);
    preview(mode);
    for (const ctx of [ram,video,copy]) {
      for (const selector of [2,7,68,70,145]) matrix(ctx,mode,0,selector);
      for (const selector of [6,5,4,69,3]) {
        matrix(ctx,mode,0,selector);
        checkCache(ctx,mode);
        curve(ctx,mode);
        if (ctx===ram) colours(ctx,mode);
      }
    }
    enter(0x7e23f6e8);
    R[4]=ram+256;
    R[MDR]=0x7e3a1e4c;
    st16(R[4]+10,2);
    stop(0x7e23f767,0x7e23f6ed);
    assert.equal(R[4],art.has(mode)?row(mode)+540:ram+256);
    colours(ram,mode);
    if (!art.has(mode)) continue;
    preview(mode===100?120:100);
    matrix(ram,mode);
    colours(ram,mode);
    for (const flag of [0x10000,0x20000]) matrix(ram,mode,flag);
    matrix(ram,mode,0,69);
    matrix(ram,mode,0,145);
  }
  for (const type of [0,1,2,3]) for (const code of [69,70]) blend(type,code);
}
test('independent shot, live and CPU 1 records, bypasses and cache misses', () => {
  switches();
  const changes = [
    0x10c,0x11e,0x122,0x126,0x12a,0x132,0x13c,0x161,0x178,0x18e,0x192,0x199,0x19d,
    0x1c0,0x1c4,0x1c8,0x1cc,0x1e3,0x1eb,0x1ec,0x1ef,0x1f0,0x1f3,0x1f8,0x200,0x21e,
    0x22d,0x249,0x24b,0x24e,0x253,0x258,0x272,0x27a,0x282,0x28a,0x29c,0x2b0,0x2e1,
    0x2e9,0x2f1,0x30a,0x338,0x36f,0x383,0x3a2,0x3c8,0x403,0x430,0x46d,0x4aa,
  ];
  for (const offset of changes) {
    const at=0x7e120000+offset, old=dbgRead(at,1)[0];
    st8(at,old^1);
    try {
      assert.throws(()=>{
        compare(0,101,3);
        compare(1,101,3);
        switches();
      },assert.AssertionError,`mutant ${at.toString(16)}`);
    } finally { st8(at,old); }
  }
  switches();
  console.log('packed routing mutations killed',30+changes.length);
});
