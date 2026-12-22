// Run the ring bench in the pinned E068 interpreter, using the verified BIN's
// actual hooks, control code and initial state. No physical lens access.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

export const ringCases = new Map([
  ['e-p1-v27-ringprobe5b', {variant:'5', cases:{poll:877}}],
  ['e-p1-v27-ringprobe22', {variant:'22', cases:{live:14108, restart:13494, faults:17741, timing:8514}}],
  ['e-p1-v27-ringprobe23', {variant:'23', cases:{capture:11725, live:14284, restart:13646, faults:18025, timing:8518}}],
]);

// Offsets of CALL/JMP instructions whose targets the test linker redirects.
// Check the production targets, then bridge those addresses to the bench.
const display = [[0,0x6f1b300c], [0x19,0x6f1b1f35], [0x32,0x6f52fb57],
  [0x3f,0x6f52f2c5], [0x4e,0x6f520f17], [0x5d,0x6f5220cb], [0x6c,0x6f5342ad], [0x7e,0x6f1c0401]];
const poll = [[0x872,0x6f1dbff6], [0x885,0x6f1cf2f8]];
const common = ['.lvhook', '.text', '.data', '.ring', '.ringdata'];
const liveHook = 0x6f52fb4e, liveEntry = 0x6f334200;

// The GNU bench calls s0_lv directly. Redirect just that CALL in the
// harness to the camera's hook so the candidate's entry jump runs too.
function enterThroughHook({addr, data}) {
  const sites = [];
  for (let i = 0; i + 7 <= data.length; i++) {
    if (data[i] === 0xdd && data.readUInt16LE(i + 5) === 0x0c20 &&
        addr + i + data.readInt32LE(i + 1) === liveEntry) sites.push(i);
  }
  assert.equal(sites.length, 1, 'expected one live-view caller');
  const [site] = sites;
  data.writeInt32LE(liveHook - addr - site, site + 1);
}

export function loadBench(mem, main, sections, passive) {
  const required = new Set(common.concat(passive ? ['.askhook'] : ['.caphook','.timerhook','.rxhook']));
  const linked = new Map(sections.map(([name, addr, bytes]) => [name, {addr, data:Buffer.from(bytes,'base64')}]));
  const harness = linked.get('.h');
  assert.ok(harness, 'missing test program');
  enterThroughHook(harness);
  for (const [name, {addr, data}] of linked) {
    if (!required.delete(name)) {
      mem.dbgWrite(addr, data);
      continue;
    }
    const offset = (addr & 0x0fffffff) - 0x0f191420;
    const candidate = main.subarray(offset, offset + data.length);
    const redirects = name === '.text' ? display : name === '.ring' && passive ? poll : [];
    for (const [site, target] of redirects) {
      const fake = addr + site + data.readInt32LE(site + 1);
      assert.ok(fake >= harness.addr && fake < harness.addr + harness.data.length, `bad ${name} stub`);
      data.writeInt32LE(target - addr - site, site + 1);
      const jump = Buffer.alloc(5);
      jump[0] = 0xdc;
      jump.writeInt32LE(fake - target, 1);
      mem.dbgWrite(target, jump);
    }
    assert.ok(data.length && candidate.equals(data), `candidate differs from ring fixture: ${name}`);
    mem.dbgWrite(addr, candidate);
  }
  assert.equal(required.size, 0, `missing ring sections: ${[...required]}`);
  // crt0 moves main's result from d0 to d1 just before the simulator syscall.
  assert.equal(harness.data.readUInt32BE(15), 0x818001f0);
  return harness.addr;
}

export function executeRing({mem, cpu, it}, main, fixture, passive) {
  mem.initMemory(16 << 20);
  cpu.resetCpu(400_000_000);
  it.resetInterp();
  for (const [base, size, off] of [
    [0x60000000,0x400000,0], [0x6f190000,0x400000,0x400000],
    [0xaee20000,0x20000,0x800000], [0xaf330000,0x50000,0x900000],
  ]) mem.addRegion({base, size, kind:mem.K_RAM, off:mem.DRAM_OFF + off, name:'ring'});
  const start = loadBench(mem, main, fixture.sections, passive);
  const hooks = new Map([[liveHook,'hook'], [liveEntry,'liveView'], [0x6f1d8b91,'poll'], [0x6f1d8985,'capability'],
    [0x6f1d895f,'timer'], [0x6f34aa96,'receive'], [0x6f394534,'next'], [0x6f39445d,'previous']]);
  const calls = Object.fromEntries([...hooks.values()].map(name => [name, 0]));
  const states = new Set();
  it.setProbes([...hooks.keys()], pc => {
    calls[hooks.get(pc)]++;
    // P22/P23: 72-byte message area, followed by the control state.
    if (!passive && pc === liveEntry) states.add(mem.ld32(0xaf33d9c0 + 72));
  });
  cpu.R[cpu.PC] = start;
  it.setBreakpoints([start + 15]);
  const rc = it.run(cpu.S.limit);
  assert.equal(rc, it.RUN_BP, `ring stopped at ${cpu.R[cpu.PC].toString(16)}: ${cpu.S.fault}`);
  assert.equal(cpu.R[cpu.PC], start + 15);
  assert.equal(cpu.R[cpu.D0], 0, 'ring bench returned a failed assertion');
  assert.ok(calls.liveView > 0, 'missing live-view passes');
  assert.equal(calls.hook, calls.liveView, 'live-view hook bypassed');
  return {operations:fixture.operations, instructions:cpu.S.insns, calls, states:[...states]};
}

export function checkRing(result, profile, id) {
  assert.equal(result.operations, profile.cases[id], `unexpected ${id} script length`);
  if (id === 'poll') {
    assert.ok(result.calls.poll > 0, 'missing lens polls');
    return;
  }
  assert.ok(result.calls.capability > 0, 'missing capability checks');
  if (id === 'faults') return;
  for (const hook of ['timer','receive','next','previous']) {
    assert.ok(result.calls[hook] > 0, `missing ${hook} in ${id}`);
  }
  if (id === 'capture' || id === 'restart') {
    assert.ok(result.states.includes(7) && result.states.includes(9), 'missing active or interrupted state');
  }
}

export function replayRing(core, root, main, profile, id) {
  const fixture = JSON.parse(execFileSync('python3', ['-I', '-B',
    fileURLToPath(new URL('ring_fixture.py', import.meta.url)), root, profile.variant, id],
    {input:main, maxBuffer:4 << 20, stdio:['pipe','pipe','inherit']}));
  const result = executeRing(core, main, fixture, profile.variant === '5');
  checkRing(result, profile, id);
  return result;
}
