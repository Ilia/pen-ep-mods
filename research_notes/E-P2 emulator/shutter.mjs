// #131 finding 2026-12-26: a full shutter press in the lab (events 0x02000100 half, 0x02000101 full, handed to the GUI task as the answer of its own event wait 0x6F3719AD) and what the
// picture review does: its busy flag 0x604582D1, its handlers and the screens. The capture itself is not modelled: the review's own events
// are posted by hand (EVENTS, hex, at 300 ms steps).   heavy.sh node "research_notes/E-P2 emulator/shutter.mjs" BIN OUT ARTCODE [EVENTS]
import { writeFileSync } from 'node:fs';
import { openLab, stopAtIdle, callAt, A, CALL } from '../../emulator/ep2/live.mjs';
const [bin, out, art, evs = ''] = process.argv.slice(2), lab = await openLab(bin), { e, cpu } = lab, { R } = cpu, h = (x) => (x >>> 0).toString(16);
e.hook(0x6F3BF9A0, 'S-DIAL', () => { R[1] = R[3] = 2; });
e.run({ maxLabMs: 1900, maxMs: 1e6 }); stopAtIdle(lab);
callAt(lab, A.infoSet, CALL.set, { 0: 37, 1: Number(art) });
const names = { 0x6F4099EF: 'U2', 0x6F40805C: 'done-a', 0x6F4080B0: 'done-b', 0x6F408178: 'ready', 0x6F408925: 'review-draw', 0x6F4082C0: 'review-start', 0x6F38A414: 'progress', 0x6F3C66A2: 'screen', 0x6F4067E8: 'take' };
for (const [pc, n] of Object.entries(names)) e.hook(Number(pc), n, () => { console.log(e.labMs().toFixed(1), n, 'd0', h(R[0]), 'flag', e.r8(0x604582D1), 'from', h(R[cpu.MDR])); });
let last = -1; e.hook(0x6F371C64, 'gui-post', () => { console.log(e.labMs().toFixed(1), 'gui-post', h(R[0])); });
e.hook(0x6F1C2CA7, 'key-post', () => { console.log(e.labMs().toFixed(1), 'key-post', h(R[0])); });
const shot = (n) => { const b = e.rd(((e.store.get(0x9BE00038) & 0x3fffffff) | 0x40000000) >>> 0, 480 * 240), px = Buffer.alloc(76800); let c = 0;
  for (let y = 0; y < 240; y++) for (let x = 0; x < 320; x++) { const v = b[y * 480 + (x >> 1)], q = x & 1 ? v >> 4 : v & 15; px[y * 320 + x] = q * 17; c += q !== 0; }
  console.log(e.labMs().toFixed(1), 'shot', n, 'pixels', c, 'flag', e.r8(0x604582D1)); writeFileSync(`${out}-${n}.pgm`, Buffer.concat([Buffer.from('P5 320 240 255\n'), px])); };
const queue = ['2000100', '2000101', ...evs.split(',').filter(Boolean)].map((x) => parseInt(x, 16));
let n = 0, armed = false;
e.hook(0x6F3719AD, 'gui-wait', () => { if (!armed) return; armed = false; const ev = queue.shift(); console.log(e.labMs().toFixed(1), 'EVENT', h(ev)); e.ret(ev); });
while (queue.length) {
  const left = queue.length, t = e.labMs(); armed = true;
  e.at(t + 5, () => e.press('info')); e.at(t + 65, () => e.release('info'));       // a key wakes the task, its event stays queued
  const q = e.run({ maxLabMs: 300, maxMs: 1e6 }); if (q.why !== 'labtime') console.log(JSON.stringify(q)); shot(n++);
  if (queue.length === left) { console.log('GUI task never waited again'); break; }
}
console.log(e.errLog.slice(4).join('\n'));
