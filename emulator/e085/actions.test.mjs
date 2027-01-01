// Replay the actual Button Function pickers. Direct info writes bypass
// part of the mode controller and are not a substitute for this sequence.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { A, CALL, callAt, replayFor } from './lv.mjs';
import { boot, capture, dialSample, display, enableAid, keyEvent, plane, press } from './session.mjs';
import { checkAspectHooks, checkExtendedBody } from './aspect-hooks.mjs';
import { checkShootingIcon } from './strip.mjs';
import { checkPhoto } from './photo.mjs';
import { checkGrid, checkRow } from './control-panel.mjs';
import { startWindow } from './start-window.mjs';
import { liveMechanism } from './camtop.mjs';
import { lcdMarks } from './film-text.mjs';
import { checkReview, reviewTrace } from './recview.mjs';

const image = process.env.E085_ACTIONS_IMAGE;
const cold = process.env.E085_COLD_IMAGE;
const live = process.env.E085_LIVE_CONTROLS;

function checkInstallation({ e }) {
  assert.equal(e.r32(0x6f1e9284), 0x6ea6ca00);
  const extended = checkAspectHooks(e);
  if (extended) checkExtendedBody(e);
  else assert.equal(Buffer.from(e.rd(0x6ea7f000, 10)).toString('utf16le'), '%X.F\0');
  assert.deepEqual([e.r32(0x605fd608), e.r16(0x605fd60c)], [0x6ea6ca23, 1]);
  const route = Buffer.from(e.rd(0x6f06f42b, 6)).toString('hex');
  assert.deepEqual([route, e.r32(0x6f1b9dec)], combined({ e })
    ? ['dc95d79fffcb', 0x6ea6cb70] : ['5804a005c876', 0x6f06f37e], 'Picture Mode layout hooks');
  // A working picker can hide a truncated list in the mode controller.
  // Check all old rows as well as both new assignments on each button.
  for (const [record, original, rows, pointer, count] of [
    [0x6ea16204, 0x6ea151be, 0x6f1d747c, 0x6f0ccec8, 16],
    [0x6ea1622c, 0x6ea151fe, 0x6f1d75b8, 0x6f0cd3da, 11],
  ]) {
    const values = e.r32(record + 4), picker = e.r32(pointer);
    assert.equal(e.r16(record + 12), 2 * (count + 2));
    assert.deepEqual(e.rd(values, count * 2), e.rd(original, count * 2));
    assert.deepEqual(e.rd(picker, count * 12), e.rd(rows, count * 12));
    for (const [index, code, label] of [[count, 169, 203], [count + 1, 392, 70]]) {
      const row = picker + index * 12;
      assert.deepEqual([e.r16(values + index * 2), e.r32(row), e.r32(row + 4), e.r32(row + 8)],
        [code, code, label, label]);
    }
  }
  return extended;
}

function assignments(lab, first, second) {
  for (const [id, tag, value] of [[72, 0x8612, first], [74, 0x8632, second], [73, 0x8622, 66]]) {
    const info = callAt(lab, A.info, CALL.info, { 0: id });
    const param = callAt(lab, A.getter, CALL.getter, { 0: tag, 1: 0, 4: 0 });
    assert.deepEqual([info.ok, info.d0, param.ok, param.d0], [true, value, true, value], `assignment ${id}`);
  }
}

function keys(lab, names, expected) {
  for (const name of names.split(' ')) press(lab, name);
  const snap = capture(lab);
  if (expected) {
    const rgb = display(lab.e, snap.pixels).rgb;
    assert.equal(createHash('sha256').update(rgb).digest('hex'), expected, names);
  }
  return snap;
}

function advance(lab, ms) {
  const { e } = lab, errors = e.errLog.length;
  assert.equal(replayFor(e, ms).why, 'labtime');
  assert.deepEqual(e.errLog.slice(errors), []);
  assert.equal(e.denied.length, 0);
}

function dial(lab, mode) {
  dialSample(lab.e, mode);
  advance(lab, 5000);
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState], [2, 3], mode);
}

function openButtons(lab) {
  // English, Custom Menu on, then B > Button Function.
  keys(lab, 'MENU DOWN DOWN DOWN RIGHT DOWN RIGHT DOWN OK DOWN DOWN DOWN RIGHT RIGHT DOWN OK MENU');
  keys(lab, 'LEFT UP RIGHT DOWN RIGHT DOWN DOWN RIGHT', '17f50c1143bc001b4dfc8bc0a4293f20fe653127718c1d1eb0d7e35762a06fdc');
}

