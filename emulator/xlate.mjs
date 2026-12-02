// Translate every E-PM2 (E101 v1.6) address the boot lab names to the E-P3 (E085 v1.6) build, with om-emu's own
// cross-build matcher (src/fw/xmap.mjs buildMap: windows of normalized instructions, walked pairwise; data votes from
// paired 32-bit immediates).
//   build/node/bin/node emulator/xlate.mjs > emulator/xlate.json
// Needs build/OLY_E_101_1600_0000_0000/b0.bin and build/OLY_E_085_1600_0000_0000/b0.bin (tools/oe.py unpack).
import fs from 'node:fs';
import path from 'node:path';
import { buildMap, dataBest, callBest } from '../third_party/om-emu/emu/src/fw/xmap.mjs';
import { calledOffsets } from '../third_party/om-emu/emu/src/fw/place.mjs';

const ROOT = path.resolve(new URL('..', import.meta.url).pathname);
const EMU = path.join(ROOT, 'third_party/om-emu/emu');
const A = { rom: Buffer.from(fs.readFileSync(path.join(ROOT, 'build/OLY_E_101_1600_0000_0000/b0.bin'))), base: 0x7E421020 };
const B = { rom: Buffer.from(fs.readFileSync(path.join(ROOT, 'build/OLY_E_085_1600_0000_0000/b0.bin'))), base: 0x6E601420 };
const FILES = ['src/boot/e101.mjs', 'src/boot/e101dev.mjs', 'src/boot/e101keys.mjs', 'src/boot/bootlab.mjs', 'bin/boot.mjs'];

// every address in the code (comments skipped), with the file and line it is on
const uses = new Map();
for (const f of FILES) fs.readFileSync(path.join(EMU, f), 'utf8').split('\n').forEach((line, i) => {
  const code = line.replace(/\/\/.*$/, '');
  for (const m of code.matchAll(/0x([0-9a-fA-F]{8})\b/g)) {
    const v = parseInt(m[1], 16) >>> 0;
    if (!((v >= 0x7E421020 && v < A.base + A.rom.length) || (v >= 0x60000000 && v < 0x61000000) || (v >= 0xA0000000 && v < 0xA1000000) || (v >>> 24) === 0x8F)) continue;
    if (!uses.has(v)) uses.set(v, []);
    uses.get(v).push(`${f}:${i + 1}`);
  }
});
const codeAddrs = [...uses.keys()].filter((v) => v >= A.base && v < A.base + A.rom.length);
// the lab's own addresses first, then every called function of E101, as bin/port.mjs seeds its map
const seeds = [...new Set([...codeAddrs.map((v) => v - A.base), ...calledOffsets(A.rom).keys()])];
const map = buildMap(A.rom, B.rom, { baseA: A.base, baseB: B.base, seeds, log: (s) => process.stderr.write(`xmap: ${s}\n`) });
// the instruction pairs (E101 block offset -> E085 block offset, -1 unpaired), for lookups without a 7-minute rebuild
fs.writeFileSync(path.join(ROOT, 'build/xmap-e101-e085.i32'), Buffer.from(map.code.buffer));

const hex = (v) => `0x${(v >>> 0).toString(16).toUpperCase()}`;
const out = [];
for (const [v, where] of [...uses].sort((x, y) => x[0] - y[0])) {
  const row = { e101: hex(v), where };
  if (v >= A.base && v < A.base + A.rom.length) {
    const o = v - A.base, ob = map.code[o];
    if (ob >= 0) Object.assign(row, { e085: hex(B.base + ob), how: 'paired' });
    else { const c = callBest(map.calls, o); if (c) Object.assign(row, { e085: hex(B.base + c.to), how: `calls ${c.votes}/${c.total}` }); }
  } else {
    const d = dataBest(map.data, v);
    if (d) Object.assign(row, { e085: hex(d.to), how: `votes ${d.votes}/${d.total}` });
  }
  out.push(row);
}
process.stdout.write(JSON.stringify({ stats: map.stats, addresses: out }, null, 1) + '\n');
const missing = out.filter((r) => !r.e085);
process.stderr.write(`translated ${out.length - missing.length}/${out.length}; missing: ${missing.map((r) => r.e101).join(' ')}\n`);
