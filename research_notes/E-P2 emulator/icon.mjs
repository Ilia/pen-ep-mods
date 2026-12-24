// #176 research: which routine gives the stock live-view battery icon: node icon.mjs [routine hex, answer]; prints the icon's pixels.
// 6f3a6721 255 blanks it (colour 15), 6f3a6721 75 draws three quarters, 6f3a5374 255 changes nothing (never called).
import { openLab, readCells } from '../../emulator/ep2/live.mjs';
const [pc, val] = process.argv.slice(2);
const { e, cpu } = await openLab('firmware/OLY_E_070_1302_0000_0000.BIN', {});
let n = 0; if (pc) e.hook(parseInt(pc, 16), 'x', () => { n++; e.ret(Number(val)); });
e.run({ maxLabMs: 1200, maxMs: 1e6 });
const base = ((e.store.get(0x9BE00038) & 0x3fffffff) | 0x40000000) >>> 0; let px = 0;
for (let y = 0; y < 16; y++) for (const b of e.rd(base + y * 480 + 144, 16)) px += (b & 15 ? 1 : 0) + (b >> 4 ? 1 : 0);
console.log(pc, val, 'calls', n);
for (let y = 1; y < 15; y++) console.log(Array.from({ length: 28 }, (_, x) => { const q = 292 + x, b = e.r8(base + y * 480 + (q >> 1)); const v = q & 1 ? b >> 4 : b & 15; return v ? v.toString(16) : '.'; }).join(''));
