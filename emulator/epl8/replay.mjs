// E126 1.1. All routine offsets below are relative to decoded MAIN.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { R, S, PC, SP, MDR, A0, D0, resetCpu } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, K_RAM, DRAM_OFF, dbgWrite, dbgRead, ld8, ld16, ld32, st8, st16, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

// The loader has already supplied the reset head. Model the controller's
// early reads from MAIN only, not adjustment data, storage or flash writes.
function earlyFlash({base, main, until}) {
  until(base + 0x13f9);
  assert.equal(R[MDR], base + 0x13f);
  R[PC] = R[MDR]; // Flash device initialisation is a stand-in.
  R[SP] += 4;
  R[D0] = 0;
  const reads = [];
  for (const offset of [0x1cb,0x1f0,0x215,0x23a,0x254]) {
    until(base + 0x14e4);
    assert.equal(R[MDR], base + offset);
    const source = (R[A0] >>> 0) - 0x40300020;
    const destination = R[A0+1] >>> 0;
    const length = R[D0+1];
    assert.ok(source >= 0 && length > 0 && source + length <= main.length);
    dbgWrite(destination, main.subarray(source, source + length));
    reads.push([source,destination,length]);
    R[D0] = 0;
    R[PC] = R[MDR];
    R[SP] += 32;
  }
  until(base + 0x283);
  assert.deepEqual(Buffer.from(dbgRead(0x47001000,4096)), main.subarray(0x10497e0,0x104a7e0));
  return reads;
}

function resetPrefix(machine) {
  const {base, until, main} = machine;
  initMemory(32 << 20);
  resetInterp();
  for (const addr of [base, base + 0x40000000]) {
    addRegion({base:addr, size:main.length, off:DRAM_OFF, kind:K_RAM, name:'MAIN'});
  }
  dbgWrite(base, main.subarray(0, 0xefe0));
  // Use separate SRAM, CPU-local storage, and cached /
  // uncached aliases of the same 12 MiB early data area.
  for (const [addr, size, offset] of [
    [0, 0x10000, 0], [0x47000000, 0x10000, 0x10000],
    [0x8ff00000, 0x10000, 0x20000], [0x98e00000, 0x10000, 0x30000],
    [0x98100000, 0x10000, 0x40000], [0x98900000, 0x10000, 0x50000],
    [0x60000000, 0xc00000, 0x100000], [0xa0000000, 0xc00000, 0x100000],
  ]) {
    addRegion({base: addr, size, off: DRAM_OFF + 0x1300000 + offset, kind: K_RAM, name: 'reset'});
  }
  resetCpu(500000);
  R[PC] = base;
  R[SP] = 0x47000ffc;
  const fills = [];
  // Stand in for the OSD clear engine, as in om-emu's E101 boot lab.
  for (const returnOffset of [0x40, 0x5b, 0x76]) {
    until(base + 0x401);
    assert.equal(R[MDR], base + returnOffset);
    const [start, end] = [R[D0], R[D0+1]].map(v => (v & 0x3fffffff) | 0x40000000);
    assert.ok(start >= 0x60000000 && start < end && end <= 0x60c00000);
    dbgWrite(start, Buffer.alloc(end - start));
    fills.push([start, end]);
    R[PC] = R[MDR];
    R[SP] += 76;
  }
  // The vector setup reloads SP, masking any earlier frame imbalance.
  until(base + 0x7a);
  assert.equal(R[SP], 0x47000ffc, 'OSD fill stack imbalance');
  until(base + 0xf4);
  assert.equal(R[SP], 0x47000ffc);
  const vectors = Array.from({length:7}, (_, i) => ld16(0x8000 + 4*i));
  assert.deepEqual(vectors, [32,72,80,88,96,104,112]);
  until(base + 0x13a);
  assert.deepEqual(Buffer.from(dbgRead(0x60000fe0, 0x634)), main.subarray(0xe000, 0xe634));
  const reads = earlyFlash(machine);
  assert.deepEqual(fills, [[0x6051b900,0x6058dadc],[0x60a31a40,0x60af8384],[0x60b099c0,0x60b0a248]]);
  assert.deepEqual(reads, [
    [0xefe0,0xbd980000,0xe0800], [0x19efe0,0xa048a540,0x1c66c],
    [0x1d2fe0,0xa04be540,0x436c], [0x1dafe0,0xa04c6540,4], [0x10497e0,0xbe9ba800,4096],
  ]);
  return { fills, vectors, reads, instructions:S.insns, stop:R[PC], applicationStarted:false };
}

