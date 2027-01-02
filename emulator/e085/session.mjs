// #180: drive E085's own UI_IN scanner. The host supplies switch samples.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { A, BASE, CALL, CELLS, callAt, callBytes, openLab, readCells, replayFor, runStart, startupChecks, stopAtIdle } from './lv.mjs';
import { display } from './screen.mjs';
export { display };

// UI_IN's group descriptors at 0x6e910690 point at 8-byte records. Feed samples
// to the scanner task: the RTOS forbids posting GUI events from the IRQ itself.
// At 0x6ee40440 the firmware maps 0x87 to EV_PRESS_PLAY_KEY. The
// preceding ladder contact (0x84) maps to EV_PRESS_DEL_KEY at 0x6ee40460.
const LADDER = ['INFO', 'MENU', 'ERASE', 'PLAY', 'ZOOM', 'CUSTOM', 'RIGHT', 'LEFT', 'UP', 'DOWN'];
export const KEYS = { INFO: 0x1205, MENU: 0x89, PLAY: 0x87, ERASE: 0x84, ZOOM: 10, CUSTOM: 11, CUSTOM2: 0x120a,
  RIGHT: 8, LEFT: 7, UP: 5, DOWN: 6, OK: 4, HALF: 0x100, SHUTTER: 0x101 };
const SAMPLE = 0x6e710ba8, PAD = 0x11800;

export function keyEvent(e, name, released) {
  assert.ok(Object.hasOwn(KEYS, name), `Unknown key: ${name}`);
  if (name === 'HALF') {
    // IRQ 120: the system controller reports the changed port to UI_IN.
    e.setPorts(released ? e.ports | 2 : e.ports & ~2);
    return;
  }
  if (name === 'SHUTTER') {
    // Supply just the GIO edge and its registered callback argument. The
    // guest reads the pin again and runs the release debounce timer.
    e.pins.set(0xa0, released ? 1 : 0);
    e.post(0x6e711d1b, released ? 0x6e910384 : 0x6e910378);
    return;
  }
  if (name === 'CUSTOM2') {
    // Group 10 uses its own interrupt handler. It checks the pin against
    // the edge record before submitting the new switch byte to UI_IN.
    e.pins.set(0x0500000b, released ? 1 : 0);
    e.post(0x6e712043, released ? 0x6e9103cc : 0x6e9103c0);
    return;
  }
  const ok = name === 'OK', group = ok ? 7 : 6, bit = ok ? 0 : LADDER.indexOf(name);
  // OK is active low. The other four switches share this sample.
  const idle = ok ? e.r8(0x60551a00) | 1 : 0;
  sample(e, PAD + (released ? 64 : 0), group, released ? idle : idle ^ (1 << bit), ok ? 1 : 2);
}

// Group 5 is a latched one-hot selector. A turn produces one change event,
// not a key press followed by a release. The firmware owns the mode change.
export function dialSample(e, mode) {
  // E085 table 0x6E9105B0: 0x31 opens Live Guide, 0x0A enters Movie.
  const positions = { P: 0, IAUTO: 1, ART: 2, SCN: 3, MOVIE: 4, M: 5, S: 6, A: 7 };
  assert.ok(Object.hasOwn(positions, mode), `Unknown dial position: ${mode}`);
  sample(e, PAD + 128, 5, 1 << positions[mode], 1);
}

function sample(e, at, group, value, size) {
  const data = at + 32;
  // Save the deferred caller's return slot before the nested call. Without
  // the private word, rets jumps back into the pad instead of returning.
  e.wr(at, [0xf8, 0xfe, 0xfc, 0x85, group, ...callBytes(at + 5, SAMPLE, 0, 4),
    // Wake the key task as the ADC interrupt does at 0x6e71175c.
    0xfc, 0xac, 0x1a, 0x7c, 0x69, 0x6e, 0x85, 1, ...callBytes(at + 20, 0x6e62105f, 0xc0, 12),
    0xf8, 0xfe, 4, 0xf0, 0xfc]);
  e.w16(data, value);
  e.post(at, data, size);
}

export async function boot(file, { card, flashState, start = runStart } = {}) {
  const lab = await openLab(file, { card, flashState });
  const failed = startupChecks(start(lab)).filter(([, ok]) => !ok);
  assert.deepEqual(failed, [], 'E085 failed to reach live view');
  if (lab.e.card) {
    const { e } = lab;
    assert.ok(e.card.reads > 0 && e.r32(0x6059c92c) === 1, 'E085 failed to mount the virtual card');
    assert.equal(e.card.unknown.size, 0, 'unsupported SD commands');
    assert.doesNotMatch(e.console, /Media Error/);
  }
  return lab;
}

