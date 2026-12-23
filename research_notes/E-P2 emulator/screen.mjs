// #176 research: the E070's 4-bpp OSD plane after N ms of lab time as a PGM (palette index x 16), to look at the drawn text.
//   heavy.sh node "research_notes/E-P2 emulator/screen.mjs" OUT.pgm [ms] [plane hex]
import { writeFileSync } from 'node:fs';
import { openBody } from '../../emulator/ep2/lab.mjs';
const [out, ms = '1500', plane] = process.argv.slice(2);
const { e } = await openBody('firmware/OLY_E_070_1302_0000_0000.BIN', { cam: true });
e.run({ maxLabMs: Number(ms), maxMs: 1e6 });
const h = (v) => (v >>> 0).toString(16);
console.log('osd', e.osd.runs, e.osd.cmds, e.osd.bitmaps, e.osd.log.slice(0, 6), [...e.osd.unknown]);
console.log('display', [...e.store].filter(([a]) => a >>> 20 === 0x9be && (a & 0xfff) < 0x200).map(([a, v]) => `${h(a)}=${h(v)}`).join(' '));
const base = plane ? parseInt(plane, 16) : e.r32(0) || 0x6f010000, W = 960, H = 720, b = e.rd(base, W * H / 2), px = Buffer.alloc(W * H);
for (let i = 0; i < W * H; i++) px[i] = ((i & 1) ? b[i >> 1] >> 4 : b[i >> 1] & 15) * 17;
writeFileSync(out, Buffer.concat([Buffer.from(`P5 ${W} ${H} 255\n`), px]));