function defaults({enter, until, base, done, stack}) {
  const rows = {};
  for (const [id, value] of [[47,15132],[48,44],[49,2268],[112,2304],[114,2048],
    [172,1536],[174,1536],[270,1],[511,1],[512,1],[852,0]]) {
    enter(base + 0x279cff, 4);
    R[D0] = id;
    until(done);
    assert.equal(R[SP], stack);
    assert.equal(R[D0], value, `default for setting ${id}`);
    rows[id] = R[D0];
  }
  return rows;
}

function crops({enter, until, base, ctx, out, done, stack, main}, id) {
  function dimension(offset, column) {
    enter(base + offset, 0);
    R[D0] = id;
    R[D0+1] = column;
    until(done);
    assert.equal(R[SP], stack);
    return R[D0];
  }
  const sizes = Array.from({length:22}, (_, i) => [dimension(0x4b1ef4,i), dimension(0x4b1f08,i)]);
  enter(base + 0x4e107c, 32);
  R[A0+2] = ctx;
  R[A0+3] = out;
  st8(ctx + 605, id);
  until(base + 0x4e1186);
  const window = Array.from({length:6}, (_,i) => ld16(out + 2*i));
  const pair = 0x19fa10 + (id-1)*2;
  assert.deepEqual(window.slice(2,4), [...main.subarray(pair,pair+2)], `inconsistent ratio ${id}`);
  const [w,h,,,x,y] = window;
  assert.ok(w > 0 && h > 0 && x+w <= 448 && y+h <= 288, `invalid crop ${id}: ${window}`);
  return {id, sizes, window};
}

// The 448x288 fixture above never calls these two routines. Exercise the
// separate 320x240 rectangle consumers, not the menu's size strings.
function framing({enter, until, base, ctx, out}, {id, window}) {
  enter(base+0x4cc380,20);
  R[A0+2]=ctx;
  R[A0+3]=out;
  st8(ctx,id);
  until(base+0x4cc3a2);
  const width=ld16(out+12), height=ld16(out+14);
  enter(base+0x4cc24b,64);
  R[A0+2]=ctx;
  st8(ctx+605,id);
  until(base+0x4cc27c);
  assert.equal(ld16(R[SP]+42),id,'unexpected rectangle ID');
  const left=ld16(R[SP]+28), top=ld16(R[SP]+30);
  const [,,n,d]=window;
  // Stock rounds the shorter axis to an even pixel count.
  const scale=Math.min(320/n,240/d);
  const matches=Math.abs(width-n*scale)<=1 && Math.abs(height-d*scale)<=1 &&
    width+2*left===320 && height+2*top===240;
  return {id,width,height,left,top,matches};
}

// Run both CapRev_RecView scalers with a synthetic 4:3 display. Supply
// setting reads only; the firmware computes the sizes before LCD drawing.
function reviewArea({enter, until, base, ctx, out, stack, done}, id, height, secondary, mode) {
  enter(base + (secondary ? 0x73fb2f : 0x73fa4d), secondary ? 28 : 32);
  R[A0] = ctx;
  R[A0+1] = out;
  R[D0] = secondary ? 640 : 1;
  R[D0+1] = height;
  st16(ctx+396,4);
  st16(ctx+398,3);
  st16(ctx+404,640);
  st16(ctx+406,height);
  const settings = secondary ? [[270,id]] : [[270,id],[10,mode]];
  for (const [key,value] of settings) {
    until(base+0x29ad35);
    assert.equal(R[D0],key);
    R[D0] = value;
    R[PC] = R[MDR];
    R[SP] += 4;
  }
  until(done);
  assert.equal(R[SP],stack);
  return [ld32(out),ld32(out+4)];
}

