// #176: the generated boot body's own helpers, in a process of their own (om-emu's memory is one per process and the host checks reload it):
//   E070_LIVE_INTEGRATION=1 heavy.sh build/node/bin/node --test emulator/ep2/body.test.mjs
import assert from 'node:assert/strict';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import * as L from './live.mjs';

const INTEGRATION = process.env.E070_LIVE_INTEGRATION === '1';
const stockFile = join(fileURLToPath(new URL('../..', import.meta.url)), 'firmware/OLY_E_070_1302_0000_0000.BIN');
test('emulator: the boot body keeps flash writes and lists its tasks', { skip: !INTEGRATION }, async () => {
  const lab = await L.openLab(stockFile, { ms: 300 }), { e } = lab;
  const { tasks, taskReport } = await import('./e070.mjs');            // after openLab: the board is chosen before the body loads
  assert.equal(L.runStart(lab).stop, 'labtime');
  assert.ok(L.stopAtIdle(lab));
  assert.ok(tasks(e, 0).some((t) => t.entry === 0x6f559ead), 'the mov task'); assert.match(taskReport(e, 0), /WAI/); assert.ok(taskReport(e, 1, { all: true }).length > 0);
  const src = 0x00018000, at = 0x43dd0000;
  e.wr(src, Uint8Array.from({ length: 512 }, (_, i) => i & 255));
  assert.equal(L.callAt(lab, 0x6F19C6C0, [0xf0, 40], { 0: 0, 4: at, 5: src, 1: 512 }).d0, 0);
  const doc = e.flashStateDoc(), page = doc.flash.find(([a]) => (a & 0x0fffffff) === (at & 0x0fffffff & ~0xffff));
  assert.ok(page, 'the written page is kept');
  assert.equal(Buffer.from(page[1], 'base64')[5], 5);
});
