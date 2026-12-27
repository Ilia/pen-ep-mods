// Run the E085 record constructor and output selector before serialisation.
// The two ART pairs are outputs of those routines, never fixture inputs.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { R, PC, SP, MDR, A0, D0 } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { dbgRead, st8, st16, st32, ld16 } from '../../third_party/om-emu/emu/src/core/mem.mjs';
import { field } from './photo.mjs';
import { recordedSerializer, checkRecordedNames } from './recorded-name.mjs';

// Picture Mode, still ISP mode, native effect and strength (first variant).
const shots = [
  [2, 3, 0, 0], [100, 70, 2, 1280], [101, 69, 1, 2304],
  [102, 71, 3, 1280], [103, 72, 4, 1280], [104, 74, 6, 1280],
  [105, 73, 5, 2304], [106, 86, 9, 2304], [107, 85, 10, 1280],
];

function prepare({ enter, until, stack, done, ctx }, [mode, isp, effect, strength], raw) {
  const job = ctx + 0x8000, params = ctx + 0xa000;
  enter(0x6e8d8512, 0);
  R[A0 + 3] = ctx;
  until(0x6e8d8526);
  st8(ctx + 14947, mode);
  st8(ctx + 15596, 1);
  st16(ctx + 14928, isp);
  st32(job + 76, ctx);
  function invoke(pc, frame) {
    R.fill(0);
    R[PC] = pc;
    R[SP] = stack - frame;
    R[MDR] = done;
    st32(stack, done);
    R[A0] = ctx;
    if (pc === 0x6e8e2616) {
      R[A0 + 1] = params;
      R[D0] = raw ? 0 : 1;
      R[D0 + 1] = job;
      if (effect) {
        // Both paths clear 0529. Only JPEG calls the constructor again.
        until(0x6e8e2cc1);
        assert.deepEqual(pairs(), [0, 0, effect, strength], `ART reset ${mode}`);
      }
    }
    until(done);
    assert.equal(R[SP], stack);
  }
  const pairs = () => [3398, 3400, 3540, 3542].map(i => ld16(ctx + i));
  invoke(0x6e8dd01a, 28);
  assert.deepEqual(pairs(), [effect, strength, effect, strength], `ART constructor ${mode}`);
  // A zero-initialised field could hide a missing store on the JPEG path.
  st16(ctx + 14856, 0xffff);
  st16(job + 104, 0xffff);
  invoke(0x6e8e2616, 24);
  assert.deepEqual([ld16(job + 104), ld16(ctx + 14856)], raw ? [3, 2] : [1, 0], 'output type');
  assert.equal(ld16(ctx + 14930), raw ? (effect ? 3 : 0) : isp, 'output ISP mode');
  assert.deepEqual(pairs(), [raw ? 0 : effect, raw ? 0 : strength, effect, strength], `ART output ${mode}`);
  return Buffer.from(dbgRead(ctx, 0x4000));
}

// Offsets in the camera settings IFD are relative to the MakerNote, not
// the TIFF header. RAW uses the end of the supplied 20,000-byte record.
function checkEffects(tiff, raw, [mode, , effect, strength]) {
  const exif = field(tiff, tiff.readUInt32LE(4), 0x8769, 4, 1);
  const size = raw ? 20000 - 3160 : 10368;
  const at = field(tiff, exif, 0x927c, 7, size);
  assert.ok(at + size <= tiff.length, 'truncated E085 MakerNote');
  const maker = tiff.subarray(at, at + size);
  assert.equal(maker.toString('latin1', 0, 12), 'OLYMPUS\0II\x03\0');
  const settings = field(maker, 12, 0x2020, 13, 1);
  function pair(tag, count) {
    const offset = field(maker, settings, tag, 3, count);
    assert.ok(offset + count * 2 <= maker.length, 'truncated ART field');
    return [maker.readUInt16LE(offset), maker.readUInt16LE(offset + 2)];
  }
  assert.deepEqual(pair(0x529, 4), raw ? [0, 0] : [effect, strength], `serialised ART 0529 ${mode}`);
  assert.deepEqual(pair(0x52f, 20), [effect, strength], `serialised ART 052f ${mode}`);
}

export function checkOutputs(lab, p, names, original) {
  const { descriptionOffset } = lab;
  const { stock, candidate, source } = recordedSerializer(lab);
  const baseline = createHash('sha256');
  const custom = Buffer.from('Owner description'.padEnd(31) + '\0');
  for (const shot of shots) {
    const [mode] = shot;
    for (const raw of [false, true]) {
      const record = prepare(lab, shot, raw);
      assert.deepEqual(record.subarray(p.description, p.description + 32), original);
      const expected = stock(p, original, record);
      const input = source();
      baseline.update(expected);
      const at = descriptionOffset(expected, raw);
      assert.deepEqual(expected.subarray(at, at + 32), original);
      checkEffects(expected, raw, shot);
      if (names.has(mode)) expected.write(names.get(mode).padEnd(31) + '\0', at, 'ascii');
      const actual = candidate(p, original, record);
      assert.ok(actual.equals(expected), `prepared output ${mode}, RAW ${raw}`);
      assert.ok(source().equals(input), 'prepared source changed');
      custom.copy(expected, at);
      custom.copy(input, p.description);
      assert.ok(candidate(p, custom, record).equals(expected), `custom output ${mode}, RAW ${raw}`);
      assert.ok(source().equals(input), 'custom source changed');
    }
  }
  // Pin all 18 complete outputs from unmodified E085 1.6. Restoring
  // just the entry instruction cannot detect edits to shared routines.
  assert.equal(baseline.digest('hex'), 'cde9b2998eb9b0d2349ce61e544060e70c2c85ed44043f28b4d80e0efcaba1a8',
    'stock prepared output baseline');
  checkRecordedNames(lab, p, names, original, prepare(lab, shots[5], true));
}
