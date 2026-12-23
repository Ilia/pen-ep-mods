// #176 research: the first OSD command lists the E070 starts (words before decoding).
import { openBody } from '../../emulator/ep2/lab.mjs';
const { e } = await openBody('firmware/OLY_E_070_1302_0000_0000.BIN', { cam: true });
let n = 0; const h = (v) => (v >>> 0).toString(16).padStart(8, '0');
e.wHooks.set(0x9CC00024, (v) => { if (n++ >= 12) return; const b = e.osd.cpu(e.store.get(0x9CC00018) ?? 0);
  console.log(e.labMs().toFixed(1), 'start', v, 'list', h(b), 'cnt', e.store.get(0x9CC00038), e.store.get(0x9CC0003C), (b === 0x40000000 ? ["-"] : Array.from({ length: 40 }, (_, i) => h(e.r32(b + 4 * i)))).join(' '), '| fifo', e.osd.fifo.slice(0, 12).map(h).join(' ')); });
e.run({ maxLabMs: 1200, maxMs: 1e6 });
