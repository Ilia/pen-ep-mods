import assert from 'node:assert/strict';
import test from 'node:test';
import { checkHandoff } from './af-handoff.mjs';

test('AF handoff rejects a failed first lookup and a fault at the DISPLAY store', () => {
  const cpu = { R: new Int32Array(16).fill(0x9876), PC: 9, SP: 8, PSW: 10 };
  const saved = cpu.R.slice(), stock = 0x61000000;
  for (const fault of ['lookup', 'parked', 'denied', 'stack', 'stop']) {
    const hooks = new Map();
    let calls = 0, parked = null;
    const e = {
      m: { cores: { state: () => ({ parked }), problem: () => null } }, denied: [],
      hook(at, name, fn) { hooks.set(at, [name, fn]); },
      unhook(at) { hooks.delete(at); },
      r32: () => stock, r16: at => at === 0x606051f8 ? 1 : 2,
      rd: (_, n) => Buffer.alloc(n), wr() {}, w16() {}, w32() {},
      run({ maxInsns }) {
        if (calls++ < 3) {
          if (calls === 1 && fault === 'lookup') return { why: 'fault' };
          // Only the second lookup points at the current AF plane.
          cpu.R[0] = calls === 2 ? stock : 0;
          return { why: 'hook:probe-done' };
        }
        assert.equal(maxInsns, 300000);
        assert.deepEqual([cpu.R[9], cpu.R[8], cpu.R[10], cpu.R[0]], [0x6e8904c3, 0x3f000, 0x9076, stock]);
        const [name, hit] = hooks.get(0x6e8904c9);
        assert.equal(hit(), 'stop');
        if (fault === 'parked') parked = 'DISPLAY';
        if (fault === 'denied') e.denied.push(0x9a900040);
        if (fault === 'stack') cpu.R[8] += 4;
        return { why: fault === 'stop' ? 'maxInsns' : `hook:${name}` };
      },
    };
    const errors = { lookup: /lookup failed: fault/, parked: /CPU 1 parked/, denied: /refused MMIO/,
      stack: /DISPLAY stack/, stop: /maxInsns/ };
    assert.throws(() => checkHandoff({ e, cpu }), errors[fault]);
    assert.equal(calls, fault === 'lookup' ? 1 : 4);
    assert.deepEqual(cpu.R, saved);
    assert.equal(hooks.size, 0);
  }
});
