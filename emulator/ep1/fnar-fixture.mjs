// The pinned lab's assisted Picture Mode scenario checks the 11-entry
// 2.6 list before assigning Fn in RAM. For the 12-entry trial check the
// new length and both trailing values. Only the host fixture changes.
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { realpathSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

export function patchFixture(src) {
  const size = 'mem.ld16(0x6f4a480c) !== 22';
  const end = 'mem.ld16(OPTION + 2) !== 2000';
  assert.ok(src.includes(size) && src.includes(end), 'unexpected pinned Fn fixture');
  return src.replace(size,'mem.ld16(0x6f4a480c) !== 24')
    .replace(end,'mem.ld16(OPTION + 2) !== 396 || mem.ld16(OPTION + 4) !== 2000');
}

export function routeFixture(fixture,url,result) {
  if (url !== fixture) return result;
  return {...result, source:patchFixture(result.source.toString())};
}

if (process.env.OM3_REPO) {
  const fixture = pathToFileURL(realpathSync(
    `${process.env.OM3_REPO}/tools/emulator/dual/fn-assignment.mjs`)).href;
  registerHooks({
    load(url, context, next) {
      return routeFixture(fixture,url,next(url,context));
    },
  });
}
