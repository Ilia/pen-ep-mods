import assert from 'node:assert/strict';
import { test } from 'node:test';
import { checkRing, executeRing, loadBench, ringCases } from './ring.mjs';

const profile = suffix => ringCases.get('e-p1-v27-ringprobe' + suffix);
const calls = {liveView:1750, poll:0, capability:137, timer:76, receive:8, next:1, previous:1};

test('release and sleep require both control states, complete scripts and both aperture directions', () => {
  for (const [suffix, id, operations] of [['23','capture',11725], ['22','restart',13494], ['23','restart',13646]]) {
    const check = overrides => checkRing({operations, calls, states:[7,9], ...overrides}, profile(suffix), id);
    check({});
    assert.throws(() => check({operations:operations - 1}), /script length/);
    for (const states of [[7], [9]]) assert.throws(() => check({states}), /interrupted state/);
    for (const hook of ['capability','timer','receive','next','previous']) {
      for (const count of [0, -1]) assert.throws(() => check({calls:{...calls, [hook]:count}}), /missing/);
    }
  }
});

test('passive polling and fault isolation do not require aperture movement', () => {
  checkRing({operations:877, calls:{poll:4}}, profile('5b'), 'poll');
  assert.throws(() => checkRing({operations:877, calls}, profile('5b'), 'poll'), /missing lens polls/);
  checkRing({operations:18025, calls:{capability:196}}, profile('23'), 'faults');
  assert.throws(() => checkRing({operations:18025, calls:{capability:0}}, profile('23'), 'faults'));
  for (const [id, operations] of [['live',14284], ['timing',8518]]) {
    checkRing({operations,calls}, profile('23'), id);
    assert.throws(() => checkRing({operations,calls:{...calls,previous:0}}, profile('23'), id));
  }
});

// Synthetic link with different stock and bench targets. No firmware or compiler needed.
function fixture(passive = false) {
  const start = 0x6f355000, main = Buffer.alloc(0x400000);
  const parts = new Map();
  const writes = new Map();
  const mem = {dbgWrite:(addr, data) => writes.set(addr, data)};
  function part(name, addr, size) {
    const data = Buffer.alloc(size, 0x55);
    const offset = (addr & 0x0fffffff) - 0x0f191420;
    const image = main.subarray(offset, offset + size);
    image.set(data);
    parts.set(name, [addr, data]);
    return {data, image};
  }
  const program = part('.h', start, 100).data;
  program.writeUInt32BE(0x818001f0, 15);
  function caller(site) {
    program[site] = 0xdd;
    program.writeInt32LE(0x6f334200 - start - site, site + 1);
    program.writeUInt16LE(0x0c20, site + 5);
  }
  caller(93);
  part('.lvhook', 0x6f52fb4e, 9);
  part('.data', 0xaf339e00, 2);
  const ring = part('.ring', 0x6f33d000, passive ? 2201 : 32);
  if (passive) {
    part('.ringdata', 0xaf33d900, 48);
    part('.askhook', 0x6f1d8b91, 24);
    for (const [pc, target] of [[0x6f33d872,0x6f1dbff6], [0x6f33d885,0x6f1cf2f8]]) {
      ring.image.writeInt32LE(target - pc, pc - 0x6f33d000 + 1);
      ring.data.writeInt32LE(start + 60 - pc, pc - 0x6f33d000 + 1);
    }
  } else {
    part('.ringdata', 0xaf33d9c0, 276);
    part('.caphook', 0x6f1d8985, 7);
    part('.timerhook', 0x6f1d895f, 5);
    part('.rxhook', 0x6f34aa96, 5);
  }
  const addr = 0x6f334200;
  const {image, data} = part('.text', addr, 1000);
  for (const [site, target] of [[0,0x6f1b300c], [25,0x6f1b1f35], [50,0x6f52fb57], [63,0x6f52f2c5],
    [78,0x6f520f17], [93,0x6f5220cb], [108,0x6f5342ad], [126,0x6f1c0401]]) {
    image.writeInt32LE(target - addr - site, site + 1);
    data.writeInt32LE(start + 80 - addr - site, site + 1);
  }
  const sections = () => [...parts].map(([name,[a,b]]) => [name,a,b.toString('base64')]);
  const load = () => loadBench(mem, main, sections(), passive);
  return {start, parts, ring, image, data, writes, load, caller, sections, main, mem};
}

