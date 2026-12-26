#!/usr/bin/env node
// #176 E-P2 (E070 1.3) start-up to live polling and live-view services (docs/specs/issue-176-e-p2-emulator-full.md):
//   node emulator/check_e070_live.mjs CANDIDATE.BIN [--ms 1500] [--json OUT] [--version 2.7]
// runs stock (the control, with a replay trampoline at the live-view hook site) and then the candidate, each in its own process, and
// prints one PASS / FAIL line per check; exit 0 when every check of both passes. --version N.M (tools/make.py passes it for a 2.7 build:
// 2.6 for a test build, the release's own for a final one, #179): the FIRMWARE screen and the digit after the start-up.
//   node emulator/check_e070_live.mjs --run BIN [--trampoline] [--ms N]      one run, JSON on stdout
// An emulator job: only through .pen-heavy-tools/heavy.sh (tools/make.py runs it serially at nice 15).
import { spawnSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { openLab, runStart, stopAtIdle, probes, runKeys, keyChecks, startupChecks, probeChecks, verdict, ROWS_DEFAULTS, iconPaths, runBatteryOn, batteryOnChecks, namesFilms, runJapanese, japaneseNote } from './ep2/live.mjs';
import { runLooks, looksChecks } from './ep2/looks.mjs';
import { runMarks, marksChecks, hasMarks } from './ep2/marks.mjs';
import { checkStabiliser } from './ep2/stab.mjs';
import { checkAspect } from './ep2/aspect.mjs';
import { checkFdmf } from './ep2/fdmf.mjs';
import { checkRows, checkStockRow, hasRows } from './ep2/rows.mjs';
import { checkWidgets, hasWidgets } from './ep2/widgets.mjs';
import { runLiveControl, liveControlChecks } from './ep2/lcscreen.mjs';
import { checkVersion, V } from './ep2/version.mjs';
import { unpack } from './ep2/oe.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const STOCK = path.join(ROOT, 'firmware/OLY_E_070_1302_0000_0000.BIN');
const args = process.argv.slice(2);
const opt = (n, d) => { const i = args.indexOf(n); return i < 0 ? d : args[i + 1]; };
const ms = Number(opt('--ms', 1500));

async function one(bin, trampoline) {
  const lab = await openLab(bin, { ms, trampoline, stockRom: unpack(readFileSync(STOCK)).blocks[0] }), t0 = Date.now();
  const obs = runStart(lab), digit = String.fromCharCode(lab.e.r8(V.digitAt)), idle = stopAtIdle(lab), p = idle ? probes(lab) : null, keys = idle ? runKeys(lab) : null;
  return { trampoline, wallMs: Date.now() - t0, idle, obs, digit, probes: p, keys };
}

export function rows(run, control) {
  const r = startupChecks(run.obs);
  if (run.trampoline) r.push(['replay trampoline taken at every pass', run.obs.trampHits === run.obs.waitEntries.length && run.obs.trampHits > 0, `${run.obs.trampHits}`]);
  r.push(['idle stop for direct calls', run.idle, '']);
  if (run.probes) r.push(...probeChecks(run.probes, control?.probes ?? null, run.rowsBuild ? ROWS_DEFAULTS : {}));
  if (run.keys) r.push(...keyChecks(run.keys, control?.keys ?? null));
  return r.map(([n, ok, d]) => [`${run.tag}: ${n}`, ok, d]);
}

// the checks that need no lab: menu rows (#136 9.1), stabiliser (#128), the aspect case blocks (#134), face detection in MF (#135),
// the widgets (#136) and the FIRMWARE screen (#179), on the candidate's block 0 against stock's
export function hostRows(candMain, stockMain, candBlock1 = null, version = null) {
  const r = [];
  const guard = (name, f) => { try { const out = f(); r.push([name, true, typeof out === 'object' ? JSON.stringify(out) : String(out ?? '')]); } catch (x) { r.push([name, false, String(x.message).split('\n')[0]]); } };
  guard('menu rows: stock row BULB FOCUSING (control)', () => checkStockRow(stockMain).join(' '));
  if (hasRows(candMain)) guard('menu rows R1-R6, R8, R9 (#136 9.1)', () => checkRows(candMain, stockMain));
  else guard('menu rows (no rows in the candidate): stock answers', () => checkStockRow(candMain).join(' '));
  const icon = iconPaths(candMain);
  r.push([`battery icon: ${icon.op || icon.bits ? 'both drawing paths taken' : 'both drawing paths stock'}`, icon.op === icon.bits, `op table entry ${icon.op ? 'hooked' : 'stock'}, icon bits ${icon.bits ? 'hooked' : 'stock'}`]);
  for (const row of [...checkStabiliser(candMain, stockMain), ...checkAspect(candMain, stockMain), ...checkFdmf(candMain, stockMain)]) r.push(row);
  if (candBlock1 && hasWidgets(candMain)) guard('widgets (#136): film name, focus meter, battery %, saved RAW reads OFF, clean view, the three icon paths', () => checkWidgets(candMain, candBlock1, stockMain));
  if (version) guard(`FIRMWARE screen shows BODY ${version} (#179)`, () => { const v = checkVersion(candMain, version.replace('.', '')); return `${v.idle} / ${v.body} / ${v.again}${v.wrong ? ` / wrong table ${v.wrong}` : ''}`; });
  return r.map(([n, ok, d]) => [`candidate: ${n}`, ok, d]);
}

export function child(bin, trampoline, exec = spawnSync, mode = '--run') {
  const a = [fileURLToPath(import.meta.url), mode, bin, '--ms', String(ms), ...(trampoline ? ['--trampoline'] : [])];
  const res = exec(process.execPath, a, { encoding: 'utf8', maxBuffer: 64 << 20, timeout: 3 * 3600 * 1000 });
  if (res.status !== 0) throw new Error(`run of ${bin} failed (${res.status}): ${(res.stderr || '').slice(-600)}`);
  return JSON.parse(res.stdout);
}

const main = Boolean(process.argv[1]) && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (main && args[0] === '--run') process.stdout.write(JSON.stringify(await one(args[1], args.includes('--trampoline'))));
else if (main && args[0] === '--looks') { const r = await runLooks(args[1]); delete r.obs.cells; process.stdout.write(JSON.stringify({ rows: looksChecks(r) })); }
else if (main && args[0]?.startsWith('--marks-')) process.stdout.write(JSON.stringify(await runMarks(args[1], args[0].slice(8))));
else if (main && args[0]?.startsWith('--lc-')) process.stdout.write(JSON.stringify(await runLiveControl(args[1], args[0].slice(5))));
else if (main && args[0] === '--battery') process.stdout.write(JSON.stringify({ rows: batteryOnChecks(await runBatteryOn(args[1])) }));
else if (main && args[0] === '--japanese') process.stdout.write(JSON.stringify({ note: japaneseNote(await runJapanese(args[1])) }));
else if (main) {
  const cand = args.find((a, i) => !a.startsWith('--') && !['--ms', '--json', '--version'].includes(args[i - 1]));
  if (!cand) { console.error('usage: check_e070_live.mjs CANDIDATE.BIN [--ms N] [--json OUT]'); process.exit(2); }
  const candBlocks = unpack(readFileSync(path.resolve(cand))).blocks, candMain = Buffer.from(candBlocks[0]), version = opt('--version');
  if (version && !/^\d\.\d$/.test(version)) { console.error(`--version ${version}: N.M`); process.exit(2); }
  const control = { ...child(STOCK, true), tag: 'stock' }, candidate = { ...child(path.resolve(cand), false), tag: 'candidate', rowsBuild: hasRows(candMain) };
  const looks = child(path.resolve(cand), false, spawnSync, '--looks').rows.map(([n, ok, d]) => [`candidate: ${n}`, ok, d]);
  const host = hostRows(candMain, Buffer.from(unpack(readFileSync(STOCK)).blocks[0]), Buffer.from(candBlocks[1]), version);
  if (version) host.push([`candidate: FIRMWARE minor digit after the start-up to live polling is ${version[2]} (#179)`, candidate.digit === version[2], candidate.digit]);
  const extra = (mode) => child(path.resolve(cand), false, spawnSync, mode);
  const battery = iconPaths(candMain).op ? extra('--battery').rows.map(([n, ok, d]) => [`candidate: ${n}`, ok, d]) : [];
  const marks = ['off', 'peak', 'zebra'].flatMap((m) => marksChecks(extra(`--marks-${m}`), hasMarks(candMain))).map(([n, ok, d]) => [`candidate: ${n}`, ok, d]);
  // Live Control as drawn, in P and iAUTO, against stock's screens (camera finding 2026-12-26: stray boxes on IMAGE ASPECT)
  const live = ['P', 'iAUTO'].flatMap((m) => liveControlChecks(extra(`--lc-${m}`), child(STOCK, false, spawnSync, `--lc-${m}`))).map(([n, ok, d]) => [`candidate: ${n}`, ok, d]);
  const all = [...rows(control, null), ...rows(candidate, control), ...looks, ...marks, ...battery, ...live, ...host], v = verdict(all);
  for (const l of v.lines) console.log(l);
  if (candidate.probes && namesFilms(candidate.probes)) console.log(extra('--japanese').note);
  console.log(`${all.filter(([, ok]) => ok).length}/${all.length} passed (stock ${control.wallMs} ms, candidate ${candidate.wallMs} ms wall)`);
  if (opt('--json')) writeFileSync(opt('--json'), JSON.stringify({ control, candidate }, null, 1));
  process.exit(v.ok ? 0 : 1);
}
