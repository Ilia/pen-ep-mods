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

export function routeStartup(fixture,url,result) {
  if (url !== fixture) return result;
  return {...result,source:patchStartScenario(result.source.toString())};
}

if (process.env.OM3_REPO) {
  const fixture = pathToFileURL(realpathSync(
    `${process.env.OM3_REPO}/tools/emulator/dual/scenarios.mjs`)).href;
  registerHooks({
    load(url,context,next) {
      return routeStartup(fixture,url,next(url,context));
    },
  });
}
