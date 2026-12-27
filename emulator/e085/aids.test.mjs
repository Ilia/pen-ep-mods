// Supply only video samples and key contacts. The E085 MOV and DISPLAY
// tasks must draw the correct marks in the final LCD composite.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { A, BASE, CALL, callAt, openLab, replayFor, runStart, startupChecks } from './lv.mjs';
import { capture, display, enableAid, press, selectEnglish } from './session.mjs';
import { checkLabel } from './overlay.mjs';
import { filmBody } from './film-text.mjs';

const image = process.env.E085_AIDS_IMAGE || process.env.E085_EXIF_IMAGE;

// For the virtual trial only, replace 1.B's existing overlay in flash.
// MOV and DISPLAY must reach it through the installed jumps after reset.
function install(lab, file) {
  const { e, fw } = lab;
  const code = readFileSync(file);
  const offset = 0x6ea6d000 - BASE, state = 0x6ea75020 - BASE;
  const original = fw.rom.subarray(offset, offset + 2410);
  assert.equal(createHash('sha256').update(original).digest('hex'),
    'e69e6ed32ef0862e6bec3d3960495c62244dd3cc0cd3b3f3c4549b212bc34acf');
  assert.ok(code.length > original.length && code.length <= 0x4000);
  assert.ok(fw.rom.subarray(offset + original.length, offset + code.length).every(v => v === 255));
  assert.ok(fw.rom.subarray(state, state + 8).every(v => v === 255));
  const base = fw.blocks[0].block.load + 32;
  e.flash.write(base + offset, code);
  e.flash.write(base + state, Buffer.alloc(8));
}

function chart({ e }) {
  const data = Buffer.alloc(1600 * 480, 255);
  for (let i = 0; i < data.length; i += 2) data[i] = 80;
  data[240 * 1600 + 2 * 300] = 250; // clipped and also an edge
  data[240 * 1600 + 2 * 401] = 120; // edge of exactly 40
  const frames = [0, 1, 2].map(i => e.r32(0x606065b0 + 16 * i) >>> 0);
  assert.deepEqual(frames, [0xada76300, 0xadb66300, 0xad986300]);
  for (const frame of frames) e.wr(frame, data);
  assert.equal(replayFor(e, 200).why, 'labtime');
}

function checkScreen(lab, state, focus) {
  const { e } = lab;
  const snap = capture(lab);
  assert.deepEqual([snap.guiSuper, snap.guiState, snap.aspect], [2, state, 1]);
  const mode = callAt(lab, A.info, CALL.info, { 0: 35 });
  assert.deepEqual([mode.ok, mode.d0], [true, focus]);
  if (state === 9) return checkLabel(e, snap, null);
  const { rgb, stats } = display(e, snap.pixels);
  assert.equal(stats.img3, focus === 1 ? 32 : 16, 'one 4×4 LCD cell per mark');
  for (const [left, colour] of [[300, [253, 0, 253]], [400, [254, 0, 0]]]) {
    if (left === 400 && focus !== 1) continue;
    for (let y = 240; y < 244; y++) {
      for (let x = left; x < left + 4; x++) {
        const i = 3 * (720 * y + x);
        assert.deepEqual([...rgb.subarray(i, i + 3)], colour, `LCD ${x},${y}`);
      }
    }
  }
}

if (image) test('E085: shooting LCD zebra and MF peaking through Live Control and clean INFO', async () => {
  const lab = await openLab(image);
  if (process.env.E085_SCREEN_AIDS) install(lab, process.env.E085_SCREEN_AIDS);
  const obs = runStart(lab);
  assert.deepEqual(startupChecks(obs).filter(([, ok]) => !ok), [], 'screen aid startup');
  if (!process.env.E085_SCREEN_AIDS) assert.equal(filmBody(lab.e), 'Z');
  selectEnglish(lab);
  enableAid(lab, 7043);
  enableAid(lab, 7045);
  chart(lab);
  checkScreen(lab, 3, 0);
  press(lab, 'OK');
  for (let i = 0; i < 8; i++) press(lab, 'DOWN');
  for (const key of ['RIGHT', 'RIGHT', 'OK']) press(lab, key);
  checkScreen(lab, 3, 1);
  for (const state of [4, 9, 3]) {
    press(lab, 'INFO');
    checkScreen(lab, state, 1);
  }
  for (const key of ['OK', 'LEFT', 'OK']) press(lab, key);
  checkScreen(lab, 3, 2);
  assert.deepEqual(lab.e.denied, []);
  assert.ok(lab.e.errLog.every(line => line.includes('0x2a001001')));
});
