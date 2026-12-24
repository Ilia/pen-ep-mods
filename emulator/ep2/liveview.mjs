// #174: the E070 live-view replay skeleton. Runs the image's own stock code that the E-P2 2.7 live-view hook (#129 #130
// #135 #136) sits in or calls, with only the services named below modelled. On the stock image these are the controls;
// a candidate passes the same calls through its hook (the observable results must not change, see the #174 spec).
// Addresses: docs/specs/issue-174-e-p2-emulator-parity.md section 4 (each V by an E068 twin match or the bytes).
import assert from 'node:assert/strict';
import { load, services, call, core, SP } from './machine.mjs';

const { cpu, mem } = core;
const { R, D0, A0 } = cpu;

export const E070 = {
  // mov task wait wrapper (E068 0x6F52FB4E): receive one message from the queue in the u16 at QUEUE, time-out in TIMEOUT
  wrapper: 0x6f559ff4, wrapperCall: 0x6f559eb8, receive: 0x6f562ab4, queue: 0x6f1ac790, timeout: 0x60470930,
  back: 0x6f559ffd, replay: '004208fca430094760',                     // clr d0; mov d0,(8,sp); mov (0x60470930),d0
  // INFO / settings getters (E068 0x6F34CA1E / 0x6F34CA65 / prm get 0x6F1C0401 / prm set 0x6F1C044E)
  info: 0x6f373a3a, infoSet: 0x6f373a81, prmGet: 0x6f1c1124, prmSet: 0x6f1c1171, tags: 0x6f40e774, ram6000: 0x604516d8,
  // GUI battery mark (E068 0x6F37CFD2), its class / level / power-on flag cells (E068 0x601F34A0 / 0x601F349E / 0x6023F378)
  mark: 0x6f3a5374, markBack: 0x6f3a537b, battClass: 0x603f3c64, battLevel: 0x603f3c62, markFlag: 0x60452c30,
  // battery check (E068 0x6F1E0FA5): mode 1 goes on at EQ1 (`call 0x6F1E1B34,[d2],8`), any other mode at NE1
  battCheck: 0x6f1e2120, battEq1: 0x6f1e2126, battNe1: 0x6f1e212e, battRead: 0x6f1e1b34, battOther: 0x6f1e2d4b,
};

// the stock answer of the GUI battery mark, as disassembled (the same on E068 and E070): on battery power (class bit 512)
// the level 75 / 50 / 1 as it is, 100 only while the power-on flag is 1, anything else 255
export const stockMark = (cls, level, flag) => !(cls & 512) ? 255 : level === 100 ? (flag === 1 ? 100 : 255)
  : [75, 50, 1].includes(level) ? level : 255;

// L1: the wrapper as its only caller enters it (`call 0x6F559FF4,[],12`): the receive gets the queue id from the u16 cell
// and the time-out from the cell; it returns the message when the receive returns 0, else 0.
export function checkWrapper(p = E070) {
  const queue = mem.ld16(p.queue);
  const seen = [];
  for (const [timeout, rc, message] of [[60, 0, 0x1234abcd], [-1, 0, 7], [60, -5, 0x55], [1, 1, 0x66]]) {
    mem.st32(p.timeout, timeout);
    const svc = services([[p.receive, 'df2010', () => {
      // the receive's frame: [a2],16 below the wrapper's 12; the time-out is the wrapper's (4,sp)
      const frame = R[cpu.SP] + 16;
      seen.push({ queue: R[D0] & 0xffff, d1: R[1], a1: R[A0 + 1], timeout: mem.ld32(frame + 4) | 0, buffer: R[A0] - frame });
      mem.st32(R[A0], message);
      return rc;
    }]]);
    const out = call(p.wrapper, 0, 12, {}, svc);
    assert.equal(out.d0, rc === 0 ? message >>> 0 : 0, `wrapper result, receive ${rc}`);
    assert.deepEqual(seen.at(-1), { queue, d1: 0, a1: 3, timeout, buffer: 8 }, 'receive arguments');
  }
  return { queue, calls: seen.length };
}

