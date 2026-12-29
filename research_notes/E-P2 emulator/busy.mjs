// #131 finding 2026-12-26 (black screen instead of the progress bar while a photo with a vignette is developed): the picture review's own busy
// sequence (0x6F4083DD: progress 30, screen 81; 0x6F408426: progress 100, screen 81) run in the GUI task, at its next wait for an event (0x6F3719AD) after an INFO key.
//   heavy.sh build/node/bin/node "research_notes/E-P2 emulator/busy.mjs" BIN OUT_PREFIX [DIAL]      one PGM per plane and step
import { writeFileSync } from 'node:fs';
import { openLab } from '../../emulator/ep2/live.mjs';
const [bin, out, dial = '2'] = process.argv.slice(2), lab = await openLab(bin), { e, cpu } = lab, { R, PC, SP } = cpu, h = (x) => (x >>> 0).toString(16);
e.hook(0x6F3BF9A0, 'S-DIAL', () => { R[1] = R[3] = Number(dial); });
const planes = (name) => { for (const o of [0x38, 0x34]) { const at = e.store.get(0x9BE00000 + o) ?? 0; if (!at) continue;
  const b = e.rd(((at & 0x3fffffff) | 0x40000000) >>> 0, 480 * 240), px = Buffer.alloc(76800); let n = 0;
  for (let y = 0; y < 240; y++) for (let x = 0; x < 320; x++) { const v = b[y * 480 + (x >> 1)], q = x & 1 ? v >> 4 : v & 15; px[y * 320 + x] = q * 17; n += q !== 0; }
  console.log(name, h(o), h(at), 'pixels', n); writeFileSync(`${out}-${name}-${h(o)}.pgm`, Buffer.concat([Buffer.from('P5 320 240 255\n'), px])); } };
// a chain of calls from one hook: [function, call form, d0, d1]; a0 = a1 = 0
const F = { progress: [0x6F38A414, 0, 0], screen: [0x6F3C66A2, 0xf0, 28], mode: [0x6F37CA53, 0xf0, 28], draw: [0x6F3A41DD, 0xf0, 188], close: [0x6F3A459E, 0xf0, 68] };
const steps = { busy30: [['progress', 30], ['screen', 81], ['mode', 0], ['draw', 0]], busy100: [['progress', 100], ['screen', 81], ['close', 0], ['draw', 0]] };
const STUB = 0x00030400; let todo = null, back = null;
e.hook(0x6F3719AD, 'gui-wait', () => { if (!todo) return; const list = steps[todo], name = todo; todo = null; back = R.slice();
  const c = []; let at = STUB; const put = (...b) => { c.push(...b); at += b.length; };
  for (const [f, d0] of list) { const [fn, regs, frame] = F[f];
    put(0x90, 0x00, 0x95, 0x00);                                                                   // mov 0,a0 ; mov 0,a1
    put(0x2c, d0 & 255, d0 >> 8); put(0x2d, 0, 0);                                                 // mov d0,d0 ; mov 0,d1
    const rel = Buffer.alloc(4); rel.writeInt32LE((fn - at) | 0); put(0xdd, ...rel, regs, frame); }
  e.wr(STUB, c); e.hook(at, 'busy-done', () => { console.log('chain done', e.labMs().toFixed(0)); planes(name); R.set(back); e.unhook(at); }); R[PC] = STUB; });
let t = 2000;
e.at(1900, () => planes('before'));
for (const s of Object.keys(steps)) { const at = t; e.at(at, () => e.press('info')); e.at(at + 60, () => { todo = s; e.release('info'); }); t += 700; }
const r = e.run({ maxLabMs: t, maxMs: 1e6 }); console.log(JSON.stringify(r), 'faults', e.errLog.slice(-1));
