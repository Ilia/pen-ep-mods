// #135: FACE DETECT off and greyed in MF (docs/specs/issue-135-e-p2-face-detect-mf.md section 5, F2-F4 on the image itself). Real: the
// candidate's info getter 0x6F373A3A (whose own getter call 0x6F373F0A the build re-points), grey condition 19 called by `calls` through the
// word the candidate's condition table 0x6F411744 holds (the rule engine 0x6F3851BE calls it so, at 0x6F385228), and the four face-engine /
// exposure reads run from their `mov 0x9111,d0` to the instruction behind the call. Modelled: the saved settings (prm get, rows.mjs `menu`).
// Not run: the whole grey test 0x6F3851BE on item 364, because another of its conditions (list 4, 14, 17, 18, 19, 65) polls the timer register
// 0x98E0001C (0x6F1908CF), which the lab does not model; instead the condition table and both rule tables must equal stock but for condition
// 19's word, and condition 19 must be listed by item 364 alone. Stock is the control: there the AF mode changes nothing. A build must answer
// FACE DETECT = 0 and grey in MF without asking the getter for 0x9111, and answer as stock in S-AF / C-AF.
import { BASE, STUB, core } from './machine.mjs';
import { menu } from './rows.mjs';

const { cpu, it, mem } = core, { R, D0, PC } = cpu;
export const F = { table: 0x6f411744, no: 19, slot: 0x6f411790, cond: 0x6f3855d7, fd: 364, af: 36, mode: 35, fdTag: 0x9111, sp: 0x60780000,
  engine: [0x6f2168a2, 0x6f220728, 0x6f23d74b, 0x6f25af9c], rules: [[0x6f411dd8, 270], [0x6f412ac4, 24]] };
export const hasFdmf = (main) => main.readUInt32LE(F.slot - BASE) !== F.cond;
const tag = (id) => mem.ld32(0x6f40e774 + 4 * id) & 0xffff;

// [stored FACE DETECT, AF mode (0 S-AF, 1 MF, 2 C-AF, 3 none), setting 35 (67 greys FACE DETECT in stock)]
export const CASES = [];
for (const fd of [0, 1]) for (const af of [0, 1, 2, 3]) for (const m35 of [0, 67]) CASES.push([fd, af, m35]);

// one engine read: from `mov 0x9111,d0` (site - 9) to the instruction behind the call
function engineRead(m, site) {
  cpu.resetCpu(200_000); it.setBreakpoints([site + 7]);
  it.setProbes([...m.svc.keys()], (pc) => { R[D0] = m.svc.get(pc).fn(); });
  Object.assign(R, { [PC]: site - 9, [cpu.SP]: F.sp });
  const rc = it.run(cpu.S.limit); it.setProbes([], null);
  return rc === it.RUN_BP && R[cpu.SP] === F.sp ? R[D0] >>> 0 : `stopped at 0x${(R[PC] >>> 0).toString(16)}`;
}

// a function entered by `calls (a0)` from a stub in RAM, as the rule engine enters a condition
function callsAt(m, fn) {
  mem.dbgWrite(STUB, Buffer.from([0xf0, 0xf0]));
  cpu.resetCpu(200_000); it.setBreakpoints([STUB + 2]);
  it.setProbes([...m.svc.keys()], (pc) => { R[D0] = m.svc.get(pc).fn(); });
  Object.assign(R, { [PC]: STUB, [cpu.SP]: F.sp, [cpu.A0]: fn });
  const rc = it.run(cpu.S.limit); it.setProbes([], null);
  return rc === it.RUN_BP && R[cpu.SP] === F.sp ? R[D0] >>> 0 : `stopped at 0x${(R[PC] >>> 0).toString(16)}`;
}

// the rule records {u16 item, u32 list, u32 count}: which items list condition `no`, and the highest condition any list holds
export function ruleFacts(main, no = F.no) {
  const users = []; let top = 0;
  for (const [table, n] of F.rules) for (let i = 0; i < n; i++) {
    const r = table + 12 * i - BASE, lst = main.readUInt32LE(r + 4) - BASE, list = [...main.subarray(lst, lst + main.readUInt32LE(r + 8))];
    if (list.includes(no)) users.push(main.readUInt16LE(r));
    top = Math.max(top, ...list);
  }
  return { users, top };
}

export function answers(main) {
  const m = menu(main), word = mem.ld32(F.slot) >>> 0;
  const set = (o) => { for (const [id, v] of Object.entries(o)) m.saved.set(`${tag(Number(id)).toString(16)}:0`, v); };
  const asked = () => m.log.filter(([op, k]) => op === 'get' && k.startsWith(`${F.fdTag.toString(16)}:`)).length;
  return CASES.map(([fd, af, m35]) => {
    set({ [F.fd]: fd, [F.af]: af, [F.mode]: m35 });
    m.log.length = 0;
    const info = m.run('get', F.fd).d0, engine = F.engine.map((s) => engineRead(m, s)), reads = asked(), grey = callsAt(m, word);
    return { info, engine, asked: reads, grey: typeof grey === 'number' ? (grey ? 1 : 0) : grey };
  });
}

// the grey tables of a build equal stock's but for condition 19's word (condition table to the highest listed condition, both rule tables)
export function tablesAsStock(main, stockMain) {
  const { top } = ruleFacts(stockMain), rng = [[F.table, 4 * (top + 1)], ...F.rules.map(([t, n]) => [t, 12 * n])];
  const diff = [];
  for (const [a, len] of rng) for (let i = 0; i < len; i++) if (main[a - BASE + i] !== stockMain[a - BASE + i] && !(a + i >= F.slot && a + i < F.slot + 4)) diff.push(a + i);
  return diff;
}

// what a build must answer, from stock's answers to the same case
export function rule([fd, af], stock) {
  if (af !== 1) return stock;
  return { info: 0, engine: stock.engine.map(() => 0), asked: 0, grey: 1 };
}

export function checkFdmf(main, stockMain) {
  const ref = answers(stockMain), got = answers(main), ours = hasFdmf(main);
  const want = CASES.map((c, i) => (ours ? rule(c, ref[i]) : ref[i]));
  const bad = CASES.findIndex((_, i) => JSON.stringify(got[i]) !== JSON.stringify(want[i]));
  const diff = tablesAsStock(main, stockMain), { users } = ruleFacts(main);
  return [[`face detection (${ours ? 'off and greyed in MF' : 'as stock'}): info, four engine reads, grey condition ${F.no}, ${CASES.length} cases`, bad < 0,
    bad < 0 ? '' : `FACE DETECT, AF mode, setting 35 ${CASES[bad]}: ${JSON.stringify(got[bad])}, expected ${JSON.stringify(want[bad])}`],
  [`face detection: grey tables as stock but condition ${F.no}, which only item ${F.fd} lists`, diff.length === 0 && users.join() === String(F.fd),
    `${diff.length} other bytes differ${diff.length ? ` (first 0x${diff[0].toString(16)})` : ''}; condition ${F.no} listed by ${users.join(' ')}`]];
}
