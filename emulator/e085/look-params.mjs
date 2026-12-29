// Check both in-place parameter stores with the installed jumps and code.
// Only the live Picture Mode getter is supplied. The still mode is already
// in d0 on entry. Compare the surrounding bytes as well as the three fields.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { R, PC, SP, MDR, A0, D0 } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { dbgRead, dbgWrite } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const table = 0x6ea78a10;
const rows = [[-4, -5, -2], [4, 4, 1], [0, -2, 0], [1, 2, -1], [-3, 3, 1], [2, -3, -1]];
// Packed rows from the virtual card fixture, independent of the signed
// values expected in the live and still records. Byte four is reserved.
const packed = Buffer.from('fcfbfe80' + '04040180' + '00fe0080' + '0102ff80' + 'fd030180'
  + '02fdff80' + 'fe010080' + '03fc0180' + '01fefe80' + 'ff03ff80', 'hex');

function expectedRecord(live, mode, keep, settings) {
  const data = Buffer.alloc(live ? 96 : 48, 0xa5);
  if (live) data[80] = 255; // Saturation from the original getter.
  else data[14947 - 14910] = mode;
  if (!settings) return data;
  for (const [i, value] of settings.entries()) {
    if (keep & (1 << i)) continue;
    if (live) data[[76, 80, 81][i]] = value;
    else if (i === 2) data[14936 - 14910] = value;
    else data.writeInt16LE(value, [14918, 14944][i] - 14910);
  }
  return data;
}

function replay({ enter, until, ctx, stack }, live, mode, keep, settings) {
  const site = live ? 0x6e89c7f0 : 0x6e793cd4, end = live ? 0x6e89c7f7 : 0x6e793cdd;
  const record = live ? ctx : ctx + 14910;
  enter(site, 0);
  const expected = expectedRecord(live, mode, keep, settings);
  dbgWrite(record, Buffer.alloc(expected.length, 0xa5));
  R[D0] = live ? -1 : mode;
  R[2] = live ? 123 : ctx;
  R[3] = 456;
  R[6] = live ? ctx : 789;
  R[7] = 900;
  if (live) {
    until(0x6e630d6b, end);
    assert.deepEqual([R[PC], R[D0], R[A0], R[1], R[SP]], [0x6e630d6b, 0x9481, 0, 0, stack - 12]);
    R[SP] += 12;
    R[PC] = R[MDR];
    R[D0] = mode;
  }
  until(end, end - 1);
  assert.deepEqual([R[PC], R[SP], R[A0], R[2], R[3], R[6], R[7]],
    [end, stack, live ? ctx + 83 : 0, live ? 123 : ctx, 456, live ? ctx : ctx + 14947, 900], 'parameter return');
  assert.deepEqual(Buffer.from(dbgRead(record, expected.length)), expected, `parameter store ${live}/${mode}/${keep}`);
}

export function checkLookParams(lab, installed, combined = false, ten = false) {
  for (const [site, stock, jump] of [[0x6e793cd4, '900026633af16af052', 'dc2c3b2e00cbcbcbcb'],
    [0x6e89c7f0, 'f852509053f178', 'dc5cb01d00cbcb']]) {
    assert.equal(Buffer.from(dbgRead(site, stock.length / 2)).toString('hex'), installed ? jump : stock, 'parameter site');
  }
  if (!installed) return;
  assert.equal(createHash('sha256').update(dbgRead(0x6ea77800, 156)).digest('hex'),
    ten ? 'a0b66983e7c3eb917de6e3e2b14672bf97b2a832f6f3f40e6dbcb912e924c8c3'
      : combined ? '830dccd4bdaacac7a0e70c4a645ecbc03d97b89739eba3742c3a3d3403c710ac'
      : 'cf47ef8b9dd6ac74ccedfd1f6eada41189ad94117ece62df7d2df0849c2cda53', 'parameter hooks');
  const slots = ten ? [...rows, [-2, 1, 0], [3, -4, 1], [1, -2, -2], [-1, 3, -1]] : rows;
  const initial = Buffer.from(dbgRead(table, 4 * slots.length));
  assert.deepEqual(initial, Buffer.alloc(4 * slots.length, 128), 'parameter defaults');
  try {
    for (let keep = 0; keep < 8; keep++) {
      const data = packed.subarray(0, initial.length).map((v, i) => keep & (1 << (i % 4)) ? 128 : v);
      dbgWrite(table, data);
      for (let mode = keep ? 100 : 0; mode < (keep ? 100 + slots.length : 256); mode++) {
        replay(lab, false, mode, keep, slots[mode - 100]);
        replay(lab, true, mode, keep, slots[mode - 100]);
      }
    }
  } finally {
    dbgWrite(table, initial);
  }
  console.log(`PASS E085: ${ten ? 652 : 596} live and still parameter stores`);
}
