#!/usr/bin/env node
// #175 E-P3 (E085 1.6) start-up and live-view checks (docs/specs/issue-175-e-p3-emulator-parity.md section 5):
//   build/node/bin/node emulator/check_e085_lv.mjs CANDIDATE.BIN [--ms 5000] [--json OUT]
// runs the stock image (control, with the live-view hook replay trampoline at the wait wrapper) and then the candidate,
// each in its own process (om-emu's machine is one per process), and prints one PASS / FAIL line per check; exit 0 when
// every check of both passes. Compare the direct calls and the native Image Aspect pages, then
// require a portrait capture with the expected EXIF dimensions on the virtual card.
//   build/node/bin/node emulator/check_e085_lv.mjs --run BIN [--trampoline] [--ms N]   one run, JSON on stdout
// An emulator job: only through .pen-heavy-tools/heavy.sh (tools/make.py runs it serially at nice 15).
import { spawnSync } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { openLab, runStart, stopAtIdle, probes, startupChecks, probeChecks, verdict } from './e085/lv.mjs';
import { checkPages, replay } from './e085/replay.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const STOCK = path.join(ROOT, 'firmware/OLY_E_085_1600_0000_0000.BIN');
const args = process.argv.slice(2);
const opt = (n, d) => { const i = args.indexOf(n); return i < 0 ? d : args[i + 1]; };
const ms = Number(opt('--ms', 5000));

async function one(bin, trampoline) {
  const lab = await openLab(bin, { ms, trampoline });
  const t0 = Date.now();
  const obs = runStart(lab);
  const idle = stopAtIdle(lab);
  const p = idle ? probes(lab) : null;
  let pages, replayError;
  if (idle && startupChecks(obs).every(([, ok]) => ok)) {
    try { pages = await replay(lab); }
    catch (error) { replayError = error.message; }
  }
  return { bin: path.basename(bin), stock: lab.fw.stock, trampoline, wallMs: Date.now() - t0, idle, obs, probes: p, pages, replayError };
}

// the rows of one run: start-up, the trampoline's own count on the control, the direct calls against the control
export function rows(run, control) {
  const r = startupChecks(run.obs).map(([n, ok, d]) => [`${run.tag}: ${n}`, ok, d]);
  if (run.trampoline) r.push([`${run.tag}: replay trampoline taken at every wait`, run.obs.trampHits === run.obs.waitEntries.length && run.obs.trampHits > 0, `${run.obs.trampHits}`]);
  r.push([`${run.tag}: idle stop for direct calls`, run.idle, '']);
  if (run.probes) for (const [n, ok, d] of probeChecks(run.probes, control?.probes ?? null)) r.push([`${run.tag}: ${n}`, ok, d]);
  const name = `${run.tag}: Image Aspect pages, both wraps and portrait EXIF`;
  try {
    if (!run.pages) throw new Error(run.replayError || 'replay did not complete');
    checkPages(run.pages, control?.pages);
    r.push([name, true, `${run.pages.length} choices, 2272x3024`]);
  } catch (error) { r.push([name, false, error.message]); }
  return r;
}

function child(bin, trampoline) {
  const a = [fileURLToPath(import.meta.url), '--run', bin, '--ms', String(ms), ...(trampoline ? ['--trampoline'] : [])];
  const res = spawnSync(process.execPath, a, { encoding: 'utf8', maxBuffer: 64 << 20, timeout: 3 * 3600 * 1000 });
  if (res.status !== 0) throw new Error(`run of ${bin} failed (${res.status}): ${(res.stderr || '').slice(-600)}`);
  return JSON.parse(res.stdout);
}

const main = Boolean(process.argv[1]) && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (main && args[0] === '--run') {
  const run = await one(args[1], args.includes('--trampoline'));
  process.stdout.write(JSON.stringify(run));
} else if (main) {
  const cand = args.find((a, i) => !a.startsWith('--') && !['--ms', '--json'].includes(args[i - 1]));
  if (!cand) { console.error('usage: check_e085_lv.mjs CANDIDATE.BIN [--ms N] [--json OUT]'); process.exit(2); }
  const control = { ...child(STOCK, true), tag: 'stock' };
  const candidate = { ...child(path.resolve(cand), false), tag: 'candidate' };
  const all = [...rows(control, null), ...rows(candidate, control)];
  const v = verdict(all);
  for (const l of v.lines) console.log(l);
  console.log(`${all.filter(([, ok]) => ok).length}/${all.length} passed (stock ${control.wallMs} ms, candidate ${candidate.wallMs} ms wall)`);
  if (opt('--json')) writeFileSync(opt('--json'), JSON.stringify({ control, candidate }, null, 1));
  process.exit(v.ok ? 0 : 1);
}
