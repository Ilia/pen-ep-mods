// #176: translate every E-PM2 (E101 1.6) address om-emu's boot lab names to the E-P2 (E070 1.3), with om-emu's own cross-build
// matcher (as emulator/xlate.mjs does for the E-P3). The E070 kernel and drivers are the E101's family, its device blocks are the
// E-P1's, so the MMIO words are voted too.
//   heavy.sh build/node/bin/node emulator/ep2/xlate101.mjs > emulator/ep2/xlate-e101-e070.json
// Needs build/OLY_E_101_1600_0000_0000/b0.bin and build/OLY_E_070_1302_0000_0000/b0.bin (tools/oe.py unpack). Writes the
// instruction pairs to build/xmap-e101-e070.i32 (E101 block offset -> E070 block offset, -1 unpaired) for find101.py.
import fs from 'node:fs';
import path from 'node:path';
import { buildMap, dataBest, callBest } from '../../third_party/om-emu/emu/src/fw/xmap.mjs';
import { calledOffsets } from '../../third_party/om-emu/emu/src/fw/place.mjs';

const ROOT = path.resolve(new URL('../..', import.meta.url).pathname);
const EMU = path.join(ROOT, 'third_party/om-emu/emu');
const A = { rom: fs.readFileSync(path.join(ROOT, 'build/OLY_E_101_1600_0000_0000/b0.bin')), base: 0x7E421020 };
const B = { rom: fs.readFileSync(path.join(ROOT, 'build/OLY_E_070_1302_0000_0000/b0.bin')), base: 0x6F181420 };
const FILES = ['src/boot/e101.mjs', 'src/boot/e101dev.mjs', 'src/boot/e101keys.mjs', 'src/boot/bootlab.mjs', 'bin/boot.mjs'];

const uses = new Map();
for (const f of FILES) fs.readFileSync(path.join(EMU, f), 'utf8').split('\n').forEach((line, i) => {
  for (const m of line.matchAll(/0x([0-9a-fA-F]{8})\b/g)) {           // comments too: they name the evidence addresses
    const v = parseInt(m[1], 16) >>> 0;
    if (v < 0x47000000 || v >= 0xB0000000 || (v >= 0x48000000 && v < 0x60000000)) continue;
    if (!uses.has(v)) uses.set(v, []);
    uses.get(v).push(`${f}:${i + 1}`);
  }
});
const inA = (v) => v >= A.base && v < A.base + A.rom.length;
const seeds = [...new Set([...[...uses.keys()].filter(inA).map((v) => v - A.base), ...calledOffsets(A.rom).keys()])];
const map = buildMap(A.rom, B.rom, { baseA: A.base, baseB: B.base, seeds, log: (s) => process.stderr.write(`xmap: ${s}\n`) });
fs.writeFileSync(path.join(ROOT, 'build/xmap-e101-e070.i32'), Buffer.from(map.code.buffer));
// all 32-bit data votes (cells, MMIO, tables), for lookups without a rebuild
fs.writeFileSync(path.join(ROOT, 'build/votes-e101-e070.json'), JSON.stringify([...map.data].map(([k, m]) => [k, [...m].sort((x, y) => y[1] - x[1]).slice(0, 4)])));

const hex = (v) => `0x${(v >>> 0).toString(16).toUpperCase()}`;
const out = [];
for (const [v, where] of [...uses].sort((x, y) => x[0] - y[0])) {
  const row = { e101: hex(v), where };
  if (inA(v)) {
    const ob = map.code[v - A.base], c = callBest(map.calls, v - A.base);
    if (ob >= 0) Object.assign(row, { e070: hex(B.base + ob), how: 'paired' });
    else if (c) Object.assign(row, { e070: hex(B.base + c.to), how: `calls ${c.votes}/${c.total}` });
  } else {
    const d = dataBest(map.data, v);
    if (d) Object.assign(row, { e070: hex(d.to), how: `votes ${d.votes}/${d.total}` });
  }
  out.push(row);
}
process.stdout.write(JSON.stringify({ stats: map.stats, addresses: out }, null, 1) + '\n');
const missing = out.filter((r) => !r.e070);
process.stderr.write(`translated ${out.length - missing.length}/${out.length}\n`);
