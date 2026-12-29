// E108 1.8. Use the firmware's constructor, output preparation and TIFF
// writer. The first ART pair is cleared by the guest, never by the fixture.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { R, PC, SP, MDR } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { dbgRead, dbgWrite, st8, st16, st32, ld16 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const site = 0x7e3e7471, entry = 0x7e12f480;
const native = Buffer.from('5c0c5810fad0580a', 'hex');
const jump = Buffer.from('dc0f80d4ffcbcbcb', 'hex');
const names = ['LEICA M', 'PRO-MIST', 'ORANGE & TEAL', 'EVERYTHING', 'TRI-X 400', 'CINE 800'];
const effects = [[2, 1280], [1, 2304], [3, 1280], [4, 1280], [6, 1280], [5, 2304], [9, 2304], [10, 1280]];
const text = name => Buffer.from(name.padEnd(31) + '\0');
const original = text('OLYMPUS DIGITAL CAMERA');
const read = (at, n) => Buffer.from(dbgRead(at, n));

// The bracket selector walks 20-byte records, resolving Custom (6)
// through byte 1. Put another valid entry first to exercise the stride.
function bracket({ ctx, stack, done, until }, mode, variant, custom) {
  R.fill(0);
  R[PC] = 0x7e3efd11;
  R[SP] = stack - 8;
  R[MDR] = done;
  R[4] = ctx;
  R[0] = custom ? 6 : mode;
  st8(ctx + 18162, 7);
  st8(ctx + 18182, R[0]);
  st8(ctx + 18183, custom ? mode : 2);
  st8(ctx + 18193, variant);
  until(done);
  assert.equal(R[SP], stack);
}

// Run the selection part of RAW Data Edit. Supply only the setting
// getter replies; the guest writes the mode and variant into the record.
function edit({ ctx, stack, until }, mode, variant, custom) {
  const getter = 0x7e141667, stop = 0x7e6109ad;
  R.fill(0);
  R[PC] = 0x7e6107cf;
  R[SP] = stack;
  R[7] = ctx;
  function reply(tag, value) {
    until(stop, getter);
    assert.deepEqual([R[PC], R[0], R[1], R[4], R[SP]], [getter, tag, 0, 0, stack - 12]);
    // A breakpoint one instruction late still sees the same arguments
    // but the getter has already overwritten the caller's d3.
    const call = R[MDR] - 7, bytes = read(call, 7);
    assert.equal(bytes[0], 0xdd);
    assert.equal(call + bytes.readInt32LE(1), R[PC], 'RAW edit getter entry');
    assert.equal(bytes.readUInt16LE(5), 0x0cc0, 'saved d2/d3 and frame size');
    R[0] = value;
    R[SP] += 12;
    R[PC] = R[MDR];
  }
  reply(0x9481, custom ? 6 : mode);
  if (custom) reply(0x9d11, mode);
  for (const tag of [0x8121, 0x8131, 0x8e41, 0x8a61, 0x8a61, 0x8f22, 0x3739, 0x3719,
    0x9719, 0x8bf1, 0x8119, 0x82a9, 0x8889, 0x9651, 0x9661, 0x6749, 0x6201, 0x61c1,
    0x61d1, 0x61e1, 0x6a01, 0x6b11]) reply(tag, 0);
  reply(0x44c1, variant);
  until(stop);
  assert.equal(R[SP], stack);
}

