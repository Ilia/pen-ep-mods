// E068 strict-start control flow with a deterministic DIV-overflow result.
// The instruction and all state are guest-produced. No key or setting is
// seeded. The report still records the assumed quotient and remainder.
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { realpathSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

export function patchStartScenario(src) {
  const start = 'start:    {...detached},';
  assert.ok(src.includes('const camera = {...detached,divResult:0'), 'unexpected DIV experiment');
  assert.ok(src.includes(start), 'unexpected start scenario');
  return src.replace(start,'start:    {...detached,divResult:0,limit:38_000_000},');
}

// #42: every store of the GUI battery mark (the three `movbu d0,(0x60244873)` after a call of 0x6F37CFD2) during start-up, with
// the live-view flag and the BATTERY % row's storage at that moment, so the mark hook's conditions can be checked against the
// order the real start-up runs in (camera, overlays13: the stock icon still showed for 30 s after power-on).
const MARK_STORES = [0x6f3db3ab, 0x6f3ded61, 0x6f3deecc];
export function patchBootMarks(src) {
  const probes = '  const probes = [...points.keys()];';
  const call = '    checkpoint(pc);\n    locale?.(pc);\n';
  assert.ok(src.includes(probes), 'unexpected boot probes');
  assert.equal(src.split(call).length, 2, 'unexpected boot probe callback');
  return src.replace(probes, `  const probes = [...points.keys(), ${MARK_STORES.join(', ')}];\n  report.batteryMarks = [];`)
    .replace(call, `${call}    if (${JSON.stringify(MARK_STORES)}.includes(pc)) report.batteryMarks.push({pc: h(pc), instruction: S.insns,
      mark: R[0] & 255, liveView: mem.ld8(0x601f79ad), livePolling: report.guiQueue?.liveAt !== undefined});\n`);
}

export function routeStartup(fixture,url,result,boot) {
  if (url === boot) return {...result,source:patchBootMarks(result.source.toString())};
  if (url !== fixture) return result;
  return {...result,source:patchStartScenario(result.source.toString())};
}

if (process.env.OM3_REPO) {
  const fixture = pathToFileURL(realpathSync(
    `${process.env.OM3_REPO}/tools/emulator/dual/scenarios.mjs`)).href;
  const boot = pathToFileURL(realpathSync(`${process.env.OM3_REPO}/tools/emulator/dual/boot.mjs`)).href;
  registerHooks({
    load(url,context,next) {
      return routeStartup(fixture,url,next(url,context),boot);
    },
  });
}
