import assert from 'node:assert/strict';
import { test } from 'node:test';
import cases from './cases.json' with {type:'json'};
import { edits, proofFor, checkSites, checkResult, checkWrite } from './replay.mjs';

test('stock-derived edits include reversions and changes at both block edges', () => {
  const before = [Buffer.from('abcde'), Buffer.from('abc'), Buffer.from('a')];
  assert.deepEqual(edits(before, [Buffer.from('12cd3'), before[1], Buffer.from('4')]), [
    {block:0, offset:0, expect:'6162', new:'3132'},
    {block:0, offset:4, expect:'65', new:'33'},
    {block:2, offset:0, expect:'61', new:'34'},
  ]);
  assert.throws(() => edits(before, before.slice(1)));
  assert.throws(() => edits([Buffer.alloc(1)], [Buffer.alloc(2)]));
});

test('the replay is derived from verified stock and spec, never supplied candidate bytes', () => {
  const code = Buffer.alloc(0x400000);
  const stock = {hash:'stock',blocks:[code,Buffer.from([1])]};
  const base = {hash:'v26',blocks:[code,Buffer.from([2])]};
  const pin = 'a1'.repeat(32);
  const spec = {stock_sha256:'stock',sha256:pin,ops:[3]};
  const api = {STOCK:'stock',V26:'v26',applyOps(blocks,ops) {
    assert.equal(blocks,stock.blocks);
    assert.equal(ops,spec.ops);
    return [code,Buffer.from(ops)];
  }};
  const run = (changes, expected) => proofFor(api, stock, base, {...spec,...changes}, 'base.bin', false, expected);
  const proof = {baseFile:'base.bin',baseHash:'v26',outputHash:pin,
    ops:[{block:1,offset:0,expect:'02',new:'03'}]};
  assert.deepEqual(run(), proof);
  assert.deepEqual(run({},pin), proof);
  assert.deepEqual(run({sha256:null},pin), proof);
  assert.throws(() => run({stock_sha256:'wrong'}));
  assert.throws(() => run({}, '0'.repeat(64)));
  for (const sha256 of [null, '', pin+'a', pin.slice(1), 'g'.repeat(64)]) {
    assert.throws(() => run({sha256}), /pinned spec/);
  }
  stock.hash = 'other';
  assert.throws(() => run());
  stock.hash = 'stock';
  base.hash = 'other';
  assert.throws(() => run());
});

test('site checks reject changed entries, including the last byte of each window', () => {
  const base = Buffer.alloc(0x400000);
  const target = Buffer.from(base);
  assert.throws(() => checkSites(Buffer.alloc(10), target, true));
  for (const pc of [0x6f207817, 0x6f3b78e1, 0x6f3c6dc7, 0x6f3911bd, 0x6f34cab1, 0x6f567151, 0x6f33a000]) {
    for (const byte of [0,31]) {
      const offset = pc - 0x6f191420 + byte;
      target[offset] = 1;
      const failure = {message:`Incompatible fixture at 0x${pc.toString(16)}`};
      assert.throws(() => checkSites(base,target,false),failure);
      if (pc === 0x6f567151 || pc === 0x6f33a000) checkSites(base,target,true);
      else assert.throws(() => checkSites(base,target,true),failure);
      target[offset] = 0;
    }
  }
});

function record(id) {
  const r = structuredClone(cases[id]);
  r.hash = 'image';
  r.reason ??= 'fixture stopped';
  for (const step of r.steps) {
    step.reason ??= r.reason;
    step.status = r.status;
    step.hash = r.hash;
  }
  return r;
}

test('a blocked job is insufficient: require every step, identity and exact guest outcome', () => {
  const run = r => checkResult(r,'image',cases.card);
  run(record('card'));
  for (const change of [
    r => r.steps.pop(), r => r.steps.reverse(), r => r.hash = 'stale',
    r => r.steps[3].hash = 'wrong', r => r.steps[3].selectedExif.orf = 'old',
    r => r.steps[2].partial.status = 'failed', r => r.steps[1].status = 'failed',
    r => r.steps[3].reason = 'Wall-clock limit exceeded',
    r => r.status = 'failed', r => r.steps[0].sd[0].loaded = false,
  ]) {
    const r = record('card');
    change(r);
    assert.throws(() => run(r));
  }
  const strict = record('start');
  checkResult(strict,'image',cases.start);
  strict.steps[0].reason = 'Wall-clock limit exceeded';
  assert.throws(() => checkResult(strict, 'image', cases.start));
  const exif = record('exif');
  exif.steps[0].skipped++;
  assert.throws(() => checkResult(exif, 'image', cases.exif));
});

test('the sole setting write must be inside menu lifetime with matching key releases', () => {
  const guiQueue = {
    pictureMode:{openedAt:10,closedAt:20,writes:[{instruction:15}]},
    menuEvents:['right','right','ok','ok'].map(key => ({key})),
  };
  const check = () => checkWrite({guiQueue});
  check();
  for (const instruction of [10,20,21,9]) {
    guiQueue.pictureMode.writes = [{instruction}];
    assert.throws(check);
  }
  guiQueue.pictureMode.writes = [{instruction:15},{instruction:17}];
  assert.throws(check);
  guiQueue.pictureMode.writes.pop();
  guiQueue.menuEvents.pop();
  assert.throws(check);
});
