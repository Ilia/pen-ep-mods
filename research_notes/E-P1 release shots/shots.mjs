// #164: emulator captures for the E-P1 2.7 beta release notes, from the build's own bytes. Nothing is retouched or composited:
//  - the start-up screens are the lab's capture of the camera's OSD planes (boot.mjs displayProbe) after a real start-up in English;
//  - the overlay plane (0xAEE20000, where 2.7 draws the film name, battery % and focus meter) is the build's live-view hook run in
//    that start-up's memory, drawn with the camera's palette (0x6025D1CC, R G B per entry) and index 0 (transparent) as black. The
//    lab's OSD capture does not include this plane, and the emulator has no sensor image, so the two are separate pictures;
//  - the PICTURE MODE strip is the lab's own menu render (ui mode, card look LOCAL PROFILE in ART 2).
// Every picture is scaled 3x by nearest neighbour.
//   node "research_notes/E-P1 release shots/shots.mjs" <out dir> [--build e-p1-v27-overlays16]
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

export const PLANE = 0xaee20000, PALETTE = 0x6025d1cc, SHOWN = 0x6025b909, HOOK = 0x6f52fb4e, BACK = 0x6f52fb57;

// nearest-neighbour scale of an RGBA picture
export function scale({width, height, rgba}, k = 3) {
  const out = new Uint8Array(width * k * height * k * 4);
  for (let y = 0; y < height * k; y++)
    for (let x = 0; x < width * k; x++) {
      const s = 4 * (Math.floor(y / k) * width + Math.floor(x / k)), d = 4 * (y * width * k + x);
      out[d] = rgba[s]; out[d + 1] = rgba[s + 1]; out[d + 2] = rgba[s + 2]; out[d + 3] = rgba[s + 3];
    }
  return {width:width * k, height:height * k, rgba:out};
}

// the plane (one byte a pixel) through a palette [[r,g,b], ...]; index 0 is transparent on the camera: black here
export function planeRgba(plane, palette, width = 320, height = 240) {
  const rgba = new Uint8Array(width * height * 4);
  for (let i = 0; i < width * height; i++) {
    const [r, g, b] = plane[i] ? palette[plane[i]] ?? [255, 0, 255] : [0, 0, 0];
    rgba.set([r, g, b, 255], 4 * i);
  }
  return {width, height, rgba};
}

export function readPalette(mem, n = 8) {
  return Array.from({length:n}, (_, i) => [0, 1, 2].map(k => mem.ld8(PALETTE + 4 * i + k)));
}

// The build's live-view hook in a started camera's memory, as emulator/ep1/textlang.mjs runs it: the stock settings getter and
// the plane services stand in (widgets.mjs), everything else is the camera's RAM. `settings`: Map of setting id or 'row<info>'.
export function hookPasses({mem, cpu, it}, settings, passes, sp = 0x60380000) {
  it.resetInterp();
  cpu.setFetchGuard?.(null);
  const {R, D0, PC, SP} = cpu;
  const services = new Map([
    [0x6f1b300c, ['dff014', () => 0]],
    [0x6f1c0401, ['dfc00c', () => {
      const key = R[D0] === 0x85d4 ? `row${R[1]}` : R[D0];
      if (!settings.has(key)) throw Error(`setting ${key}`);
      return settings.get(key);
    }]],
    [0x6f52f2c5, ['dff044', () => { mem.dbgWrite(PLANE, new Uint8Array(76800)); return 0; }]],
    [0x6f520f17, ['dfe010', () => { mem.st8(SHOWN, R[D0]); return 0; }]],
    [0x6f5220cb, ['df8008', () => 0]], [0x6f5342ad, ['de0000', () => 0]],
  ]);
  for (const [pc, [ret]] of services) mem.dbgWrite(pc, Buffer.from(ret, 'hex'));
  for (let n = 0; n < passes; n++) {
    cpu.resetCpu(4_000_000);
    it.setProbes([...services.keys()], pc => { R[D0] = services.get(pc)[1](); });
    it.setBreakpoints([BACK]);
    R[PC] = HOOK; R[SP] = sp;
    let rc;
    try { rc = it.run(cpu.S.limit); } finally { it.setBreakpoints([]); it.setProbes([], null); }
    if (rc !== it.RUN_BP) throw Error(`live-view hook stopped: rc ${rc} pc 0x${(R[PC] >>> 0).toString(16)} ${JSON.stringify(cpu.S.fault)}`);
  }
  return Buffer.from(mem.dbgRead(PLANE, 76800));
}