function review(machine, id) {
  return {
    id,
    display: reviewArea(machine,id,436,false,0),
    full: reviewArea(machine,id,480,false,0),
    secondary: reviewArea(machine,id,480,true,0),
    override: reviewArea(machine,id,436,false,4),
  };
}

function releases({enter, until, base}) {
  // Start immediately after key classification. These are not hardware key codes.
  return [[0x8c8186,0x8c81a0,0x8c7f32], [0x8c814a,0x8c8159,0x8c8159]].map(
    ([start, idle, other]) => [0,23,1,18,24].map((value,i) => {
      enter(base + start, 36);
      R[D0] = value;
      until(base + idle, base + other, base + 0x8c35f9);
      const destination = R[PC] - base;
      assert.equal(destination, [idle,other,0x8c35f9,0x8c35f9,0x8c35f9][i]);
      return destination;
    }));
}

function tones({enter, until, base}, flag) {
  return Array.from({length:26}, (_,i) => {
    enter(base + 0x901473, 32);
    R[A0+2] = flag;
    R[D0+2] = i-1;
    until(base + 0x9015a7);
    return R[D0+3];
  });
}

export function exif({enter, until, base, ctx, out, done, stack}, type, shot) {
  enter(base + 0x4c42da, 40);
  R[A0] = ctx;
  R[A0+1] = out;
  st16(ctx + 18084, type);
  const marker = Buffer.from((shot?.input ?? `E126 type ${type}`).padEnd(31) + '\0');
  dbgWrite(ctx + 1448, marker);
  if (shot) {
    st8(ctx+18187,shot.id);
    st8(ctx+18889,shot.variant);
    st16(ctx+3554,shot.art);
    st16(ctx+3556,shot.artDetail ?? 0);
    st16(ctx+3754,shot.effect);
    st16(ctx+3756,shot.effectDetail ?? 0);
  }
  until(done);
  assert.equal(R[SP], stack);
  assert.deepEqual(Buffer.from(dbgRead(ctx+1448,32)),marker);
  const bytes = Buffer.from(dbgRead(out, 0x20000));
  assert.equal(bytes.readUInt32LE(0), type === 2 ? 0x4f524949 : 0x002a4949);
  const ifd = bytes.readUInt32LE(4);
  const count = bytes.readUInt16LE(ifd);
  const fields = [];
  for (let i = 0; i < count; i++) {
    const p = ifd + 2 + 12*i;
    if (bytes.readUInt16LE(p) !== 0x10e) continue;
    assert.equal(bytes.readUInt16LE(p+2), 2);
    assert.equal(bytes.readUInt32LE(p+4), 32);
    const pos = bytes.readUInt32LE(p+8);
    const expected = shot ? Buffer.from(shot.expected.padEnd(31)+'\0') : marker;
    assert.deepEqual(bytes.subarray(pos, pos+32), expected);
    fields.push(pos);
  }
  assert.equal(fields.length, 1);
  if (shot) return bytes.fill(0,fields[0],fields[0]+32);
  return {type, count, description:fields[0]};
}

// Use the E126 MakerNote writer's own two filter identifiers.
function shotFields({enter,until,base,stack,ctx},id) {
  enter(base+0x4a620e,40);
  st32(stack-32,ctx);
  R[A0+3]=ctx+3554;
  R[A0+2]=ctx+3754;
  R[D0+2]=ctx+3632;
  st8(ctx+18187,id);
  st8(ctx+18889,1);
  until(base+0x4a662f);
  return {id,variant:1,art:ld16(ctx+3554),effect:ld16(ctx+3754),effectDetail:ld16(ctx+3756)};
}

