// #128: the stabiliser follows the IS setting. Real: the start-up call of bc_init (0x6F1BB118) and the UI status wrapper 0x6F377CC2, as the
// image has them. Modelled: prm get (0x3151 = IS), the status read 0x6F1E7129. Stock is the control: the setting changes nothing.
import { BASE, call, core, load, services } from './machine.mjs';

const { cpu, it, mem } = core, { R, D0, PC } = cpu;
export const S = { initCall: 0x6f1bb118, init: 0x6f1e69d3, type: 0x60391ec8, ui: 0x6f377cc2, status: 0x6f1e7129, prm: 0x6f1c1124, is: 0x3151 };
export const hasIs = (main) => main.readUInt32LE(S.initCall + 1 - BASE) !== 0x0002b8bb;

// [IS value, status, type cell before] -> {type: the cell at bc_init's entry, ui: the wrapper's answer}
export const CASES = [];
for (const is of [0, 1]) for (const status of [0x8001, 0x0001, 0x4001, 0x0002]) for (const type of [0, 1]) CASES.push([is, status, type]);
export function answers(main) {
  load(main);
  return CASES.map(([is, status, type]) => {
    const svc = services([[S.prm, 'dfc00c', () => ((R[D0] & 0xffff) === S.is ? is : 0)], [S.status, 'df8008', () => status]]);
    mem.st16(S.type, type);
    cpu.resetCpu(10_000); it.setBreakpoints([S.init]); it.setProbes([...svc.keys()], (pc) => { R[D0] = svc.get(pc).fn(); });
    Object.assign(R, { [PC]: S.initCall, [cpu.SP]: 0x60780000 });
    const rc = it.run(cpu.S.limit); it.setProbes([], null);
    const init = rc === it.RUN_BP && R[cpu.SP] === 0x6077fffc ? mem.ld16(S.type) : 'not reached';
    mem.st16(S.type, type);
    return { init, ui: call(S.ui, 0xc0, 12, {}, svc).d0 & 0xffff };
  });
}
// the E-P1 #3 rule: IS OFF writes type 0 before the start and never shows the damage bit; IS ON leaves the type and shows the bit for a
// damaged unit or one not started this boot, unless overheated (bit 14)
export function rule([is, status, type], stockUi) {
  const bit = is === 0 ? 0 : (status & 0x8000) || (type === 0 && !(status & 0x4000)) ? 0x8000 : 0;
  return { init: is === 0 ? 0 : type, ui: (stockUi & 0x7fff) | bit };
}
export function checkStabiliser(main, stockMain) {
  const ref = answers(stockMain), got = answers(main), ours = hasIs(main);
  const want = CASES.map((c, i) => (ours ? rule(c, ref[i].ui) : ref[i]));
  const bad = CASES.findIndex((_, i) => got[i].init === 'not reached' || JSON.stringify(got[i]) !== JSON.stringify(want[i]));
  return [[`stabiliser (${ours ? 'follows the IS setting' : 'as stock'}): start type and UI status, ${CASES.length} cases`, bad < 0,
    bad < 0 ? '' : `IS, status, type ${CASES[bad]}: ${JSON.stringify(got[bad])}, expected ${JSON.stringify(want[bad])}`]];
}
