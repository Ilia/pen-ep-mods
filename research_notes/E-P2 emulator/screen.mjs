// #176 research: the E070's 4-bpp OSD plane after N ms of lab time as a PGM (palette index x 16), to look at the drawn text.
//   heavy.sh node "research_notes/E-P2 emulator/screen.mjs" OUT.pgm [ms] [plane hex] [card folder]
import { writeFileSync } from 'node:fs';
import { openBody, cardImage } from '../../emulator/ep2/lab.mjs';
const [out, ms = '1500', plane, card] = process.argv.slice(2);
const { e, cpu } = await openBody('firmware/OLY_E_070_1302_0000_0000.BIN', card ? { card: await cardImage(card), rtc: 1767225600 } : {});
const evs = []; e.hook(0x6F3DE6C1, 'ev', () => { evs.push(`${e.labMs().toFixed(1)}:${(cpu.R[0] >>> 0).toString(16)}`); });
for (const kv of (process.env.PINS ?? '').split(',').filter(Boolean)) { const [k, v] = kv.split(':'); e.pins.set(parseInt(k, 16), Number(v)); }
if (process.env.PORTS) e.ports = Number(process.env.PORTS);
e.run({ maxLabMs: Number(ms), maxMs: 1e6 });
const h = (v) => (v >>> 0).toString(16);
console.log('events', evs.join(' '), 'frames', e.front.frames);
console.log('osd', e.osd.runs, e.osd.cmds, e.osd.bitmaps, e.osd.log.slice(0, 6), [...e.osd.unknown]);
console.log('display', [...e.store].filter(([a]) => a >>> 20 === 0x9be && (a & 0xfff) < 0x200).map(([a, v]) => `${h(a)}=${h(v)}`).join(' '));
const base = plane ? parseInt(plane, 16) : e.r32(0) || 0x6f010000, W = 960, H = 720, b = e.rd(base, W * H / 2), px = Buffer.alloc(W * H);
for (let i = 0; i < W * H; i++) px[i] = ((i & 1) ? b[i >> 1] >> 4 : b[i >> 1] & 15) * 17;
writeFileSync(out, Buffer.concat([Buffer.from(`P5 ${W} ${H} 255\n`), px]));
