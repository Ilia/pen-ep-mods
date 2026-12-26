// #180: drive E085's own UI_IN event handler. The host supplies key events, not GUI responses.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { A, BASE, CALL, callAt, callBytes, openLab, readCells, runStart, startupChecks, stopAtIdle } from './lv.mjs';

export const KEYS = { MENU: 0x89, INFO: 0x1205, OK: 4, UP: 5, DOWN: 6, LEFT: 7, RIGHT: 8, ZOOM: 10, CUSTOM: 11 };
const EMIT = 0x6e7108f9, PAD = 0x11800;

// Counterpart of om-emu's e101keys.emitKey. E085 xlate.json pairs the emitter by four callers.
// mov event,d0; mov 12,d1; call UI_IN,[d2,d3,a2,a3],20; rets. The two pads cannot overwrite one another.
export function keyEvent(e, name, released) {
  assert.ok(Object.hasOwn(KEYS, name), `Unknown key: ${name}`);
  const at = PAD + (released ? 32 : 0), key = KEYS[name];
  e.wr(at, [0xfc, 0xcc, key & 255, key >>> 8, Number(released), 2, 0x85, 12,
    ...callBytes(at + 8, EMIT, 0xf0, 20), 0xf0, 0xfc]);
  e.post(at);
}

export async function boot(file) {
  const lab = await openLab(file);
  const failed = startupChecks(runStart(lab)).filter(([, ok]) => !ok);
  assert.deepEqual(failed, [], 'E085 failed to reach live view');
  return lab;
}

export function press({ e }, name) {
  const start = e.labMs();
  keyEvent(e, name, false);
  e.at(start + 80, () => keyEvent(e, name, true));
  const stop = e.run({ maxLabMs: 500, maxMs: 60000 });
  assert.equal(stop.why, 'labtime', `${name}: ${stop.why}`);
  assert.equal(e.denied.length, 0, `${name}: refused device access`);
}

function invoke(lab, fn, form, d0, d1 = 0) {
  const result = callAt(lab, fn, form, { 0: d0, 1: d1, 4: 0 });
  assert.ok(result.ok, `E085 service 0x${fn.toString(16)}: ${result.why}`);
  return result.d0;
}

// Read the mode controller's list through its pointer, not a second copy of the menu.
// Run the camera's JPEG size functions for class 0 (large) on the booted image.
export function aspects(lab) {
  const rom = Buffer.from(lab.fw.rom.buffer, lab.fw.rom.byteOffset, lab.fw.rom.byteLength);
  const record = 0x6ea170a0 - BASE;
  assert.equal(rom.readUInt16LE(record), 392);
  const start = rom.readUInt32LE(record + 4) - BASE, count = rom.readUInt16LE(record + 12);
  assert.ok(count > 0 && count <= 9 && start >= 0 && start + count <= rom.length, 'invalid aspect list');
  assert.ok(stopAtIdle(lab), 'no idle point for aspect calls');
  return Array.from(rom.subarray(start, start + count), (id) => {
    assert.ok(id >= 1 && id <= 9, `invalid aspect code ${id}`);
    return [id, invoke(lab, 0x6e8e97a2, [0, 0], id), invoke(lab, 0x6e8e97b6, [0, 0], id)];
  });
}

export function checkNative(list) {
  assert.deepEqual(list.slice(0, 5), [[1, 4032, 3024], [3, 4032, 2272], [2, 4032, 2688],
    [4, 3024, 3024], [9, 2272, 3024]], 'E-P3 native aspect order and JPEG sizes');
  assert.equal(new Set(list.map(([id]) => id)).size, list.length, 'duplicate aspect');
}

export function state(lab) {
  const { e } = lab;
  assert.ok(stopAtIdle(lab), 'no idle point for readback');
  const { guiSuper, guiState } = readCells(e);
  const aspect = invoke(lab, A.info, CALL.info, 392);
  assert.equal(aspect, invoke(lab, A.getter, CALL.getter, 0x3081), 'aspect differs from saved setting');
  return { guiSuper, guiState, aspect, picture: invoke(lab, A.info, CALL.info, 169), draws: e.osd.runs };
}

// Keep palette indices available even when the display hardware's alpha is unknown.
export function plane(e) {
  const address = e.store.get(0x9a90004c);
  assert.ok(address, 'no 8-bit display plane');
  const data = e.rd((address & 0x3fffffff) | 0x40000000, 896 * 480);
  const pixels = Buffer.alloc(720 * 480);
  for (let y = 0; y < 480; y++) pixels.set(data.subarray(y * 896, y * 896 + 720), y * 720);
  return pixels;
}

export function capture(lab) {
  const status = state(lab), pixels = plane(lab.e);
  return { ...status, screen: createHash('sha256').update(pixels).digest('hex'), pixels };
}