function prepare(lab, mode, variant, raw, select, custom) {
  const { enter, until, ctx, stack, done } = lab;
  enter(0x7e3e7f13, 0);
  R[7] = ctx;
  until(0x7e3e7f27);
  const job = ctx + 0x8000;
  // Level 1 suppresses the level-2 diagnostic. With level 0 the
  // logger queries the RTOS task, which this routine fixture lacks.
  st32(0x605f4e30, 1);
  if (select) {
    st8(ctx + 17471, 104);
    st8(ctx + 18147, 255);
    st16(ctx + 3722, 6);
    st16(ctx + 3724, 1280);
    select(lab, mode, variant, custom);
    assert.deepEqual([read(ctx + 17471, 1)[0], read(ctx + 18147, 1)[0]], [mode, variant]);
  } else {
    st8(ctx + 17471, mode);
    st8(ctx + 18147, variant);
  }
  st16(ctx + 17448, 3);
  st32(job + 84, ctx);
  const pair = effects[mode - 100] ?? [0, 0];
  const pairs = () => [3554, 3556, 3722, 3724].map(i => ld16(ctx + i));
  function call(pc, frame) {
    R.fill(0);
    R[PC] = pc;
    R[SP] = stack - frame;
    R[MDR] = done;
    st32(stack, done);
    R[4] = ctx;
  }
  call(0x7e3ecd83, 28);
  until(done);
  assert.equal(R[SP], stack);
  assert.deepEqual(pairs(), [...pair, ...pair], `constructor ${mode}`);
  st16(ctx + 17376, 0xffff);
  st16(job + 112, 0xffff);
  call(0x7e3ef4d4, 24);
  R[0] = raw ? 0 : 1;
  R[1] = job;
  R[5] = ctx + 0xa000;
  if (mode !== 2) {
    until(0x7e3efc8e);
    assert.deepEqual(pairs(), [0, 0, ...pair], 'first ART pair cleared');
  }
  until(done);
  assert.equal(R[SP], stack);
  assert.deepEqual([ld16(job + 112), ld16(ctx + 17376)], raw ? [3, 2] : [1, 0], 'output type');
  assert.deepEqual(pairs(), [...(raw ? [0, 0] : pair), ...pair], `prepared ${mode}`);
  assert.deepEqual(read(ctx + 1448, 32), original);
  st32(ctx + 48, 20000);
  return read(ctx, 20000);
}

function write({ enter, until, ctx, out, stack, done }, record, patch) {
  dbgWrite(site, patch);
  enter(0x7e3e6e29, 40);
  dbgWrite(ctx, record);
  R[4] = ctx;
  R[5] = out;
  until(done);
  assert.equal(R[SP], stack);
  return { source: read(ctx, record.length), bytes: read(out, 0x20000), result: R[4] };
}

function compare(lab, record, name) {
  const expected = write(lab, record, native);
  const actual = write(lab, record, jump);
  const raw = record.readUInt16LE(17376) === 2;
  const offset = lab.descriptionOffset(expected.bytes, raw);
  assert.deepEqual(expected.bytes.subarray(offset, offset + 32), record.subarray(1448, 1480));
  if (name) text(name).copy(expected.bytes, offset);
  assert.ok(actual.bytes.equals(expected.bytes), `TIFF ${record[17471]} RAW=${raw} name=${name}`);
  assert.ok(actual.source.equals(expected.source), 'modified source record');
  assert.equal(actual.result, expected.result);
  return actual.source;
}

function controls(lab, record, raw) {
  for (const offset of [3554, 3556, 3722, 3724, 17471]) {
    const bad = Buffer.from(record);
    bad[offset] ^= 1;
    compare(lab, bad);
  }
  // A near match, including a different last byte, is an owner field.
  for (let i = 0; i < 32; i++) {
    const custom = Buffer.from(record);
    custom[1448 + i] ^= 1;
    compare(lab, custom);
  }
  if (!raw) {
    const other = Buffer.from(record);
    other.writeUInt16LE(1, 17376);
    compare(lab, other, names[0]);
  }
}

export function checkDescription(lab) {
  const installed = read(site, 8);
  const promised = ['1.E\0', '1.L\0', '1.Q\0'].includes(read(0x7e128010, 8).toString('utf16le'));
  if (!promised && installed.equals(native)) return;
  assert.deepEqual(installed, jump, 'E108 description branch');
  assert.equal(createHash('sha256').update(read(entry, 426)).digest('hex'),
    '5a5cc17ec38dd8d663e554354c90979a704d6d44eb6cae2671011a661979b6e3', 'E108 description code');
  try {
    for (const raw of [false, true]) {
      for (const [i, variant] of [1, 0, 1, 0, 1, 1, 0, 1, 0].entries()) {
        const record = prepare(lab, i === 8 ? 2 : 100 + i, variant, raw);
        const reused = compare(lab, record, names[i]);
        compare(lab, reused, names[i]);
        if (!raw) {
          for (const select of [bracket, edit]) {
            for (const custom of [false, true]) {
              const selected = prepare(lab, record[17471], variant, false, select, custom);
              compare(lab, selected, names[i]);
            }
          }
        }
        if (i === 0) controls(lab, record, raw);
        if (![0, 2, 4, 5].includes(i)) continue;
        for (const alternate of [0, 2, 3, 255]) {
          record[18147] = alternate;
          compare(lab, record);
        }
      }
    }
  } finally {
    dbgWrite(site, installed);
  }
  console.log('PASS E108: recorded film names, JPEG and RAW preparation, reused records and owner descriptions');
}
