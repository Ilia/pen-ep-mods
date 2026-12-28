#!/usr/bin/env node
// The E-P3 (E085 v1.6) in om-emu's boot lab: the same report and update runs as om-emu's bin/boot.mjs for the E-PM2,
// on the generated body emulator/e085/e085.mjs. om-emu is not changed: the model E085 is registered at run time, a copy
// of E101's entry (the same E118-family board) with E085's own main block, image base and vector page.
//   build/node/bin/node emulator/boot-e085.mjs report BIN [--ms 2000]
//   build/node/bin/node emulator/boot-e085.mjs update BIN --card DIR [--ms 3000] [--watch HEX:NAME]...
import path from 'node:path';
import { checkBootRun } from './e085/boot-result.mjs';
import { checkPreload } from './e085/preload.mjs';
import { resetInputs } from './e085/reset-inputs.mjs';
import { observeEvents } from './e085/boot-events.mjs';

const OM = new URL('../third_party/om-emu/emu/', import.meta.url);
// E085 1.6 decoded MAIN; don't depend on a separately extracted build/ tree.
const STOCK = { len: 0xD7FFC0, sha256: 'cbb40cf70deebd5371cc11e52a011efe4738ab245f18634e4cface57070343de' };
const BASE = 0x6E601420, VECTOR_PAGE = 0x6E610000;        // bodies/e-p3/NOTES.md check 2; om-emu facts.mjs vectorPage

const [cmd, binFile, ...rest] = process.argv.slice(2);
const opt = (name, dflt) => { const i = rest.indexOf(name); return i < 0 ? dflt : rest[i + 1]; };
const watches = rest.flatMap((x, i) => (rest[i - 1] === '--watch' ? [x] : []));
if (!['report', 'update'].includes(cmd) || !binFile) { console.error('usage: boot-e085.mjs report|update BIN [--ms N] [--card DIR] [--watch HEX:NAME]'); process.exit(2); }

// the model, before anything that reads it is imported
const { MODELS } = await import(new URL('src/fw/models.mjs', OM).href);
const { FACTS, PORTS } = await import(new URL('src/fw/ports.mjs', OM).href);
MODELS.E085 = { ...MODELS.E101, name: 'E-P3', bin: 'OLY_E_085_1600_0000_0000.BIN', image_base: BASE, rom_len: STOCK.len, rom_sha256: STOCK.sha256 };
FACTS.E085 = structuredClone(FACTS.E101);
FACTS.E085.board.vector_page = VECTOR_PAGE;
PORTS.E085 = {};                                           // no HLE lab address table: the boot lab names its own
process.env.OM_EMU_MODEL = 'E085';

const host = await import(new URL('host/boot.mjs', OM).href);
const { buildFat16 } = await import(new URL('src/boot/e101card.mjs', OM).href);
const { createE085, tasks } = await import('./e085/e085.mjs');
const { S } = await import(new URL('src/boot/bootlab.mjs', OM).href);
const cpu = await import(new URL('src/core/cpu.mjs', OM).href);

const fw = host.readBin(binFile, 'E085');
checkPreload(fw.rom);
const card = opt('--card') ? buildFat16(host.folderTree(opt('--card'))).img : null;
const e = createE085({ rom: fw.rom, blocks: fw.blocks, card });
// MMIO blocks the E-P3 uses and the E-PM2 does not: plain storage (H-PLAINREG), each found by a refused access
const E085_BLOCKS = [
  [0x99100000, '? (first write from 0x6e88c18b)'],
  [0x98A00000, '? (first read from 0x6e8923e6)'],
  [0x9A800000, '? (first write from 0x6eb7a7be)'],
  [0x9AC00000, '? (first read 0x9ac00004 from 0x6f34adb2)'],
];
// E085_EXTRA=hex,hex,...: more plain blocks for a trial run (emulator/find-blocks.sh); a block it finds goes above
for (const h of (process.env.E085_EXTRA || '').split(',').filter(Boolean)) E085_BLOCKS.push([parseInt(h, 16), '? (trial)']);
for (const [base, name] of E085_BLOCKS) e.block(base, name);
// the E-P3's key inputs read through S-GIOIN (polled every 10 ms at start): released = 1. --pins HEX:LEVEL,... sets
// any pin for a trial run
resetInputs(e, card);
for (const kv of (opt('--pins', '') || '').split(',').filter(Boolean)) { const [k, v] = kv.split(':'); e.pins.set(parseInt(k, 16), Number(v)); }
const labMs = () => e.labMs();
// the console, prm tag messages left out, each line cut at 200 characters, at most 400 lines (the updater's end screen
// prints SW_ON without a break while it waits for the power switch)
const CON = (s) => s.split('\n').filter((l) => !/TAG_NOT_EXIST|^ 0000/.test(l)).map((l) => l.slice(0, 200)).slice(0, 400);
const taskStates = (c) => { const by = {}; for (const t of tasks(e, c)) by[t.state] = (by[t.state] || 0) + 1; return JSON.stringify(by); };
process.stderr.write(`image: ${path.basename(binFile)} ${fw.stock ? '(stock)' : `(main block ${fw.sha256.slice(0, 16)}, not stock)`}\n`);

