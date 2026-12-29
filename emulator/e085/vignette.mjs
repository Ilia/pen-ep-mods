// E085 still image and embedded preview. Execute both patched call sites
// and the native gain-map builder. Only its scratch allocation is supplied.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { R, A0, D0, SP, PC, MDR } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { dbgRead, dbgWrite, st8, st16, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';
import { callBytes } from './frames.mjs';

const stock = 0x6e93bba4, pointers = 0x6ea7f728, tables = 0x6ea7f740;
const digest = (at, n) => createHash('sha256').update(dbgRead(at, n)).digest('hex');

// Start at the original bracketing function with a real register-save
// frame. Copying the base shot's flags must not enable its look elsewhere.
function bracket({ enter, until, ctx, stack, out }, mode, master, enabled) {
  enter(out, 0);
  dbgWrite(out, Buffer.from(callBytes(out, 0x6e8e2d44, 0xa0, 8)));
  R[A0] = ctx;
  R[D0] = 6;
  R[D0 + 2] = 123;
  R[A0 + 2] = 456;
  const entry = ctx + 15602;
  st8(entry, 6);
  st8(entry + 1, mode);
  dbgWrite(entry + 12, Buffer.alloc(6, 1));
  for (const [tag, value] of [[0x6201, master], [0x61d1, 0]]) {
    until(0x6e630d6b, out + 7);
    assert.deepEqual([R[PC], R[D0], R[D0 + 1], R[A0]], [0x6e630d6b, tag, 0, 0], 'bracket settings');
    R[D0] = value;
    R[SP] += 12;
    R[PC] = R[MDR];
  }
  until(out + 7);
  assert.deepEqual([R[D0 + 2], R[A0 + 2], R[SP]], [123, 456, stack], 'bracket return');
  const other = enabled && !master ? 0 : 1;
  assert.deepEqual([...dbgRead(ctx + 15590, 6)], [enabled ? 1 : master, other, +enabled, other, other, other],
    `bracket effects ${mode}`);
}

function gainMap({ enter, until, ctx, out, stack }, site, mode, expected) {
  const job = ctx + 0x4000, shot = ctx + 0x5000;
  enter(site, 0);
  R[A0] = ctx;
  st32(ctx, out);
  for (const off of [4, 8]) {
    st16(ctx + off, 128);
    st16(ctx + off + 2, 96);
  }
  st32(job + 76, shot);
  st8(shot + 14947, mode);
  // The main-image call uses the caller's sp+4; the preview uses a2.
  if (site === 0x6e8ded23) st32(stack + 4, job);
  else R[A0 + 2] = job;
  until(0x6e744090);
  assert.equal(R[A0 + 1] >>> 0, expected, `vignette table ${mode}`);
  until(site + 7);
  assert.deepEqual([R[D0], R[SP]], [0, stack], 'vignette return');
  return digest(out, 128 * 96 * 2);
}

function checkMaps(lab, ten) {
  // Original 0x6e74421a with the stock table, then with E-P1's CINE
  // table in its place. Hash only the 12,288 16-bit output gains.
  const original = '7760493c3587b42bc312b6f6af5b70527fe75b0fec966222fd49b548faf0f679';
  const cine = 'f6bc50c16ee24140d56cdc335e3b99d047fb2380614170781f47fa362e913a1a';
  for (const site of [0x6e8ded23, 0x6e8dee43]) {
    for (const mode of [2, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 255]) {
      const address = mode === 105 ? tables + 640 : stock;
      assert.equal(gainMap(lab, site, mode, address), mode === 105 ? cine : original, `default map ${mode}`);
    }
  }
  // A card look can replace exactly one slot. Exercise both a flat
  // field and a strongly darkened one, including Soft Focus and Grainy.
  for (const gain of [1024, 256]) {
    const flat = Buffer.alloc(128);
    for (let i = 0; i < 64; i++) flat.writeUInt16LE(gain, 2 * i);
    const expected = Buffer.alloc(128 * 96 * 2);
    for (let i = 0; i < expected.length; i += 2) expected.writeUInt16LE(gain + 7, i);
    const hash = createHash('sha256').update(expected).digest('hex');
    for (let k = 0; k < (ten ? 10 : 6); k++) {
      const address = k < 6 ? tables + 128 * k : 0xaea76200 + 736 * (k - 6) + 574;
      st32((ten ? 0x6ea71c80 : pointers) + 4 * k, address);
      dbgWrite(address, flat);
      for (const site of [0x6e8ded23, 0x6e8dee43]) {
        assert.equal(gainMap(lab, site, 100 + k, address), hash, `supplied map ${k}`);
      }
    }
  }
  assert.equal(gainMap(lab, 0x6e8dee43, ten ? 110 : 106, stock), original, 'stock extra effect');
  for (const master of [0, 1]) {
    for (let mode = 99; mode <= 110; mode++) {
      bracket(lab, mode, master, mode >= 100 && mode !== 105 && mode < (ten ? 110 : 106));
    }
  }
}

export function checkVignette(lab, installed, combined = false, ten = false) {
  const sites = [[0x6e79402b, 6], [0x6eb5bada, 7], [0x6e8e2dbe, 6], [0x6e8e61e4, 7],
    [0x6e8ded23, 7], [0x6e8dee43, 7]];
  const hooks = createHash('sha256');
  for (const [at, n] of sites) hooks.update(dbgRead(at, n));
  if (!installed) {
    assert.equal(hooks.digest('hex'), 'd1459fb6bd5c20da28d9d2c88fc06372d81bf787b89593a41c3b89eb412af889', 'unexpected vignette hooks');
    return;
  }
  assert.equal(hooks.digest('hex'), '3d0a29fb2903b07768fc11cbf451d1b1a78fc6bd4239c9f0a9d0f8b2a5a317f1', 'vignette hooks');
  assert.equal(digest(0x6ea7f600, 1088), ten ? '0d0ea477fd49263bc5431f15f50d4e3740b14423509a6f25768168b511456e41'
    : combined ? '009ebd350753804cbbc5dc64a4892a69345eb1a554b5d56b0aec2ba5a85e5597'
    : 'a5907e9207e3ff39187a62c1231b8ebfb213dbe579e87f9b9a388afb812c508e', 'vignette image');
  assert.equal(digest(stock, 128), '296cb9ab59148b81d4d8fc6862cf6970bba510b7a97b9b27d9f4326b3ffdde75', 'stock vignette');
  const saved = [[pointers, 24 + 768], [0x6e70c5f9, 9], [0x6e70c608, 3],
    ...(ten ? [[0x6ea71c80, 40], [0x6ea76200, 2944]] : [])]
    .map(([at, n]) => [at, Buffer.from(dbgRead(at, n))]);
  try {
    dbgWrite(0x6e70c5f9, Buffer.from('fcdc00002160df2008', 'hex')); // scratch at 0x60210000
    dbgWrite(0x6e70c608, Buffer.from('df0004', 'hex'));
    checkMaps(lab, ten);
  } finally {
    for (const [at, bytes] of saved) dbgWrite(at, bytes);
  }
}
