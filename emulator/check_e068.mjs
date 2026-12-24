// Local integration tests, Node 24+. See ep1-nostalgia-om.md for setup.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { test } from 'node:test';
import { parseArgs } from 'node:util';
import { pathToFileURL } from 'node:url';
import cases from './ep1/cases.json' with {type:'json'};
import { checkResult, checkWrite, proofFor } from './ep1/replay.mjs';
import { replayRing, ringCases } from './ep1/ring.mjs';
import { replayCrop } from './ep1/crop.mjs';
import { replayFnAspect } from './ep1/fnar.mjs';
import { withFnFixture } from './ep1/fnar-run.mjs';
import { replayClean } from './ep1/clean.mjs';
import { replayWidgets } from './ep1/widgets.mjs';
import { replayRows } from './ep1/rows.mjs';
import { controlFor, replayArtVig } from './ep1/artvig.mjs';
import { checkIcon } from './ep1/batticon.mjs';
import { withLoadedSections } from './ep1/sega.mjs';
import { batteryGlyphs, checkRowStart, checkStrictStart, withStartupDivPolicy } from './ep1/startup-run.mjs';

const {values} = parseArgs({options:{
  root:{type:'string', default:resolve(import.meta.dirname, '..')},
  base:{type:'string'},
  build:{type:'string', default:'e-p1-v26'},
  expect:{type:'string'},
  'menu-only':{type:'boolean', default:false},
}});
const name = values.build;
const rows = /^e-p1-v27-overlays([2-9]|1[0-9])?$/.test(name);
const widgets = rows || /^e-p1-v27-widgets2?$/.test(name);
const fnAspect = widgets || name === 'e-p1-v27-fnar';
const cleanProbe = name === 'e-p1-v27-cleanp';
const iconHook = /^e-p1-v27-overlays1[2-9]$/.test(name);              // #42: the stock battery icon gives way (overlays12 on)
const iconDraw = /^e-p1-v27-overlays1[6-9]$/.test(name);              // #42: what draws the icon is hooked too (overlays16 on)
const artVig = /^e-p1-v27-overlays1[5-9]$/.test(name);   // #113 (overlays15 on); its control is the build itself with overlays14's bytes at the #113 sites
assert.match(name, /^e-p1-v2[67][a-z0-9-]*$/);
const root = resolve(values.root);
const menuOnly = values['menu-only'];
const deps = resolve(import.meta.dirname, '../build/ep1-lab');
const lab = join(deps, 'lab');
process.env.OM3_EMU = join(deps, 'core/emu');
process.env.OM3_REPO = lab;
const git = (...args) => execFileSync('git', ['-C',lab,...args], {encoding:'utf8'}).trim();
assert.equal(git('rev-parse','HEAD'), '8ca4f8fd5d1c4d9b8bf6ff8217676509b5bc8083');
assert.equal(git('status','--porcelain'), '', 'Use a clean Nostalgia-OM checkout');
const load = path => import(pathToFileURL(join(lab, path)));
const fw = await load('tools/emulator/dual/firmware.mjs');
fw.checkPin();
const {applyOps} = await load('firmware/ep1_patch.mjs');
const {runJob} = await load('tools/emulator/dual/lab.mjs');

const file = 'OLY_E_068_1402_0000_0000.BIN';
const stock = join(root,'firmware',file);
const base = values.base ? resolve(values.base) : join(root,'build/e-p1-v26',file);
const image = join(root,'build',name,file);
const spec = JSON.parse(readFileSync(join(root,'builds',name+'.json')));
assert.equal(spec.name, name);
assert.equal(spec.stock, file);
const proof = proofFor({...fw,applyOps}, fw.readFirmware(stock), fw.readFirmware(base),
  spec, base, menuOnly, values.expect);
// The worker repeats the proof on the exact bytes it executes.
assert.equal(fw.sha256(readFileSync(image)), proof.outputHash);