// When the card warning closes the state changes before the final repaint.
// Keep a bounded wait: a stuck warning must fail rather than swallow a key.
function warningVisible(e) {
  const group = e.r8(CELLS.guiSuper[0]);
  if (group === 1) return e.r8(CELLS.guiState[0]) === 5;
  return group === 2 && display(e, plane(e)).stats.p4b === 640 * 480;
}

function advance(e, name, maxLabMs) {
  const { why } = replayFor(e, maxLabMs);
  assert.equal(why, 'labtime', `${name}: ${why}`);
}

function waitForPlayback(e) {
  // With a file on the card, PLAY can still be switching services at
  // 500 ms. An empty card goes directly to the playback screen.
  for (let i = 0; e.r8(CELLS.guiSuper[0]) === 1 && e.r8(CELLS.guiState[0]) === 4; i++) {
    assert.ok(i < 4, 'PLAY: switching services timed out');
    advance(e, 'PLAY', 500);
  }
}

export function press({ e, cpu, frames }, name, halfUpMs = 850) {
  const start = e.labMs();
  const starts = frames?.starts;
  const errors = e.errLog.length;
  const full = name === 'SHUTTER';
  const closingPanel = name === 'OK' && e.r8(CELLS.guiSuper[0]) === 4 && e.r8(CELLS.guiState[0]) === 2;
  const first = full ? 'HALF' : name;
  keyEvent(e, first, false);
  const seen = [];
  const emitter = 0x6e7108f9;
  e.hook(emitter, 'UI_IN key', () => { seen.push(cpu.R[0] >>> 0); });
  try {
    if (full) {
      e.at(start + 400, () => keyEvent(e, name, false));
      e.at(start + 700, () => keyEvent(e, name, true));
    }
    e.at(start + (full ? halfUpMs : 80), () => keyEvent(e, first, true));
    advance(e, name, full ? 1350 : 500);
    if (name === 'PLAY') waitForPlayback(e);
    // Live Control ignores the next direction while the panel is sliding
    // in or out. The small card can also trigger an AVCHD warning on exit.
    const panel = name === 'OK' && e.r8(CELLS.guiSuper[0]) === 4 && e.r8(CELLS.guiState[0]) === 9;
    if (frames?.starts !== starts || panel || closingPanel) {
      // After an exposure the guest shows the review for five seconds.
      advance(e, name, full ? 6500 : 3500);
      if (closingPanel) {
        for (let i = 0; warningVisible(e); i++) {
          assert.ok(i < 8, 'Live Control exit: card warning did not clear');
          advance(e, name, 500);
        }
      }
      assert.equal(frames.replies, frames.requests, 'incomplete live-view restart');
    }
    assert.equal(e.denied.length, 0, `${name}: refused device access`);
    assert.deepEqual(e.errLog.slice(errors), [], `${name}: firmware error`);
    const expected = full ? [0x02000100, 0x02000101, 0x02010101, 0x02010100]
      : [0x02000000 | KEYS[name], 0x02010000 | KEYS[name]];
    assert.deepEqual(seen, expected, `${name}: wrong key events: ${seen.map(x => x.toString(16))}`);
  } finally { e.unhook(emitter); }
}

function invoke(lab, fn, form, d0, d1 = 0) {
  const result = callAt(lab, fn, form, { 0: d0, 1: d1, 4: 0 });
  assert.ok(result.ok, `E085 service 0x${fn.toString(16)}: ${result.why}`);
  return result.d0;
}

// The standalone LCD replays start with blank settings. Enable just
// their own aid through the firmware, at selectEnglish's idle boundary.
// The Custom Menu replay separately exercises the keys and persistence.
export function enableAid(lab, id) {
  assert.equal(invoke(lab, A.info, CALL.info, id), 0, 'aid must start off');
  invoke(lab, 0x6e85e22a, [0xe0, 20], id, 1);
  assert.equal(invoke(lab, A.info, CALL.info, id), 1, 'aid did not turn on');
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
  if (list.length !== 5) {
    assert.deepEqual(list.slice(5), [[5, 3776, 3024], [6, 4032, 2016], [8, 4032, 1728], [7, 4032, 1488]],
      'added aspect order and JPEG sizes');
  }
}

