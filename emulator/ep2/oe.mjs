// #174: read an Olympus OE container as tools/oe.py does (header 32 | payload | trailer 32 per block; payload 16-byte groups
// permuted by LANES, every byte XOR 0xFF; header + decoded payload + trailer sum to 0 mod 2^32), for the E070 checks.
import assert from 'node:assert/strict';

const LANES = [1, 3, 0, 2, 6, 4, 7, 5, 11, 10, 9, 8, 13, 14, 12, 15];

export function decode(p) {
  const out = Buffer.alloc(p.length);
  for (let g = 0; g < p.length; g += 16) for (let o = 0; o < 16; o++) out[g + o] = p[g + LANES[o]] ^ 0xff;
  return out;
}

const sum = (b) => { let s = 0; for (let i = 0; i < b.length; i += 4) s = (s + b.readUInt32LE(i)) >>> 0; return s; };

export function encode(c) {
  const out = Buffer.alloc(c.length);
  for (let g = 0; g < c.length; g += 16) for (let o = 0; o < 16; o++) out[g + LANES[o]] = c[g + o] ^ 0xff;
  return out;
}

// A copy of the container with `bytes` written at `offset` of decoded block `index` and that block's checksum word
// recomputed (the tests' deliberately broken candidates; tools/make.py builds real ones).
export function patch(data, index, offset, bytes) {
  const out = Buffer.from(data);
  let off = 0;
  for (let i = 0; i < index; i++) off += 64 + out.readUInt32LE(off + 12);
  assert.equal(out.toString('latin1', off, off + 2), 'OE', `block ${index}`);
  const len = out.readUInt32LE(off + 12);
  assert.ok(offset >= 0 && offset + bytes.length <= len, 'patch inside the block');
  const code = decode(out.subarray(off + 32, off + 32 + len));
  Buffer.from(bytes).copy(code, offset);
  encode(code).copy(out, off + 32);
  const t = off + 32 + len;
  out.writeUInt32LE(0, t + 28);
  out.writeUInt32LE((0x100000000 - ((sum(out.subarray(off, off + 32)) + sum(code) + sum(out.subarray(t, t + 32))) >>> 0)) >>> 0, t + 28);
  return out;
}

export function unpack(data) {
  const blocks = [], headers = [];
  let off = 0;
  while (data.toString('latin1', off, off + 2) === 'OE') {
    const len = data.readUInt32LE(off + 12);
    const header = data.subarray(off, off + 32), trailer = data.subarray(off + 32 + len, off + 64 + len);
    const code = decode(data.subarray(off + 32, off + 32 + len));
    assert.equal((sum(header) + sum(code) + sum(trailer)) >>> 0, 0, `block ${blocks.length}: checksum`);
    assert.ok(trailer.subarray(0, 28).equals(header.subarray(0, 28)), `block ${blocks.length}: trailer`);
    blocks.push(code); headers.push(Buffer.from(header));
    off += 64 + len;
  }
  return { blocks, headers };
}