function pick(lab) {
  openButtons(lab);
  const picture = '6761bad3ac8f9dd30fa540617274572a48aa8b6026fe6aac98af83f3cd1238c4';
  const aspect = '8d54293e40327952364bd1ff60464f7910708a8e4b8c263baed926f8855c36c1';
  keys(lab, 'RIGHT DOWN DOWN DOWN', picture);
  keys(lab, 'DOWN', aspect);
  keys(lab, 'DOWN', '701f55603b300505de5440dc99e093886584ac829d26fd6fba19bcf12abc2cc7'); // AEL/AFL
  keys(lab, 'UP', aspect);
  keys(lab, 'UP', picture);
  keys(lab, 'OK', '0ea94b35be189f37121abb8e3f9384693bed01c91239c567464ff9dba99f27d9');
  assignments(lab, 169, 2252);
  const exposure = 'e081a20c636b3683da1f7c5af02420758a9a8a2254928dc05f56a8b8719f5b92';
  const secondAspect = '82040cb96276af0cbe04709406568aa060782aa8920b4783b6ca7e0876f06fd2';
  keys(lab, 'DOWN RIGHT', exposure);
  keys(lab, 'UP', secondAspect);
  // Already assigned on Fn1, Picture Mode is skipped here.
  keys(lab, 'UP', '80b36bf02f0c4c81c29fdd849c216d464353331507bda05fd954f28a4975c5aa'); // Off
  keys(lab, 'DOWN', secondAspect);
  keys(lab, 'DOWN', exposure);
  keys(lab, 'UP OK', '957d645fecb8b8bb2af8009e71be459f1d3156977573b7f8bf76a009a7494d1e');
  assignments(lab, 169, 392);
  press(lab, 'HALF');
}

// Inspect completed DISPLAY updates, not arbitrary points inside the
// GUI redraw. A still image at the end of the replay can miss a blink.
function watchLabels(lab, ms) {
  const { e } = lab;
  const frames = [];
  setProbes([0x6e890693], () => {
    const layers = e.store.get(0x9a900030);
    const p8 = e.store.get(0x9a90004c) >>> 0;
    const img3 = e.store.get(0x9a900040) >>> 0;
    assert.equal(layers & 0x21, 0x21, 'live video and shooting OSD must stay enabled');
    const legacy = (layers & 8) && [0xaea80000, 0xaea9a400].includes(img3);
    // No marks are enabled. On the installed build the two labels are
    // the only nonzero pixels on the private half-size layer.
    function ink(x, y, w, h) {
      let n = 0;
      for (let row = y; row < y + h; row++) {
        for (const v of e.rd(p8 + 896 * row + x, w))
          if (v >= 248 && v <= 253) n++;
        if (legacy && !(row & 1)) for (const v of e.rd(img3 + 224 * row + x / 2, w / 2))
          if (v) n++;
      }
      return n;
    }
    const mode = e.rd(p8 + 430 * 896 + 16, 24).includes(4);
    const film = ink(12, 364, 172, 54), battery = ink(24, 54, 72, 30);
    // A palette reset can make both labels invisible without changing
    // a single pixel index. Compare against the live counter palette.
    if ((film || battery) && e.r8(0x6e89068d) === 0xdc) {
      for (const [i, source] of [4, 5, 6, 16, 17, 18].entries()) {
        const colour = e.store.get(0x9a900400 + source * 4);
        assert.notEqual(colour, undefined);
        assert.equal(e.store.get(0x9a9007e0 + i * 4), colour, 'lost label palette');
      }
    }
    frames.push([film, battery, mode]);
  });
  try { advance(lab, ms); } finally { setProbes([], null); }
  assert.ok(frames.length >= ms / 40, 'too few DISPLAY commits');
  return frames;
}

function checkSteadyLabels(frames) {
  const [film, battery] = frames[0];
  assert.ok(frames.every(([, , mode]) => mode), 'native mode tile missing');
  assert.ok(film && battery, `missing ORANGE & TEAL or Battery %: ${film}, ${battery}`);
  assert.deepEqual([...new Set(frames.map(([n]) => n))], [film], '21:9 film name blink');
  assert.deepEqual([...new Set(frames.map(([, n]) => n))], [battery], '21:9 percentage blink');
}

