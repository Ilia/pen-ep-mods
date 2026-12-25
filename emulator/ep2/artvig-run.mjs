// #131 vignette check on an E-P2 build spec, every item reported. Exit 1 if any fails.
//   node emulator/ep2/artvig-run.mjs <spec.json> [--quick] [--break texture|plain|key] [--self-test]
// The control is the same spec without the vignette module's ops (their notes name src/vig_ep2.S). Images are built in memory over
// the unpacked stock block build/OLY_E_070_1302_0000_0000/b0.bin; the CPU core is the E-P1 lab's (build/ep1-lab/core/emu).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { pathToFileURL } from 'node:url';
import { breakImage, broken, checkCodes, checkGates, checkLoader, checkStill, ratioOf, runStills, slotOf, stills } from './artvig.mjs';

const {values, positionals} = parseArgs({allowPositionals:true, options:{quick:{type:'boolean'}, break:{type:'string'}, 'self-test':{type:'boolean'}}});
const root = resolve(import.meta.dirname, '../..');
process.env.OM3_EMU = join(root, 'build/ep1-lab/core/emu');
const {loadCore} = await import(pathToFileURL(join(root, 'build/ep1-lab/lab/tools/emulator/dual/firmware.mjs')));
const stock = readFileSync(join(root, 'build/OLY_E_070_1302_0000_0000/b0.bin'));
const spec = JSON.parse(readFileSync(positionals[0]));
const isVig = o => o.note?.includes('src/vig_ep2.S');
function image(ops) {
  const main = Buffer.from(stock);
  for (const o of ops) {
    if (o.block !== 0) continue;
    // an op gives `new`, or `parts`: hex pieces and copies of the stock block (tools/make.py part(); the menu rows use them)
    const at = Number(o.offset), b = o.new !== undefined ? Buffer.from(o.new, 'hex')
      : Buffer.concat(o.parts.map((q) => (q.hex !== undefined ? Buffer.from(q.hex, 'hex') : stock.subarray(Number(q.copy), Number(q.copy) + q.length))));
    if (o.expect !== undefined) assert.equal(stock.subarray(at, at + b.length).toString('hex'), o.expect, `expect at ${o.offset}`);
    b.copy(main, at);
  }
  return main;
}
assert.ok(spec.ops.some(isVig), 'no vignette module in this spec');
const core = await loadCore();
const ctl = image(spec.ops.filter(o => !isVig(o)));
const cand = values.break ? breakImage(image(spec.ops), values.break) : image(spec.ops);
let failed = 0;
const report = (what, fn) => {
  try { const r = fn(); console.log(`ok    ${what}${r === undefined ? '' : ' ' + JSON.stringify(r)}`); }
  catch (e) { failed++; console.log(`FAIL  ${what}: ${e.message.split('\n')[0]}`); }
};
report('class and UI tests, codes 60-95, off and on', () => checkCodes(core, cand));
report('look files through the SD loader to the photo', () => checkLoader(core, cand));
if (!values.quick) {
  report('gates, every enable value', () => checkGates(core, cand));
  const before = runStills(core, ctl);
  report('control: without the module no slot follows its look', () => stills.forEach((s, i) => {
    if (s.on) assert.throws(() => checkStill(s, before[i], before[i]), undefined, s.id);
  }));
  runStills(core, cand, (s, r, i) => report(`${s.id} (ART ${slotOf[s.code]}, code ${s.code}, enable ${s.on})`, () => {
    checkStill(s, r, before[i]);
    return {ratio:+ratioOf(r.after).toFixed(3), dims:r.build?.join(' '), order:r.order.join(' '), texture:r.texture, Minsns:+(r.insns / 1e6).toFixed(1), extra:r.insns - before[i].insns};
  }));
  if (values['self-test']) for (const kind of Object.keys(broken)) report(`rejects a broken image: ${kind}`, () => {
    const bad = breakImage(cand, kind);
    assert.throws(() => runStills(core, bad, (s, r, i) => checkStill(s, r, before[i])));
  });
}
console.log(failed ? `${failed} failed` : 'all passed');
process.exitCode = failed ? 1 : 0;