const orfTrial='40b1e137add6820469f0d77cf103cf80579c4e5d34a49d115ea680e1f97cc222';
const sdBankTrial='279ed53b6880ee0fbffb5cedfa46ec8b7ff7915dfaf8663ade6e15c369e89e5d';
const sdBankExfat='177c544e8de8cd710d86e773e510e569f51df03ef23d5ca8af03b0dfa52d0c18';
const sdBankRestart='a261cb494571c70044a5e46f311f7a1648c42ca4283b9e26004ce6a1fb736d0d';
const sdBankComplete='92b490ec5a59ab3c29a84c1e415c22569e254216c0c476479d43b8b9e2e4c3b3';
const sdBank14='7a488dd167f85b523c04fbc657616132b2e3abdefaf748f74f735f5d56575ceb';
const sdBankPasses='d1f9cbffabbb0e260c22994550f90a3ad88b587ae76762a4235b8d5239f1289d';
const sdBankSingle='b03e9474c485600df447e56990792b3be1aa8805e7c2f8cc1ee64f37c55325e8';
const sdBankLive='1417e1caf5719a48c2d2649fb0ad64efdde86f714c9bbb80ce7a1aa888ad06d5';
const sdBanks=[sdBankTrial,sdBankExfat,sdBankRestart,sdBankComplete,sdBank14,sdBankPasses,sdBankSingle,sdBankLive];

function rawDescription(machine,slot,expected) {
  const {base,ctx,stack,out,until,done}=machine;
  const input='OLYMPUS DIGITAL CAMERA';
  const shot=shotFields(machine,100+slot);
  // Run the stock ORF transition. Skip two unrelated copies and the
  // diagnostic call; use the real ART reset and output-type dispatch.
  R[PC]=base+0x4a6e70;
  R[SP]=stack-32;
  st32(stack-20,out);
  st32(out+124,ctx);
  R[A0+3]=ctx;
  st16(ctx+18164,3);
  until(base+0x4a6e8d);
  R[PC]=base+0x4a6eb4;
  until(base+0x4a7fd4);
  R[PC]=R[MDR];
  R[SP]+=172;
  until(done);
  const detail=[1280,4352,1280,1280,1280,4352][slot];
  assert.deepEqual([R[SP],ld16(ctx+18084),ld16(ctx+3554),ld16(ctx+3556),ld16(ctx+3754),ld16(ctx+3756)],
    [stack,2,0,0,shot.effect,detail]);
  assert.deepEqual([ld8(ctx+18187),ld8(ctx+18889)],[shot.id,1]);
  const raw={...shot,input,art:0,effectDetail:detail};
  exif(machine,2,{...raw,expected});
  for (const type of [0,1]) exif(machine,type,{...raw,expected:input});
  for (const change of [{art:99},{artDetail:1},{effect:0},{effectDetail:detail+1},{variant:2},{id:106}])
    exif(machine,2,{...raw,...change,expected:input});
  exif(machine,2,{...raw,input:'User text',expected:'User text'});
}

function filmDescriptions(machine,hash) {
  const {main,base} = machine;
  if (main[0x4c4922]!==0xdc) return false;
  const names = ['LEICA M','PRO-MIST','ORANGE & TEAL','EVERYTHING','TRI-X 400','CINE 800'];
  const input = 'OLYMPUS DIGITAL CAMERA';
  for (let slot=0;slot<6;slot++) {
    rawDescription(machine,slot,hash===orfTrial || sdBanks.includes(hash) ? names[slot] : input);
    const shot = {...shotFields(machine,100+slot),input};
    const ptr = base+0x3d400+44*slot+12;
    const saved = Buffer.from(dbgRead(ptr,32));
    for (const type of [0,1,2]) {
      const built = exif(machine,type,{...shot,expected:names[slot]});
      const custom = `CARD ${slot+1} 12345678`;
      dbgWrite(ptr,Buffer.from(custom+'\0','utf16le'));
      const card = exif(machine,type,{...shot,expected:custom});
      assert.ok(built.equals(card),'card label changed other metadata');
      dbgWrite(ptr,saved);
      // Type 2 with both ART words cleared and a matching effect is
      // the valid ORF case in rawDescription. Reject a partial clear.
      for (const change of [{variant:2},{art:0,artDetail:type===2?1:0},{effect:0},{id:106},{id:0}])
        exif(machine,type,{...shot,...change,expected:input});
      exif(machine,type,{...shot,input:'User text',expected:'User text'});
    }
  }
  return true;
}