function checkLabelTimeout(frames, normal) {
  // The GUI posts the timeout and repaints on separate tasks. Allow
  // one tenth of a second for the stock OSD flip, not a second timeout.
  const hidden = frames.findIndex(([, , mode]) => !mode);
  assert.ok(hidden > 0 && hidden < frames.length - 25, 'missing stock icon transition');
  assert.ok(frames.slice(hidden).every(([, , mode]) => !mode), 'mode tile returned without input');
  // Locate the first missing name, then require the battery to make
  // exactly the same transition on every sampled frame.
  const cleared = frames.findIndex(([film]) => !film);
  assert.ok(cleared > 0, `stale film and battery ink: ${frames.at(-1)}`);
  assert.ok(Math.abs(hidden - cleared) <= 6, `stock and custom timeout frames: ${hidden}, ${cleared}`);
  for (const [i, [film, battery]] of frames.entries())
    assert.deepEqual([film, battery], i < cleared ? normal.slice(0, 2) : [0, 0], 'partial withdrawal or blink');
}

const labelTrial = process.env.E085_LABEL_TRIAL;
if (labelTrial) test('E085: ORANGE & TEAL at 21:9 follows the shooting icons through review', async () => {
  const lab = await liveMechanism(labelTrial, { battery: true });
  pick(lab);
  dial(lab, 'A');
  for (const id of [7040, 7042]) enableAid(lab, id);
  for (let i = 0; i < 7; i++) press(lab, 'CUSTOM2');
  press(lab, 'CUSTOM');
  advance(lab, 2100);
  keys(lab, 'RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT OK');
  advance(lab, 2100);
  press(lab, 'HALF');
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState, snap.aspect, snap.picture], [2, 3, 8, 102]);
  const normal = watchLabels(lab, 1800);
  const trace = reviewTrace(lab);
  try { press(lab, 'SHUTTER'); } finally { trace.stop(); }
  checkReview(lab.e, trace);
  advance(lab, 7500);
  const idle = watchLabels(lab, 4500);
  assert.deepEqual([lab.e.r8(0x607147a9), lab.e.r32(0x6067ca54), lab.e.r8(0x60681aad)], [3, 1, 0],
    'native idle timeout without a change of INFO layout');
  press(lab, 'HALF');
  assert.equal(lab.e.r32(0x6067ca54), 0, 'HALF did not wake the shooting display');
  const wake = watchLabels(lab, 1800);
  press(lab, 'INFO');
  assert.equal(capture(lab).guiState, 4);
  const histogram = watchLabels(lab, 1800);
  for (const frames of [normal, wake, histogram]) checkSteadyLabels(frames);
  assert.deepEqual(wake[0], normal[0], 'same name and percentage after review');
  checkLabelTimeout(idle, normal[0]);
});

// The individual preview checks start with the aids off. Exercise the
// same live stream across changes to both Fn selections and shot review.
const trial = process.env.E085_ART_TRIAL_IMAGE;
if (trial) test('E085: ART, Image Aspect and shutter review with all five aids', async () => {
  const lab = await liveMechanism(trial, { battery: true });
  const { e } = lab;
  pick(lab);
  dial(lab, 'A');
  for (const id of [7040, 7041, 7042, 7043, 7045]) enableAid(lab, id);
  keys(lab, 'OK DOWN DOWN DOWN DOWN DOWN DOWN DOWN DOWN RIGHT RIGHT OK');
  const scene = Buffer.alloc(1600 * 480, 128);
  for (let y = 0; y < 480; y++) {
    for (let x = 0; x < 640; x++) scene[y * 1600 + 2 * x] = x < 320 ? 252 : (y % 2 ? 200 : 64);
  }
  let shots = 0;
  for (const [i, aspect] of [1, 3, 2, 4, 9, 5, 6, 8, 7, 1, 1].entries()) {
    const mode = i === 10 ? 2 : 100 + i;
    if (i > 0 && i < 10) press(lab, 'CUSTOM2');
    press(lab, 'CUSTOM');
    advance(lab, 2100);
    const steps = i === 0 ? 5 : i === 10 ? 3 : 1;
    for (let j = 0; j < steps; j++) press(lab, 'RIGHT');
    press(lab, 'OK');
    advance(lab, 2100);
    press(lab, 'HALF');
    for (const frame of [0xada76300, 0xadb66300, 0xad986300]) e.wr(frame, scene);
    advance(lab, 350);
    checkTrial(lab, mode, aspect);
    if ([101, 106, 109].includes(mode)) {
      const trace = reviewTrace(lab);
      try { press(lab, 'SHUTTER'); } finally { trace.stop(); }
      checkReview(e, trace);
      const files = listFat(e.card.img).filter(f => f.path.startsWith('/DCIM/'));
      assert.equal(files.length, ++shots);
      const [w, h, name] = mode === 101 ? [4032, 2272, 'PRO-MIST']
        : mode === 106 ? [4032, 2016] : [4032, 3024];
      checkPhoto(files.find(f => f.path.endsWith(`000${shots}.JPG`)), w, h, name);
      checkTrial(lab, mode, aspect);
    }
  }
  assignments(lab, 169, 392);
});

