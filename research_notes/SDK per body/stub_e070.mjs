// #177: run the E070 SDK stubs' own code on the pinned om-emu core (emulator/ep2/machine.mjs), which check_e070.mjs does not
// reach: its boot model ends at the kernel's interrupt poll, before the start-up task calls the stub, and it wants stock bytes
// at the live-view wrapper.
//   heavy.sh build/node/bin/node "research_notes/SDK per body/stub_e070.mjs" CANDIDATE.BIN
// 1 start-up   the start-up site calls 0x6F1B1A00; that stub entered as the task does (`call ..,[],4`): the canary passes, the
//              FIRMWARE digit site reads `mov 0x36,d0`, the replaced stock call 0x6F54DB08 is made once, the windows are 0xFF
// 2 live view  (a build with the hook) the #174 wrapper check through the hook: receive arguments, results, stack; and the
//              info getter, battery mark and battery check unchanged
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { unpack } from '../../emulator/ep2/oe.mjs';
import { BASE, load, services, call, core } from '../../emulator/ep2/machine.mjs';
import { E070, checkWrapper, checkInfo, checkMark, checkBattery, checkSites } from '../../emulator/ep2/liveview.mjs';

const SITE = 0x6f1bb2fb, STUB = 0x6f1b1a00, NEXT = 0x6f54db08, DIGIT = 0x6f395bd8, CANARY = [0xaf342c5f, 0xaf342c90, 0xaf342dbf];
const { mem } = core;
const main = unpack(readFileSync(process.argv[2])).blocks[0];
const at = (a, n) => main.subarray(a - BASE, a - BASE + n);

load(main);
assert.equal(at(SITE, 1)[0], 0xdd, 'the start-up site is a call');
assert.equal((SITE + at(SITE, 7).readInt32LE(1)) >>> 0, STUB, 'the start-up site calls the stub');
let next = 0;
call(STUB, 0, 4, {}, services([[NEXT, 'df0004', () => { next++; return 0; }]]));
assert.equal(next, 1, 'the replaced call is re-issued once');
assert.deepEqual([0, 1, 2].map((i) => mem.ld8(DIGIT + i) & 0xff), [0x2c, 0x36, 0x00], 'FIRMWARE digit: mov 0x36,d0');
for (const c of CANARY) assert.equal(mem.ld8(c) & 0xff, 0xff, `window byte 0x${c.toString(16)} restored`);
console.log("PASS E070 stub start-up: canary digit '6', stock call re-issued, windows restored");

load(main);
if (at(E070.wrapper, 1)[0] === 0xdc) {
  assert.throws(() => checkSites(main), assert.AssertionError);     // why check_e070.mjs refuses this image
  const w = checkWrapper(), tags = checkInfo(), marks = checkMark(), battery = checkBattery();
  console.log(`PASS E070 stub live view through the hook: wrapper x${w.calls}, ${Object.keys(tags).length} info tags, ${marks} marks, battery ${battery.join(' ')}`);
} else {
  console.log('no live-view hook in this image');
}