// Check the LCD rectangles separately from the AF windows. The native
// 3:2 LCD picture is 426 lines high; the 640-wide AF window is 424.
const GEOMETRY = [
  // code, label, medium, small, AF bounds, ratio, LCD size
  [1, 292, 2560, 1920, 1280, 960, [0, 320, 0, 240], [4, 3], 640, 480],
  [3, 291, 2560, 1440, 1280, 720, [0, 320, 30, 210], [16, 9], 640, 360],
  [2, 293, 2544, 1696, 1296, 864, [0, 320, 14, 226], [3, 2], 640, 426],
  [4, 294, 1920, 1920, 960, 960, [40, 280, 0, 240], [6, 6], 480, 480],
  [9, 295, 1440, 1920, 720, 960, [70, 250, 0, 240], [3, 4], 360, 480],
  // The 5:4 preview rounds to 608 pixels. The two wide AF grids round
  // independently, so they cannot be derived by doubling the smaller grid.
  [5, 1052, 2400, 1920, 1200, 960, [8, 312, 0, 240], [19, 15], 608, 480],
  [6, 1053, 2560, 1280, 1280, 640, [0, 320, 40, 200], [2, 1], 640, 320],
  [8, 1054, 2560, 1096, 1280, 552, [0, 320, 51, 189], [21, 9], 640, 274, [0, 640, 104, 376]],
  [7, 1055, 2560, 944, 1280, 472, [0, 320, 61, 179], [65, 24], 640, 236, [0, 640, 124, 356]],
];

function pageTable(e, ...sites) {
  const pointer = e.r32(sites[0] + 2);
  for (const pc of sites) {
    assert.equal(e.r16(pc), 0xdcfc, 'Image Aspect table load');
    assert.equal(e.r32(pc + 2), pointer, 'inconsistent Image Aspect pointers');
  }
  return pointer;
}

export function checkGeometry(lab, list) {
  checkNative(list);
  const { e } = lab;
  const codes = pageTable(e, 0x6f0f19ef, 0x6f0f1a3f, 0x6f0f1ade);
  const labels = pageTable(e, 0x6f0f19e4, 0x6f0f1ad3);
  for (const pc of [0x6f0f1ab2, 0x6f0f1aca]) assert.equal(e.r8(pc), list.length - 1, 'Image Aspect wrap');
  for (const [i, [id]] of list.entries()) assert.equal(e.r32(codes + 4 * i), id, `Image Aspect page ${i}`);
  const words = (a, count) => Array.from({ length: count }, (_, i) => e.r16(a + i * 2));
  for (const [i, [id, label, mw, mh, sw, sh, window, ratio, lw, lh, af640]] of GEOMETRY.slice(0, list.length).entries()) {
    const [, w, h] = list[i];
    assert.deepEqual(words(labels + 18 * i, 9), [label, 4032, 3024, w, h, mw, mh, sw, sh], `size labels ${id}`);
    for (const [cls, width, height] of [[11, mw, mh], [7, sw, sh]]) {
      assert.equal(invoke(lab, 0x6e8e97a2, [0, 0], id, cls), width, `JPEG width ${id}:${cls}`);
      assert.equal(invoke(lab, 0x6e8e97b6, [0, 0], id, cls), height, `JPEG height ${id}:${cls}`);
    }
    for (const table of [0x6e9b9552, 0x6e9c8468]) {
      assert.deepEqual(words(table + 8 * id, 4), window, `crop ${id} at ${table.toString(16)}`);
    }
    assert.deepEqual(words(0x6e9f2800 + 8 * id, 4), af640 ?? window.map(x => x * 2), `AF 640 crop ${id}`);
    for (const table of [0x6e9e1e5c, 0x6e9e2884, 0x6e9e29ac, 0x6e9e376c, 0x6e9e9030]) {
      assert.deepEqual([...e.rd(table + 2 * (id - 1), 2)], ratio, `live ratio ${id}`);
    }
    for (const table of [0x6e9e1e78, 0x6e9e1fa0]) {
      assert.deepEqual(words(table + 10 * (id - 1), 5), [id, lw, lh, (640 - lw) / 2, (480 - lh) / 2], `LCD ${id}`);
    }
  }
}

export function state(lab) {
  const { e } = lab;
  assert.ok(stopAtIdle(lab), 'no idle point for readback');
  const { guiSuper, guiState } = readCells(e);
  const aspect = invoke(lab, A.info, CALL.info, 392);
  assert.equal(aspect, invoke(lab, A.getter, CALL.getter, 0x3081), 'aspect differs from saved setting');
  return { guiSuper, guiState, aspect, picture: invoke(lab, A.info, CALL.info, 169), draws: e.osd.runs };
}

// Keep the uncomposited 8-bit overlay available for pixel comparisons.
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

// Blank settings start in Japanese. Change the language through Setup
// and verify the guest loaded English before comparing menu pixels.
export function selectEnglish(lab) {
  for (const key of ['MENU', 'DOWN', 'DOWN', 'DOWN', 'RIGHT', 'DOWN', 'RIGHT', 'DOWN', 'OK', 'MENU']) {
    press(lab, key);
  }
  const snap = capture(lab);
  const language = callAt(lab, A.info, CALL.info, { 0: 1012 });
  assert.deepEqual([snap.guiSuper, snap.guiState, language.ok, language.d0], [2, 3, true, 1]);
}
