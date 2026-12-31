// Run the linked Fn constructor and callback. The service breakpoints stand
// in for the OS, not the assignment checks, button pairing or crop order.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { R, S, SP, PC, MDR } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, st8, st16, st32, ld32, ld8 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const start = 0x6ea6ca00, fn = start + 0x23, refresh = 0x6f000af7;
const setter = 0x6e630db8, hook = 0x6e85bef9, enable = 0x6e85beee, stock = 0x6f060562;
const info = 0x6e85e1d8, set = 0x6f0fdbc4, dial = 0x6e70fc08;
const stack = 0x3f000, ret = 0x31000, table = 0x6ea78000;
const stops = [setter, hook, enable, stock, ret, info, set, dial, refresh];

function drive(flag, entry, key, assigned, current, [group, state, busy = 0, shutter = 0, position = 4, program]) {
  R.fill(0);
  R[PC] = entry; R[SP] = stack; R[MDR] = ret; R[0] = key;
  R[2] = 22; R[3] = 33; R[6] = 66; R[7] = 77;
  st32(stack, ret);
  st8(0x607147a8, group); st8(0x607147a9, state);
  st8(0x605aed0d, busy); st8(0x60551932, shutter);
  S.insns = 0; S.limit = 2000; S.fault = null;
  // A call one byte early can otherwise execute a zero byte then hit the mock.
  setBreakpoints(stops.flatMap(p => [p - 1, p, p + 1]));
  const calls = [];
  for (let i = 0; i < 8; i++) {
    assert.equal(run(S.limit), RUN_BP);
    const pc = R[PC];
    assert.ok(stops.includes(pc));
    if (pc === stock || pc === ret) break;
    if (pc === setter) {
      calls.push([pc, R[0], R[1], R[4], R[5]]);
      R[SP] += 16;
    } else if (pc === info) {
      calls.push([pc, R[0]]);
      R[0] = R[0] === 36 ? program : R[0] === 392 ? current : assigned;
      R[SP] += 16;
    } else if (pc === set) {
      calls.push([pc, R[0], R[1]]);
      R[SP] += 32;
    } else if (pc === refresh) {
      calls.push([pc, R[0]]);
      R[SP] += 12;
    } else if (pc === dial) {
      R[0] = position;
      R[SP] += 16;
    } else if (pc === hook) calls.push([pc, R[4]]);
    else calls.push([pc]);
    R[PC] = R[MDR];
  }
  assert.deepEqual([R[SP], ld32(stack), R[2], R[3], R[6], R[7]], [stack, ret, 22, 33, 66, 77]);
  assert.equal(R[PC], entry === start ? stock : ret);
  if (entry === start) assert.equal(R[MDR], ret);
  return [R[0], calls, ld8(flag), ld8(flag + 1)];
}

const pending = start + 0x1b1;

function stop(pc) {
  setBreakpoints([pc - 1, pc, pc + 1]);
  assert.equal(run(S.limit), RUN_BP, `expected ${pc.toString(16)} at ${R[PC].toString(16)}`);
  assert.equal(R[PC], pc);
}

function enter(pc) {
  R.fill(0);
  R[PC] = pc; R[SP] = stack; R[MDR] = ret;
  st32(stack, ret);
  S.insns = 0; S.limit = 1000; S.fault = null;
}

function resume(frame) {
  R[SP] += frame;
  assert.equal(ld32(R[SP]), R[MDR]);
  R[PC] = R[MDR];
}

function route(layout, request, allowed) {
  enter(start + 0x1c0);
  st32(stack + 4, layout);
  st8(pending, request);
  if (request) {
    stop(0x6eb87f8a);
    assert.equal(ld8(pending), 0);
    R[4] = table;
    st32(table, table + 4);
    st32(table + 4, table + 8);
    // Availability is a C++ virtual call. Return through the guest's rets.
    dbgWrite(table + 8, Uint8Array.from([0x80, +allowed, 0xf0, 0xfc]));
    resume(4);
    stop(table + 8);
    assert.deepEqual([R[0], R[4], R[SP]], [169, table, stack]);
  }
  if (request && allowed) {
    stop(0x6f06f4b3);
    assert.deepEqual([R[2], R[3]], [16, 1]);
  } else {
    stop(layout === 5 ? 0x6f06f4a5 : 0x6f06f431);
    assert.deepEqual([R[0], R[2]], [layout, 0]);
  }
  assert.deepEqual([R[SP], ld32(stack + 4), ld8(pending)], [stack, layout, 0]);
}

