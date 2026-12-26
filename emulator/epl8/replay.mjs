// E126 1.1. All routine offsets below are relative to decoded MAIN.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { R, S, PC, SP, MDR, A0, D0, resetCpu } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, K_RAM, DRAM_OFF, dbgWrite, dbgRead, ld16, st8, st16 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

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

function exif({enter, until, base, ctx, out, done, stack}, type) {
  enter(base + 0x4c42da, 40);
  R[A0] = ctx;
  R[A0+1] = out;
  st16(ctx + 18084, type);
  const marker = Buffer.from(`E126 type ${type}`.padEnd(31) + '\0');
  dbgWrite(ctx + 1448, marker);
  until(done);
  assert.equal(R[SP], stack);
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
    assert.deepEqual(bytes.subarray(pos, pos+32), marker);
    fields.push(pos);
  }
  assert.equal(fields.length, 1);
  return {type, count, description:fields[0]};
}

export function replay(machine) {
  const hash = createHash('sha256').update(machine.main).digest('hex');
  const report = {
    hash,
    defaults: defaults(machine),
    releases: releases(machine),
    tones: [0,1].map(flag => tones(machine, flag)),
    crops: Array.from({length:9}, (_,i) => crops(machine, i+1)),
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
    '25602356cb880c281c4cee018515be96ac2ab5638d7aa2277a436583b053f171': '02db9b7b855b332b9c6e377c4f07fd74f96c394e500833f53c067378ba9fc022',
    'a934f4244da78cf6afdbb87a6d7e28732a6a7bb41280db7b5b184e59d2aa9139': '452606336653c02398added2c3cd360ee1140c9a0a0079bf5676ea198bb1c2d1',
    '8f1fca17ce5a2fb2c27ca103ca55c2e1fbd7230b1c35a4f9560c285436a79e65': '26808b116f22a10191723182a4f1691a6dd19ac42a30309824d40720d319cb50',
    'd73df0b45da557b27fdbc29988eecc88ba54adaadd0f4d556a320a76605b0266': '0165f41db33003480f1b482d12bb6bef6515f9098ec52caf16d4c21b29d73d43',
  };
  assert.equal(createHash('sha256').update(JSON.stringify(report.crops)).digest('hex'),
    cropTrials[report.hash] ?? '08b400289b8c9b9c386e0b9eca6a6838ea6a000b25334dfc5cfe1d39258455ab', 'E126 crop regression');
  assert.deepEqual(report.exif.map(x => [x.count, x.description]), [[15,2424],[24,2364],[24,2376]]);
  return report;
}
