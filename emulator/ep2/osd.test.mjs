// #176: the E070 OSD draw engine's commands (e070osd.mjs) on a plain memory: fill, copy, run-length bitmaps in every token format, colour
// tables, list and FIFO start, bad commands. No emulated CPU.   build/node/bin/node --test emulator/ep2/osd.test.mjs
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { osdEngine } from './e070osd.mjs';

const MEM = 0x60000000, DST = 0x60010000, SRC = 0x60001000;
function lab() {
  const m = new Uint8Array(0x40000), lines = [], at = (a) => a - MEM;
  const l = { store: new Map(), m: { devices: { intc: { drive() {}, setLine: (i, v) => lines.push([i, v]) } } }, lines, m8: m,
    r8: (a) => m[at(a)], w8: (a, v) => { m[at(a)] = v; }, rd: (a, n) => m.subarray(at(a), at(a) + n), wr: (a, b) => m.set(b, at(a)),
    r32: (a) => new DataView(m.buffer).getUint32(at(a), true), w32: (a, v) => new DataView(m.buffer).setUint32(at(a), v, true) };
  l.dev = osdEngine(l);
  return l;
}
const hi = (a) => (a & 0x60000000) >>> 0, lo = (a, bit = 0) => (((a & 0x1fffffff) << 3) | bit) >>> 0;
const dims = (w, h, stride) => ((h - 1) | ((w - 1) << 12) | ((stride / 32) << 22)) >>> 0;
const fifo = (l, words) => { for (const w of words) l.dev.write(0x9CC00028, w); l.dev.write(0x9CC00024, 2); };
const px4 = (l, x, y, stride = 32) => { const b = l.r8(DST + y * stride + (x >> 1)); return x & 1 ? b >> 4 : b & 15; };
const row4 = (l, n, y = 0) => Array.from({ length: n }, (_, x) => px4(l, x, y));
// a bitmap header {lines - 1 : 12, width - 1 : 12, format : 8} and its data at SRC
const source = (l, w, h, fmt, data) => { l.w32(SRC, ((h - 1) | ((w - 1) << 12) | (fmt << 24)) >>> 0); l.wr(SRC + 4, Uint8Array.from(data)); };
const bitmap = (depth, flags = 0) => [(0x30 | (depth << 8) | flags | hi(DST)) >>> 0, SRC, lo(DST), 1];

test('fill: 4 bpp whole and odd edges, 8 bpp, one line of stride 32', () => {
  const l = lab();
  fifo(l, [(0x210 | (7 << 16) | hi(DST)) >>> 0, lo(DST), dims(4, 2, 32)]);
  assert.deepEqual([row4(l, 6), row4(l, 6, 1), row4(l, 6, 2)], [[7, 7, 7, 7, 0, 0], [7, 7, 7, 7, 0, 0], [0, 0, 0, 0, 0, 0]]);
  fifo(l, [(0x210 | (9 << 16) | hi(DST)) >>> 0, lo(DST, 4), dims(3, 1, 32)]);
  assert.deepEqual(row4(l, 6), [7, 9, 9, 9, 0, 0]);
  fifo(l, [(0x310 | (0x5a << 16) | hi(DST)) >>> 0, lo(DST + 64), dims(3, 1, 32)]);
  assert.deepEqual([...l.rd(DST + 64, 4)], [0x5a, 0x5a, 0x5a, 0]);
});

test('copy: whole bytes and single pixels', () => {
  const l = lab();
  l.wr(SRC, Uint8Array.of(0x21, 0x43));
  const w0 = (0x220 | (hi(SRC) >>> 3) | hi(DST)) >>> 0;
  fifo(l, [w0, lo(SRC), dims(4, 1, 32), lo(DST), ((1 << 22) >>> 0)]);
  assert.deepEqual(row4(l, 5), [1, 2, 3, 4, 0]);
  fifo(l, [w0, lo(SRC, 4), dims(3, 1, 32), lo(DST + 32), ((1 << 22) >>> 0)]);
  assert.deepEqual(row4(l, 4, 1), [2, 3, 4, 0]);
});

