// #174 unit tests without an emulated CPU: the source port, the E070 boot rows, the OE reader, the block profile, the
// start-up verdict and the translator's row logic. node --test emulator/ep2/units.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { portSource, replaceExact, isE068 } from './port.mjs';
import { portBoot, ROWS, STAGE2, KEEP, table } from './e070-boot.mjs';
import { decode, unpack } from './oe.mjs';
import { blockProfile, register, STOCK } from './profile.mjs';
import { checkStartup, runStartup, EXPECTED, LIMIT } from './startup.mjs';
import { POLL, POINTS, WINDOWS } from './e070-boot.mjs';
import { patch } from './oe.mjs';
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
  assert.match(out, /'idle'\]\]\);\n  for \(const \[pc, name\] of \[\[1863849517,"e070-handler-register"\]/);
  assert.match(out, /\[0x99a00140, 0x99a00143\],\n  \[0x8fe00000, 0x8fe00000\],\n  \[0x8ff00000, 0x8ff00007\],\n\];/);
  assert.doesNotMatch(out, /report\.unmodelled/);
  assert.match(portBoot(src, 'x', undefined, { discover: true }), /const u = report\.unmodelled \?\?= \[\]/);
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
  checkpoints: EXPECTED.boot.checkpoints.map((name) => ({ name })),
  flashReads: [{ source: '0x4006ec00', destination: '0xaf190000', length: 0x1e1000, backed: 0x1e1000 }, ...Array(6).fill({})],
  status: 'blocked', reason: 'Instruction limit', pc: '0x6f1a43e6', instructions: LIMIT, ...over,
});

test('checkStartup: order, first read, backing, reads, expected stop', () => {
  assert.match(checkStartup(report()).summary, /^reset > flash-init-return > e070-handler-register > kernel-kcb > kernel-cpu-local > icr-poll; 7 flash reads; blocked: Instruction limit at 0x6f1a43e6/);
  const names = EXPECTED.boot.checkpoints;
  assert.throws(() => checkStartup(report({ checkpoints: [names[1], names[0], ...names.slice(2)].map((name) => ({ name })) })), /checkpoint 0/);
  assert.throws(() => checkStartup(report({ checkpoints: names.slice(0, 5).map((name) => ({ name })) })), /checkpoint 5/);
  assert.throws(() => checkStartup(report({ flashReads: [] })), /first flash read/);
  const first = report().flashReads[0];
  assert.throws(() => checkStartup(report({ flashReads: [{ ...first, length: 0x1aa000 }] })), /first flash read/);
  assert.throws(() => checkStartup(report({ flashReads: [{ ...first, backed: 5 }] })), /backed/);
  assert.throws(() => checkStartup(report({ flashReads: [first] })), /flash reads/);
  assert.throws(() => checkStartup(report({ reason: 'CPU fault 1 at 0x0' })), (e) => e.actual === 'CPU fault 1 at 0x0');
  assert.throws(() => checkStartup(report({ status: 'passed' })), (e) => e.actual === 'passed' && e.expected === 'blocked');
  for (const pc of [POLL[0] - 1, POLL[1] + 1]) assert.throws(() => checkStartup(report({ pc: '0x' + pc.toString(16) })), /stop at/);
  for (const pc of POLL) assert.ok(checkStartup(report({ pc: '0x' + pc.toString(16) })));
  const exp = { checkpoints: ['reset'], firstRead: { source: '0x4006ec00', destination: '0xaf190000', length: 0x1e1000 }, minInstructions: 5e6 };
  assert.throws(() => checkStartup(report(), exp), /instructions/);
  assert.ok(checkStartup(report({ instructions: 5e6, pc: '0x1' }), exp), 'no stop, reads or status asked');
});

test('E070 boot additions: windows inside one bank, points distinct', () => {
  for (const [lo, hi] of WINDOWS) assert.ok(lo <= hi && lo >>> 16 === hi >>> 16);
  assert.equal(new Set(POINTS.map((p) => p[0])).size, POINTS.length);
  assert.deepEqual(POINTS.map((p) => p[1]), EXPECTED.boot.checkpoints.slice(2));
});

test('patch: writes decoded bytes and keeps the checksum', () => {
  const data = container([Buffer.alloc(32, 1), Buffer.alloc(16, 2)]);
  const out = patch(data, 1, 4, [9, 8]);
  const { blocks } = unpack(out);
  assert.deepEqual([...blocks[1].subarray(3, 7)], [2, 9, 8, 2]);
  assert.deepEqual([...blocks[0]], Array(32).fill(1));
  assert.ok(data.equals(container([Buffer.alloc(32, 1), Buffer.alloc(16, 2)])), 'input unchanged');
  assert.deepEqual([...unpack(patch(data, 0, 31, [7])).blocks[0].subarray(30)], [1, 7]);
  assert.throws(() => patch(data, 2, 0, [1]), /block 2/);
  assert.throws(() => patch(data, 1, 15, [1, 2]), /inside the block/);
  assert.throws(() => patch(data, 1, -1, [1]), /inside the block/);
});

test('runStartup: child arguments, failures and the JSON report', () => {
  let seen;
  const ok = (cmd, args) => { seen = args; return { status: 0, stdout: '{"a":1}', stderr: '' }; };
  assert.deepEqual(runStartup('X.BIN', 'app', 123, ok), { a: 1 });
  assert.deepEqual(seen.slice(1), ['X.BIN', 'app', '123']);
  runStartup('X.BIN', undefined, undefined, ok);
  assert.deepEqual(seen.slice(1), ['X.BIN', 'boot', '4000000']);
  runStartup('X.BIN', 'boot', 0, ok);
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

test('#176: hook sites: stock, a whole jmp hook, anything else refused', async () => {
  const { checkSites } = await import('./liveview.mjs');
  const base = 0x6f181420, m = Buffer.alloc(0x51ffc0), put = (a, h) => Buffer.from(h, 'hex').copy(m, a - base);
  put(0x6f559eb8, 'cd3c01000c'); put(0x6f559ff4, '004208fca430094760'); put(0x6f3a5374, 'dd8a3afdff0004'); put(0x6f1e2120, '8215a501c90a');
  assert.deepEqual(checkSites(m), { wrapper: false, mark: false, battery: false });
  put(0x6f559ff4, 'dc0c90c5ffcbcbcbcb'); put(0x6f1e2120, 'dc00001000cb');
  assert.deepEqual(checkSites(m), { wrapper: true, mark: false, battery: true });
  put(0x6f559ff4, 'dc0c90c5ffcbcbcb60'); assert.throws(() => checkSites(m), /first 9 bytes/, 'a stock byte left behind');
  put(0x6f559ff4, 'dc0000007fcbcbcbcb'); assert.throws(() => checkSites(m), /first 9 bytes/, 'a jump out of block 0');
});
