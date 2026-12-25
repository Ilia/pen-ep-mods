// #133: why GATE (0x6F343900 in builds/e-p2-v27-fn.json) answers as it does in the E070 lab: each of its tests at an idle stop of live
// view, with Fn FUNCTION = PICTURE MODE (175). Research aid, not a gate.
//   heavy.sh build/node/bin/node "research_notes/E-P2 emulator/fn_gate.mjs" CANDIDATE.BIN
import { openLab, runStart, stopAtIdle, callAt, A, CALL } from '../../emulator/ep2/live.mjs';

const bin = process.argv[2];
const lab = await openLab(bin, { ms: 1500 });
runStart(lab); stopAtIdle(lab);
const { e } = lab;
e.run({ maxLabMs: 1100, maxMs: 3600_000 }); stopAtIdle(lab);
callAt(lab, A.infoSet, CALL.set, { 0: 71, 1: 175 });
const ctx = 0x60457CC4, idx = e.r16(ctx + 6);
const out = {
  depth: e.r32(0x6038F5B4), ctxIdx: idx, top: (e.r32(ctx + 8 * idx) >>> 0).toString(16),
  fn: callAt(lab, A.info, CALL.info, { 0: 71 }).d0, s65: callAt(lab, 0x6F3BCFF0, [0xf0, 20], { 0: 65 }).d0 & 0xffff,
  s169: callAt(lab, 0x6F3BCFF0, [0xf0, 20], { 0: 169 }).d0 & 0xffff, grey: callAt(lab, 0x6F3851BE, [0xf0, 24], { 0: 175, 1: 1, 4: 1, 5: 1 }),
  ptab: (callAt(lab, 0x6F3E35E1, [0, 4], {}).a0 >>> 0).toString(16), gate: callAt(lab, 0x6F343900, [0xf0, 20], { 4: ctx }),
  mode: callAt(lab, A.info, CALL.info, { 0: 35 }).d0,
};
console.log(JSON.stringify(out));
// a real Fn press: hits at the hooked return, R, GATE (with its a0) and the post
const hits = { site: 0, R: 0, zero: 0, gate: [], post: [], tail: 0 };
const { R } = lab.cpu;
e.hook(0x6F3E0CC5, 'fn-site', () => { hits.site++; hits.d0 = R[0]; hits.sp12 = (e.r32((R[lab.cpu.SP] >>> 0) + 12) >>> 0).toString(16); });
e.hook(0x6F1B490A, 'R-zero', () => { hits.zero++; });
e.hook(0x6F343900, 'gate', () => { hits.gate.push((R[4] >>> 0).toString(16)); });
e.hook(0x6F3383D5, 'post', () => { hits.post.push((R[0] >>> 0).toString(16)); });
e.at(e.labMs() + 1, () => e.press('fn')); e.at(e.labMs() + 60, () => e.release('fn'));
e.run({ maxLabMs: 400, maxMs: 3600_000 });
console.log(JSON.stringify(hits));
console.log(JSON.stringify({ afterPress: (await import('../../emulator/ep2/live.mjs')).readCells(e) }));