// Start at the native packed-effect dispatch, with synthetic request fields.
// These checks stop at parameter selection, before the imaging hardware.
function filmTables({enter, until, base, ctx, done, stack, main}) {
  const bank = 0xe5a30;
  const film = main.readUInt32LE(0x5d43b8) === base+bank+0xd00;
  const hashes = [];
  for (let slot=0; slot<6; slot++) {
    enter(base+0x476f55,24);
    R[D0+1] = 0x01010064 + slot;
    R[A0] = ctx;
    st16(ctx+14,0x100);
    until(done);
    assert.equal(R[SP],stack);
    const curve = R[A0]-base;
    const stock = [0x5b600e,0x5b5e0e,0x5b620e,0x5b640e,0x5b920e,0x5b660e];
    assert.equal(curve,film ? bank+512*slot : stock[slot]);
    const hash = createHash('sha256').update(dbgRead(base+curve,512));
    if (slot !== 4) {
      enter(base+0x4751c6,0);
      R[D0+1] = 0x01010064 + slot;
      until(base+0x475487);
      const pair = R[A0+1];
      assert.equal(R[D0],pair+12);
      hash.update(dbgRead(pair,24));
    }
    hashes.push(hash.digest('hex'));
  }
  // Second pass: only variant I should use the TRI-X curve.
  for (const variant of [1,2]) {
    enter(base+0x477291,4);
    R[A0] = ctx;
    st32(ctx+4,ctx+128);
    st32(ctx+48,0x01000068+(variant<<16));
    st16(ctx+128+12,0x101);
    until(done);
    assert.equal(R[A0]-base,variant===2 ? 0x5b780e : film ? bank+2048 : 0x5b680e);
  }
  for (const id of [0x01010064,0x01020064,0x0200008f]) {
    enter(base+0x4741ef,0);
    R[D0+3] = id;
    until(base+0x47424f);
    const offset = R[A0+1]-base;
    if (film && id===0x01010064) {
      assert.equal(Buffer.from(dbgRead(base+offset,18)).toString('hex'),'660080001a00660080001a00660080001a00');
    } else {
      assert.equal(offset,id===0x0200008f ? 0x5c11a6 : 0x5c1182);
    }
  }
  if (film) assert.deepEqual(hashes, [
    'ac9b7944331b3903547f1ed49f86848d6647a53586f95405eb7845118887119f',
    '08ac156cc4869d1b2ecb61c5d70f0f0c60e2d75bfc15c478408fd19bf73e9043',
    '8a06bbf4092da8d0a0a7f623f6886cd068804f4786fc073824008487594abe64',
    '5fb279d29baa6236369edbacbe6d2c555749768300f8075116f8ac47aa02afe5',
    'ebaef70b61490c66117cdfc2117ac4bbc80f55637c4c813d26d399a4b080d158',
    '7cbfd58b6eff60d5ceebbf9a6533fd3b7cccad18dbc6f54b749d332e5515379b',
  ]);
  return {film,hashes};
}

