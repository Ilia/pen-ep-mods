// #174: translate every E-P1 (E068 1.4) address that the E-P1 lab's start-up path, the E-P1 2.7 host checks and the SDK's
// stock API name to the E-P2 (E070 1.3), with om-emu's own cross-build matcher (src/fw/xmap.mjs buildMap), as
// emulator/xlate.mjs does for E101 -> E085 and research_notes/E-P2 address table/pairmap.mjs for the #127 table.
//   heavy.sh build/node/bin/node emulator/ep2/xlate.mjs > emulator/ep2/xlate-e068-e070.json
// Needs build/OLY_E_068_1402_0000_0000/b0.bin and build/OLY_E_070_1302_0000_0000/b0.bin (tools/oe.py unpack) and the
// E-P1 lab at build/ep1-lab/lab. A row is a candidate, not a fact: emulator/ep2/lab.mjs uses only the rows it lists,
// each checked there against the E070 bytes or by the run itself.
import fs from 'node:fs';
import path from 'node:path';
import { buildMap, dataBest, callBest } from '../../third_party/om-emu/emu/src/fw/xmap.mjs';
import { calledOffsets } from '../../third_party/om-emu/emu/src/fw/place.mjs';

const ROOT = path.resolve(new URL('../..', import.meta.url).pathname);
const A = { rom: fs.readFileSync(path.join(ROOT, 'build/OLY_E_068_1402_0000_0000/b0.bin')), base: 0x6F191420 };
const B = { rom: fs.readFileSync(path.join(ROOT, 'build/OLY_E_070_1302_0000_0000/b0.bin')), base: 0x6F181420 };
const LAB = 'build/ep1-lab/lab/tools/emulator/dual/';
const FILES = [
  ...['boot.mjs', 'div.mjs', 'queues.mjs', 'scpu.mjs', 'boot-keys.mjs', 'fn-assignment.mjs', 'zoom-replay.mjs'].map((f) => LAB + f),
  ...['startup-fixture.mjs', 'widgets.mjs', 'crop.mjs', 'rows.mjs', 'fnar.mjs', 'fnar-fixture.mjs', 'clean.mjs', 'replay.mjs']
    .map((f) => 'emulator/ep1/' + f),
  'sdk/bodies/e068/fw_api.toml',
];

export const inCode = (v, img) => v >= img.base && v < img.base + img.rom.length;
export const inData = (v) => (v >= 0x60000000 && v < 0x70000000) || (v >= 0xa0000000 && v < 0xb0000000);

// every 8-digit address in a source (comments after // or # skipped), with the file and line it is on
export function collect(files, read, img) {
  const uses = new Map();
  for (const f of files) read(f).split('\n').forEach((line, i) => {
    const code = line.replace(/(\/\/|#).*$/, '');
    for (const m of code.matchAll(/0x([0-9a-fA-F]{8})\b/g)) {
      const v = parseInt(m[1], 16) >>> 0;
      if (!inCode(v, img) && !inData(v)) continue;
      if (!uses.has(v)) uses.set(v, []);
      uses.get(v).push(`${f}:${i + 1}`);
    }
  });
  return uses;
}

const hex = (v) => `0x${(v >>> 0).toString(16).toUpperCase()}`;

// one row per address: a code address by its instruction pair, else by the calls to it; a data address by the votes of
// the paired instructions that hold it as an immediate
export function row(v, where, map, a, b) {
  const out = { e068: hex(v), where };
  if (inCode(v, a)) {
    const o = v - a.base, ob = map.code[o];
    if (ob >= 0) return { ...out, e070: hex(b.base + ob), how: 'paired' };
    const c = callBest(map.calls, o);
    return c ? { ...out, e070: hex(b.base + c.to), how: `calls ${c.votes}/${c.total}` } : out;
  }
  const d = dataBest(map.data, v);
  return d ? { ...out, e070: hex(d.to), how: `votes ${d.votes}/${d.total}` } : out;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const uses = collect(FILES, (f) => fs.readFileSync(path.join(ROOT, f), 'utf8'), A);
  const codeAddrs = [...uses.keys()].filter((v) => inCode(v, A));
  const seeds = [...new Set([...codeAddrs.map((v) => v - A.base), ...calledOffsets(A.rom).keys()])];
  const map = buildMap(A.rom, B.rom, { baseA: A.base, baseB: B.base, seeds, log: (s) => process.stderr.write(`xmap: ${s}\n`) });
  fs.writeFileSync(path.join(ROOT, 'build/xmap-e068-e070.i32'), Buffer.from(map.code.buffer));
  const out = [...uses].sort((x, y) => x[0] - y[0]).map(([v, where]) => row(v, where, map, A, B));
  process.stdout.write(JSON.stringify({ stats: map.stats, addresses: out }, null, 1) + '\n');
  const missing = out.filter((r) => !r.e070);
  process.stderr.write(`translated ${out.length - missing.length}/${out.length}\n`);
}
