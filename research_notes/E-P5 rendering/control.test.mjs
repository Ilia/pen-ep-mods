// Negative control: the same shutter sequence on stock must expose
// inherited ART processing, including the two final non-contiguous IDs.
import assert from 'node:assert/strict';
import test from 'node:test';
import { start, checkLive } from '../../build/lab/emulator/e108/live.mjs';
import { press } from '../../build/lab/emulator/e108/menu.mjs';
import { shutter } from '../../build/lab/emulator/e108/shutter.mjs';
import { attachStill } from '../../build/lab/emulator/e108/still.mjs';
import { listFat } from '../../build/lab/third_party/om-emu/emu/src/boot/e101card.mjs';
import { checkPhoto } from '../../build/lab/emulator/e085/photo.mjs';
import { stockJobs } from './stock-jobs.mjs';

const modes = [2,100,101,102,103,104,105,106,107,108,109,119,120];
const selectors = [2,70,69,71,72,74,73,86,85,91,96,163,181];
const file = process.env.E108_NEUTRAL;

test('single JPEGs: native ART jobs on stock and twelve different firmware curves', () => {
  const lab = start({file, sizeMiB:240});
  const {e,cpu:{R,SP}} = lab;
  checkLive(lab,true);
  attachStill(lab);
  if (!file) stockJobs(lab);
  for (const [slot,mode] of modes.entries()) {
    if (slot) {
      const keys = slot === 1 ? 'OK UP RIGHT RIGHT RIGHT RIGHT RIGHT OK' : 'OK RIGHT OK';
      for (const key of keys.split(' ')) press(lab,key);
    }
    const native = slot && !file;
    const live = native || slot===2 ? selectors[slot] : 2;
    assert.deepEqual([e.r8(0x605ea1e3),e.r8(0xa087d195)], [mode,live]);
    const y = [], records = [], errors = new Map(e.errSeen);
    const trace = shutter(lab, new Map([
      [0x7e232c1c, () => y.push([e.r8(R[SP]+8), R[4]])],
      [0x7e3e6e29, () => records.push(e.r8(R[4]+17471))],
    ]));
    assert.deepEqual(e.errSeen,errors);
    assert.deepEqual(records,[native || slot===2 ? mode : 2]);
    assert.ok(trace.recording.some(v => Array.isArray(v) && v[0] === '88/10' && v[1] === 0));
    const files = listFat(e.card.img);
    assert.equal(files.length,slot+1);
    checkPhoto(files.at(-1),4608,3456,'OLYMPUS DIGITAL CAMERA');
    console.log(slot,live,y.length,[...new Set(y.map(([m,a]) => `${m}/${a.toString(16)}`))]);
    if (native) assert.ok(y.some(([m]) => m === live), `no ART ${slot} job`);
    else if (slot) {
      assert.ok(y.length>=2);
      for (const [m,ptr] of y) {
        assert.equal(ptr,0x7e121000+(slot-1)*576);
        assert.ok(m===3 || (slot===2 && m===69));
      }
    } else assert.deepEqual(y,Array(3).fill([3,0x7e448ac0]));
  }
});
