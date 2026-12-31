import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { build, pack } from './build_badges.mjs';

const parent = readFileSync('builds/e-p5-v27-aspects-scp.json');
const resources = readFileSync('build/OLY_E_108_1800_0000_0000/b1.bin');

test('E108: the padded bitmap must fit before the next table', () => {
  const entries = [[0, {w:1, h:1, pixels:Uint8Array.of(16)}]];
  // 24-byte record, 4-byte bitmap header and 2-byte run padded to 4.
  assert.equal(pack(64,entries,Buffer.alloc(4),96).new.length, 64);
  assert.throws(() => pack(64,entries,Buffer.alloc(4),95), /allocation too small/);
});

test('E108: reject another base spec or damaged stock graphics', () => {
  assert.throws(() => build(parent.subarray(1), resources), assert.AssertionError);
  assert.throws(() => build(parent, resources.subarray(1)), assert.AssertionError);
});

test('E108: reproduce the pinned artwork and preserve all capture and settings operations', () => {
  const result = build(parent,resources);
  const old = JSON.parse(parent);
  assert.equal(result.ops.length, old.ops.length);
  const changed = result.ops.filter((op,i) => JSON.stringify(op) !== JSON.stringify(old.ops[i]));
  assert.deepEqual(changed.map(op => [op.block,op.offset]),
    [[0,'0x26ff0'], [0,'0x2cc20'], [0,'0x27fe0'], [0,'0x2b410']]);
  assert.deepEqual(result, JSON.parse(readFileSync('builds/e-p5-v27-aspects-type.json')));
});
