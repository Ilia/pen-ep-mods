// Writes the E-P1 (E068) -> E-P2 (E070) instruction pair map that gen_table.py reads (build/xmap-e068-e070.i32).
// Same matcher as emulator/xlate.mjs (om-emu xmap.mjs). About 35 s.   node "research_notes/E-P2 address table/pairmap.mjs"
import fs from 'node:fs';
const R = new URL('../../', import.meta.url).pathname;
const { buildMap } = await import(R + 'third_party/om-emu/emu/src/fw/xmap.mjs');
const { calledOffsets } = await import(R + 'third_party/om-emu/emu/src/fw/place.mjs');
const A = { rom: fs.readFileSync(R + 'build/OLY_E_068_1402_0000_0000/b0.bin'), base: 0x6F191420 };
const B = { rom: fs.readFileSync(R + 'build/OLY_E_070_1302_0000_0000/b0.bin'), base: 0x6F181420 };
const map = buildMap(A.rom, B.rom, { baseA: A.base, baseB: B.base, seeds: [...calledOffsets(A.rom).keys()] });
fs.writeFileSync(R + 'build/xmap-e068-e070.i32', Buffer.from(map.code.buffer));
