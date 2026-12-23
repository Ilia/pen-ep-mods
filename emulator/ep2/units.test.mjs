// #174 unit tests without an emulated CPU: the source port, the E070 boot rows, the OE reader, the block profile, the
// start-up verdict and the translator's row logic. node --test emulator/ep2/units.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { portSource, replaceExact, isE068 } from './port.mjs';
import { portBoot, ROWS, STAGE2, KEEP, table } from './e070-boot.mjs';
import { decode, unpack } from './oe.mjs';
import { blockProfile, register, STOCK } from './profile.mjs';
import { checkStartup, runStartup, EXPECTED } from './startup.mjs';
import { collect, row, inCode, inData } from './xlate.mjs';

const lab = new URL('../../build/ep1-lab/lab/tools/emulator/dual/boot.mjs', import.meta.url);

test('isE068: code, both DRAM views, and nothing else', () => {
  for (const v of [0x6f191420, 0x6f191420 + 0x51ffbf, 0x60000000, 0x6fffffff, 0xa0000000, 0xafffffff]) assert.ok(isE068(v), v.toString(16));
  for (const v of [0x5fffffff, 0xb0000000, 0x9be00000, 0x47000000, 0x221816d4]) assert.ok(!isE068(v), v.toString(16));
});

test('portSource: literals, RESET offsets, one pass, comments and keep', () => {
  const t = new Map([[0x6f191420, 0x6f181420], [0x6f19b569, 0x6f18b46a], [0x60028e70, 0x60228e70]]);
  const src = 'const A = 0x6f191420; const B = RESET + 0xa149; x(0x60028E70); // 0x6f1a0000 stays\nconst M = 0x9be00038, K = 0x60ff0000;';
  const { source, used } = portSource(src, t, new Set([0x60ff0000]));
  assert.equal(source, 'const A = 0x6f181420; const B = 0x6f18b46a; x(0x60228e70); // 0x6f1a0000 stays\nconst M = 0x9be00038, K = 0x60ff0000;');
  assert.deepEqual([...used].sort(), [0x60028e70, 0x6f191420, 0x6f19b569].sort());
  // a rewritten value that is itself an E068 address is not looked up again
  assert.equal(portSource('0x6f191420', new Map([[0x6f191420, 0x6f191591]])).source, '0x6f191591');
  assert.throws(() => portSource('f(0x6f1a0000, 0xa0001000)', t), /0x6f1a0000[\s\S]*0xa0001000/);
  assert.throws(() => portSource('RESET + 0x10', new Map()), /0x6f191430/);
  assert.equal(portSource('RESET + 0x10', new Map(), new Set([0x6f181420]), 0x6f181420 - 0x10).source, '0x6f181420');
});

test('replaceExact refuses drift', () => {
  assert.equal(replaceExact('a b a', 'a', 'c', 2), 'c b c');
  assert.throws(() => replaceExact('a b a', 'a', 'c'), /pinned text/);
  assert.throws(() => replaceExact('a b', 'z', 'c'), /pinned text/);
});

test('E070 boot rows: unique, distinct U targets, labels', () => {
  const e068 = ROWS.map((r) => r[0]), e070 = ROWS.map((r) => r[1]);
  assert.equal(new Set(e068).size, e068.length);
  assert.equal(new Set(e070).size, e070.length);
  for (const [a, b, label] of ROWS) {
    assert.ok(['V', 'I', 'U'].includes(label));
    assert.equal(label === 'U', (b >>> 24) === 0x5f, `0x${a.toString(16)}`);
    assert.ok(isE068(a));
  }
  assert.equal(table().get(0x6f191420), 0x6f181420);
  assert.ok(STAGE2.every((v) => isE068(v) && !table().has(v)));
  assert.ok([...KEEP].every(isE068));
});

