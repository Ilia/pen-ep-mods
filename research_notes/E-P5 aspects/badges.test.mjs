import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { decode_bitmap } from '../../third_party/om-emu/emu/refs/osdfmt.mjs';
import { decodeBlock, walkBytes } from '../../third_party/om-emu/emu/src/fw/olyfw.mjs';

const packed = readFileSync(process.env.E108_ASPECT_IMAGE);
const [main, resource] = walkBytes(packed).blocks.slice(0, 2).map(block => {
  const result = decodeBlock(packed.subarray(block.off, block.off + block.len + 64), block);
  assert.ok(result.cksum_ok);
  return Buffer.from(result.data);
});

function icon(id) {
  const dir = resource.readUInt32LE(0x7f0) - 0xbe101020;
  const base = id >= 3328 ? 0xbe101020 : id < 476 ? 0xbf0e2e20 : 0xbf55ac20;
  const block = id >= 3328 ? main : resource;
  const desc = main.readUInt32LE(dir + 4*id) - base;
  const data = block.readUInt32LE(desc + 16) - base;
  const w = block.readUInt16LE(desc + 2), h = block.readUInt16LE(desc + 4);
  const bitmap = Buffer.from(block.subarray(data, data + block.readUInt32LE(desc + 12)));
  // 1.S encoded format 11 as a continuous stream across rows. Read the
  // old pixels as one line so the regression fails on the actual strokes.
  if (bitmap[3] === 11) bitmap.writeUInt32LE(0x0b000000 + (w*h - 1)*4096);
  const [,,,pixels] = decode_bitmap(bitmap);
  return Array.from({length:h}, (_, y) => Array.from(pixels.slice(y*w, y*w+w)));
}

// The 1.S photo shows broken diagonals on the 2 and 9. Compare actual ink,
// not just the text or the number of different bitmap hashes.
for (const active of [false, true]) test(`E108: native 21:9 strokes, highlighted=${active}`, () => {
  const added = icon(3332 + Number(active));
  const top = active ? 14 : 11, bottom = active ? 35 : 28;
  const native = icon(active ? 472 : 477);
  assert.equal(added.length, native.length);
  const sources = active ? [[473,38,12],[471,8,9],[472,30,4],[471,41,13]]
    : [[478,30,9],[476,6,7],[477,24,2],[476,32,10]];
  const strokes = sources.map(([id,x,w]) => icon(id).map(row => row.slice(x,x+w)));
  const gap = active ? 3 : 2;
  for (let y = top; y < bottom; y++) {
    let x = 8;
    for (const glyph of strokes) {
      const ink = row => row.map(p => p === 16);
      assert.deepEqual(ink(added[y].slice(x, x + glyph[y].length)), ink(glyph[y]), `row ${y}, x ${x}`);
      x += glyph[y].length + gap;
    }
  }
  for (const id of [3328,3330,3332,3334]) {
    const badge = icon(id + Number(active));
    assert.deepEqual(badge.slice(0,top), native.slice(0,top));
    assert.deepEqual(badge.slice(bottom), native.slice(bottom));
  }
});
