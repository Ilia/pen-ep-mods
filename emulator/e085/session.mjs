// #180: drive E085's own UI_IN scanner. The host supplies switch samples.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { compose } from '../../third_party/om-emu/emu/src/boot/e101screen.mjs';
import { A, BASE, CALL, callAt, callBytes, openLab, readCells, runStart, startupChecks, stopAtIdle } from './lv.mjs';

// UI_IN's group descriptors at 0x6e910690 point at 8-byte records. Feed samples
// to the scanner task: the RTOS forbids posting GUI events from the IRQ itself.
const LADDER = ['INFO', 'MENU', 'PLAY', 'ERASE', 'ZOOM', 'CUSTOM', 'RIGHT', 'LEFT', 'UP', 'DOWN'];
export const KEYS = { INFO: 0x1205, MENU: 0x89, PLAY: 0x84, ERASE: 0x87, ZOOM: 10, CUSTOM: 11,
  RIGHT: 8, LEFT: 7, UP: 5, DOWN: 6, OK: 4 };
const SAMPLE = 0x6e710ba8, PAD = 0x11800;

export function keyEvent(e, name, released) {
  assert.ok(Object.hasOwn(KEYS, name), `Unknown key: ${name}`);
  const ok = name === 'OK', group = ok ? 7 : 6, bit = ok ? 0 : LADDER.indexOf(name);
  const at = PAD + (released ? 64 : 0), data = at + 32;
  // Save the deferred caller's return slot before the nested call. Without
  // the private word, rets jumps back into the pad instead of returning.
  e.wr(at, [0xf8, 0xfe, 0xfc, 0x85, group, ...callBytes(at + 5, SAMPLE, 0, 4),
    // Wake the key task as the ADC interrupt does at 0x6e71175c.
    0xfc, 0xac, 0x1a, 0x7c, 0x69, 0x6e, 0x85, 1, ...callBytes(at + 20, 0x6e62105f, 0xc0, 12),
    0xf8, 0xfe, 4, 0xf0, 0xfc]);
  // OK is active low. The other four switches share this sample.
  const idle = ok ? e.r8(0x60551a00) | 1 : 0;
  e.w16(data, released ? idle : idle ^ (1 << bit));
  e.post(at, data, ok ? 1 : 2);
}

export async function boot(file, { card, flashState } = {}) {
  const lab = await openLab(file, { card, flashState });
  const failed = startupChecks(runStart(lab)).filter(([, ok]) => !ok);
  assert.deepEqual(failed, [], 'E085 failed to reach live view');
  if (lab.e.card) {
    const { e } = lab;
    assert.ok(e.card.reads > 0 && e.r32(0x6059c92c) === 1, 'E085 failed to mount the virtual card');
    assert.equal(e.card.unknown.size, 0, 'unsupported SD commands');
    assert.doesNotMatch(e.console, /Media Error/);
  }
  return lab;
}

export function press({ e, cpu, frames }, name) {
  const start = e.labMs();
  const starts = frames?.starts;
  const errors = e.errLog.length;
  keyEvent(e, name, false);
  const seen = [];
  const emitter = 0x6e7108f9;
  e.hook(emitter, 'UI_IN key', () => { seen.push(cpu.R[0] >>> 0); });
  try {
    e.at(start + 80, () => keyEvent(e, name, true));
    const stop = e.run({ maxLabMs: 500, maxMs: 60000 });
    assert.equal(stop.why, 'labtime', `${name}: ${stop.why}`);
    // On the small virtual card, 1.6 briefly shows an AVCHD warning after
    // MENU. Let the guest dismiss it and restart AF before reading the display.
    if (frames?.starts !== starts) {
      const settled = e.run({ maxLabMs: 3500, maxMs: 60000 });
      assert.equal(settled.why, 'labtime', `${name}: ${settled.why}`);
      assert.equal(frames.replies, frames.requests, 'incomplete live-view restart');
    }
    assert.equal(e.denied.length, 0, `${name}: refused device access`);
    assert.deepEqual(e.errLog.slice(errors), [], `${name}: firmware error`);
    assert.deepEqual(seen, [0x02000000 | KEYS[name], 0x02010000 | KEYS[name]], `${name}: wrong key events: ${seen.map(x => x.toString(16))}`);
  } finally { e.unhook(emitter); }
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

// E085 loads one 256-entry palette, not the E101's alternating 128-entry
// banks. In particular 0xff clears the overlay, whereas 0x7f can be opaque.
export function display(e, pixels) {
  const frame = compose(e, { order: ['p4a', 'p4b'] });
  const palette = Array.from({ length: 256 }, (_, i) => {
    const colour = e.store.get(0x9a900400 + i * 4) ?? 0;
    const y = colour & 255, cb = ((colour >>> 8) & 255) - 128, cr = ((colour >>> 16) & 255) - 128;
    const rgb = [y + 1.402 * cr, y - 0.344 * cb - 0.714 * cr, y + 1.772 * cb];
    return { alpha: ((colour >>> 24) & 15) / 15, rgb: rgb.map(v => Math.min(255, Math.max(0, Math.trunc(v)))) };
  });
  frame.stats.p8 = 0;
  for (const [i, index] of pixels.entries()) {
    const { alpha, rgb } = palette[index];
    if (!alpha) continue;
    frame.stats.p8++;
    for (let c = 0; c < 3; c++) {
      const j = 3 * i + c;
      frame.rgb[j] = frame.rgb[j] * (1 - alpha) + rgb[c] * alpha;
    }
  }
  return frame;
}
