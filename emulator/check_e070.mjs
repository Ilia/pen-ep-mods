// #174: E-P2 (E070 1.3) host checks before card staging, after the #166 gates (emulator/check_pen.mjs). The argument is
// the exact candidate .BIN make.py is about to stage. Runs serially, one emulated CPU at a time:
//   1. the live-view replay skeleton (emulator/ep2/liveview.mjs) on the candidate's decoded MAIN;
//   2. the start-up replay (emulator/ep2/startup.mjs) in a child process: the E-P1 lab's boot model, ported to E070.
// Prints one PASS line per check; any failure exits non-zero. Host model only: no LCD, sensor, timing or card.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { unpack } from './ep2/oe.mjs';
import { replayLiveView } from './ep2/liveview.mjs';
import { runStartup, checkStartup } from './ep2/startup.mjs';

const file = process.argv[2];
assert.ok(file, 'usage: check_e070.mjs CANDIDATE.BIN');
const data = readFileSync(file);
assert.equal(data.subarray(2, 4).toString('hex'), '0700', 'an E070 container');
const { blocks } = unpack(data);
assert.equal(blocks.length, 4, 'four OE blocks');

const lv = replayLiveView(blocks[0]);
console.log(`PASS E070 live view: wrapper queue ${lv.wrapper.queue} x${lv.wrapper.calls}, info tags ${JSON.stringify(lv.tags)}, ` +
  `${lv.marks} battery marks, battery check ${lv.battery.join(' ')}`);
const start = checkStartup(await runStartup(file));
console.log(`PASS E070 start-up: ${start.summary}`);
