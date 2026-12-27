import assert from 'node:assert/strict';
import test from 'node:test';
import { start, checkLive, checkWindow } from './live.mjs';
import { panel, press } from './menu.mjs';

const file = process.env.E108_ASPECT_IMAGE;
const shooting = '2c4773a2aa456d7b6905bb41c536defd69e930a00cd85f0b9d935b5375e3cdd4';
const panels = [
  ['5:4', 'e82b9e014c9c3ab5dddb1abe6bf2a7f04d8a888a5e16d15c78e00cfb8f21f0a2',
    '6f9f8314d5d97ba0607a95acb8dcff22ac012e8ed4f5f0b4a51597b2ccf40813',
    '28151f4d89eb470af8e32257e7b4cacaf8865fe458d78b6b5d71b73b4c30ee6b'],
  ['2:1', '297442bee999651bb0d8044206a9e5046ed355201b957bed9016f50c09175764',
    'bd014904eb30577a4afb7b4644dda2037b953786878851e148b22958eb3eda66',
    '65311a47b363bed40f37bf099f6760412f4cc51af368f81db09c8cf18a1a8b3a'],
  ['21:9', '3c6055a9aa11ef75298d7f8aba08779af63bb3c3496ff482426db7aa86d37315',
    'a9ba921dfb84dc611fa655a81109288c458d5112e0b0793f44b99006dae839c8',
    '28fda264cbd572902e217a9f5d588185747c364b025e06906ccd60eb94e030a2'],
  ['65:24', '009abb12bd323888142b26f2c8b0dec0797269a555a95ead8c05713365570ee4',
    '367e5be0bb1f840fdfafe3c4e23e71dfb27152b7be039a7772dad06813a565a7', shooting],
];
// Each inspected panel includes the highlighted sidebar icon, the
// scrolling strip and the large JPEG dimensions above it.
const strip = {
  '4:3': '85f8bdb1d74afbf8f68040ec22b93cb365fe36cdccdd111c546c33a65ddb3b01',
  '16:9': '0ab8b5986f81dfea7f2f5bd03b004344405b91ba0f12565cb7dae8f679450feb',
  '3:2': 'aac2750c803e8a713dd8ddb5733414dfcd24913e2d88302afb1281c116e353ac',
  '1:1': '2e52e9cdb204b1ea947d2c70259e2cacb97e4ec7c792a99dcc3446566f42ada6',
  '3:4': 'bb50528480117d3a657f97eed3418f4ec8212f0ef48594960415e48530016cf8',
  '5:4': 'da05e841e4b15651ab22eb20bba3b0f139d4118c836f7987a994094f518bf5b7',
  '2:1': 'c4df465b2955c5e51255a0dd602aea6acc5d044bb83db65313333bf392bad675',
  '21:9': 'b802b10d31131a9be081fda10a9cb2aacf08b108b13f172d777f889b4daf6b68',
  '65:24': 'd7dfd3f34003654463bbb5d1253ec82d510fee0f421db2ec66461266db9c005b',
};

function boot(flashState, fast = true) {
  const lab = start({ file, flashState, fast });
  checkLive(lab, fast);
  checkWindow(lab, flashState ? [7, 0, 122] : [1, 0, 0]);
  return lab;
}

if (file) test('E108: MENU, shooting and Live Control show the selected ratio across flash-only restart', () => {
  const lab = boot();
  for (const [ratio, sizes, row, badge] of panels) {
    for (const key of ['MENU', 'RIGHT', 'UP', 'UP', 'RIGHT']) press(lab, key);
    if (ratio === '5:4') for (let i = 0; i < 3; i++) press(lab, 'UP');
    assert.equal(press(lab, ratio === '5:4' ? 'UP' : 'DOWN'), sizes, `${ratio} sizes`);
    assert.equal(press(lab, 'OK'), row, `${ratio} row`);
    assert.equal(press(lab, 'MENU'), badge, `${ratio} shooting badge`);
  }
  const writer = boot(lab.e.flashStateDoc());
  assert.equal(panel(writer.e), shooting, '65:24 before flash commit');
  const { flash } = writer.e.flashStateDoc();
  assert.ok(flash.length);
  boot({ flash: structuredClone(flash) }, false);
  const restored = boot({ flash });
  assert.equal(panel(restored.e), shooting, '65:24 after restart');
  press(restored, 'OK');
  press(restored, 'DOWN');
  assert.equal(press(restored, 'DOWN'), strip['65:24']);
  assert.equal(press(restored, 'RIGHT'), strip['4:3']);
  assert.equal(press(restored, 'RIGHT'), strip['16:9']);
  for (const ratio of ['4:3', '65:24', '21:9', '2:1', '5:4', '3:4', '1:1', '3:2', '16:9', '4:3', '65:24']) {
    assert.equal(press(restored, 'LEFT'), strip[ratio], ratio);
  }
  assert.equal(press(restored, 'OK'), '7a9d810e2d6175ae3dfb7f1068d3545853ebcd0264059e763e3aeef769ea186a');
});
