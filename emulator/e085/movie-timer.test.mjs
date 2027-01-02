// Run the packed MOV call and both native timer tables, substituting
// only the setting read. Also enter from a different caller.
import assert from 'node:assert/strict';
import test from 'node:test';
import { R, S, PC, SP, PSW } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { addRegion, dbgWrite, DRAM_OFF, initMemory, K_RAM, st8, st16 } from '../../third_party/om-emu/emu/src/core/mem.mjs';
import { callBytes } from './frames.mjs';
import { BASE, openLab } from './lv.mjs';

const mov = 0x6e89d1cf, other = 0x10000;
function mapTimer(rom) {
  initMemory(20 << 20);
  resetInterp();
  for (const [i, base] of [0, 0x60600000, 0x60700000, 0x6e600000].entries()) {
    addRegion({ base, size: (i === 3 ? 14 : 1) << 20, off: DRAM_OFF + i * 0x100000, kind: K_RAM, name: 'Movie' });
  }
  dbgWrite(BASE, rom);
  dbgWrite(other, Buffer.from(callBytes(other, 0x6e8a18b9, 0xc0, 12)));
}

function delay(caller, gui, recording, quality, setting, effect) {
  st16(0x607147a8, gui);
  st8(0x60605de8, recording);
  dbgWrite(0x6e630d6b, Buffer.from([0x80, setting, 0xdf, 0xc0, 12])); // mov setting,d0; ret [d2,d3],12
  R.fill(0);
  R[0] = quality;
  R[1] = effect;
  R[2] = 123;
  R[3] = 456;
  R[PC] = caller;
  R[SP] = 0x80000;
  R[PSW] = 0xf00;
  S.insns = 0;
  S.fault = null;
  S.limit = 200;
  setBreakpoints([caller + (caller === other ? 7 : 5)]);
  assert.equal(run(S.limit), RUN_BP, `Movie timer at ${R[PC].toString(16)}`);
  assert.deepEqual([R[SP], R[2], R[3]], [0x80000, 123, 456]);
  return R[0];
}

function checkTimer(rom) {
  mapTimer(rom);
  const archived = Buffer.from(rom.subarray(0x6e9e370c - BASE, 0x6e9e3710 - BASE)).readUInt32LE() === 0x6ea77700;
  for (const quality of [3, 4, 5]) for (const setting of [1, 2]) {
    const native = setting === 2 ? 470 : quality === 4 ? 85 : 150;
    for (const [caller, gui, recording] of [[other, 0xf02, 0], [mov, 0xf02, 1], [mov, 0xf02, 2],
      [mov, 0xf01, 0], [mov, 0x302, 0], [mov, 0x1002, 0], [mov, 0xe02, 0]]) {
      assert.equal(delay(caller, gui, recording, quality, setting, 83), native);
    }
    assert.equal(delay(mov, 0xf02, 0, quality, setting, 83), 0);
    // Stock zero-extends the quality halfword on entry to effect 83.
    assert.equal(delay(other, 0xf02, 0, quality | 0x10000, setting, 83), native);
    if (archived) {
      assert.equal(delay(mov, 0xf02, 0, quality, setting, 82), setting === 2 || quality !== 4 ? 470 : 180);
    }
    assert.equal(delay(mov, 0xf02, 0, quality, setting, 74), 0);
  }
}

const image = process.env.E085_MOVIE_IMAGE;
if (image) test('E085: only Movie standby changes the effect 83 delay', async () => {
  checkTimer((await openLab(image)).fw.rom);
});

function timerGrid(rom) {
  mapTimer(rom);
  const grid = [];
  for (const caller of [mov, 0x6e89d28f, other]) {
    for (const [gui, recording] of [[0xf02, 0], [0xf02, 1], [0xf02, 2], [0xf01, 0], [0xe02, 0], [0x1002, 0]]) {
      for (const quality of [3, 4, 5]) for (const setting of [1, 2]) {
        for (let effect = 68; effect <= 98; effect++) {
          grid.push({ caller, gui, recording, quality, setting, effect,
            ms: delay(caller, gui, recording, quality, setting, effect) });
        }
      }
    }
  }
  return grid;
}

const retest = process.env.E085_RETEST_IMAGE;
if (retest) test('E085: both Movie callers preserve recording and unrelated timers', async () => {
  const { fw } = await openLab(retest);
  const reference = Buffer.from(fw.rom);
  assert.equal(reference.readUInt32LE(0x6e9e370c - BASE), 0x6e8a18ed);
  reference.set(Buffer.from('860c16aa45', 'hex'), 0x6e8a18b9 - BASE);
  const expected = timerGrid(reference);
  for (const row of expected) {
    if (row.caller !== other && row.gui === 0xf02 && !row.recording &&
        [78, 79, 80, 81, 82, 83, 87, 88, 93, 97].includes(row.effect)) row.ms = 0;
  }
  const actual = timerGrid(fw.rom);
  for (const [i, row] of actual.entries()) assert.deepEqual(row, expected[i]);
});
