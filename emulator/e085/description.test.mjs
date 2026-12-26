// Select the actual Picture Modes and inspect each file written by the guest.
import assert from 'node:assert/strict';
import test from 'node:test';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { boot, capture, press, selectEnglish } from './session.mjs';
import { checkPhoto } from './photo.mjs';
import { checkFilmText } from './film-text.mjs';

const image = process.env.E085_EXIF_IMAGE;
const sequence = [
  [5, 100, 'LEICA M'], [1, 101, 'PRO-MIST'], [1, 102, 'ORANGE & TEAL'],
  [1, 103, 'EVERYTHING'], [1, 104, 'TRI-X 400'], [1, 105, 'CINE 800'],
  [1, 106, 'OLYMPUS DIGITAL CAMERA'], [1, 107, 'Portra 400'], [5, 2, 'OLYMPUS DIGITAL CAMERA'],
];

if (image) test('E085: seven film names and two stock descriptions on the virtual card', async () => {
  const lab = await boot(image);
  const { e } = lab;
  assert.equal(Buffer.from(e.rd(0x6e8d7b5d, 5)).toString('hex'), 'dca32bfaff');
  if (e.r32(0x6f058326) === 0x6ea7f000) {
    checkFilmText(lab.fw.blocks[1].data);
    selectEnglish(lab);
  }
  assert.equal(capture(lab).picture, 2);
  for (const [i, [steps, mode, name]] of sequence.entries()) {
    press(lab, 'OK');
    if (!i) press(lab, 'UP');
    for (let n = 0; n < steps; n++) press(lab, 'RIGHT');
    const panel = capture(lab);
    assert.deepEqual([panel.guiSuper, panel.guiState, panel.picture], [4, 2, mode]);
    press(lab, 'OK');
    assert.equal(capture(lab).picture, mode);
    press(lab, 'SHUTTER');
    const after = capture(lab);
    assert.deepEqual([after.guiSuper, after.guiState, after.picture, after.aspect], [2, 3, mode, 1]);
    const files = listFat(e.card.img).filter(f => f.path.startsWith('/DCIM/'));
    assert.equal(files.length, i + 1, `photo for mode ${mode}`);
    const file = files.find(f => f.path === `/DCIM/100OLYMP/P101000${i + 1}.JPG`);
    assert.ok(file);
    checkPhoto(file, 4032, 3024, name);
  }
});
