// #177: what the E085 SDK stub's own code did in the #175 lab, which check_e085_lv.mjs does not read: after the start to live
// polling, the canary's digit (hook/lazy.c, run by the first live-view pass), the three data windows, and the image in RAM.
//   heavy.sh build/node/bin/node "research_notes/SDK per body/stub_e085.mjs" CANDIDATE.BIN DIGIT_ADDRESS
// DIGIT_ADDRESS: `mn10300-elf-nm <scratch>/sdk.elf | grep sdk_digit`. The stock file is the control: the copy ends before it.
import assert from 'node:assert/strict';
import { openLab, runStart } from '../../emulator/e085/lv.mjs';

const [bin, digit] = [process.argv[2], Number(process.argv[3])];
const CORE = 0x6ea6d000, WINDOWS = [0xaea75fff, 0xaea76000, 0xaea76fff], BASE = 0x6e601420;
const lab = await openLab(bin, { ms: 5000 });
const obs = runStart(lab);
const { e, fw } = lab;
assert.equal(obs.stop, 'labtime');
const got = Array.from({ length: 64 }, (_, i) => e.r8(CORE + i)), file = [...fw.rom.subarray(CORE - BASE, CORE - BASE + 64)];
assert.deepEqual(got, file, 'the first bytes of .text are in RAM as in the file');
for (const w of WINDOWS) assert.equal(e.r8(w), 0xff, `window byte 0x${w.toString(16)}`);
assert.equal(String.fromCharCode(e.r8(digit)), '6', 'the canary passed');
console.log(`PASS E085 stub: ${obs.waitEntries.length} live-view passes through the hook, canary digit '6', windows restored, .text in RAM`);