// L2: the INFO getter and setter on the ids the 2.7 features read; prm get / set answered from a map keyed by tag:index.
// The tags are the stock E070 answers (40 INFO style, 71 Fn, 175 PICTURE MODE, 401 / 431 as #166) and equal E068's.
export const TAGS = { 40: 0x8321, 71: 0x8612, 175: 0x9481, 401: 0x30c1, 431: 0x3151 };
export function checkInfo(p = E070, expected = TAGS) {
  const ids = Object.keys(expected).map(Number);
  const saved = new Map(), log = [];
  const key = () => `${(R[D0] & 0xffff).toString(16)}:${R[1] & 0xffff}`;
  const svc = () => services([
    [p.prmGet, 'dfc00c', () => { log.push(['get', key()]); return saved.get(key()) ?? 0; }],
    [p.prmSet, 'dfe010', () => { log.push(['set', key(), R[A0 + 1] >>> 0]); saved.set(key(), R[A0 + 1] >>> 0); return 0; }],
  ]);
  const out = {};
  for (const id of ids) {
    const tag = expected[id];
    log.length = 0;
    call(p.infoSet, 0xe0, 16, { [D0]: id, 1: 3 }, svc());
    const setLog = log.splice(0);
    const got = call(p.info, 0xc0, 12, { [D0]: id }, svc()).d0 & 0xffff;
    assert.equal(got, 3, `info ${id} reads back`);
    assert.ok(setLog.some(([op, k]) => op === 'set' && k.startsWith(`${tag.toString(16)}:`)), `set of ${id} goes to tag ${tag.toString(16)}`);
    assert.ok(log.some(([op, k]) => op === 'get' && k.startsWith(`${tag.toString(16)}:`)), `get of ${id} reads tag ${tag.toString(16)}`);
    out[id] = tag;
  }
  // id 6000 lives in RAM, not behind prm get
  mem.st16(p.ram6000, 0x4321); log.length = 0;
  assert.equal(call(p.info, 0xc0, 12, { [D0]: 6000 }, svc()).d0 & 0xffff, 0x4321, 'id 6000');
  assert.deepEqual(log, [], 'id 6000 without prm get');
  return out;
}

// L3: the GUI battery mark over every class / level / power-on flag case, as the GUI calls it (`call 0x6F3A5374,[],4`)
export function checkMark(p = E070) {
  let n = 0;
  for (const level of [100, 75, 50, 1, 0, 99]) for (const cls of [512, 256, 0x300, 0]) for (const flag of [0, 1, 2]) {
    mem.st16(p.battLevel, level); mem.st16(p.battClass, cls); mem.st8(p.markFlag, flag);
    assert.equal(call(p.mark, 0, 4, { [D0]: 0x5a5a }).d0 & 0xff, stockMark(cls, level, flag), `mark: level ${level}, class ${cls}, flag ${flag}`);
    n++;
  }
  return n;
}

// L4: the battery check's entry as the #42 capture stub must replay it: mode 1 reaches EQ1 with the raw sample in d2,
// any other mode reaches NE1. Run from the entry, stopped at the two continuations.
export function checkBattery(p = E070) {
  const { it } = core;
  const out = [];
  for (const [raw, mode] of [[740, 1], [600, 0], [0x1ff, 2], [3, 0x101]]) {
    cpu.resetCpu(1000);
    it.setBreakpoints([p.battEq1, p.battNe1]);
    Object.assign(R, { [cpu.PC]: p.battCheck, [cpu.SP]: SP, [D0]: raw, 1: mode, 2: 22 });
    assert.equal(it.run(cpu.S.limit), it.RUN_BP, `battery check: ${cpu.S.fault}`);
    assert.deepEqual([R[cpu.PC] >>> 0, R[2], R[cpu.SP]], [(mode & 255) === 1 ? p.battEq1 : p.battNe1, raw, SP], `battery check mode ${mode}`);
    out.push(R[cpu.PC] === p.battEq1 ? 'eq1' : 'ne1');
  }
  return out;
}

// The sites a 2.7 build hooks: stock, or replaced by one whole `jmp rel32` + nops into block 0 (#176). Anything else is refused. Returns
// which are hooked: such a routine needs its feature's memory, so it is judged on the running camera (emulator/check_e070_live.mjs), not
// in isolation here.
export function checkSites(main, p = E070, base = 0x6f181420) {
  const at = (a, n) => main.subarray(a - base, a - base + n).toString('hex');
  assert.equal(at(p.wrapperCall, 5), 'cd3c01000c', 'the wrapper\'s only call');
  const hooked = {};
  for (const [name, addr, stock, what] of [['wrapper', p.wrapper, p.replay, 'the wrapper\'s first 9 bytes'],
    ['mark', p.mark, 'dd8a3afdff0004', 'the mark\'s first instruction'], ['battery', p.battCheck, '8215a501c90a', 'the battery check\'s entry']]) {
    const n = stock.length / 2, now = at(addr, n), to = addr + main.readInt32LE(addr - base + 1);
    hooked[name] = now !== stock && now.startsWith('dc') && now.slice(10) === 'cb'.repeat(n - 5) && to >= base && to < base + main.length;
    if (!hooked[name]) assert.equal(now, stock, what);
  }
  return hooked;
}

export function replayLiveView(main) {
  load(main);
  const hooked = checkSites(main), run = (name, f) => (hooked[name] ? 'hooked' : f());
  const wrapper = run('wrapper', checkWrapper);
  const tags = checkInfo();
  const marks = run('mark', checkMark);
  const battery = run('battery', checkBattery);
  return { wrapper, tags, marks, battery };
}
