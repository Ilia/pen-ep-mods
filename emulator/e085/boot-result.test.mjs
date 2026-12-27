import assert from 'node:assert/strict';
import test from 'node:test';
import { checkBootRun } from './boot-result.mjs';

test('E085: updater success text cannot mask a late fault or refused access', () => {
  const e = {
    console: 'BURE_FUZAI TYPE_FIRMUP_WRITE_OK',
    denied: [],
    m: { cores: { state: () => ({ started: true, insns: 1, halted: true, parked: null }), problem: () => null } },
  };
  const complete = { why: 'labtime' };
  checkBootRun(e, complete);
  for (const why of ['fault', 'exception', 'break', 'maxMs', 'limit']) {
    assert.throws(() => checkBootRun(e, { why }), new RegExp(`stopped early: .*${why}`));
  }
  e.denied.push(['r', 123, 4, 456]);
  assert.throws(() => checkBootRun(e, complete), /refused MMIO: .*123/);
  e.denied.length = 0;
  for (const state of [{ started: false, insns: 1 }, { started: true, insns: 0 }, { started: true }]) {
    e.m.cores.state = () => state;
    assert.throws(() => checkBootRun(e, complete), /CPU 1 did not run/);
  }
  e.m.cores.state = () => ({ parked: 'unhandled stop' });
  assert.throws(() => checkBootRun(e, complete), /CPU 1 parked: unhandled stop/);
  e.m.cores.state = () => ({ parked: null });
  e.m.cores.problem = () => new Error('secondary fault');
  assert.throws(() => checkBootRun(e, complete), /secondary fault/);
});
