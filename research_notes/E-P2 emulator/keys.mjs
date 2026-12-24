// #176 research: press keys in stock live view and look: node keys.mjs OUTDIR key@ms,key@ms.. [ms] [watch pcs hex,..] ; one PGM per
// key 280 ms after its press, the GUI key events (0x6F3719AD's returns) and the watched functions.
import { writeFileSync } from 'node:fs';
import { openLab, readCells, A } from '../../emulator/ep2/live.mjs';
const [out, keys, ms = '4000', watch = ''] = process.argv.slice(2);
const { e, cpu } = await openLab(process.env.BIN ?? 'firmware/OLY_E_070_1302_0000_0000.BIN', process.env.LANG_ID ? { language: Number(process.env.LANG_ID) } : {});
const h = (v) => (v >>> 0).toString(16), seen = {};
for (const a of watch.split(',').filter(Boolean)) { const pc = parseInt(a, 16), prev = e.hooks.get(pc)?.fn; e.hook(pc, a, (l, p) => { const k = `${a} d0=${h(cpu.R[0])} from ${h(cpu.R[cpu.MDR])}`; if (!(seen[k] = (seen[k] ?? 0) + 1) || seen[k] === 1) console.log(e.labMs().toFixed(0), k); return prev?.(l, p); }); }
const events = [];
e.hook(0x6F1C2CA7, 'key-post', () => { events.push(`${e.labMs().toFixed(0)}:${h(cpu.R[0])}`); });
const shot = (name) => {
  const b = e.rd(((e.store.get(0x9BE00038) & 0x3fffffff) | 0x40000000) >>> 0, 480 * 240), px = Buffer.alloc(320 * 240);
  for (let y = 0; y < 240; y++) for (let x = 0; x < 320; x++) { const v = b[y * 480 + (x >> 1)]; px[y * 320 + x] = ((x & 1) ? v >> 4 : v & 15) * 17; }
  writeFileSync(`${out}/${name}.pgm`, Buffer.concat([Buffer.from('P5 320 240 255\n'), px]));
};
for (const [i, kv] of keys.split(',').filter(Boolean).entries()) {
  const [k, t] = kv.split('@');
  e.at(Number(t), () => e.press(k)); e.at(Number(t) + 60, () => e.release(k));
  e.at(Number(t) + 280, () => { shot(`${i}-${k}`); console.log(e.labMs().toFixed(0), k, JSON.stringify(readCells(e))); });
}
const r = e.run({ maxLabMs: Number(ms), maxMs: 1e6 });
console.log(JSON.stringify(r), h(r.pc ?? 0), e.regs(), e.stderrTail(300));
console.log(r.why, 'events', events.join(' '), 'marks', e.hooks.get(A.battMark)?.count);
console.log(Object.entries(seen).map(([k, n]) => `${k} x${n}`).join('\n'));
console.log(e.errLog.slice(3).join('\n'), 'denied', e.denied.length);
