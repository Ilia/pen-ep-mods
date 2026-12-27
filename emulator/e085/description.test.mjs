// Select the actual Picture Modes and inspect each file written by the guest.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { boot, capture, display, enableAid, press, selectEnglish } from './session.mjs';
import { checkPhoto } from './photo.mjs';
import { checkFilmText, filmBody } from './film-text.mjs';
import { checkLabel } from './overlay.mjs';

const image = process.env.E085_EXIF_IMAGE;
const sequence = [
  [5, 100, 'LEICA M'], [1, 101, 'PRO-MIST'], [1, 102, 'ORANGE & TEAL'],
  [1, 103, 'EVERYTHING'], [1, 104, 'TRI-X 400'], [1, 105, 'CINE 800'],
  [1, 106, 'OLYMPUS DIGITAL CAMERA'], [1, 107, 'Portra 400'], [5, 2, 'OLYMPUS DIGITAL CAMERA'],
];

// Inspected English Live Control frames, including the label, selected
// cell and right-hand icon. ART 7, 9 and 10 retain their stock names.
const pages = [
  '7207b5fcc50c7dffe027caf162a7920ff80e2b2afadda368f759ff63d1c1d349',
  '9541f8c4848d6ffffd6029c113cada49e54005922d0380e0e8e8ee5a3348cda9',
  'abf7851bb22e112e7fd3bd299fddcf7e62cc05894fe8970c7e7d22170f879d12',
  '20cc618585da1152b2d6903e3a4254d52b7bd15e24d0abec7fc9ebe7bf3dea5f',
  '96762c0b12a7323c6893f24eb859916b5ba34924323e853cc2d843bb560154f6',
  '239044b85a969f01338b4b3fb6814af62b21e95bf4def31a419bb1470037583a',
  '65ce2dc2f61e6fefbb13fa76624385e655741db5097108fd4a93e14da5eb8324',
  '46e70747fdd2b9a55a287a1e52701e7865dcd4be6b48fee12ba551efa3473a8c',
  'f762cb0b5b01a6d9e4c8b026931da9d8c29919f86299ad00e5680f63bec9f542',
  'e86e2e390bc9075d373ebbf54b3c1e4edc7524b5a30c3c0ecfb7ded9e0be2f5e',
];

function checkFilmPages(lab, version) {
  selectEnglish(lab);
  if ('BZ'.includes(version)) enableAid(lab, 7042);
  press(lab, 'OK');
  press(lab, 'UP');
  for (const mode of [3, 4, 5, 6, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 7, 1, 2]) {
    press(lab, 'RIGHT');
    const snap = capture(lab);
    assert.deepEqual([snap.guiSuper, snap.guiState, snap.picture], [4, 2, mode]);
    if (mode >= 100) {
      const rgb = display(lab.e, snap.pixels).rgb;
      assert.equal(createHash('sha256').update(rgb).digest('hex'), pages[mode - 100], `ART ${mode - 99} pixels`);
    }
  }
  press(lab, 'OK');
}

if (image) test('E085: seven film names and two stock descriptions on the virtual card', async () => {
  const lab = await boot(image);
  const { e } = lab;
  assert.equal(Buffer.from(e.rd(0x6e8d7b5d, 5)).toString('hex'), 'dca32bfaff');
  const version = filmBody(e), looks = version !== 'E';
  if (looks) {
    checkFilmText(lab.fw.blocks[1].data);
    checkFilmPages(lab, version);
  }
  assert.equal(capture(lab).picture, 2);
  for (const [i, [steps, mode, name]] of sequence.entries()) {
    press(lab, 'OK');
    if (!i && !looks) press(lab, 'UP');
    for (let n = 0; n < steps; n++) press(lab, 'RIGHT');
    const panel = capture(lab);
    assert.deepEqual([panel.guiSuper, panel.guiState, panel.picture], [4, 2, mode]);
    press(lab, 'OK');
    const before = capture(lab);
    assert.equal(before.picture, mode);
    const label = name === 'OLYMPUS DIGITAL CAMERA' ? null : name;
    if ('OMBZ'.includes(version)) checkLabel(e, before, label);
    press(lab, 'SHUTTER');
    const after = capture(lab);
    assert.deepEqual([after.guiSuper, after.guiState, after.picture, after.aspect], [2, 3, mode, 1]);
    if ('OMBZ'.includes(version)) checkLabel(e, after, label);
    const files = listFat(e.card.img).filter(f => f.path.startsWith('/DCIM/'));
    assert.equal(files.length, i + 1, `photo for mode ${mode}`);
    const file = files.find(f => f.path === `/DCIM/100OLYMP/P101000${i + 1}.JPG`);
    assert.ok(file);
    checkPhoto(file, 4032, 3024, name);
  }
});