function dispatch() {
  for (const layout of [0, 1, 2, 3, 4, 5, 6]) {
    route(layout, 0, false);
    route(layout, 1, false);
    route(layout, 1, true);
    enter(start + 0x170);
    R[5] = layout;
    R[0] = 0x9abf;
    stop(0x6f06f37e);
    assert.deepEqual([R[0], R[5], R[SP]], [0x9abf, layout, stack]);
  }
  enter(start + 0x170);
  R[5] = 16;
  const item = stack - 44;
  stop(0x6efd8924);
  assert.deepEqual([R[0], R[1], R[4]], [35, 36, item]);
  dbgWrite(item, Buffer.alloc(40, 0xa5));
  resume(4);
  stop(0x6f0ba245);
  assert.deepEqual([R[4], R[5], ld32(item + 36), ld8(item + 1)], [item + 36, item, 0, 16]);
  st8(item + 9, 3);
  resume(80);
  stop(0x6efd893c);
  assert.deepEqual([R[0], R[1], R[4], R[5]], [35, 36, item, 1]);
  const expected = Buffer.alloc(36, 0xa5);
  expected[1] = 16; expected[9] = 3;
  assert.deepEqual(Array.from(expected, (_, i) => ld8(item + i)), [...expected]);
  resume(16);
  stop(ret);
  assert.deepEqual([R[SP], R[0], ld32(stack)], [stack, 5, ret]);
}

function stationary(send, down, up, read, flags) {
  for (const program of [0, 1, 2, 7, 9, 70, 76, 0x10003]) {
    assert.deepEqual(send(down, 169, 1, [2, 3, 0, 0, 0, program]), [down, [[info, 36]], 0, 0]);
  }
  for (const program of [3, 4, 5, 6]) {
    const context = [2, 3, 0, 0, 0, program];
    assert.deepEqual(send(down, 169, 1, context), [0x02000004, [[info, 36], read], ...flags]);
    assert.deepEqual(send(up), [0x02010004, [], 0, 0]);
    assert.deepEqual(send(down, 2252, 1, context), [down, [[info, 36], read], 0, 0]);
  }
  assert.deepEqual(send(down, 169, 1, [2, 3, 4]), [0x02000004, [read], ...flags]);
  assert.deepEqual(send(up), [0x02010004, [], 0, 0]);
  assert.deepEqual(send(down, 169, 1, [2, 3, 4, 1]), [down, [], 0, 0]);
}

