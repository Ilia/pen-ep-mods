// E085 1.6 uses the same record for multiple output files. Compare both
// the complete TIFF and the record left behind by the stock serialiser.
import assert from 'node:assert/strict';
import { R, PC, SP, MDR } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { dbgRead, dbgWrite, st8, st16, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';
import { callBytes } from './frames.mjs';

const site = 0x6e8d8007;
const native = Buffer.from('5c0cf16f5b10', 'hex');
const jump = Buffer.from('dcf926faffcb', 'hex');
const bytes = (a, n) => Buffer.from(dbgRead(a, n));
const getter = 0x6e630d6b;

// Only the selection routines below may ask for settings. The serialiser
// must be independent of the current setting, even for a Custom bracket.
function reply(until, stop, tag, value) {
  until(stop, getter);
  assert.deepEqual([R[PC], R[0], R[1], R[4]], [getter, tag, 0, 0]);
  R[0] = value;
  R[SP] += 12;
  R[PC] = R[MDR];
}

function bracket({ enter, until, ctx, out, stack }, mode, variant) {
  enter(out, 0);
  dbgWrite(out, Buffer.from(callBytes(out, 0x6e8e2d44, 0xa0, 8)));
  R[4] = ctx;
  R[0] = 6;
  st8(ctx + 14947, 2);
  st8(ctx + 15602, 6);
  st8(ctx + 15603, mode);
  st8(ctx + 15613, variant);
  for (const tag of [0x6201, 0x61d1]) reply(until, out + 7, tag, 0);
  until(out + 7);
  assert.equal(R[SP], stack);
  const record = bytes(ctx, 0x4000);
  assert.deepEqual([record[14947], record[15596]], [mode, variant], 'bracket selection');
  return record;
}

// Enter the native RAW Data Edit selection block with the source ORF's
// processing data. The reset flag can change the result back to Natural.
function edit({ enter, until, ctx, stack }, source, mode, variant, custom, reset) {
  const stop = 0x6eb5bb53;
  enter(0x6eb5b8a2, 744);
  dbgWrite(ctx, source);
  R[6] = ctx;
  st32(R[SP] + 24, ctx + 14928);
  st32(R[SP] + 32, ctx + 0x9000);
  st16(ctx + 0x900e, Number(reset));
  st32(ctx + 2360, 10);
  st32(ctx + 2364, 20);
  reply(until, stop, 0x9481, custom ? 6 : mode);
  if (custom) reply(until, stop, 0x9d11, mode);
  for (const tag of [38481, 38497, 26441, 36417, 35425, 39265, 12417, 25089, 25025, 25041, 25057, 27137, 27409]) {
    reply(until, stop, tag, 0);
  }
  reply(until, stop, 0x44c1, variant);
  until(stop);
  assert.equal(R[SP], stack - 744);
  const record = bytes(ctx, 0x4000);
  const natural = reset && mode >= 100;
  assert.deepEqual([record[14947], record[15596], record.readUInt16LE(14930)],
    [natural ? 2 : mode, reset ? 0 : variant, natural ? 3 : 74], 'RAW Data Edit selection');
  return record;
}

function jpeg({ enter, until, ctx, done, stack }, record) {
  enter(0x6e8dd01a, 28);
  dbgWrite(ctx, record);
  R[4] = ctx;
  until(done);
  assert.equal(R[SP], stack);
  // A RAW edit can still contain the source ORF's effect. Check that
  // the constructor rebuilt both tags before comparing serialisations.
  const mode = record[14947], variant = record[15596];
  const effect = [2, 1, 3, 4, 6, 5, 9, 10][mode - 100] ?? 0;
  const strength = [1280, 2304, 1280, 1280, 1280, 2304, 2304, 1280][mode - 100] ?? 0;
  const full = variant === 2 ? ({ 100: 16, 102: 15, 104: 19, 105: 17 }[mode] ?? effect) : effect;
  assert.deepEqual([3398, 3400, 3540, 3542].map(at => bytes(ctx + at, 2).readUInt16LE()),
    [effect, strength, full, strength], `rebuilt JPEG effects ${mode}/${variant}`);
  st16(ctx + 14856, 0);
  return bytes(ctx, 0x4000);
}

export function recordedSerializer(lab) {
  assert.deepEqual(bytes(site, 6), jump, 'missing combined EXIF hook');
  const { serialize, ctx } = lab;
  // Capture the actual jump before disabling it for the stock comparison.
  const installed = bytes(site, 6);
  function run(p, marker, record) {
    return serialize(p, marker, undefined, undefined, record);
  }
  function stock(p, marker, record) {
    dbgWrite(site, native);
    try {
      return run(p, marker, record);
    } finally {
      dbgWrite(site, installed);
    }
  }
  function candidate(p, marker, record, core = 0) {
    st32(0x8050, core);
    return run(p, marker, record);
  }
  return { stock, candidate, source: () => bytes(ctx, 0x4000) };
}

export function checkRecordedNames(lab, p, names, original, source) {
  const { stock, candidate, source: input } = recordedSerializer(lab);
  function compare(record, name, marker = original, core = 0) {
    const expected = stock(p, marker, record);
    const before = input();
    const offset = lab.descriptionOffset(expected, record.readUInt16LE(14856) === 2);
    assert.deepEqual(expected.subarray(offset, offset + 32), marker);
    if (name) expected.write(name.padEnd(31) + '\0', offset, 'ascii');
    assert.ok(candidate(p, marker, record, core).equals(expected), `recorded name for ${record[14947]}`);
    assert.ok(input().equals(before), 'EXIF hook changed the source');
  }
  for (const mode of [2, 7, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110]) {
    const record = Buffer.alloc(0x4000);
    record[14947] = mode;
    record[15596] = 1;
    compare(record, names.get(mode));
    compare(record, null, original, 1);
  }
  for (let i = 0; i < 32; i++) {
    const custom = Buffer.from(original);
    custom[i] ^= 1;
    compare(source, null, custom);
  }
  for (const i of [3398, 3399, 3400, 3401, 3540, 3541, 3542, 3543]) {
    const bad = Buffer.from(source);
    bad[i] ^= 1;
    compare(bad, null);
  }
  checkSelections(lab, names, source, compare);
}

function checkSelections(lab, names, source, compare) {
  const { ctx, enter, until, done } = lab;
  enter(0x6e7538cd, 8);
  R[4] = ctx + 9532;
  until(done);
  bytes(ctx + 9532, 5120).copy(source, 9532);
  for (const mode of [2, 100, 101, 102, 103, 104, 105, 106, 107]) {
    for (const variant of [1, 2]) {
      const other = variant === 2 && [100, 102, 104, 105].includes(mode);
      const name = other ? null : names.get(mode);
      compare(jpeg(lab, bracket(lab, mode, variant)), name);
      for (const custom of [false, true]) {
        for (const reset of [false, true]) {
          const record = edit(lab, source, mode, variant, custom, reset);
          compare(jpeg(lab, record), reset ? null : name);
        }
      }
    }
  }
}