test('bitmaps: byte tokens (2, 0x0a, 9) and word tokens (1, 3, 0x0b); colour 0 is transparent', () => {
  const l = lab();
  source(l, 5, 1, 2, [(3 << 4) | 1, 0x00, (5 << 4) | 1]);                          // 3 x2, 0 x1, 5 x2
  fifo(l, bitmap(2)); assert.deepEqual(row4(l, 6), [3, 3, 0, 5, 5, 0]);
  source(l, 3, 1, 9, [(2 << 6) | 2]);
  fifo(l, bitmap(2)); assert.deepEqual(row4(l, 5), [2, 2, 2, 5, 5]);
  const word = (bits, toks) => { let v = 0n; toks.forEach((t, k) => { v |= BigInt(t) << BigInt(bits * k); }); return Array.from({ length: 8 }, (_, i) => Number((v >> BigInt(8 * i)) & 255n)); };
  source(l, 6, 1, 1, word(4, [(1 << 2) | 1, (2 << 2) | 3]));                          // 1 x2, 2 x4
  fifo(l, bitmap(2)); assert.deepEqual(row4(l, 6), [1, 1, 2, 2, 2, 2]);
  source(l, 4, 1, 3, word(10, [(6 << 2) | 0, (7 << 2) | 0, (8 << 2) | 0, (9 << 2) | 0]));
  fifo(l, bitmap(2)); assert.deepEqual(row4(l, 4), [6, 7, 8, 9], 'the fourth token crosses the 32-bit half');
  source(l, 4, 1, 0x0b, word(12, [(4 << 4) | 1, (3 << 4) | 1]));
  fifo(l, bitmap(3)); assert.deepEqual([...l.rd(DST, 5)], [4, 4, 3, 3, 0], '8 bpp');
});

test('bitmaps through a colour table: inline words and the loaded one', () => {
  const l = lab();
  source(l, 2, 1, 2, [1 << 4, 2 << 4]);
  fifo(l, [...bitmap(2, 0x1800), 0x000a0b00, 0, 0, 0]);
  assert.deepEqual(row4(l, 2), [0x0b, 0x0a]);
  l.wr(0x60002000, Uint8Array.from({ length: 256 }, (_, i) => (i + 5) & 15));
  fifo(l, [0x40, 0x60002000 >>> 6]); fifo(l, bitmap(2, 0x800));
  assert.deepEqual(row4(l, 2), [6, 7]);
});

test('list start, status and interrupt, refused commands', () => {
  const l = lab(), list = 0x60003000;
  [(0x210 | (3 << 16) | hi(DST)) >>> 0, lo(DST), dims(2, 1, 32), 0xff].forEach((w, i) => l.w32(list + 4 * i, w));
  l.store.set(0x9CC00018, list); l.dev.write(0x9CC00008, 1); l.dev.write(0x9CC00024, 1);
  assert.deepEqual(row4(l, 3), [3, 3, 0]);
  assert.equal(l.dev.read(0x9CC00004), 1); assert.deepEqual(l.lines.at(-1), [98, true]);
  l.dev.write(0x9CC00004, 1); assert.deepEqual(l.lines.at(-1), [98, false]);
  l.dev.write(0x9CC00028, 5); l.dev.write(0x9CC0002C, 1); assert.deepEqual(l.osd.fifo, []);
  source(l, 2, 1, 7, [0]); fifo(l, bitmap(2)); fifo(l, bitmap(1)); fifo(l, [0x110, 0, 0]); fifo(l, [0x120, 0, 0, 0, 0]);
  fifo(l, [0x77]); source(l, 1, 1, 2, [0x10]); fifo(l, [...bitmap(2, 0x2000), 0]);
  assert.deepEqual(l.osd.log.map((x) => x.split(':')[0]), ['bitmap format 7', 'bitmap depth', 'fill depth', 'copy depth', 'unknown opcode 0x00000077 at word 0', 'bitmap scaled (drawn unscaled)']);
});
