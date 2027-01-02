// Exercise both Drive directions through Live Control. The GUI setter
// alone accepts values even when the menu would skip them.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { STOCK } from '../check_e085_lv.mjs';
import { A, CALL, CELLS, callAt, replayFor } from './lv.mjs';
import { boot, capture, dialSample, enableAid, press, selectEnglish } from './session.mjs';
import { liveMechanism } from './camtop.mjs';
import { filmBody } from './film-text.mjs';

function checkDrive(lab, mode, sequential, row) {
  const s = capture(lab);
  const panel = row !== undefined;
  assert.deepEqual([s.guiSuper, s.guiState, s.picture], [panel ? 4 : 2, panel ? 2 : 3, mode]);
  const info = callAt(lab, A.info, CALL.info, { 0: 50 });
  assert.deepEqual([info.ok, info.d0], [true, sequential], `Drive in Picture Mode ${mode}`);
  const tags = [[0x8391, sequential], [0x9481, mode]];
  if (panel) tags.push([0x3162, row], [0x92b2, row]);
  for (const [tag, value] of tags) {
    const saved = callAt(lab, A.getter, CALL.getter, { 0: tag, 1: 0, 4: 0 });
    assert.deepEqual([saved.ok, saved.d0], [true, value], `parameter ${tag.toString(16)} in Picture Mode ${mode}`);
  }
}

// On stock, MOV wakes every display tick but some effects republish
// img1 only every fourth or sixth tick. A wake alone is not a refresh.
const stockTicks = { 101: 6, 104: 4, 105: 4, 106: 6, 107: 4, 108: 4, 109: 6 };
function checkPreview({ e, cpu, frames }, mode, ticks = stockTicks[mode] ?? 1) {
  const hook = e.hooks.get(A.lvWaitRet), original = hook.fn;
  const commands = frames.commands, errors = e.errLog.length;
  const buffers = [0, 1, 2].map(i => e.r32(0x606065b0 + i * 16));
  assert.ok(buffers.every(Boolean) && new Set(buffers).size === 3, `frame buffers in Picture Mode ${mode}`);
  const start = e.labMs();
  // Sample at a consistent phase. Before the first wake, the display
  // may already have latched the buffer for that wake.
  let previous, last = start, wakes = 0, longest = 0;
  hook.fn = (...args) => {
    if (cpu.R[0] & 1) {
      wakes++;
      const image = e.r32(CELLS.img1[0]);
      assert.ok((e.store.get(0x9a900030) & 0x20) && buffers.includes(image) && image === e.store.get(0x9a900038),
        `img1 in Picture Mode ${mode}`);
      if (image !== previous) {
        const now = e.labMs();
        longest = Math.max(longest, now - last);
        last = now;
        previous = image;
      }
    }
    return original(...args);
  };
  try {
    assert.equal(replayFor(e, 1000).why, 'labtime');
  } finally {
    hook.fn = original;
  }
  longest = Math.max(longest, e.labMs() - last);
  assert.deepEqual(e.errLog.slice(errors), []);
  assert.deepEqual(e.denied, []);
  if (cadence || mist) console.log('Picture Mode', mode, 'wakes', wakes, 'requests', frames.commands - commands, 'longest img1 gap (ms)', longest);
  assert.ok(e.labMs() - start >= 1000 && wakes >= 59 && frames.commands - commands >= 170,
    `Picture Mode ${mode}: ${wakes} wakes, ${frames.commands - commands} command 7 submissions`);
  assert.ok(longest <= ticks * 16.683 + 2, `Picture Mode ${mode}: ${longest} ms between img1 updates`);
  return wakes;
}

// A direct preview bypass could rotate img1 while dropping the soft layer.
// Watch the native submission AND return, not just the colour hook.
function checkMist(lab) {
  const { e, cpu } = lab;
  let sent = 0, done = 0;
  setProbes([0x6e8a1dd9, 0x6e8a1de0], pc => {
    if (pc === 0x6e8a1dd9) {
      assert.equal(sent, done, 'previous blend still outstanding');
      const job = cpu.R[6] >>> 0;
      assert.deepEqual([e.r8(0x606062a8), e.r16(job + 32), e.r16(job + 34)], [69, 218, 38]);
      sent++;
    } else {
      assert.equal(cpu.R[0], 0, 'blend failed');
      done++;
    }
  });
  try {
    const wakes = checkPreview(lab, 101, 1);
    assert.ok(Math.abs(done - wakes) <= 1 && Math.abs(sent - wakes) <= 1, `${sent}/${done} blends for ${wakes} wakes`);
  } finally {
    setProbes([], null);
  }
}