function bootReport() {
  const events = observeEvents(e, cpu);
  const t0 = Date.now();
  let r;
  try { r = e.run({ maxLabMs: Number(opt('--ms', 2000)), maxMs: 300000 }); } catch (x) { r = { why: 'exception', message: String(x.message).slice(0, 300) }; }
  console.log('stop:', JSON.stringify(r), '| lab ms', labMs().toFixed(1), '| wall ms', Date.now() - t0, '| insns cpu0', S.insns, 'cpu1', e.m.cores.state().insns);
  console.log('console (' + CON(e.console).length + ' lines):\n  ' + CON(e.console).join('\n  '));
  console.log('boot marks:', e.marks.length, 'last', e.marks.slice(-3).map((m) => m[0]).join(' '));
  for (const c of [0, 1]) { try { console.log(`cpu${c} tasks:`, taskStates(c)); } catch (x) { console.log(`cpu${c} tasks: (unreadable: ${x.message})`); } }
  console.log('application events taken:', events());
  console.log('application API:', e.apiLog.map(line => line.slice(line.indexOf(' ') + 1)).join(' ; '));
  console.log('firmware error log entries:', e.errLog.length, e.errLog.slice(0, 5).join(' ; '));
  console.log('stand-ins and observers hit:', [...e.hooks.values()].filter((h) => h.count).map((h) => `${h.name} x${h.count}`).join(', '));
  console.log('GIO pins read:', [...e.pinReads].map(([k, n]) => `0x${k.toString(16)}x${n}`).join(' '));
  console.log('I2C transfers', e.i2cLog.length, '| SIO client transfers', e.sioLog.length, '| BC transactions', e.bcLog.length, '| SD commands', e.sdLog.length, '| refused MMIO', e.denied.length);
  if (e.denied.length) console.log('refused MMIO:', e.denied.slice(0, 8).map(([d, a, w, pc]) => `${d} 0x${(a >>> 0).toString(16)}/${w} pc 0x${(pc >>> 0).toString(16)}`).join(', '));
  const c1 = e.m.cores.state();
  console.log('cpu1:', c1.parked ? 'PARKED ' + c1.parked : (c1.halted ? 'idle' : 'running'), '| problems:', e.m.cores.problem()?.message ?? 'none');
  // the E-P3's start ends with Usr1_3 and ':-)' (the E-PM2's with Usr4 and ':-)'), and must not take the updater's branch
  checkBootRun(e, r);
  const ok = /Usr1_3/.test(e.console) && e.console.includes(':-)') && !e.console.includes('[usr]firmup');
  console.log(ok ? 'STAGE 2: PASS (kernel on both cores, Usr1..Usr1_3 done, tasks scheduled, no fault)' : 'STAGE 2: FAIL');
  return ok;
}

if (cmd === 'report') process.exit(bootReport() ? 0 : 1);

// update: OK held (pin 0x3: held at power-on it sends the E-P3 into [usr]firmup, released it does not), the update
// file on the card
const W = { '6e73f3cd': 'FIRMUP_SRV task body', '6e73ef4a': 'FIRMUP_CLI task body' };
for (const w of watches) { const [p, ...n] = w.split(':'); W[p.toLowerCase().replace(/^0x/, '')] = n.join(':') || 'watched pc'; }
e.pins.set(0x3, 0);
const seen = {};
for (const [p, n] of Object.entries(W)) e.hook(parseInt(p, 16), 'w' + p, () => { if (!seen[p]) console.log(`t=${labMs().toFixed(3)} ms first reach ${p}: ${n}`); seen[p] = (seen[p] || 0) + 1; });
let r;
try { r = e.run({ maxLabMs: Number(opt('--ms', 3000)), maxMs: 600000 }); } catch (x) { r = { why: 'exception', message: String(x.message).slice(0, 300) }; }
console.log('stop:', JSON.stringify(r), 'lab ms', labMs().toFixed(1));
console.log('console:\n  ' + CON(e.console).join('\n  '));
console.log('counts', JSON.stringify(seen));
for (const c of [0, 1]) { try { console.log(`cpu${c} tasks`, taskStates(c)); } catch (x) { console.log(`cpu${c} tasks (unreadable)`); } }
console.log('errors', e.errLog.length, e.errLog.slice(0, 4).join(' ; '));
console.log('flash writes', e.flashLog.length, e.flashLog.slice(-3).join(' ; '));
if (e.card) console.log(`card: ${e.card.reads} blocks read, ${e.card.writes} written`);
console.log('problems:', e.m.cores.problem()?.message ?? 'none');
checkBootRun(e, r);
// --expect BIN: after the update, is each of BIN's blocks (32-byte head + body) what the flash now holds?
function compareFlash(expected) {
  const want = host.readBin(expected, 'E085');
  let all = true;
  for (const b of want.blocks) {
    const img = new Uint8Array(32 + b.data.length); img.set(b.head, 0); img.set(b.data, 32);
    const got = e.flash.read(b.block.load, img.length);
    let diff = 0; for (let i = 0; i < img.length; i++) if (got[i] !== img[i]) diff++;
    all &&= diff === 0;
    console.log(`flash vs ${path.basename(expected)} ${b.name} at 0x${(b.block.load >>> 0).toString(16)}: ${diff === 0 ? 'IDENTICAL' : `${diff} bytes differ`} (${img.length} bytes)`);
  }
  console.log(all ? 'FLASH: every block of the expected file is in flash' : 'FLASH: MISMATCH');
}
if (opt('--expect')) compareFlash(opt('--expect'));
