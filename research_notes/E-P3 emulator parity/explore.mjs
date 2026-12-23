#!/usr/bin/env node
// #175 evidence: how far the stock E-P3 (E085 1.6) start runs in the om-emu boot lab (emulator/e085/e085.mjs) toward live
// view, with each stand-in choice. Read-only on the image; prints a report, optionally a PNG of the composed screen.
//   build/node/bin/node "research_notes/E-P3 emulator parity/explore.mjs" BIN [--ms 4000] [--take-fake none|19,..]
//       [--api-fake none|Q:C,..] [--cam] [--img] [--png FILE] [--watch HEX:NAME]...
// Heavy (an emulator run): only through .pen-heavy-tools/heavy.sh.
import path from 'node:path';
import fs from 'node:fs';

const OM = new URL('../../third_party/om-emu/emu/', import.meta.url);
const [binFile, ...rest] = process.argv.slice(2);
const opt = (n, d) => { const i = rest.indexOf(n); return i < 0 ? d : rest[i + 1]; };
const has = (n) => rest.includes(n);
const watches = rest.flatMap((x, i) => (rest[i - 1] === '--watch' ? [x] : []));
const { MODELS } = await import(new URL('src/fw/models.mjs', OM).href);
const { FACTS, PORTS } = await import(new URL('src/fw/ports.mjs', OM).href);
MODELS.E085 = { ...MODELS.E101, name: 'E-P3', bin: 'OLY_E_085_1600_0000_0000.BIN', image_base: 0x6E601420, rom_len: 0xD7FFC0,
  rom_sha256: 'cbb40cf70deebd5371cc11e52a011efe4738ab245f18634e4cface57070343de' };
FACTS.E085 = structuredClone(FACTS.E101); FACTS.E085.board.vector_page = 0x6E610000; PORTS.E085 = {};
process.env.OM_EMU_MODEL = 'E085';
const host = await import(new URL('host/boot.mjs', OM).href);
const { compose } = await import(new URL('src/boot/e101screen.mjs', OM).href);
const { createE085, tasks } = await import('../../emulator/e085/e085.mjs');
const { S, R, D0, MDR } = await import(new URL('src/boot/bootlab.mjs', OM).href);
const list = (s, f) => (s === undefined ? undefined : s === 'none' ? [] : s.split(',').filter(Boolean).map(f));
const fw = host.readBin(binFile, 'E085');
const o = { rom: fw.rom, blocks: fw.blocks, cam: has('--cam'), img: has('--img') };
if (opt('--take-fake') !== undefined) o.takeFake = list(opt('--take-fake'), (x) => parseInt(x, 16));
if (opt('--api-fake') !== undefined) o.apiFake = list(opt('--api-fake'), (x) => x);
const e = createE085(o);
for (const b of [0x99100000, 0x98A00000, 0x9A800000, 0x9AC00000]) e.block(b, '? (boot-e085.mjs E085_BLOCKS)');
for (const p of [0x2, 0x3]) e.pins.set(p, 1);
// the task names: {u16 id, char[24]} records, name = names[(id & 0x7fff) - 1] (the E-PM2's layout, docs/reference/firmware-map.md)
const names = new Map();
{ const b = Buffer.from(fw.rom.buffer, fw.rom.byteOffset, fw.rom.length), base = 0x6E601420; let at = b.indexOf(Buffer.from('MOV_TASK\0')) - 2;
  while (b.readUInt16LE(at - 26) === b.readUInt16LE(at) - 1 && b[at - 24] >= 0x41) at -= 26;
  for (let k = 0; k < 400 && b[at + 2] >= 0x30; k++, at += 26) names.set(b.readUInt16LE(at), b.subarray(at + 2, at + 26).toString('latin1').split('\0')[0]);
  console.log('task name table at', (base + at - 26 * names.size).toString(16), names.size, 'names'); }
const reach = {};
for (const w of watches) { const [p, ...n] = w.split(':'); const pc = parseInt(p, 16); e.hook(pc, 'w' + p, () => { const k = n.join(':') || p; reach[k] ??= { first: e.labMs().toFixed(1), n: 0, d0: [] }; reach[k].n++; if (reach[k].d0.length < 6) reach[k].d0.push((R[D0] >>> 0).toString(16) + '<' + (R[MDR] >>> 0).toString(16)); }); }
const osdDst = new Map();
e.osd.trace = (w) => { const k = (w[0] & 0xff).toString(16) + ' ' + ((((w[0] & 0x60000000) >>> 0) + ((((w[0]&0xff)===0x20 ? w[3] : w[2]) >>> 3))) >>> 0).toString(16).slice(0, 5); osdDst.set(k, (osdDst.get(k) || 0) + 1); };
const t0 = Date.now();
let r; try { r = e.run({ maxLabMs: Number(opt('--ms', 4000)), maxMs: 900000 }); } catch (x) { r = { why: 'exception', message: String(x.message).slice(0, 300) }; }
console.log('stop', JSON.stringify(r), 'lab ms', e.labMs().toFixed(1), 'wall ms', Date.now() - t0, 'insns', S.insns, 'cpu1', e.m.cores.state().insns);
console.log('console tail:', e.console.split('\n').filter((l) => !/TAG_NOT_EXIST|^ 0000/.test(l)).slice(-25).join(' | '));
for (const c of [0, 1]) {
  try { console.log(`cpu${c} tasks:\n  ` + tasks(e, c).filter((t) => t.state !== 'DMT').map((t) => `${(t.id & 0xffff).toString(16)} ${names.get((t.id & 0x7fff) - 1) ?? '?'} ${t.state} entry ${t.entry.toString(16)}`).join('\n  ')); } catch (x) { console.log('tasks', x.message); }
}
console.log('take log:', e.takeLog.slice(0, 40).join(' ; '));
console.log('api log:', e.apiLog.slice(0, 30).join(' ; '));
console.log('cam log:', e.camLog.slice(0, 20).join(' ; '));
console.log('img jobs:', e.imgLog.length, e.imgLog.slice(0, 5).join(' ; '));
console.log('quick start log:', e.fastLog.join(' | '));
console.log('events:', e.evLog.length, 'last', e.evLog.slice(-8).map((x) => x[1]).join(','));
console.log('errors:', e.errLog.length, e.errLog.slice(0, 8).join(' ; '));
console.log('osd: runs', e.osd.runs, 'cmds', e.osd.cmds, 'bitmaps', e.osd.bitmaps, 'notes', e.osd.log.slice(0, 4).join(' / '));
console.log('frames', e.vsc.frames, 'pwm duty', e.pwmDuty, 'refused', e.denied.slice(0, 6).map(([d, a, w, pc]) => `${d} ${(a >>> 0).toString(16)} pc ${(pc >>> 0).toString(16)}`).join(', '));
console.log('hooks hit:', [...e.hooks.values()].filter((h) => h.count).map((h) => `${h.name} x${h.count}`).join(', '));
console.log('osd destinations (op, address prefix):', JSON.stringify([...osdDst].slice(0, 30)));
console.log('display regs 0x40..0x60:', [0x40,0x44,0x48,0x4c,0x50,0x54,0x58,0x5c].map((o) => (e.store.get(0x9A900000 + o) ?? 0).toString(16)).join(' '));
console.log('watched:', JSON.stringify(reach));
const shot = compose(e);
console.log('screen planes drawn:', JSON.stringify(shot.stats));
if (opt('--png')) { host.writePng(opt('--png'), shot); console.log('png', path.resolve(opt('--png'))); }
fs.writeSync(1, '');
