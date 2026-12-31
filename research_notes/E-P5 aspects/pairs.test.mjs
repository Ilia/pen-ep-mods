import assert from 'node:assert/strict';
import test from 'node:test';
import { listFat } from '../../build/lab/third_party/om-emu/emu/src/boot/e101card.mjs';
import { start, checkLive, checkWindow } from '../../build/lab/emulator/e108/live.mjs';
import { press } from '../../build/lab/emulator/e108/menu.mjs';
import { rawShot, checkFile } from '../../build/lab/emulator/e108/raw-capture.mjs';
import { attachRawEngine } from '../../build/lab/emulator/e108/raw-engine.mjs';
import { checkRecording } from '../../build/lab/emulator/e108/recording.mjs';
import { attachStill } from '../../build/lab/emulator/e108/still.mjs';

test('E108: ART 5 pairs save the selected crop in both ORF and JPEG', () => {
  const file = process.env.E108_ASPECT_IMAGE;
  const lab = start({ file, sizeMiB: 240 });
  checkLive(lab, true);
  const { e } = lab;
  attachStill(lab);
  attachRawEngine(e);
  const keys = seq => seq.split(' ').forEach(k => press(lab, k));
  // ART 5 converts RAW alone to paired recording.
  keys('OK DOWN DOWN DOWN LEFT LEFT OK OK UP UP UP UP RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT OK');
  const sizes = file ? [[7,4608,1704,0,122], [8,4608,1976,0,103], [6,4608,2304,0,80], [5,4320,3456,16,0]]
    : [[9,2592,3456,140,0], [4,3456,3456,80,0], [2,4608,3072,0,27], [3,4608,2592,0,60]];
  for (const [i, [id,w,h,x,y]] of sizes.entries()) {
    keys(i ? 'OK LEFT OK' : 'OK DOWN DOWN DOWN LEFT OK');
    assert.deepEqual([e.r8(0x6041d9a1), e.r8(0x6041d9c0), e.r8(0x605ea1e3), e.r8(0x605ea1e5)],
      [1, 1, 104, 1]);
    const errors = new Map(e.errSeen);
    const { trace, records } = rawShot(lab, 2);
    checkRecording(trace, 5, e.labMs(), true);
    checkWindow({trace}, [id,x,y]);
    assert.deepEqual(e.errSeen, errors);
    assert.equal(e.card.unknown.size, 0);
    const files = listFat(e.card.img);
    assert.equal(files.length, 2 * (i + 1));
    const pair = files.slice(-2);
    assert.deepEqual(pair.map(f => f.path), ['ORF','JPG'].map(ext => `/DCIM/100OLYMP/PB14000${i+1}.${ext}`));
    pair.forEach((f, n) => checkFile(f, records[n], 5, false, [id,w,h]));
  }
});