const {blocks: [main]} = await fw.readBuiltFirmware(image, proof);
const out = mkdtempSync(join(deps, name+'-'));
console.log('E068 host model only:', name, proof.outputHash, out);
console.log('No physical LCD, sensor, timing, card writes or lens validation.');
if (menuOnly) console.log('Candidate EXIF and virtual card not exercised.');
writeFileSync(join(out,'inputs.json'), JSON.stringify({
  name, hash:proof.outputHash, stock:fw.STOCK, base:fw.V26, core:fw.PIN,
  lab:git('rev-parse','HEAD'), menuOnly, pinned:Boolean(spec.sha256)
}, null, 2));

// Sequential top-level tests: only one emulated CPU is live at a time.
async function replay(id, mode, extra = {}, hash = id === 'stock' ? fw.STOCK : proof.outputHash) {
  const job = {id, mode, model:'E068', language:'en', image, proof, ...extra};
  const record = await (id === 'stock' || extra.image ? runJob(job, out) : withLoadedSections(main, () => runJob(job, out)));
  checkResult(record, hash, cases[id]);
  return record.steps[0];
}

await test('host model: stock serializer 37/37 (26 mod-only cases excluded)', async () => {
  await replay('stock','exif',{image:stock,proof:undefined});
});
await test('host model: stock and candidate strict startup pass DIV and reach live polling', async () => {
  await withStartupDivPolicy(true,async () => {
    const before = checkStrictStart(await replay('start','app',{id:'stock-start',scenario:'start',language:undefined,image:stock,proof:undefined},fw.STOCK));
    const candidate = checkStrictStart(await replay('start','app',{scenario:'start',language:undefined}));
    console.log('battery marks at start-up', JSON.stringify(candidate.batteryMarks));
    // #42 (camera, overlays15): with BATTERY % ON the stock battery icon must not be drawn at power-on. Stock draws it top
    // right (the control: the corner record works); the candidate starts again with the row read as ON.
    let rowOn;
    if (iconHook) {
      assert.deepEqual([...new Set(before.topRight.filter(j => j.kind === 1).map(j => j.pointer))].sort(), batteryGlyphs,
        'stock draws its battery icon top right at power-on (the corner record works)');
      process.env.PEN_BATTERY_ROW = '1';
      try { rowOn = checkStrictStart(await replay('start-row','app',{scenario:'start',language:undefined})); }
      finally { delete process.env.PEN_BATTERY_ROW; }
      checkRowStart(candidate, rowOn);
    }
    writeFileSync(join(out,'startup.json'), JSON.stringify({name,hash:proof.outputHash,stock:before,candidate,rowOn}, null, 2));
  });
});
await test('host model: assisted Fn → Right → OK writes Flat once and closes', async () => {
  await withFnFixture(fnAspect,async () => {
    checkWrite(await replay('confirm','app',{scenario:'confirm'}));
  });
});

if (fnAspect) {
  await test('host model: Fn release steps all eight aspects, respects gates and preserves Picture Mode', async () => {
    const {blocks, hash} = await fw.readBuiltFirmware(image, proof);
    const result = replayFnAspect(await fw.loadCore(),blocks[0]);
    assert.deepEqual(result,{order:[1,3,2,4,5,6,8,9],blocked:15,keys:12,rejected:3});
    writeFileSync(join(out,'fnar.json'), JSON.stringify({name, hash, ...result}, null, 2));
  });
}

let table = 0;
if (widgets) {
  await test('host model: film name, focus meter and battery through the live-view hook, with and without peaking', async () => {
    const {blocks, hash} = await fw.readBuiltFirmware(image, proof);
    const result = replayWidgets(await fw.loadCore(),blocks,rows,/overlays([5-9]|1[0-9])$/.test(name),/overlays([7-9]|1[0-9])$/.test(name),/overlays([89]|1[0-9])$/.test(name),
      /overlays(9|1[0-9])$/.test(name));
    ({table} = result);
    writeFileSync(join(out,'widgets.json'), JSON.stringify({name, hash, ...result}, null, 2));
    console.log('widgets', JSON.stringify(result));
  });
}

if (iconDraw) {
  await test('host model: the stock battery icon is drawn as stock, or not at all with BATTERY % ON outside the warning band', async () => {
    const {blocks, hash} = await fw.readBuiltFirmware(image, proof);
    const result = checkIcon(await fw.loadCore(),fw.readFirmware(stock).blocks[0],blocks[0]);
    writeFileSync(join(out,'batticon.json'), JSON.stringify({name, hash, ...result}, null, 2));
    console.log('battery icon', JSON.stringify(result));
  });
}