test('load candidate instructions unchanged, bridge only the modeled services', () => {
  const {start, image, writes, load} = fixture();
  assert.equal(load(), start);
  assert.deepEqual(writes.get(0x6f334200), image);
  assert.equal(writes.get(0x6f1c0401)[0], 0xdc);
  assert.equal(writes.get(0x6f1c0401).readInt32LE(1) + 0x6f1c0401, start + 80);
  assert.equal(writes.get(start).readInt32LE(94) + start + 93, 0x6f52fb4e);
  assert.ok(writes.has(0xaf33d9c0));
});

test('passive poll must use the production allocator, queue and reply hook', () => {
  const {parts, start, writes, load, ring} = fixture(true);
  load();
  for (const target of [0x6f1dbff6, 0x6f1cf2f8]) {
    assert.equal(writes.get(target).readInt32LE(1) + target, start + 60);
  }
  ring.image[0x873]++;
  assert.throws(load, /candidate differs/);
  ring.image[0x873]--;
  parts.delete('.askhook');
  assert.throws(load, /missing ring sections/);
});

test('refuse a changed ring handler, hook, service call, fake target or incomplete harness', () => {
  for (const change of [
    f => f.ring.image[1]++, f => f.image[1]++, f => f.image[8]++, f => f.image[900]++,
    f => f.data.writeInt32LE(f.start - 0x6f334200 - 1, 1),
    f => f.data.writeInt32LE(f.start - 0x6f334200 + 100, 1),
    f => f.parts.get('.rxhook')[1][1]++, f => f.parts.get('.h')[1][15]++,
    f => f.caller(40), f => f.parts.get('.h')[1][93]++, f => f.parts.get('.h')[1][94]++,
    f => f.parts.get('.h')[1][98]++,
    ...['.h','.lvhook','.ring','.text','.ringdata','.data','.timerhook','.caphook','.rxhook'].map(n => f => f.parts.delete(n)),
  ]) {
    const f = fixture();
    change(f);
    assert.throws(f.load, assert.AssertionError);
  }
});

test('the guest must return success through the expected hook and exit address', () => {
  const {start, mem, main, sections} = fixture();
  const hook = 0x6f52fb4e, entry = 0x6f334200;
  let pc;
  const memory = {...mem, initMemory(){}, addRegion(){}, ld32(addr) {
    assert.equal(pc, entry);
    assert.equal(addr, 0xaf33da08);
    return 7;
  }};
  function run({rc=1, exit=start+15, status=0, visits=[hook,entry]} = {}) {
    const cpu = {R:[0,0], PC:0, D0:1, S:{insns:111}, resetCpu(n){ this.S.limit = n; }};
    const it = {
      RUN_BP:1, resetInterp(){}, setProbes(pcs, callback){ this.hit = callback; },
      setBreakpoints(pcs){ assert.deepEqual(pcs, [start+15]); },
      run(limit) {
        assert.equal(cpu.R[0], start);
        assert.equal(limit, 400_000_000);
        for (pc of visits) this.hit(pc);
        cpu.R = [exit, status];
        return rc;
      },
    };
    return executeRing({cpu, it, mem:memory}, main, {sections:sections(), operations:3}, false);
  }
  const result = run();
  assert.equal(result.calls.hook, 1);
  assert.deepEqual(result.states, [7]);
  assert.throws(() => run({rc:3}), /ring stopped/);
  assert.throws(() => run({exit:start+16}), assert.AssertionError);
  assert.throws(() => run({status:100}), /failed assertion/);
  assert.throws(() => run({visits:[]}), /missing live-view/);
  assert.throws(() => run({visits:[entry]}), /bypassed/);
});