export function replay(machine) {
  const hash = createHash('sha256').update(machine.main).digest('hex');
  // No album open in this fixture. Replay the SD trial with an empty
  // allocator bitmap; the private tables must not be consulted.
  if (sdBanks.includes(hash)) {
    addRegion({base:0xa0ab0000,size:0x10000,off:DRAM_OFF+0x1320000,kind:K_RAM,name:'pool bitmap'});
  }
  const ratios=Array.from({length:9}, (_,i) => crops(machine, i+1));
  const report = {
    hash,
    filmTables: filmTables(machine),
    filmDescriptions: filmDescriptions(machine,hash),
    defaults: defaults(machine),
    releases: releases(machine),
    tones: [0,1].map(flag => tones(machine, flag)),
    crops: ratios,
    framing: ratios.map(row=>framing(machine,row)),
    review: [0,1,2,3,4,5,6,7,8,9,10,255].map(id=>review(machine,id)),
    exif: [0,1,2].map(type => exif(machine, type)),
    // Last: the early DRAM aliases replace the isolated routine fixtures.
    reset: resetPrefix(machine),
  };
  assert.deepEqual(report.tones, [
    [0,0,1762,1763,613,1764,618,594,1781,1786,1782,1783,1785,1784,1787,1788,1808,1809,1836,2093,1250,1251,114,1260,1466,0],
    [0,0,562,563,564,565,566,561,568,573,569,570,572,571,574,575,576,577,2376,688,596,597,2941,2940,1915,0],
  ]);
  // Only these exact MAIN images may deviate from the stock crop digest.
  // Expected sizes use the 4:3 widths and nearest 8 lines (2 for thumbnails).
  // Height on the synthetic canvas is floor(384 * denominator / numerator).
  const cropTrials = {
    'c7161c305f3e542f8da2be3fd1fa2331f81585222751a0825494775c8adbbc8e': '02db9b7b855b332b9c6e377c4f07fd74f96c394e500833f53c067378ba9fc022',
    'bd68f21b44b2bde6bcb9f87c8d736b3ef64ab01f856a42e5d424e292dd5e88b1': '452606336653c02398added2c3cd360ee1140c9a0a0079bf5676ea198bb1c2d1',
    '8c87beb402d580d5162dac5530d604e6adf7feb083feb78aa51d4929eb589389': '26808b116f22a10191723182a4f1691a6dd19ac42a30309824d40720d319cb50',
    '1f288f6543a4422882d9c9aa7daa301544160f366e66620b1f5076e04edfad4c': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    '1a0acf140a0b38a6d5dda72a943371e0c79436f1d0d369fdf167c03b3cafb924': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    'b861cb1461f628b3a2dc27aab13ce32d5a0421f73e217f601fae2755ce254275': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    'baeb9ceffb9f1f0dd339dba02ec84b4451198b99cabc1f4987ee61773b729f6d': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    '9cb4d5ee255d575da3cbc086cbe008d24e6016b8bdf216864d0d9cf930aff9ea': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    '49def60a62b5f38f32b763bfb57292c739d1ba67cf33a3ffc3cb43683d1f9437': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    '82c769cd3cd828877445172417a6d931d5573577c568d8960541283414326e24': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    'f4209ce4313b275d21d99790792d5bd01030e8df9446ff351ccdf302b3ddb626': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    '00d966aef3052dcfffae549adaddc7dc1c8ce9876df0831ed54e67b26e9bf035': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    '71fb92af1863dde630d16cac1a4bd1eb910312203b4cc339cc607935250f2c58': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    '1a5fd4c8e166d7094444c6fa833edbd1820259363e4f72edfddf722ff411bdf0': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    'e5cc4ffd70108f757bbb1f5f7101b4756765595bb5c9a712ae939495a8d2b428': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    'fda0be8e14cac1d934bdeda18ebfe1dc24019e32a86df3aed4dcf5ce182c1ce9': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    '85b4a1f1afb53a7e8360790a7324ae86e25f5fc167e8ee7179cedcd977b37954': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    '8ee323d5e399747ef85d27622290338c325ee9a8b4eba1bc2b9926454cbff8d9': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    'a60addccf0dafb600fdb6dc292967f5dd3c258f302528317f258978116c1a8dd': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    'e9cda4436884a5f91e12904a096dd9b89d99c6c9f0053d6aac551f76b1cc9de8': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    '2607bf80e09ce18470c06c7aa4f6b353f6f7178050de7ae8e9388edd252c0b77': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    '94df73f034c0991d5c14b04b0355aade0297508b4549547ffb639e529715e69f': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    [orfTrial]: '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    [sdBankTrial]: '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    [sdBankExfat]: '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    [sdBankRestart]: '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    [sdBankComplete]: '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    [sdBank14]: '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    [sdBankPasses]: '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    [sdBankSingle]: '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
    [sdBankLive]: '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
  };
  assert.equal(createHash('sha256').update(JSON.stringify(report.crops)).digest('hex'),
    cropTrials[report.hash] ?? '08b400289b8c9b9c386e0b9eca6a6838ea6a000b25334dfc5cfe1d39258455ab', 'E126 crop regression');
  assert.deepEqual(report.exif.map(x => [x.count, x.description]), [[15,2424],[24,2364],[24,2376]]);
  return report;
}
