// The application dispatch and the GUI resolve the setting separately.
// Exercise the installed GUI lookup and its choice of first-frame event.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { stock } from './boot.mjs';
import { readBin } from '../../third_party/om-emu/emu/host/boot.mjs';
import { R, PC, SP, S } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgRead, dbgWrite, ld16, ld32, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const image = process.env.E108_SELECTOR_IMAGE;
const base = 0x7e101020, sp = 0x60208000, site = 0x7eb032cd, target = 0x7e126880;
const item = 0x602c06ac, animation = 0x602c06b0;
const fn = 0x01000032, magnify = 0x01000036;

function load(file) {
  const { rom, stock: original } = readBin(file, 'E108');
  assert.equal(original, file === stock);
  initMemory(32 << 20);
  resetInterp();
  addRegion({ base, size: rom.length, off: DRAM_OFF, kind: K_RAM, name: 'MAIN' });
  addRegion({ base: 0x60200000, size: 0x600000, off: DRAM_OFF + 0x1000000, kind: K_RAM, name: 'GUI' });
  dbgWrite(base, rom);
  if (!original) {
    assert.equal(dbgRead(site, 1)[0], 0xdc);
    assert.equal((site + Buffer.from(dbgRead(site + 1, 4)).readInt32LE(0)) >>> 0, target);
    assert.equal(createHash('sha256').update(dbgRead(target, 68)).digest('hex'),
      '3f098bcaa5c3aa3e49d925a82f05f5eaa3aa87979cd8022e149c15f9155ec97c');
  }
}

function stop(pc, frame = 0) {
  setBreakpoints([pc]);
  assert.equal(run(S.limit), RUN_BP, `GUI at ${R[PC].toString(16)}`);
  assert.deepEqual([R[PC], R[SP]], [pc, sp - frame]);
}

function row(mode, key, assignment, expected, direct, supplied) {
  R.fill(0);
  R[SP] = sp;
  R[PC] = supplied === undefined ? 0x7eb032a2 : site;
  R[3] = mode;
  R[0] = supplied ?? 0;
  S.insns = 0;
  S.limit = 1500;
  S.fault = null;
  st32(sp + 116, 1);
  st32(0x607a031c, mode);
  st32(0x607a0310, 0);
  st32(0x606e48b4, assignment);
  st32(0x606e48b8, key);
  st32(item, 0x555507d0);
  st32(animation, 1);
  stop(0x7eb032db);
  assert.deepEqual([ld16(item), ld16(item + 2), ld32(animation)], [expected, 0x5555, direct ? 0 : 1]);
  if (mode !== 10 || supplied !== undefined) return;
  // Skip unrelated display setup, then run the actual event decision.
  stop(0x7ea11d2c, 4); // entry of call 0x7ea11d2c,[],4
  const events = [];
  for (const argument of [1, 13]) {
    R[SP] = sp;
    st32(sp + 116, argument);
    R[PC] = 0x7eb033e1;
    stop(0x7eb03412);
    events.push([R[2], R[0]]);
  }
  // d2 is the argument the guest actually loaded. Argument 13 always
  // bypasses animation, even when the ordinary mode-10 row is animated.
  assert.deepEqual(events, [[1, direct ? 0xa309 : 0xa308], [13, 0xa309]]);
}

function exercise(file) {
  load(file);
  // Mode 7 calls a separate service. Mode 13 is a lookup miss.
  const rows = [[1, 85], [2, 16], [3, 9], [4, 6], [5, 2075], [6, 2], [8, 10], [9, 157],
    [10, 271], [11, 384], [12, 9], [13, 2000], [14, 85], [15, 451], [17, 476], [18, 2338],
    [19, 480], [20, 439], [21, 2346], [22, 2347]];
  for (const [mode, setting] of rows) {
    for (const key of [fn, magnify, 0x01000033, 0x01000037, 0x01000006, 0x01000022, 0x0100002e, 0x02000023]) {
      for (const id of [111, 271, 6, 2000, 0x1006f, 0x1010f]) {
        const direct = file !== stock && mode === 10 && [fn, magnify].includes(key) && [111, 271].includes(id);
        row(mode, key, id, direct ? id : setting, direct);
      }
    }
  }
  // Neither a different mode returning 271 nor a different result in
  // mode 10 is a shortcut. Enter with the result already in d0.
  row(7, fn, 111, 271, false, 271);
  row(10, fn, 111, file === stock ? 271 : 111, file !== stock, 271);
  row(10, magnify, 111, 85, false, 85);
}

test('E108: stock direct GUI mode 10 always selects Image Aspect', () => exercise(stock));
if (image) test('E108: direct GUI chooses the assigned row only for Fn and Magnify', () => exercise(image));
