// #113 check on any spec, against a control spec, every still reported (not only the first failure). Exit 1 if any fails.
//   node emulator/ep1/artvig-run.mjs [--build e-p1-v27-overlays15] [--control e-p1-v27-overlays14] [--break gate|plain]
// The images are built in memory from builds/<name>.json over firmware/<stock>; no card, no build/ folder needed.
import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { pathToFileURL } from 'node:url';
import { breakImage, checkBytes, checkGates, runStills, checkStill } from './artvig.mjs';

const {values} = parseArgs({options:{
  build:{type:'string', default:'e-p1-v27-overlays15'}, control:{type:'string', default:'e-p1-v27-overlays14'}, break:{type:'string'},
}});
const root = resolve(import.meta.dirname, '../..'), deps = join(root, 'build/ep1-lab');
process.env.OM3_EMU = join(deps, 'core/emu');
const load = path => import(pathToFileURL(join(deps, 'lab', path)));
const fw = await load('tools/emulator/dual/firmware.mjs');
const {applyOps} = await load('firmware/ep1_patch.mjs');
const main = name => {
  const spec = JSON.parse(readFileSync(join(root, 'builds', name + '.json')));
  if (spec.stock_sha256 !== fw.STOCK) throw Error(`${name}: not over E-P1 1.4`);
  return applyOps(fw.readFirmware(join(root, 'firmware', spec.stock)).blocks, spec.ops)[0];
};
const core = await fw.loadCore();
const ctl = main(values.control);
const cand = values.break ? breakImage(main(values.build), values.break) : main(values.build);
const label = values.build + (values.break ? ` broken (${values.break})` : '');
let failed = 0;
const report = (what, fn) => {
  try { const r = fn(); console.log(`ok    ${what}${r === undefined ? '' : ' ' + JSON.stringify(r)}`); }
  catch (e) { failed++; console.log(`FAIL  ${what}: ${e.message.split('\n')[0]}`); }
};
console.log(`#113 check: ${label} against ${values.control}`);
report('bytes only in the #113 runs', () => checkBytes(cand, ctl));
const before = runStills(core, ctl);
runStills(core, cand, (s, r, i) => report(`still ${s.id} (code ${s.code}, enable ${s.on})`, () => checkStill(s, r, before[i])));
report('gates for every enable value', () => checkGates(core, cand));
console.log(failed ? `${failed} failed` : 'all passed');
process.exitCode = failed ? 1 : 0;