function checkTrial(lab, mode, aspect) {
  const { e, cpu, frames } = lab;
  const hook = e.hooks.get(A.lvWaitRet), original = hook.fn;
  const start = frames.commands;
  let previous, last = e.labMs(), longest = 0, changes = 0;
  hook.fn = (...args) => {
    if (cpu.R[0] & 1) {
      const frame = e.r32(0x6034cb10);
      assert.equal(e.store.get(0x9a900038), frame);
      assert.ok(e.store.get(0x9a900030) & 32);
      if (previous !== frame) {
        longest = Math.max(longest, e.labMs() - last);
        last = e.labMs();
        previous = frame;
        changes++;
      }
    }
    return original(...args);
  };
  try { advance(lab, 2000); } finally { hook.fn = original; }
  longest = Math.max(longest, e.labMs() - last);
  const s = capture(lab);
  assert.deepEqual([s.guiSuper, s.guiState, s.picture, s.aspect], [2, 3, mode, aspect]);
  for (const id of [35, 7040, 7041, 7042, 7043, 7044, 7045]) {
    const value = callAt(lab, A.info, CALL.info, { 0: id });
    assert.deepEqual([value.ok, value.d0], [true, Number(id !== 7044)], `setting ${id}`);
  }
  const plane = e.store.get(0x9a900040);
  assert.ok([0xaea80000, 0xaea9a400].includes(plane) && (e.store.get(0x9a900030) & 8));
  const data = e.rd(plane, 448 * 240);
  assert.ok(data.includes(5) && data.includes(6), 'peaking and Zebra must both be drawing');
  assert.equal(e.r32(0x6ea75020), (aspect << 8) | 5);
  assert.equal(frames.requests, frames.replies);
  console.log({ mode, aspect, changes, longest, commands: frames.commands - start });
  assert.ok(changes >= 100 && longest < 40 && frames.commands - start >= 300, 'live preview stalled');
}

function combined({ e }) {
  return e.r32(0x6ee88388) === 0x6e87a923;
}

function picture(lab, panel, aspect, legacyHash) {
  if (combined(lab)) {
    checkRow(lab, panel, aspect, 2);
    checkRow(lab, keys(lab, 'RIGHT'), aspect, 3);
    return;
  }
  assert.deepEqual([panel.guiSuper, panel.guiState, panel.picture], [4, 2, 2]);
  for (const tag of [0x3162, 0x92b2]) {
    const cursor = callAt(lab, A.getter, CALL.getter, { 0: tag, 1: 0, 4: 0 });
    assert.deepEqual([cursor.ok, cursor.d0], [true, 169]);
  }
  const muted = keys(lab, 'RIGHT', legacyHash);
  assert.deepEqual([muted.picture, muted.aspect], [3, aspect]);
}

