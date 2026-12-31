import assert from 'node:assert/strict';
import test from 'node:test';
import { start, checkLive, checkWindow } from '../../build/lab/emulator/e108/live.mjs';
import { panel, press } from '../../build/lab/emulator/e108/menu.mjs';

// Whole inspected panels, including the selected item, size and neighbours.
// The new normal badges also appear on screen when a stock item is selected.
const strip = {
  1: 'df490e439cd56c852144a666dc8b78e14a0e94e01645158a57af6fab6f80fe65',
  3: '6f3a33d6102a3016d6ea44ffc114aff5dea93cfeb1afba501907ded69b0659d4',
  2: '0f2fadef1beee1ff635d70f3ea48ac16f4af3ff4a0adb693cbd1f361faf8b534',
  4: '6f995a981b280fa67e650471d0ab56fd5ed9c6112767b67232b93fc6b5fdbcb8',
  9: '9f644e1a7a6e7727f616b73fdf907056f3591d62efb5bd551235eea836e70ff6',
  5: 'c6e2cb64d6fdcec68cc0471f1e368999f6a74fb0eec6cdcd495815bd881bbdea',
  6: '8fd3088bdead57dd1cfd9f2e00a700d06a09d6ba05f6895778d571cb4bb0ad8b',
  8: '4f25d9389fef61e83363163669e73184f537b5b87c605d2b7bbfeaa615faf7ee',
  7: 'a01c0e2ff4392b3a546f73f3b115a04d0348317a28dbe3753a1bcc545723be05',
};
const shooting = {
  5: 'd33046a865d0e3b4983a9edf6edaef73fffa84c22625ed1f1e65857e090378b4',
  6: '8f541ee18e2184e727a2c72ff506fd93c59b62f57b48e67ee27547939dcd7328',
  8: 'de67691c724507eb5b085cdcf087cb3942a85956389113293cb87b148b73a934',
  7: '7e8215bdb4064035a05b995c17760b909eec9cc39313ecf4fab9a555e6c36dad',
};

test('E108: 1.T shooting badges and Live Control after flash-only restart', () => {
  const file = process.env.E108_ASPECT_IMAGE;
  const lab = start({file});
  checkLive(lab,true);
  for (const id of [5,6,8,7]) {
    const change = id === 5 ? 'UP UP UP UP' : 'DOWN';
    for (const key of `MENU RIGHT UP UP RIGHT ${change} OK`.split(' ')) press(lab,key);
    assert.equal(press(lab,'MENU'), shooting[id], `shooting badge ${id}`);
  }
  const writer = start({file, flashState:lab.e.flashStateDoc()});
  checkLive(writer,true);
  const {flash} = writer.e.flashStateDoc();
  assert.ok(flash.length);
  const restored = start({file,flashState:{flash}});
  checkLive(restored,true);
  checkWindow(restored,[7,0,122]);
  assert.equal(panel(restored.e),shooting[7]);
  press(restored,'OK');
  press(restored,'DOWN');
  assert.equal(press(restored,'DOWN'),strip[7]);
  assert.equal(press(restored,'RIGHT'),strip[1]);
  for (const id of [7,8,6,5,9,4,2,3,1,7]) {
    assert.equal(press(restored,'LEFT'), strip[id], `Live Control ${id}`);
    assert.equal(restored.e.r8(restored.e.r32(0x603b9f2c + 8 * 0x308)), id);
  }
});
