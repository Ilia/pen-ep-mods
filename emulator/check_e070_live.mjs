#!/usr/bin/env node
// #176 E-P2 (E070 1.3) start-up to live polling and live-view services (docs/specs/issue-176-e-p2-emulator-full.md):
//   node emulator/check_e070_live.mjs CANDIDATE.BIN [--ms 1500] [--json OUT]
// runs stock (the control, with a replay trampoline at the live-view hook site) and then the candidate, each in its own process, and
// prints one PASS / FAIL line per check; exit 0 when every check of both passes.
//   node emulator/check_e070_live.mjs --run BIN [--trampoline] [--ms N]      one run, JSON on stdout
// An emulator job: only through .pen-heavy-tools/heavy.sh (tools/make.py runs it serially at nice 15).
import { spawnSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { openLab, runStart, stopAtIdle, probes, startupChecks, probeChecks, verdict } from './ep2/live.mjs';
import { unpack } from './ep2/oe.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const STOCK = path.join(ROOT, 'firmware/OLY_E_070_1302_0000_0000.BIN');
const args = process.argv.slice(2);
const opt = (n, d) => { const i = args.indexOf(n); return i < 0 ? d : args[i + 1]; };
const ms = Number(opt('--ms', 1500));

async function one(bin, trampoline) {
  const lab = await openLab(bin, { ms, trampoline, stockRom: unpack(readFileSync(STOCK)).blocks[0] }), t0 = Date.now();
  const obs = runStart(lab), idle = stopAtIdle(lab), p = idle ? probes(lab) : null;
  return { trampoline, wallMs: Date.now() - t0, idle, obs, probes: p };
}

export function rows(run, control) {
  const r = startupChecks(run.obs);
  if (run.trampoline) r.push(['replay trampoline taken at every pass', run.obs.trampHits === run.obs.waitEntries.length && run.obs.trampHits > 0, `${run.obs.trampHits}`]);
  r.push(['idle stop for direct calls', run.idle, '']);
  if (run.probes) r.push(...probeChecks(run.probes, control?.probes ?? null));
  return r.map(([n, ok, d]) => [`${run.tag}: ${n}`, ok, d]);
}

export function child(bin, trampoline, exec = spawnSync) {
  const a = [fileURLToPath(import.meta.url), '--run', bin, '--ms', String(ms), ...(trampoline ? ['--trampoline'] : [])];
  const res = exec(process.execPath, a, { encoding: 'utf8', maxBuffer: 64 << 20, timeout: 3 * 3600 * 1000 });
  if (res.status !== 0) throw new Error(`run of ${bin} failed (${res.status}): ${(res.stderr || '').slice(-600)}`);
  return JSON.parse(res.stdout);
}

const main = Boolean(process.argv[1]) && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (main && args[0] === '--run') process.stdout.write(JSON.stringify(await one(args[1], args.includes('--trampoline'))));
else if (main) {
  const cand = args.find((a, i) => !a.startsWith('--') && !['--ms', '--json'].includes(args[i - 1]));
  if (!cand) { console.error('usage: check_e070_live.mjs CANDIDATE.BIN [--ms N] [--json OUT]'); process.exit(2); }
  const control = { ...child(STOCK, true), tag: 'stock' }, candidate = { ...child(path.resolve(cand), false), tag: 'candidate' };
  const all = [...rows(control, null), ...rows(candidate, control)], v = verdict(all);
  for (const l of v.lines) console.log(l);
  console.log(`${all.filter(([, ok]) => ok).length}/${all.length} passed (stock ${control.wallMs} ms, candidate ${candidate.wallMs} ms wall)`);
  if (opt('--json')) writeFileSync(opt('--json'), JSON.stringify({ control, candidate }, null, 1));
  process.exit(v.ok ? 0 : 1);
}