test('portBoot: the pinned lab source ports totally, with no E068 literal left', () => {
  const src = readFileSync(lab, 'utf8');
  const out = portBoot(src, 'file:///p/profile.mjs');
  assert.match(out, /import \{ blockProfile \} from 'file:\/\/\/p\/profile\.mjs';/);
  assert.doesNotMatch(out, /from '\.\/firmware\.mjs'/);
  assert.match(out, /backed === 0x1e1000/);
  assert.match(out, /const RESET = 0x6f181420;/);
  assert.match(out, /const FLASH_READ = 0x6f18b46a;/);
  assert.match(out, /const FLASH_RET = 0x6f18b598;/);
  assert.match(out, /S\.vectorPage = 0x6f190000;/);
  assert.match(out, /scope: 'E070 \(E068 lab model, #174 port\)/);
  for (const line of out.split('\n')) {
    const code = line.split('//')[0];
    for (const m of code.matchAll(/\b0x([0-9a-f]{8})\b/gi)) {
      const v = parseInt(m[1], 16) >>> 0;
      assert.ok(!isE068(v) || KEEP.has(v) || (v >= 0x6f181420 && v < 0x6f181420 + 0x51ffc0), `left: ${m[0]}`);
      assert.ok(!(v >= 0x6f191420 && v < 0x6f6b13e0) || (v >= 0x6f181420 && v < 0x6f6a13e0), `E068 code left: ${m[0]}`);
    }
    assert.doesNotMatch(code, /RESET \+ 0x/);
  }
  assert.throws(() => portBoot(src.replace("from './firmware.mjs'", "from './other.mjs'"), 'x'), /pinned text/);
  assert.throws(() => portBoot(src.replace('backed === 0x1aa000', 'backed === 0'), 'x'), /pinned text/);
  assert.throws(() => portBoot(src + '\nconst X = 0x6f400000;', 'x'), /without an E070 row/);
});

function container(blocks) {
  const LANES = [1, 3, 0, 2, 6, 4, 7, 5, 11, 10, 9, 8, 13, 14, 12, 15];
  const parts = [];
  for (const code of blocks) {
    const header = Buffer.alloc(32);
    header.write('OE'); header.writeUInt16LE(0x0007, 2); header.writeUInt32LE(code.length, 12);
    const enc = Buffer.alloc(code.length);
    for (let g = 0; g < code.length; g += 16) for (let o = 0; o < 16; o++) enc[g + LANES[o]] = code[g + o] ^ 0xff;
    let s = 0;
    for (const b of [header, code]) for (let i = 0; i < b.length; i += 4) s = (s + b.readUInt32LE(i)) >>> 0;
    const trailer = Buffer.from(header); trailer.writeUInt32LE(0, 28);
    for (let i = 0; i < 28; i += 4) s = (s + trailer.readUInt32LE(i)) >>> 0;
    trailer.writeUInt32LE((0x100000000 - s) >>> 0, 28);
    parts.push(header, enc, trailer);
  }
  return Buffer.concat([...parts, Buffer.from('OM tail')]);
}

test('OE reader: decode, blocks, headers, checksum and trailer refusals', () => {
  const a = Buffer.from(Array.from({ length: 32 }, (_, i) => i)), b = Buffer.alloc(16, 0x5a);
  assert.deepEqual([...decode(Buffer.alloc(16))], Array(16).fill(255));
  const data = container([a, b]);
  const { blocks, headers } = unpack(data);
  assert.deepEqual(blocks.map((x) => x.toString('hex')), [a.toString('hex'), b.toString('hex')]);
  assert.equal(headers[1].readUInt32LE(12), 16);
  const bad = Buffer.from(data); bad[40] ^= 1;
  assert.throws(() => unpack(bad), /block 0: checksum/);
  const tr = Buffer.from(data); tr[64 + 4] += 1; tr[64 + 12] -= 1;   // trailer differs from the header, same sum
  assert.throws(() => unpack(tr), /block 0: trailer/);
  assert.deepEqual(unpack(Buffer.from('OM')).blocks, []);
});

test('block profile: stock E070, a registered candidate, nothing else', () => {
  const b0 = new URL('../../build/OLY_E_070_1302_0000_0000/b0.bin', import.meta.url);
  const b1 = new URL('../../build/OLY_E_070_1302_0000_0000/b1.bin', import.meta.url);
  const stock = [readFileSync(b0), readFileSync(b1)];
  assert.equal(blockProfile(stock), '1.3');
  const cand = [Buffer.from(stock[0]), stock[1]]; cand[0][100] ^= 1;
  assert.equal(blockProfile(cand), undefined);
  register(cand);
  assert.equal(blockProfile(cand), '1.3');
  cand[0][101] ^= 1;
  assert.equal(blockProfile(cand), undefined, 'registered bytes changed afterwards');
  assert.equal(blockProfile([stock[0]]), undefined);
  assert.equal(blockProfile(undefined), undefined);
  assert.match(STOCK.code, /^[0-9a-f]{64}$/);
});

const report = (over = {}) => ({
  checkpoints: [{ name: 'reset' }, { name: 'flash-init-return' }],
  flashReads: [{ source: '0x4006ec00', destination: '0xaf190000', length: 0x1e1000, backed: 0x1e1000 }],
  status: 'blocked', reason: 'Instruction limit', pc: '0x6f190000', instructions: 8_000_000, ...over,
});

test('checkStartup: order, first read, backing, expected stop', () => {
  assert.match(checkStartup(report()).summary, /^reset > flash-init-return; 1 flash reads; blocked: Instruction limit/);
  assert.throws(() => checkStartup(report({ checkpoints: [{ name: 'flash-init-return' }, { name: 'reset' }] })), /checkpoint 0/);
  assert.throws(() => checkStartup(report({ checkpoints: [{ name: 'reset' }] })), /checkpoint 1/);
  assert.throws(() => checkStartup(report({ flashReads: [] })), /first flash read/);
  assert.throws(() => checkStartup(report({ flashReads: [{ ...report().flashReads[0], length: 0x1aa000 }] })), /first flash read/);
  assert.throws(() => checkStartup(report({ flashReads: [{ ...report().flashReads[0], backed: 5 }] })), /backed/);
  const exp = { ...EXPECTED.boot, status: 'passed', reason: 'R', minInstructions: 9e6 };
  assert.throws(() => checkStartup(report(), exp), /Instruction limit/);
  assert.throws(() => checkStartup(report({ status: 'passed' }), exp), /Expected values to be strictly equal/);
  assert.throws(() => checkStartup(report({ status: 'passed', reason: 'R' }), exp), /instructions/);
  assert.ok(checkStartup(report({ status: 'passed', reason: 'R', instructions: 9e6 }), exp));
});

test('runStartup: child arguments, failures and the JSON report', () => {
  let seen;
  const ok = (cmd, args) => { seen = args; return { status: 0, stdout: '{"a":1}', stderr: '' }; };
  assert.deepEqual(runStartup('X.BIN', 'app', 123, ok), { a: 1 });
  assert.deepEqual(seen.slice(1), ['X.BIN', 'app', '123']);
  runStartup('X.BIN', undefined, undefined, ok);
  assert.deepEqual(seen.slice(1), ['X.BIN', 'boot']);
  assert.throws(() => runStartup('X', 'boot', 0, () => ({ status: 1, stderr: 'boom' })), /start-up child: boom/);
  assert.throws(() => runStartup('X', 'boot', 0, () => ({ error: new Error('spawn') })), /spawn/);
});

test('xlate: collect skips comments and other ranges; rows by pair, calls or votes', () => {
  const img = { base: 0x6f191420, rom: { length: 0x100 } };
  assert.ok(inCode(0x6f191420, img) && !inCode(0x6f191520, img) && inData(0x60000000) && inData(0xafffffff) && !inData(0xb0000000));
  const files = { a: 'x = 0x6f191430; // 0x6f191440\ny = 0x9be00000, z = 0x60001000 # 0x60002000', b: 'w = 0x6F191430' };
  const uses = collect(['a', 'b'], (f) => files[f], img);
  assert.deepEqual([...uses], [[0x6f191430, ['a:1', 'b:1']], [0x60001000, ['a:2']]]);
  const code = new Int32Array(0x100).fill(-1); code[0x10] = 0x20;
  const map = { code, calls: new Map([[0x11, new Map([[0x30, 2], [0x31, 1]])]]), data: new Map([[0x60001000, new Map([[0x60201000, 3], [0x60201004, 1]])]]) };
  const b = { base: 0x6f181420 };
  assert.deepEqual(row(0x6f191430, ['a:1'], map, img, b), { e068: '0x6F191430', where: ['a:1'], e070: '0x6F181440', how: 'paired' });
  assert.deepEqual(row(0x6f191431, [], map, img, b), { e068: '0x6F191431', where: [], e070: '0x6F181450', how: 'calls 2/3' });
  assert.deepEqual(row(0x6f191432, [], map, img, b), { e068: '0x6F191432', where: [] });
  assert.deepEqual(row(0x60001000, [], map, img, b), { e068: '0x60001000', where: [], e070: '0x60201000', how: 'votes 3/4' });
  assert.deepEqual(row(0x60009000, [], map, img, b), { e068: '0x60009000', where: [] });
});
