// #174: a bounded E070 machine on the pinned om-emu core (third_party/om-emu at 291b4ab, the #166 gates' core): the decoded
// MAIN at its run-time base, RAM, a call stub, and stock services answered at their entry by the epilogue the caller's
// frame needs. Nothing here models the camera; each check names what it models.
import assert from 'node:assert/strict';
import * as cpu from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import * as it from '../../third_party/om-emu/emu/src/core/interp.mjs';
import * as mem from '../../third_party/om-emu/emu/src/core/mem.mjs';

export const BASE = 0x6f181420, LENGTH = 0x51ffc0;
// E070 1.3 decoded MAIN (block 0 of OLY_E_070_1302_0000_0000.BIN)
export const STOCK_SHA256 = 'f5f0512c3e50ca6b16fd49ffadeadf14eed4971a97c7a56ceca3d2e722b738f5';
export const SP = 0x60780000, STUB = 0x60700000;
export const core = { cpu, it, mem };
const { R, D0, A0, PC } = cpu;

// regions: [base, size] pairs beyond RAM 0x60000000..0x60800000 and MAIN (cached 0x6f and uncached 0xaf names, one RAM)
export function load(main, regions = []) {
  assert.equal(main.length, LENGTH, 'E070 decoded MAIN');
  mem.initMemory(48 << 20);
  it.resetInterp();
  let off = 0;
  const add = (base, size) => { mem.addRegion({ base, size, kind: mem.K_RAM, off: mem.DRAM_OFF + off, name: 'ep2' }); };
  add(0x60000000, 0x800000); off += 0x800000;
  add(0x6f180000, 0x540000); add(0xaf180000, 0x540000); off += 0x540000;
  for (const [base, size] of regions) { add(base, size); off += size; }
  mem.dbgWrite(BASE, main);
  return mem;
}

// a service: its entry is replaced by `epilogue` (the caller's call form decides it) and fn's result goes to d0
export function services(list) {
  const map = new Map(list.map(([pc, epilogue, fn]) => [pc, { epilogue, fn }]));
  for (const [pc, { epilogue }] of map) mem.dbgWrite(pc, Buffer.from(epilogue, 'hex'));
  return map;
}

// `call entry,[mask],frame` from a stub in RAM, run to the instruction behind it. regs: initial register values by index.
// Callee-saved registers named in mask (0x80 d2, 0x40 d3, 0x20 a2, 0x10 a3) and SP must come back.
export function call(entry, mask, frame, regs = {}, svc = new Map(), limit = 1_000_000) {
  const code = Buffer.from([0xdd, 0, 0, 0, 0, mask, frame]);
  code.writeInt32LE((entry - STUB) | 0, 1);
  mem.dbgWrite(STUB, code);
  cpu.resetCpu(limit);
  it.setBreakpoints([STUB + 7]);
  it.setProbes([...svc.keys()], (pc) => { R[D0] = svc.get(pc).fn(); });
  const keep = { 2: 22, 3: 33, [A0 + 2]: 66, [A0 + 3]: 77 };
  Object.assign(R, keep, { [PC]: STUB, [cpu.SP]: SP }, regs);
  const rc = it.run(cpu.S.limit);
  it.setProbes([], null);
  assert.equal(rc, it.RUN_BP, `0x${entry.toString(16)} stopped at 0x${(R[PC] >>> 0).toString(16)}: ${cpu.S.fault}`);
  const kept = [[0x80, 2], [0x40, 3], [0x20, A0 + 2], [0x10, A0 + 3]].filter(([bit]) => mask & bit).map(([, r]) => r);
  assert.deepEqual([R[cpu.SP], ...kept.map((r) => R[r])], [SP, ...kept.map((r) => regs[r] ?? keep[r])], 'stack and saved registers');
  return { d0: R[D0] >>> 0, d1: R[1] >>> 0, a0: R[A0] >>> 0, insns: cpu.S.insns };
}
