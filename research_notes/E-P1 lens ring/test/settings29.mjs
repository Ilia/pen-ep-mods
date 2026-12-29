// Offline E068 regression. Run from the checkout root with the pinned
// Nostalgia-OM lab and the shared PEN reader. See the probe 29 test notes.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdtempSync, readFileSync, writeFileSync} from 'node:fs';
import {registerHooks} from 'node:module';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const main = resolve(process.env.PEN_MAIN ?? '../firmware');
const lab = `${main}/build/ep1-lab`;
const dual = `${lab}/lab/tools/emulator/dual`;
const {loadCore, readFirmware} = await import(`${dual}/firmware.mjs`);
const {machine, B0} = await import(`${dual}/ui-core.mjs`);
const {loadUiLanguage} = await import(`${dual}/language.mjs`);
assert.equal(execFileSync('git', ['-C', `${lab}/lab`, 'rev-parse', 'HEAD'], {encoding:'utf8'}).trim(),
  '8ca4f8fd5d1c4d9b8bf6ff8217676509b5bc8083');

// Use the lab's existing queue and picker fixtures in this process only.
const ui = pathToFileURL(`${dual}/ui.mjs`).href;
const hook = registerHooks({load(url, context, next) {
  const result = next(url, context);
  if (url !== ui) return result;
  return {...result, source:result.source.toString() + '\nexport {settings,openMenu};'};
}});
const {settings, openMenu, readCard} = await import(ui);
hook.deregister();
const core = await loadCore(`${lab}/core/emu`);
const out = mkdtempSync('build/ring29-settings-');
console.log(out);
const expected = `${out}/picture-mode.json`;
// Reviewed beta 1 transition after warming the picker. Back after a move
// retains the selection too. Never derive the expectation from the probe.
writeFileSync(expected, JSON.stringify([{
  id:174, name:'Picture Mode',
  before:[2,2,1,1,0,0,0,2,2,1,1], after:[3,3,2,2,0,0,0,3,3,2,2],
}]));
const pen = (...args) => execFileSync('python3',
  ['-I', `${main}/camera/pen_camera.py`, ...args], {encoding:'utf8'});
const watched = [3,4,5,9,35,36,54,55,56,70,71,72,115,173,174,175,271,273,396,429];

function fixture(fw, passive) {
  const m = machine({...fw, core, limit:300_000_000});
  const {mem, run, u32} = m;
  // The lab maps through the 2.6 copy end. Both 2.7 images extend it.
  const block = fw.blocks[0];
  assert.equal(block.readUInt32LE(0x29ca3), 0x6f4d0000);
  mem.dbgWrite(0x6f4be850, block.subarray(0x6f4be850-B0, 0x6f4d0000-B0));
  loadUiLanguage(mem, fw.blocks[1], 'en');
  m.map(0x6ee20000, 0x20000, 0x1b00000, 'overlay');
  const info = settings(m, true);
  const sd = readCard(m, []); // empty virtual looks directory
  // PRM 8B54 needs a separate 431-word store, larger than the lab's slots.
  mem.st32(0x60192118 + 8*0x8b5, 0x602c0000);
  const user = id => run('user getter', 0x6f34ccc6, {d0:id}).d0;
  const store = (id, value) => run('user setter', 0x6f34cce5,
    {d0:id, d1:value, mask:0x80, frame:8});
  for (const id of [34,412]) store(id, info(id)); // lab seeds current only
  const seeds = {4:768,35:4,36:0,55:1,71:passive ? 362 : 174,115:0,174:2,396:1,429:0};
  for (const id of watched) {
    const value = seeds[id] ?? u32(0x6f49e3a8 + 4*id);
    info(id, value);
    store(id, value);
    assert.deepEqual([info(id), user(id)], [value,value], `seed ${id}`);
  }
  const read = () => Object.fromEntries(watched.map(id => [id,[info(id),user(id)]]));
  function picker(keys) {
    run('init queues', 0x6f34b3d3);
    mem.st8(0x601e5d48, 2);
    mem.st16(0x601e5ce0, 0);
    mem.st16(0x6024424e, 1);
    return openMenu(m, true, keys, {state:{}, events:[], sd});
  }
  return {...m, info, read, picker};
}

