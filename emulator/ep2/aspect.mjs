// #134 A-E1 / A-E2: the candidate's aspect case blocks entered where the stock code enters them, run to each block's join, from a 4032 x
// 3024 picture for every aspect code 1-9. A build re-points codes 6 (2:1), 8 (21:9), 9 (XPN): 2016, 1728, 1488 high (E-P1 test_ar7.py);
// every other code must give stock's size. Real: the stock case code and the build's stubs. Modelled: the frame and the context only.
import assert from 'node:assert/strict';
import { core, load } from './machine.mjs';

const { cpu, it, mem } = core, { R, PC, D0, A0 } = cpu;
const SPF = 0x60770000, CTX = 0x60700000, REC = 0x60760000, W = 4032, H = 3024;
// [name, entry, join, set-up(code) -> read() of the height]
export const CHAINS = [
  ['still chain 1 (0x6F59C005)', 0x6f59c005, 0x6f59c08d, (code) => { mem.st8(CTX + 28474, code); R[A0 + 2] = CTX; mem.st16(SPF + 94, W); mem.st16(SPF + 96, H); return () => mem.ld16(SPF + 96); }],
  ['still chain 2 (0x6F59C34A)', 0x6f59c34a, 0x6f59c3c4, (code) => { mem.st8(CTX + 28474, code); mem.st32(SPF + 4, CTX); R[A0] = CTX; mem.st16(SPF + 94, W); mem.st16(SPF + 96, H); return () => mem.ld16(SPF + 96); }],
  ['still chain 3 (0x6F59CFFA)', 0x6f59cffa, 0x6f59d070, (code) => { mem.st8(CTX + 28474, code); R[A0 + 2] = CTX; mem.st16(REC, W); mem.st16(REC + 2, H); R[A0 + 1] = REC; R[A0] = REC + 2; return () => mem.ld16(REC + 2); }],
  ['still crop (0x6F5829A8)', 0x6f5829a8, 0x6f582a2c, (code) => { R[D0] = code; mem.st16(REC, W); mem.st16(REC + 2, H); mem.st32(SPF + 16, REC); R[A0 + 2] = REC + 2; R[A0 + 1] = REC + 8; R[A0] = REC + 10; return () => mem.ld16(REC + 2); }],
];
export const CODES = [1, 2, 3, 4, 5, 6, 7, 8, 9];
export const MOVED = { 6: 2016, 8: 1728, 9: 1488 };

export function heights(main) {
  load(main);
  return Object.fromEntries(CHAINS.map(([name, entry, join, setup]) => [name, CODES.map((code) => {
    cpu.resetCpu(100_000); it.resetInterp();
    R.fill(0); R[PC] = entry; R[cpu.SP] = SPF;
    const read = setup(code);
    it.setBreakpoints([join]);
    const rc = it.run(cpu.S.limit);
    return rc === it.RUN_BP && (R[PC] >>> 0) === join && R[cpu.SP] === SPF ? read() : `stopped at 0x${(R[PC] >>> 0).toString(16)}`;
  })]));
}

// stock: the reference; a build moves 6 / 8 / 9 to the build's heights and keeps the others
export function checkAspect(main, stockMain) {
  const ref = heights(stockMain), got = heights(main), moved = Object.values(got).some((l, i) => l.some((h, k) => h !== Object.values(ref)[i][k]));
  const rows = [];
  for (const [name, list] of Object.entries(got)) {
    const want = CODES.map((c, k) => (moved && MOVED[c] ? MOVED[c] : ref[name][k]));
    rows.push([`aspect ${name}: codes 1-9 ${moved ? '(6 / 8 / 9 re-pointed)' : 'as stock'}`, JSON.stringify(list) === JSON.stringify(want), `${list.join(' ')}${moved ? '' : ' (stock)'}`]);
  }
  return rows;
}
