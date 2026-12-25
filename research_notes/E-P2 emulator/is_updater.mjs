// #128 on the owner's E-P2 (broken stabiliser, runs e-p2-no-ibis-v14): what the stabiliser type is where it matters, for stock, v14 and
// a build with the #128 stub, with IMAGE STABILIZER (prm 0x3151) answered OFF or ON. One E070 boot-lab start each (emulator/ep2/live.mjs
// openLab), up to live polling. Recorded: the type cell 0x60391EC8 when the setter 0x6F1BD178 returns, at bc_init 0x6F1E69D3 (the
// stabiliser start), at the updater decision call 0x6F1BB235 (after it the card updater `[usr]firmup` or the normal start) and at the end;
// every read through the type getter 0x6F1BD183 (caller, value); calls of the stabiliser command send 0x6F1E7A7D and of the damage
// report 0x6F1E300A. The lab has no stabiliser unit, so a command is counted, not answered (its answer is the lab's stand-in).
//   heavy.sh build/node/bin/node "research_notes/E-P2 emulator/is_updater.mjs" STOCK.BIN V14.BIN CANDIDATE.BIN [--ms 1500]
import { readFileSync } from 'node:fs';
import { openLab, runStart, A } from '../../emulator/ep2/live.mjs';
import { unpack } from '../../emulator/ep2/oe.mjs';

export const IS = { type: 0x60391EC8, setter: 0x6F1BD178, setterRet: 0x6F1BAF09, getter: 0x6F1BD183, bcInit: 0x6F1E69D3, decision: 0x6F1BB235,
  send: 0x6F1E7A7D, damage: 0x6F1E300A, prm: 0x3151 };

export async function observe(bin, isValue, { ms = 1500, stock } = {}) {
  const lab = await openLab(bin, { ms, stockRom: stock });
  const { e, cpu } = lab, { R, SP } = cpu, t = () => e.r16(IS.type);
  const o = { setterRet: [], bcInit: [], decision: [], reads: [], sends: 0, damage: 0, isAsked: 0 };
  const on = (pc, name, f) => { const prev = e.hooks.get(pc)?.fn; e.hook(pc, name, (l, p) => { const r = f(); if (r !== undefined) return r; return prev?.(l, p); }); };
  if (isValue !== null) {
    const prev = e.hooks.get(A.prmGet)?.fn;
    e.hook(A.prmGet, 'S-IS', (l, p) => { if ((R[0] & 0xffff) === IS.prm) { o.isAsked++; e.ret(isValue); return; } return prev?.(l, p); });
  }
  on(IS.setterRet, 'is-setter-ret', () => { o.setterRet.push(t()); });
  on(IS.bcInit, 'is-bc-init', () => { o.bcInit.push(t()); });
  on(IS.decision, 'is-decision', () => { o.decision.push(t()); });
  on(IS.getter, 'is-getter', () => { o.reads.push([(e.r32(R[SP] >>> 0) >>> 0).toString(16), t()]); });
  on(IS.send, 'is-send', () => { o.sends++; });
  on(IS.damage, 'is-damage', () => { o.damage++; });
  const run = runStart(lab);
  return { ...o, end: t(), stop: run.stop, console: run.console, firmup: run.firmup, live: run.liveStart, errors: run.errors };
}

const main = process.argv[1] && import.meta.url.endsWith(process.argv[1].split('/').pop());
if (main) {
  const args = process.argv.slice(2), ms = Number(args.includes('--ms') ? args[args.indexOf('--ms') + 1] : 1500);
  const [stockBin, v14Bin, candBin] = args.filter((a, i) => !a.startsWith('--') && args[i - 1] !== '--ms');
  const stock = unpack(readFileSync(stockBin)).blocks[0];
  const runs = [['stock 1.3', stockBin, null], ['e-p2-no-ibis-v14', v14Bin, null], ['#128 build, IS OFF', candBin, 0], ['#128 build, IS ON (1)', candBin, 1]];
  for (const [name, bin, v] of runs) console.log(JSON.stringify({ name, ...(await observe(bin, v, { ms, stock })) }));
}