// one battery sample through the build's own capture stub at the stock battery check (widgets.mjs sample())
export function batterySample({mem, cpu, it}, raw, sp = 0x60380000) {
  cpu.resetCpu(10_000);
  it.setBreakpoints([0x6f1e0fab, 0x6f1e0fb3]);
  cpu.R[cpu.PC] = 0x6f1e0fa5; cpu.R[cpu.SP] = sp; cpu.R[cpu.D0] = raw; cpu.R[1] = 1;
  const rc = it.run(cpu.S.limit);
  it.setBreakpoints([]);
  if (rc !== it.RUN_BP) throw Error('battery capture stub did not return');
}

export const ink = (plane, r) => {
  let n = 0;
  for (let y = r.y; y < r.y + r.h; y++) for (let x = r.x; x < r.x + r.w; x++) n += plane[y * 320 + x] ? 1 : 0;
  return n;
};

// ---- the run (emulator) ----
const need = (ok, what) => { if (!ok) throw Error(what); };

async function lab(root, name) {
  const deps = join(root, 'build/ep1-lab'), labDir = join(deps, 'lab');
  process.env.OM3_EMU = join(deps, 'core/emu');
  process.env.OM3_REPO = labDir;
  await import(pathToFileURL(join(root, 'emulator/ep1/startup-fixture.mjs')));     // the BATTERY % row probe (PEN_BATTERY_ROW), before boot.mjs
  const load = p => import(pathToFileURL(join(labDir, p)));
  const fw = await load('tools/emulator/dual/firmware.mjs');
  const {applyOps} = await load('firmware/ep1_patch.mjs');
  const {proofFor} = await import(pathToFileURL(join(root, 'emulator/ep1/replay.mjs')));
  const file = 'OLY_E_068_1402_0000_0000.BIN', base = join(root, 'build/e-p1-v26', file), image = join(root, 'build', name, file);
  const spec = JSON.parse(readFileSync(join(root, 'builds', name + '.json')));
  const proof = proofFor({...fw, applyOps}, fw.readFirmware(join(root, 'firmware', file)), fw.readFirmware(base), spec, base, false);
  return {deps, image, proof, built:await fw.readBuiltFirmware(image, proof), core:await fw.loadCore(),
    applicationProbe:(await load('tools/emulator/dual/boot.mjs')).applicationProbe, frame:(await load('tools/emulator/dual/frame.mjs')).frame,
    runJob:(await load('tools/emulator/dual/lab.mjs')).runJob,
    withLoadedSections:(await import(pathToFileURL(join(root, 'emulator/ep1/sega.mjs')))).withLoadedSections};
}

// 1 and 2: live view after a start-up in English, every 2.7 row OFF, then with BATTERY % ON (startup-fixture.mjs: no stock icon)
async function liveShots(L, save) {
  const start = {...L.built, core:L.core, batteryAdc:900, usb:'detached', keyInput:'gpio', divResult:0, limit:38_000_000, language:'en'};
  const off = await L.applicationProbe(start);
  need(off.guiQueue?.liveAt > 0 && off.overlay?.rgba, 'start-up did not reach live view');
  save('live-rows-off.png', off.overlay, {liveAt:off.guiQueue.liveAt, language:off.language?.code, rows:'all OFF'});
  process.env.PEN_BATTERY_ROW = '1';
  let on;
  try { on = await L.applicationProbe(start); } finally { delete process.env.PEN_BATTERY_ROW; }
  need(on.guiQueue?.liveAt > 0 && on.overlay?.rgba, 'start-up with BATTERY % ON did not reach live view');
  save('live-battery-on.png', on.overlay, {liveAt:on.guiQueue.liveAt, language:on.language?.code, rows:'BATTERY % ON',
    stockIconJobs:(on.display?.topRight ?? []).length});
}