function check(bytes, cold) {
  const direct = bytes.length === 510;
  const update = direct || bytes.length === 351;
  const flag = start + (cold ? 0x16b : direct ? 0x158 : update ? 0x15d : 0x14b);
  if (!direct) assert.equal(bytes.length, flag + 2 - start);
  initMemory(10 << 20);
  resetInterp();
  const pages = [0, 0x6ea00000, 0x6e600000, 0x6e800000, 0x6f000000, 0x60700000, 0x60500000, 0x6e700000,
    0x6eb00000, 0x6ef00000];
  for (const [i, base] of pages.entries()) {
    addRegion({ base, size: 0x100000, kind: K_RAM, off: DRAM_OFF + i * 0x100000, name: 'Fn' });
  }
  dbgWrite(start, bytes);
  if (direct) dispatch();
  assert.deepEqual(drive(flag, start, 0, 0, 0, [0, 0]).slice(1), [[[hook, fn], [enable]], 0, 0]);
  for (const [code, id, other] of [[11, 72, 0x120a], [0x120a, 74, 11]]) {
    const down = 0x02000000 | code, up = 0x02010000 | code, read = [info, id];
    const send = (k, assignment = 169, aspect = 1, ctx = [2, 3]) => drive(flag, fn, k, assignment, aspect, ctx);
    for (const k of [up, 0x02000089, 0x02010004, 0x02020000 | code, 0x02030000 | code]) {
      assert.deepEqual(send(k), [k, [], 0, 0]);
    }
    const excluded = [[1, 3], [3, 3], [4, 2], [6, 8], [2, 1], [2, 31], [2, 3, 8], [2, 3, 0, 1]];
    if (cold) stationary(send, down, up, read, id === 72 ? [1, 0] : [0, 1]);
    else excluded.push([2, 3, 0, 0, 0]);
    for (const pos of [5, 10, 42, 49, 51, 255]) excluded.push([2, 3, 0, 0, pos, 3]);
    for (const state of [1, 2, 3, 5, 6, 7, 9, 10, 11, 12, 13, 255]) excluded.push([2, 3, state]);
    for (const ctx of excluded) {
      for (const value of [169, 392]) assert.deepEqual(send(down, value, 1, ctx), [down, [], 0, 0]);
    }
    for (const value of [15135, 2252, 66, 2000]) assert.deepEqual(send(down, value), [down, [read], 0, 0]);
    for (const [state, pos] of [[3, 1], [4, 2], [9, 3], [3, 4]]) {
      const flags = id === 72 ? [1, 0] : [0, 1];
      assert.deepEqual(send(down, 0x550000 | 169, 1, [2, state, 0, 0, pos]),
        [0x02000004, direct ? [read] : [read, [setter, 0x3162, 0, 0, 169], [setter, 0x92b2, 0, 0, 169]], ...flags]);
      assert.deepEqual(send(0x02010000 | other), [0x02010000 | other, [], ...flags]);
      assert.deepEqual(send(up, 0, 0, [4, 2]), [0x02010004, [], 0, 0]);
      assert.deepEqual(send(up), [up, [], 0, 0]);
      if (direct) {
        assert.equal(ld8(pending), 1);
        const cancel = [0, 4, 0x100, 0x89, 8][pos];
        assert.deepEqual(send(0x02000000 | cancel), [0x02000000 | cancel, [], 0, 0]);
        assert.equal(ld8(pending), 0);
      }
    }
    for (const codes of [[1, 3, 2, 4, 9], [1, 3, 2, 4, 9, 5, 6, 8, 7]]) {
      st32(0x6ea170a4, table);
      st16(0x6ea170ac, codes.length);
      dbgWrite(table, Uint8Array.from(codes));
      for (const [i, current] of codes.entries()) {
        const flags = id === 72 ? [2, 0] : [0, 2];
        const next = codes[(i + 1) % codes.length];
        for (const state of [3, 4, 9]) {
          const calls = [read, [info, 392], [set, 392, next]];
          if (state === 3 && update) calls.push([refresh, 0]);
          assert.deepEqual(send(down, 392, current, [2, state]), [0, calls, ...flags]);
          assert.deepEqual(send(up), [0, [], 0, 0]);
        }
      }
      assert.deepEqual(send(down, 392, 99), [down, [read, [info, 392]], 0, 0]);
    }
    for (const count of [0, 10]) {
      st16(0x6ea170ac, count);
      assert.deepEqual(send(down, 392), [down, [read, [info, 392]], 0, 0]);
    }
  }
}

if (process.env.E085_ACTIONS) test('E085: Fn actions, exclusions and paired releases on both buttons', () => {
  check(readFileSync(process.env.E085_ACTIONS));
});

if (process.env.E085_COLD_ACTIONS) test('E085: stationary Fn fallback and sampled dial priority', () => {
  check(readFileSync(process.env.E085_COLD_ACTIONS), true);
});

test('E085: only an available Fn Picture Mode request changes the opening animation', () => {
  const spec = JSON.parse(readFileSync(new URL('../../builds/e-p3-v27-controls-display.json', import.meta.url)));
  initMemory(4 << 20);
  resetInterp();
  for (const [i, base] of [0, 0x6ea00000, 0x6eb00000, 0x6f000000].entries()) {
    addRegion({ base, size: 0x100000, kind: K_RAM, off: DRAM_OFF + i * 0x100000, name: 'transition' });
  }
  for (const addr of [0x6f0703ef, 0x6ea6cd00]) {
    const op = spec.ops.find(o => !o.block && Number(o.offset) === addr - 0x6e601420);
    dbgWrite(addr, Buffer.from(op.new, 'hex'));
  }
  for (const layout of [0, 1, 2, 3, 4, 12, 255]) {
    for (const [request, allowed] of [[0, 1], [1, 0], [1, 1], [2, 1]]) {
      enter(0x6f0703ef);
      st8(stack + 38, layout);
      st8(pending, request);
      const picture = request === 1 && layout === 1;
      if (picture) {
        stop(0x6eb87f8a);
        R[4] = table;
        st32(table, table + 4);
        st32(table + 4, table + 8);
        dbgWrite(table + 8, Uint8Array.from([0x80, allowed, 0xf0, 0xfc]));
        resume(4);
        stop(table + 8);
        assert.deepEqual([R[0], R[4], R[SP]], [169, table, stack]);
      }
      stop(0x6f0703f5);
      assert.deepEqual([R[5], R[6], R[SP], ld8(pending), ld8(stack + 38)],
        [picture && allowed ? 3 : layout, stack, stack, request, layout]);
    }
  }
});