const preview = process.env.E085_PREVIEW_IMAGE;
const previewTable = '875f8538f1aa87707b59a1457801c78ff09cecc5d966cf1019dc36db21d11b43';
function checkPreviewTable(e, full) {
  // Only effect 83 may point at the Movie standby guard. Verify its
  // entire body before comparing all 29 entries with the earlier table.
  const table = Buffer.from(e.rd(0x6e9e36d4, 116));
  if (full && table.readUInt32LE(56) === 0x6ea77700) {
    assert.equal(createHash('sha256').update(e.rd(0x6ea77700, 42)).digest('hex'),
      '9945d29420d7416def2dd3a6be2afd7de3ce4053b68482d34c07f2bec4eefb17', 'Movie timer guard');
    table.writeUInt32LE(0x6e8a18ed, 56);
  }
  assert.equal(createHash('sha256').update(table).digest('hex'),
    full ? previewTable : 'ec8cb6901310f7f58dace6cf8b56db38e08538d76429e5ce4b7c803e567d387e');
}

const mist = process.env.E085_MIST_IMAGE || preview;
if (mist) test('E085: PRO-MIST updates as often as ART 1 in A mode', async () => {
  const lab = await liveMechanism(mist);
  selectEnglish(lab);
  dialSample(lab.e, 'A');
  assert.equal(replayFor(lab.e, 5000).why, 'labtime');
  for (const [mode, keys] of [[100, 'OK UP RIGHT RIGHT RIGHT RIGHT RIGHT OK'], [101, 'OK RIGHT OK']]) {
    for (const key of keys.split(' ')) press(lab, key);
    checkDrive(lab, mode, 0);
    if (mode === 100) checkPreview(lab, mode, 1);
    else checkMist(lab);
  }
  checkPreviewTable(lab.e, preview);
  for (const key of ['OK', 'LEFT', 'OK']) press(lab, key);
  checkDrive(lab, 100, 0);
  checkPreview(lab, 100);
});

// A rotating display alone does not prove that MOV kept the selected
// effect. Check the timer, native dispatch and its return on each wake.
function checkEffect(lab, mode, code) {
  const { e, cpu } = lab;
  // The 350 ms settling period can end between a dispatch and its
  // return. Trace from the idle readback and group events by MOV wake.
  const hook = e.hooks.get(A.lvWaitRet), original = hook.fn;
  const cycles = [];
  hook.fn = (...args) => {
    if (cpu.R[0] & 1) cycles.push([]);
    return original(...args);
  };
  const timer = e.r8(0x6e89d232) === 0xfc ? 0x6e89d238 : 0x6e89d232;
  setProbes([timer, 0x6e89d24d, 0x6e89d252], pc => {
    const cycle = cycles.at(-1);
    assert.ok(cycle, 'preview activity before first MOV wake');
    if (pc === timer) {
      if (timer === 0x6e89d238) assert.equal(e.r8(0x60605fae), 1, 'busy before arming the timer');
      assert.equal(cpu.R[1], 0, `Picture Mode ${mode} timer`);
      cycle.push('timer');
    } else if (pc === 0x6e89d24d) {
      // MOV reads this byte at 0x6E89D1C9. The Soft Focus job's
      // own byte at 0x606062A8 is not populated by every effect.
      assert.equal(e.r8(0x60605fa0), code, `Picture Mode ${mode} effect`);
      cycle.push('dispatch');
    } else {
      assert.equal(cpu.R[0], 0, 'preview dispatch failed');
      cycle.push('return');
    }
  });
  try {
    assert.equal(replayFor(e, 350).why, 'labtime');
    const settled = cycles.length;
    const wakes = checkPreview(lab, mode, 1);
    assert.equal(cycles.length, settled + wakes, 'preview wake count');
    // ART 1, 3 and 4 use the native direct path, without a MOV timer.
    const expected = [100, 102, 103].includes(mode) ? [] : ['timer', 'dispatch', 'return'];
    for (const [i, cycle] of cycles.entries()) {
      assert.deepEqual(cycle, expected, `Picture Mode ${mode} wake ${i + 1}`);
    }
  } finally {
    hook.fn = original;
    setProbes([], null);
  }
}

