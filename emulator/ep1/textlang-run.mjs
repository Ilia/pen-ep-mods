// #164: the fixed-address text readers (film-name EXIF stub, #17 film name on screen) after a real start-up in each camera
// language the lab loads (Japanese is a fresh camera's language). Exit 1 if any case fails.
//   node emulator/ep1/textlang-run.mjs [--build e-p1-v27-overlays16] [--languages ja,en,zh-CN,zh-TW] [--break] [--out DIR]
// --break: the negative control, the entry of text 58 (ART 2's look, code 69) pointed at an unmapped address after start-up:
// the stub and the screen must fail on it. Needs build/<build>/<stock> (tools/make.py) and build/e-p1-v26 (the lab's base).
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { pathToFileURL } from 'node:url';
import { proofFor } from './replay.mjs';
import { camera } from './widgets.mjs';
import { TABLE, records, screenCases, stubCases } from './textlang.mjs';

const {values} = parseArgs({options:{
  build:{type:'string', default:'e-p1-v27-overlays16'}, languages:{type:'string', default:'ja,en,zh-CN,zh-TW'},
  break:{type:'boolean', default:false}, out:{type:'string'},
}});
const root = resolve(import.meta.dirname, '../..'), deps = join(root, 'build/ep1-lab');
process.env.OM3_EMU = join(deps, 'core/emu');
process.env.OM3_REPO = join(deps, 'lab');
const load = path => import(pathToFileURL(join(deps, 'lab', path)));
const fw = await load('tools/emulator/dual/firmware.mjs');
const {applyOps} = await load('firmware/ep1_patch.mjs');
const {applicationProbe} = await load('tools/emulator/dual/boot.mjs');
const file = 'OLY_E_068_1402_0000_0000.BIN';
const spec = JSON.parse(readFileSync(join(root, 'builds', values.build + '.json')));
const image = join(root, 'build', values.build, file), base = join(root, 'build/e-p1-v26', file);
const proof = proofFor({...fw, applyOps}, fw.readFirmware(join(root, 'firmware', file)), fw.readFirmware(base), spec, base, false);
const built = await fw.readBuiltFirmware(image, proof);
const core = await fw.loadCore();
const draw = camera(Buffer.from(built.blocks[1]));
const report = {build:values.build, sha256:proof.outputHash, break:values.break, languages:{}};
let failed = 0;
console.log(`#164 text readers: ${values.build} ${proof.outputHash}${values.break ? ' (broken entry: negative control)' : ''}`);
for (const language of values.languages.split(',')) {
  const start = await applicationProbe({...built, core, batteryAdc:900, usb:'detached', keyInput:'gpio', divResult:0,
    limit:38_000_000, language});
  const live = start.guiQueue?.liveAt > 0, lang = start.language ?? {};
  const loaded = lang.loaded === true && lang.requested === language;
  // the stub and its table are the build's bytes in RAM
  const code = Buffer.from(core.mem.dbgRead(0x6f33a000, 0x98)).equals(built.blocks[0].subarray(0x6f33a000 - 0x6f191420, 0x6f33a098 - 0x6f191420));
  if (values.break) core.mem.st32(TABLE + 16 * 58, 0x30000000);
  const recs = records(core.mem);
  const stub = stubCases(core, 0x60200000);
  const screen = screenCases(core, draw, 0x60380000);
  const fails = [...(live ? [] : ['start-up did not reach live polling']), ...(loaded ? [] : ['language not loaded by the camera']),
    ...(code ? [] : ['stub bytes in RAM differ from the build']), ...stub.failures, ...screen.failures];
  failed += fails.length;
  report.languages[language] = {liveAt:start.guiQueue?.liveAt, polls:start.guiQueue?.polls, reason:start.reason,
    language:{id:lang.id, code:lang.code, table:lang.table, loaded:lang.loaded}, stubBytes:code, records:recs,
    stub:stub.rows, screen:screen.rows, failures:fails};
  console.log(`${language}: live polling ${live} (${start.guiQueue?.liveAt}), pack ${lang.code} loaded ${lang.loaded}, table ${lang.table}`);
  for (const r of recs) console.log(`  text ${r.text} (code ${r.code}): entry ${r.entry} -> ${r.pointer} n ${r.n ?? '-'}` +
    `${r.fault ? ' FAULT ' + r.fault : ` ${JSON.stringify(r.utf16)} exif ${JSON.stringify(r.exif)} screen ${JSON.stringify(r.screen)}`}`);
  const rcs = stub.rows.reduce((m, r) => (m[r.rc] = (m[r.rc] ?? 0) + 1, m), {});
  console.log(`  stub: ${stub.rows.length} calls ${JSON.stringify(rcs)}; screen: ${screen.rows.length} cases, ` +
    `${screen.rows.filter(r => r.run.rc === 'bp').length} returned, names ${JSON.stringify([...new Set(screen.rows.map(r => r.name))])}`);
  for (const f of fails) console.log(`  FAIL ${f}`);
  if (values.out) {
    mkdirSync(values.out, {recursive:true});
    writeFileSync(join(values.out, `plane-${language}.bin`), screen.plane);
  }
}
if (values.out) writeFileSync(join(values.out, 'textlang.json'), JSON.stringify(report, null, 2));
console.log(failed ? `${failed} failed` : 'all passed');
process.exitCode = failed ? 1 : 0;