function exercise(lab, extended) {
  const { e, cpu } = lab, events = [];
  e.hook(0x6e85beeb, 'translated key', () => {
    const event = cpu.R[0];
    if (event >>> 24 === 2 || event === 0) events.push(event);
  });
  function key(name, expected) {
    events.length = 0;
    press(lab, name);
    assert.deepEqual(events, expected, name);
  }
  for (const code of [3, 2, 4, 9, 5, 6, 8, 7, 1]) {
    key('CUSTOM2', [0, 0]);
    const s = capture(lab);
    assert.deepEqual([s.guiSuper, s.guiState, s.aspect, s.picture], [2, 3, code, 2]);
    if (extended) checkShootingIcon(lab, code, true);
  }
  key('CUSTOM', [0x02000004, 0x02010004]);
  advance(lab, 2700);
  picture(lab, capture(lab), 1, 'd3d3974a11ec508dade0f32f5304d86f276cb031fd7b27d6e78dbd8277f37a6f');
  press(lab, 'OK');
  if (combined(lab)) advance(lab, 2100);
  assignments(lab, 169, 392);
  press(lab, 'MENU');
  key('CUSTOM', [0x0200000b, 0x0201000b]);
  assert.equal(capture(lab).guiSuper, 3);
  press(lab, 'MENU');
  keyEvent(e, 'HALF', false);
  advance(lab, 400);
  assert.equal(e.r8(0x60551932), 1);
  key('CUSTOM2', [0x0200120a, 0x0201120a]);
  keyEvent(e, 'HALF', true);
  advance(lab, 500);
  assert.equal(capture(lab).aspect, 1);
  e.unhook(0x6e85beeb);
}

async function reboot(lab, first, second, origin) {
  // The intermediate boot lets the guest commit the restored banks. The
  // last boot gets only the flash pages, with no RAM snapshot.
  const saved = await boot(image, { flashState: lab.e.flashStateDoc() });
  assignments(saved, first, second);
  const { flash } = saved.e.flashStateDoc();
  const restored = await boot(image, { flashState: { flash }, start: next => startWindow(next, origin) });
  assignments(restored, first, second);
  return restored;
}

// A stale mask is easy to miss on the lab's normal black image. Fill
// all three video buffers with clipped luma, then change the crop with
// Fn2. Each press must replace the marks without reopening a panel.
function zebraCrops(lab) {
  const { e } = lab;
  enableAid(lab, 7045);
  const white = Buffer.alloc(1600 * 480, 128);
  for (let i = 0; i < white.length; i += 2) white[i] = 252;
  for (const [i, address] of [0xada76300, 0xadb66300, 0xad986300].entries()) {
    assert.equal(e.r32(0x606065b0 + 16 * i) >>> 0, address);
    e.wr(address, white);
  }
  // Starting at 21:9. Only archived images include the extra guard.
  const margins = lcdMarks(e)
    ? [[7, 0, 108], [1, 40, 0], [3, 0, 40], [2, 0, 0], [4, 120, 0],
       [9, 180, 0], [5, 60, 0], [6, 0, 60], [8, 0, 88]]
    : [[7, 48, 132], [1, 48, 8], [3, 48, 68], [2, 48, 36], [4, 128, 8],
       [9, 188, 8], [5, 64, 8], [6, 48, 88], [8, 48, 112]];
  for (const [code, x, y] of margins) {
    press(lab, 'CUSTOM2');
    checkZebraCrop(e, code, x, y);
  }
}

function checkZebraCrop(e, code, x, y) {
  assert.deepEqual([e.r8(0x607147a8), e.r8(0x607147a9), e.r32(0x6ea75020)],
    [2, 3, (code << 8) | 4], `MOV aspect ${code}`);
  const buffers = [0xaea80000, 0xaea9a400];
  assert.ok(buffers.includes(e.store.get(0x9a900040) >>> 0), 'LCD marks buffer');
  assert.ok(buffers.includes(e.r32(0x6ea75000) >>> 0), 'pending marks buffer');
  const mask = Buffer.alloc(448 * 240);
  for (let row = y / 2; row < 240 - y / 2; row++) {
    mask.fill(6, 448 * row + x / 2, 448 * row + 360 - x / 2);
  }
  for (const address of buffers) {
    const bytes = e.rd((address & 0x3fffffff) | 0x40000000, mask.length);
    assert.ok(mask.equals(bytes), `stale marks ${code} at ${address.toString(16)}`);
  }
  const { rgb, stats } = display(e, plane(e));
  assert.equal(stats.img3, (720 - 2 * x) * (480 - 2 * y), `LCD mask ${code}`);
  const centre = 3 * (240 * 720 + 360);
  assert.deepEqual([...rgb.subarray(centre, centre + 3)], [253, 0, 253], `LCD zebra ${code}`);
}