if (preview) test('E085: all ten ART previews refresh on every display tick in A mode', async () => {
  const lab = await liveMechanism(preview);
  selectEnglish(lab);
  dialSample(lab.e, 'A');
  assert.equal(replayFor(lab.e, 5000).why, 'labtime');
  for (const [i, code] of [70, 69, 71, 72, 74, 73, 86, 85, 91, 96].entries()) {
    const keys = i === 0 ? 'OK UP RIGHT RIGHT RIGHT RIGHT RIGHT OK' : 'OK RIGHT OK';
    for (const key of keys.split(' ')) press(lab, key);
    checkDrive(lab, 100 + i, 0);
    checkEffect(lab, 100 + i, code);
  }
  for (const key of 'OK RIGHT RIGHT RIGHT OK'.split(' ')) press(lab, key);
  checkDrive(lab, 2, 0);
  checkPreview(lab, 2);
});

// Apply the same Natural preview limits with Zebra enabled. Keep the
// video input constant so a quiet scene cannot hide the cost of drawing.
const cadence = process.env.E085_CADENCE_IMAGE;
if (cadence) test('E085: Natural maintains live preview cadence with Zebra off, grey and clipped', async () => {
  const lab = await liveMechanism(cadence);
  const { e } = lab;
  assert.equal(capture(lab).picture, 2);
  for (const [scene, luma, ink] of [['off', 128, 0], ['grey', 128, 0], ['clipped', 255, 6]]) {
    if (scene === 'grey') enableAid(lab, 7045);
    for (const addr of [0xada76300, 0xadb66300, 0xad986300]) e.wr(addr, Buffer.alloc(1600 * 480, luma));
    assert.equal(replayFor(e, 300).why, 'labtime');
    assert.equal(e.r32(0x6ea75020), scene === 'off' ? 0 : 0x104, scene);
    checkPreview(lab, 2);
    const plane = e.store.get(0x9a900040);
    if (scene !== 'off') assert.ok([0xaea80000, 0xaea9a400].includes(plane), scene);
    assert.equal(e.r8(plane + 120 * 448 + 180), ink, scene);
  }
  // Sensor completion need not coincide with the LCD interrupt.
  const frame = e.onFrame;
  try {
    for (const delay of [1, 5]) {
      e.onFrame = () => e.at(e.labMs() + delay, frame);
      assert.equal(replayFor(e, 250).why, 'labtime');
      checkPreview(lab, 2);
    }
  } finally {
    e.onFrame = frame;
  }
});

const image = process.env.E085_EXIF_IMAGE;
if (image || process.env.E085_LV_INTEGRATION === '1') test('E085: sequential and single drive in all ten ART slots', async () => {
  const lab = await boot(image || STOCK);
  if (image) assert.notEqual(filmBody(lab.e), 'E');
  selectEnglish(lab);
  press(lab, 'OK');
  press(lab, 'UP');
  checkDrive(lab, 2, 0, 169);
  for (const mode of [100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 2]) {
    const steps = mode === 100 ? 5 : mode === 2 ? 3 : 1;
    for (let i = 0; i < steps; i++) press(lab, 'RIGHT');
    checkDrive(lab, mode, 0, 169);
    press(lab, 'DOWN');
    press(lab, 'DOWN');
    checkDrive(lab, mode, 0, 2073);
    press(lab, 'RIGHT');
    checkDrive(lab, mode, 1, 2073);
    press(lab, 'OK');
    checkDrive(lab, mode, 1);
    checkPreview(lab, mode);
    press(lab, 'OK');
    checkDrive(lab, mode, 1, 2073);
    press(lab, 'LEFT');
    checkDrive(lab, mode, 0, 2073);
    press(lab, 'UP');
    press(lab, 'UP');
    checkDrive(lab, mode, 0, 169);
  }
  press(lab, 'OK');
  checkDrive(lab, 2, 0);
});
