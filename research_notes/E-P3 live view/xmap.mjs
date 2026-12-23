// Cross-build instruction map between two main-code blocks with om-emu's matcher (src/fw/xmap.mjs buildMap), seeded with
// every called function of build A (as emulator/xlate.mjs does for E101 -> E085). Writes
//   OUT.i32       Int32 per block-0 offset of A: the paired offset in B, or -1
//   OUT.data.json {va: [vb, votes, total]} best data vote per 32-bit immediate of A (RAM cells, tables, strings)
//   build/node/bin/node "research_notes/E-P3 live view/xmap.mjs" OM_EMU_DIR A.bin 0xBASEA B.bin 0xBASEB OUT
// Heavy (minutes): run it only through .pen-heavy-tools/heavy.sh.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [omemu, fa, ba, fb, bb, out] = process.argv.slice(2);
const { buildMap, dataBest } = await import(pathToFileURL(path.join(omemu, 'emu/src/fw/xmap.mjs')));
const { calledOffsets } = await import(pathToFileURL(path.join(omemu, 'emu/src/fw/place.mjs')));
const A = { rom: Buffer.from(fs.readFileSync(fa)), base: parseInt(ba, 16) };
const B = { rom: Buffer.from(fs.readFileSync(fb)), base: parseInt(bb, 16) };
const seeds = [...calledOffsets(A.rom).keys()];
const map = buildMap(A.rom, B.rom, { baseA: A.base, baseB: B.base, seeds, log: (s) => process.stderr.write(`xmap: ${s}\n`) });
fs.writeFileSync(`${out}.i32`, Buffer.from(map.code.buffer));
const data = {};
for (const va of map.data.keys()) { const d = dataBest(map.data, va); if (d) data[va >>> 0] = [d.to >>> 0, d.votes, d.total]; }
fs.writeFileSync(`${out}.data.json`, JSON.stringify(data));
let paired = 0; for (const v of map.code) if (v >= 0) paired++;
process.stderr.write(`paired ${paired} bytes-offsets; ${Object.keys(data).length} data values; ${JSON.stringify(map.stats)}\n`);