// A uniformly bright 800-pixel stride hides reads beyond the 640-pixel
// live image. Keep chroma neutral and vary only the luma in each region.
function zebraFrame(lab, padding, highlights) {
  const { e } = lab;
  const row = Buffer.alloc(1600, 128);
  for (let x = 0; x < 640; x++) {
    if (highlights && (x < 64 || x >= 576)) row[2 * x] = 255;
  }
  for (let x = 640; x < 800; x++) row[2 * x] = padding;
  const frame = Buffer.alloc(480 * row.length, row);
  for (const addr of [0xada76300, 0xadb66300, 0xad986300]) e.wr(addr, frame);
  advance(lab, 400);
  assert.equal(e.r32(0x6ea75020), 0x204, '3:2, Zebra Low only');
  const address = e.store.get(0x9a900040) >>> 0;
  assert.ok([0xaea80000, 0xaea9a400].includes(address), 'private plane displayed');
  const mask = Buffer.from(e.rd(address, 448 * 240));
  const { stats } = display(e, plane(e));
  assert.equal(stats.img3, mask.filter(v => v === 6).length * 4, 'visible Zebra cells');
  return mask;
}

const zebra = process.env.E085_ZEBRA_IMAGE;
if (zebra) test('E085: Zebra ignores bright row padding and keeps both real highlights at 3:2', async () => {
  const lab = await liveMechanism(zebra);
  pick(lab);
  dial(lab, 'A');
  assert.equal(keys(lab, 'CUSTOM2 CUSTOM2').aspect, 2);
  enableAid(lab, 7045);
  const grey = zebraFrame(lab, 0, false);
  assert.ok(grey.every(v => v === 0), 'grey scene');
  const brightTail = zebraFrame(lab, 255, false);
  assert.equal(brightTail.filter(Boolean).length * 4, 0, 'pink LCD pixels from row padding');
  const edges = zebraFrame(lab, 0, true);
  assert.ok(edges.equals(zebraFrame(lab, 255, true)), 'padding changed the highlights');
  // The 64-pixel highlights occupy the outer tenths of the video.
  // Require ink inside both, clear midtones and untouched plane padding.
  const middle = edges.subarray(120 * 448, 121 * 448);
  for (const x of [56, 660]) assert.equal(middle[x / 2], 6, `missing highlight at LCD x=${x}`);
  assert.ok(middle.subarray(44, 316).every(v => !v), 'Zebra spilled into midtones');
  assert.ok(middle.subarray(360).every(v => !v), 'ink in img3 padding');
});

// The old crop replay checks the margins the renderer already uses.
// Here the reference is the LCD: a 3:2 picture fits 720×480 exactly.
// Measure img3 before the stock icons obscure it, with no other aids.
function clippedZebra(lab, code, width) {
  const { e } = lab;
  const row = Buffer.alloc(1600, 128);
  for (let x = 0; x < width; x++) row[2 * x] = 255;
  const frame = Buffer.alloc(480 * row.length, row);
  for (const addr of [0xada76300, 0xadb66300, 0xad986300]) e.wr(addr, frame);
  advance(lab, 400);
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState, snap.aspect, e.r32(0x6ea75020)], [2, 3, code, (code << 8) | 4]);
  const address = e.store.get(0x9a900040) >>> 0;
  assert.ok([0xaea80000, 0xaea9a400].includes(address));
  const mask = Buffer.from(e.rd(address, 448 * 240));
  const count = mask.filter(v => v === 6).length * 4;
  assert.ok(count > 0);
  assert.equal(display(e, snap.pixels).stats.img3, count, 'only visible Zebra ink');
  return count;
}

const coverage = process.env.E085_ZEBRA_COVERAGE_IMAGE;
if (coverage) test('E085: clipped 3:2 video covers the entire LCD with Zebra regardless of row padding', async () => {
  const lab = await liveMechanism(coverage);
  pick(lab);
  dial(lab, 'A');
  enableAid(lab, 7045);
  const counts = {};
  for (const code of [1, 3, 2, 4, 9, 5, 6, 8, 7]) {
    if (code !== 1) press(lab, 'CUSTOM2');
    counts[code] = [clippedZebra(lab, code, 640), clippedZebra(lab, code, 800)];
  }
  console.log('Zebra LCD pixels by aspect code [neutral padding, bright padding]', counts);
  assert.deepEqual(counts[2], [720 * 480, 720 * 480], 'full 3:2 picture');
  for (const [code, [neutral, bright]] of Object.entries(counts)) {
    assert.equal(neutral, bright, `padding changed coverage for aspect ${code}`);
  }
});