if (rows) {
  await test('host model: overlay rows select, wrap, save and read back as a stock OFF / ON row', async () => {
    const {blocks, hash} = await fw.readBuiltFirmware(image, proof);
    const result = replayRows(await fw.loadCore(),fw.readFirmware(stock).blocks[0],blocks);
    writeFileSync(join(out,'rows.json'), JSON.stringify({name, hash, ...result}, null, 2));
    console.log('rows', JSON.stringify(result));
  });
}

if (artVig) {
  await test('host model: ART 2 and ART 5 apply the look\'s vignette, a slot without one stays stock, the map key holds', async () => {
    const {blocks, hash} = await fw.readBuiltFirmware(image, proof);
    const [before, passed] = ['e-p1-v27-overlays14','e-p1-v27-overlays15'].map(id => {
      const other = JSON.parse(readFileSync(join(root,'builds',id+'.json')));
      assert.equal(other.stock_sha256, fw.STOCK);
      return applyOps(fw.readFirmware(stock).blocks, other.ops)[0];
    });
    const result = replayArtVig(await fw.loadCore(),blocks[0],controlFor(blocks[0],before,passed));
    writeFileSync(join(out,'artvig.json'), JSON.stringify({name, hash, control:`${name} with the #113 bytes of e-p1-v27-overlays14`, ...result}, null, 2));
    console.log('artvig', JSON.stringify({bytes:result.bytes, gates:result.gates, rejected:result.rejected}));
    for (const s of result.stills) console.log('artvig', JSON.stringify(s));
  });
}

if (cleanProbe) {
  await test('host model: INFO/key probe passes events, samples state and redraws only on change', async () => {
    const {blocks, hash} = await fw.readBuiltFirmware(image, proof);
    const result = replayClean(await fw.loadCore(),blocks[0]);
    assert.deepEqual(result,{keys:3,rows:10,redraws:5,infoCalls:28});
    writeFileSync(join(out,'clean.json'), JSON.stringify({name, hash, ...result}, null, 2));
  });
}

if (name === 'e-p1-v27-crop' || fnAspect) {
  await test('host model: reproduce crop borders on 2.6 and verify all eight candidate ratios', async () => {
    const {blocks, hash} = await fw.readBuiltFirmware(image, proof);
    const core = await fw.loadCore();
    const control = replayCrop(core,fw.readFirmware(base).blocks[0],true);
    const candidate = replayCrop(core,blocks[0],false,table,/overlays(9|1[0-9])$/.test(name));
    writeFileSync(join(out,'crop.json'), JSON.stringify({name, hash, control, candidate}, null, 2));
  });
}

const ring = ringCases.get(name);
if (ring) {
  const {blocks, hash} = await fw.readBuiltFirmware(image, proof);
  const core = await fw.loadCore();
  for (const id of Object.keys(ring.cases)) {
    await test(`host model: ${name} lens ring — ${id}`, () => {
      const result = replayRing(core, root, blocks[0], ring, id);
      writeFileSync(join(out,`ring-${id}.json`), JSON.stringify({name, hash, id, ...result}, null, 2));
      console.log(`ring ${id}: ${result.operations} operations`, result.calls);
    });
  }
}

if (!menuOnly) {
  await test('host model: candidate serializer and film names 63/63', async () => {
    await replay('exif','exif');
  });
  for (const id of ['card','fallback']) {
    await test(`host model: ${id} → Fn picker → JPEG and ORF`, async () => {
      const looksDir = join(out,id+'-looks');
      mkdirSync(looksDir);
      const lut = Buffer.alloc(722);
      lut.write('LUT1');
      lut.writeUInt16LE(32,6);
      for (let i=0; i<256; i++) lut.writeUInt16LE(4*i,16+2*i);
      lut.write('LOCAL PROFILE',706);
      if (id === 'fallback') lut.writeUInt16LE(1000,16); // non-monotone
      writeFileSync(join(looksDir,'ART2.LUT'),lut);
      await replay(id,'ui',{looksDir});
    });
  }
}