function report({run, cpu, string, read}, path) {
  // The guest owns the iteration, getters, formatting and framing. Only
  // replace the shell buffer services and capture the text at the sink.
  let text = '';
  run('app tool getmodeinfo', 0x6f379680, {mask:0xf0, frame:88, handlers:{
    0x6f1a0644:['allocate',0,4,() => { cpu.R[cpu.A0] = 0x602e0000; return 0x602e0000; }],
    0x6f1a0653:['release',0x80,8,() => 0],
    0x6f1a061f:['print',0,4,(_d,_e,a) => {
      const line = string(a,256).split('\0')[0];
      assert.ok(line.endsWith('\n'));
      text += line;
      return 0;
    }],
  }});
  writeFileSync(`${path}.txt`, text);
  const snapshot = pen('snapshot', 'e-p1', `${path}.txt`);
  writeFileSync(`${path}.json`, snapshot);
  const {settings:rows} = JSON.parse(snapshot);
  for (const [id,pair] of Object.entries(read()))
    assert.deepEqual(rows[id].slice(0,2), pair.map(x => x|0), `getters ${id}`);
}

function observe({mem, run, u32}, block, probe, save) {
  const state = 0xaf33d900, buf = 0x602b0000;
  mem.st16(0x601e9b30, 1);
  mem.st8(0xaf339e03, 4);
  const tick = () => run('live view call', 0, {start:0x6f33420e, end:0x6f334215,
    handlers:{0x6f3348f2:['compositor',0,0,() => 0]}});
  function poll(half=2, full=1) {
    mem.st8(0x601e5d5c, half);
    mem.st8(0x601e5d48, full);
    if (!probe) return;
    const call = 0x6f33d8be;
    assert.equal(block[call-B0], 0xdd);
    run('poll_reply', call + block.readInt32LE(call-B0+1), {d0:buf, d1:31, frame:0});
  }
  poll(); tick();
  poll(); poll(0); poll(0,0); tick();
  if (probe) assert.deepEqual([u32(state),u32(state+64)], [1,0], 'cancel near lock');
  save('cancel');
  poll(); poll(0); poll(); tick();
  // WAIT, REST, gap, CW, gap, CCW, gap, FAR AF: 60 passes each.
  for (const [window,signal] of [0,0,0,1,0,2,0,0].entries()) {
    mem.st8(buf+6, signal);
    mem.st16(buf+28, window === 7 ? 0x835 : 0x721);
    for (let i=0; i<60; i++) {
      poll(window === 7 && i === 0 ? 0 : 2);
      tick();
    }
  }
  if (probe) assert.deepEqual([u32(state),u32(state+24),u32(state+68)], [10,8,1], 'DONE/MOV/KEY');
}

function compare(name, fw, scenario) {
  const probe = name === 'ringprobe29', passive = scenario === 'passive';
  const m = fixture(fw, passive);
  const initial = m.read();
  if (!passive) {
    // First entry populates additional report columns on both images.
    assert.equal(m.picker(['menu']).preview, 2);
    assert.deepEqual(m.read(), initial);
  }
  const edited = scenario === 'ok' || scenario === 'menu';
  const path = (body, label) => `${out}/${body}-${scenario}-${label}`;
  function save(label) {
    const file = path(name,label);
    report(m, file);
    if (probe) pen('check', `${path('beta1',label)}.json`, `${file}.json`);
    if (label === 'before') return;
    const from = label === 'reload' ? 'after' : 'before';
    const args = edited && label === 'after' ? ['--expect',expected] : [];
    pen('check', `${path(name,from)}.json`, `${file}.json`, ...args);
  }
  save('before');
  save('idle');
  if (passive) observe(m, fw.blocks[0], probe, save);
  else {
    const entry = m.picker(edited ? ['right',scenario] : ['menu']);
    assert.deepEqual(entry.writes, edited ? [3] : []);
    assert.equal(entry.preview, edited ? 3 : 2);
  }
  if (edited) initial[174] = [3,3];
  assert.deepEqual(m.read(), initial);
  save('after');
  // Exercise the firmware's user-to-current reload, not flash persistence.
  for (const id of [4,55,71,174]) m.info(id,0);
  m.run('reload user settings', 0x6f34cd05, {mask:0x80, frame:8});
  assert.deepEqual(m.read(), initial);
  save('reload');
  console.log(name, scenario, 'passed');
}

for (const name of ['beta1','ringprobe29']) {
  const build = `e-p1-v27-${name}`;
  const fw = readFirmware(`build/${build}/card/DCOLYMP/E0689999.BIN`);
  assert.equal(fw.hash, JSON.parse(readFileSync(`builds/${build}.json`)).sha256);
  for (const scenario of ['passive','back','menu','ok']) compare(name, fw, scenario);
}