async function reversed() {
  const lab = await boot(image);
  dial(lab, 'M');
  openButtons(lab);
  keys(lab, 'RIGHT DOWN DOWN DOWN DOWN OK', '18bb514069f70c2361bf245c8f60e668dd16df28e8af2fcf247ed711f063ef81');
  assignments(lab, 392, 2252);
  keys(lab, 'DOWN RIGHT UP OK', '3f16901706c7ad9109f3cb7d09cca4e63ce92ca0b73c049134bdacca0acaf2e3');
  assignments(lab, 392, 169);
  keys(lab, 'HALF CUSTOM');
  checkShootingIcon(lab, 3);
  press(lab, 'CUSTOM2');
  advance(lab, 2700);
  picture(lab, capture(lab), 3, '8179a755b8b20f8003c27bdf85bfa7c68aa4f613c49cac1af5fcb5eee8be3ffe');
  press(lab, 'OK');
  if (combined(lab)) advance(lab, 2100);
  assignments(lab, 392, 169);
  checkShootingIcon(lab, 3);
  // Save a non-stock choice through Fn1. A reboot that falls back to
  // its stock alias must fail even if both assignments survived.
  keys(lab, 'CUSTOM CUSTOM CUSTOM CUSTOM');
  checkShootingIcon(lab, 5);
  const restored = await reboot(lab, 392, 169, [5, 16, 0]);
  assert.equal(capture(restored).picture, 3);
  checkShootingIcon(restored, 5);
  press(restored, 'SHUTTER');
  const photos = listFat(restored.e.card.img).filter(f => f.path.startsWith('/DCIM/'));
  assert.equal(photos.length, 1);
  checkPhoto(photos[0], 3776, 3024);
}

async function panels() {
  const lab = await boot(image);
  dial(lab, 'M');
  pick(lab);
  // Enable SCP for P/A/S/M, leave the Live Control cursor on Aspect.
  keys(lab, 'MENU DOWN DOWN RIGHT DOWN DOWN DOWN DOWN DOWN RIGHT DOWN RIGHT DOWN RIGHT DOWN OK HALF');
  const first = keys(lab, 'OK DOWN DOWN', 'ae90e4d0839956ec56779c1c939659a616adbca6523d7a326fc6e623f56cab2f');
  assert.deepEqual([first.guiSuper, first.guiState], [4, 2]);
  press(lab, 'OK');
  press(lab, 'CUSTOM');
  advance(lab, 2100);
  checkRow(lab, capture(lab), 1, 2);
  checkRow(lab, keys(lab, 'RIGHT'), 1, 3);
  press(lab, 'OK');
  advance(lab, 2100);
  const again = keys(lab, 'OK', '66382e1a4f8faf4cce4370615e6f539aef23033119f3165f6d6e2ff459bb535f');
  assert.deepEqual([again.guiSuper, again.guiState, again.picture], [4, 2, 3]);
  press(lab, 'INFO');
  advance(lab, 2000);
  checkGrid(lab, capture(lab), 1, 3);
  press(lab, 'HALF');
  press(lab, 'CUSTOM');
  advance(lab, 2100);
  checkRow(lab, capture(lab), 1, 3);
  checkRow(lab, keys(lab, 'LEFT'), 1, 2);
  checkGrid(lab, keys(lab, 'HALF OK'), 1, 2);
  gridAspects(lab);
  press(lab, 'HALF');
  press(lab, 'CUSTOM');
  advance(lab, 2100);
  checkRow(lab, capture(lab), 7, 2);
  checkRow(lab, keys(lab, 'RIGHT RIGHT RIGHT RIGHT RIGHT'), 7, 100);
  const menu = keys(lab, 'MENU');
  assert.deepEqual([menu.guiSuper, menu.guiState, menu.picture, menu.aspect], [3, 2, 100, 7]);
}

function gridAspects(lab) {
  const codes = [3, 2, 4, 9, 5, 6, 8, 7, 1];
  for (const code of codes) checkGrid(lab, keys(lab, 'HALF CUSTOM2 OK'), code, 2);
  checkRow(lab, keys(lab, 'OK'), 1);
  for (const code of codes) checkRow(lab, keys(lab, 'RIGHT'), code);
  checkRow(lab, keys(lab, 'LEFT'), 7);
  press(lab, 'OK');
  advance(lab, 2100);
  checkGrid(lab, keys(lab, 'OK'), 7, 2);
  checkGrid(lab, keys(lab, 'LEFT'), 7, 2, false);
  checkGrid(lab, keys(lab, 'RIGHT'), 7, 2);
  checkRow(lab, keys(lab, 'OK'), 7);
}