// 3: the overlay plane in that memory: ART 1 (LEICA M), MF, FILM NAME, FOCUS METER and BATTERY % ON; the battery from three samples
// through the build's capture stub (raw 738, as widgets.mjs), the frame as the start-up left it (no sensor image)
function planeShot(L, save) {
  const {core} = L;
  for (const raw of [738, 738, 738]) batterySample(core, raw);
  core.mem.st16(0x601f349e, 100); core.mem.st16(0x601f34a0, 512);               // battery level and class: on battery power
  core.mem.st32(0x6025d328, 60); core.mem.st8(0x60266769, 1); core.mem.st8(0x601f79ad, 1); core.mem.st8(0x601f79a5, 1);
  core.mem.st16(0x60240464, 5);
  const settings = new Map([[0x81f1, 0], [0x30c1, 0], [0x8321, 1], [0x9a21, 0], [0xc011, 70], [0x9481, 1],
    ['row4928', 1], ['row4929', 1], ['row4930', 1]]);
  const plane = hookPasses(core, settings, 6), palette = readPalette(core.mem);
  const parts = {name:ink(plane, {x:40, y:6, w:154, h:12}), battery:ink(plane, {x:280, y:6, w:36, h:12}), meter:ink(plane, {x:100, y:192, w:124, h:14})};
  need(parts.name && parts.battery && parts.meter, `overlay plane incomplete ${JSON.stringify(parts)}`);
  save('overlay-top-row-meter.png', planeRgba(plane, palette), {settings:'ART 1 (LEICA M), MF, FILM NAME / FOCUS METER / BATTERY % ON',
    battery:'3 samples raw 738 through the capture stub', ink:parts, palette});
}

// 4: the PICTURE MODE strip with a card look named LOCAL PROFILE in ART 2 (the lab's ui replay, English; the lab renders it at 960 x 720)
async function stripShot(L, out, log) {
  const tmp = mkdtempSync(join(L.deps, 'shots-'));
  try {
    const looksDir = join(tmp, 'looks');
    mkdirSync(looksDir);
    const lut = Buffer.alloc(722);
    lut.write('LUT1'); lut.writeUInt16LE(32, 6);
    for (let i = 0; i < 256; i++) lut.writeUInt16LE(4 * i, 16 + 2 * i);
    lut.write('LOCAL PROFILE', 706);
    writeFileSync(join(looksDir, 'ART2.LUT'), lut);
    const rec = await L.withLoadedSections(L.built.blocks[0], () => L.runJob({id:'card', mode:'ui', model:'E068', language:'en', image:L.image,
      proof:L.proof, looksDir}, tmp));
    const step = rec.steps.find(s => s.lcd?.name === 'LOCAL PROFILE' && s.frame?.file);
    need(step, `no PICTURE MODE frame with the card name: ${rec.status} ${rec.reason}`);
    writeFileSync(join(out, 'picture-mode-card-name.png'), readFileSync(join(tmp, 'card', step.frame.file)));
    log.shots['picture-mode-card-name.png'] = {lab:'ui replay fn, right', name:step.lcd.name, width:step.frame.width, height:step.frame.height,
      rgbaSha256:step.frame.sha256, status:rec.status};
    console.log('picture-mode-card-name.png', step.lcd.name);
  } finally { rmSync(tmp, {recursive:true, force:true}); }
}

async function main(out, name) {
  const L = await lab(resolve(import.meta.dirname, '../..'), name);
  mkdirSync(out, {recursive:true});
  const log = {build:name, sha256:L.proof.outputHash, shots:{}};
  const save = (file, pic, what) => {
    const f = L.frame(scale(pic));
    writeFileSync(join(out, file), f.png);
    log.shots[file] = {...what, width:f.width, height:f.height, rgbaSha256:f.sha256};
    console.log(file, JSON.stringify(what));
  };
  await liveShots(L, save);
  planeShot(L, save);
  await stripShot(L, out, log);
  writeFileSync(join(out, 'shots.json'), JSON.stringify(log, null, 1));
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const args = process.argv.slice(2), at = args.indexOf('--build');
  await main(resolve(args.find((a, i) => !a.startsWith('--') && i !== at + 1)), at < 0 ? 'e-p1-v27-overlays16' : args[at + 1]);
}
