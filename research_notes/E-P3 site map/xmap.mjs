// Cross-build pair map between two TruePic VI bodies with om-emu's matcher (src/fw/xmap.mjs buildMap), seeded with every
// called function of body A. Writes, for lookups without a rebuild:
// (all under build/e3map/, never through the build/xmap-* symlinks that point into another checkout)
//   build/e3map/xmap-<a>-<b>.i32       code pairs, i32 per block-0 offset of A: the paired offset in B, or -1
//   build/e3map/xmap-<a>-<b>.data.json data votes: [[va, vb, votes, total], ...] for every A data word with total >= 2
//   build/e3map/xmap-<a>-<b>.calls.json call votes: [[oa, ob, votes, total], ...] (block offsets) for unpaired call targets
// Usage (a heavy job, about 7 minutes):
//   heavy.sh build/node/bin/node "research_notes/E-P3 site map/xmap.mjs" e086 e085
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(new URL('../..', import.meta.url).pathname);
// om-emu: this worktree's submodule when it is checked out, else OM_EMU (a read-only checkout elsewhere)
const EMU = [path.join(ROOT, 'third_party/om-emu'), process.env.OM_EMU || ''].find((d) => d && fs.existsSync(path.join(d, 'emu/src/fw/xmap.mjs')));
if (!EMU) { process.stderr.write('om-emu not found: init third_party/om-emu or set OM_EMU\n'); process.exit(2); }
const { buildMap, dataBest, callBest } = await import(path.join(EMU, 'emu/src/fw/xmap.mjs'));
const { calledOffsets } = await import(path.join(EMU, 'emu/src/fw/place.mjs'));
const BODIES = {
  e085: { stem: 'OLY_E_085_1600_0000_0000', base: 0x6E601420 },
  e086: { stem: 'OLY_E_086_1600_0000_0000', base: 0x6E601420 },
  e101: { stem: 'OLY_E_101_1600_0000_0000', base: 0x7E421020 },
};
const [ka, kb] = process.argv.slice(2);
if (!BODIES[ka] || !BODIES[kb]) { process.stderr.write(`usage: xmap.mjs <${Object.keys(BODIES)}> <same>\n`); process.exit(2); }
const load = (k) => ({ rom: Buffer.from(fs.readFileSync(path.join(ROOT, 'build', BODIES[k].stem, 'b0.bin'))), base: BODIES[k].base });
const A = load(ka), B = load(kb);
const seeds = [...calledOffsets(A.rom).keys()];
const map = buildMap(A.rom, B.rom, { baseA: A.base, baseB: B.base, seeds, log: (s) => process.stderr.write(`xmap: ${s}\n`) });
fs.mkdirSync(path.join(ROOT, 'build', 'e3map'), { recursive: true });
const out = path.join(ROOT, 'build', 'e3map', `xmap-${ka}-${kb}`);
fs.writeFileSync(`${out}.i32`, Buffer.from(map.code.buffer));
const data = [];
for (const va of map.data.keys()) { const d = dataBest(map.data, va); if (d && d.total >= 2) data.push([va >>> 0, d.to >>> 0, d.votes, d.total]); }
fs.writeFileSync(`${out}.data.json`, JSON.stringify(data));
const calls = [];
for (const oa of map.calls.keys()) { const c = callBest(map.calls, oa); if (c) calls.push([oa, c.to, c.votes, c.total]); }
fs.writeFileSync(`${out}.calls.json`, JSON.stringify(calls));
process.stderr.write(`stats ${JSON.stringify(map.stats)}; data ${data.length}; calls ${calls.length}\n`);