function firstActions(lab) {
  const aspect = keys(lab, 'CUSTOM2');
  press(lab, 'CUSTOM');
  advance(lab, 2700);
  const panel = capture(lab);
  assert.deepEqual([aspect.aspect, panel.guiSuper, panel.guiState], [3, 4, 5]);
  picture(lab, panel, 3);
  press(lab, 'OK');
  advance(lab, 2100);
  assignments(lab, 169, 392);
}

// The original replay turns the dial before opening Button Function.
// A first press on a stationary dial must also work in shooting mode.
if (cold) test('E085: both Fn shortcuts before the first dial change', async () => {
  const lab = await boot(cold);
  checkInstallation(lab);
  pick(lab);
  const position = callAt(lab, 0x6e70fc08, [0xe0, 16]);
  const mode = callAt(lab, A.info, CALL.info, { 0: 36 });
  assert.deepEqual([position.ok, position.d0, mode.ok, mode.d0], [true, 0, true, 6]);
  firstActions(lab);
});

if (live) test('E085: both Fn actions with the native live mechanism state', async () => {
  const lab = await liveMechanism(live);
  dial(lab, 'M');
  pick(lab);
  assert.equal(lab.e.r8(0x605aed0d), 4);
  firstActions(lab);
});

const selector = process.env.E085_SELECTOR_IMAGE;
if (selector) test('E085: Picture Mode leaves the flash selector background clear at 65:24', async () => {
  const lab = await liveMechanism(selector);
  pick(lab);
  dial(lab, 'A');
  for (let i = 0; i < 8; i++) press(lab, 'CUSTOM2');
  const open = key => {
    press(lab, key);
    advance(lab, 2100);
    const snap = capture(lab);
    assert.deepEqual([snap.guiSuper, snap.guiState, snap.aspect, snap.picture], [4, 5, 7, 2]);
    return snap;
  };
  const flash = display(lab.e, open('RIGHT').pixels);
  assert.equal(flash.stats.p4b, 63538, 'stock flash background');
  press(lab, 'HALF');
  advance(lab, 1500);
  const natural = open('CUSTOM');
  checkRow(lab, natural, 7, 2);
  for (const mode of [2, 3]) {
    const snap = mode === 2 ? natural : keys(lab, 'RIGHT');
    assert.equal(snap.picture, mode);
    const lcd = display(lab.e, snap.pixels);
    // The old row check starts at y=360. The camera photo shows the
    // leftover Live Control background above the icon, at y=0..102.
    for (let y = 0; y < 103; y++) {
      const start = (y * 720 + 550) * 3;
      assert.ok(lcd.rgb.subarray(start, start + 270).every((v, i) => v === flash.rgb[start + i]),
        `unexpected Picture Mode background on LCD line ${y}`);
    }
    assert.equal(lcd.stats.p4b, flash.stats.p4b);
  }
  checkRow(lab, capture(lab), 7, 3);
  press(lab, 'OK');
  advance(lab, 2100);
  const exit = capture(lab);
  assert.deepEqual([exit.guiSuper, exit.guiState, exit.picture, exit.aspect], [2, 3, 3, 7]);
  assignments(lab, 169, 392);
});

if (image) test('E085: Fn1 and Fn2 picker wraps, shooting actions and committed assignments', async () => {
  const lab = await boot(image);
  const extended = checkInstallation(lab);
  dial(lab, 'M');
  assignments(lab, 15135, 2252);
  pick(lab);
  exercise(lab, extended);
  const restored = await reboot(lab, 169, 392, [1, 0, 0]);
  for (const [mode, code] of [['P', 3], ['A', 2], ['S', 4], ['M', 9]]) {
    dial(restored, mode);
    assignments(restored, 169, 392);
    press(restored, 'CUSTOM2');
    assert.equal(capture(restored).aspect, code, mode);
    if (extended) checkShootingIcon(restored, code);
  }
  if (extended) {
    for (const [state, code] of [[4, 5], [9, 6], [3, 8]]) {
      keys(restored, 'INFO CUSTOM2');
      checkShootingIcon(restored, code, false, state);
    }
    const direct = combined(restored);
    if (direct) zebraCrops(restored);
    await reversed();
    if (direct) await panels();
  }
});
