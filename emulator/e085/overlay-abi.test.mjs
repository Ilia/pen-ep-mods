// Exercise both E085 hooks in the interpreter, including the jump back
// into the SD loader. Supply the Picture Mode and power-class getters.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { checkFilmRow, checkLabel } from './overlay.mjs';
import { checkMeter } from './meter.mjs';
import { checkBattery } from './percentage.mjs';
import { display } from './screen.mjs';
import { callBytes } from './frames.mjs';
import { BASE, ROM_LEN } from './lv.mjs';
import { R, S, PC, SP, MDR } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP, RUN_LIMIT } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st8, st16, st32, ld32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const switches = process.env.E085_SWITCHED;
const marks = process.env.E085_SCREEN_AIDS;
const fitted = process.env.E085_LCD_MARKS;
const sampleX = x => fitted ? Math.floor(x * 640 / 720) : x;
const battery = process.env.E085_BATTERY;
const binary = battery || process.env.E085_METER || process.env.E085_OVERLAY;
const tick = 0x6ea6d000, commit = tick + 20, loader = 0x6ea77000, resume = 0x6e8904c9;
const active = 0x6ea75000, front = 0xaea80000, size = 448 * 240, back = front + size;
const af = 0x20000, stack = 0x80000, getter = 0x6e630d6b, name = 0x6e87a780;
const img1 = 0x6034cb10, img3 = img1 + 8, video = 0xada76300, reg = 0x9a900040;
const bytes = (a, n) => Buffer.from(dbgRead(a, n));

function init(image = binary) {
  initMemory(20 << 20);
  resetInterp();
  const pages = [0, 0x60300000, 0x60500000, 0x60600000, 0x60700000, 0x6e800000, 0x6ea00000, 0x9a900000, 0xaea00000];
  for (const [i, base] of pages.entries())
    addRegion({ base, size: 0x100000, kind: K_RAM, name: 'overlay', off: DRAM_OFF + 0x100000 * i });
  addRegion({ base: 0xad900000, size: 0x400000, kind: K_RAM, name: 'video', off: DRAM_OFF + 0x900000 });
  addRegion({ base: 0x6e700000, size: 0x100000, kind: K_RAM, name: 'power', off: DRAM_OFF + 0xd00000 });
  addRegion({ base: 0x6eb00000, size: 0x100000, kind: K_RAM, name: 'status', off: DRAM_OFF + 0xe00000 });
  dbgWrite(tick, Buffer.isBuffer(image) ? image : readFileSync(image));
  dbgWrite(active, Buffer.alloc(32));
  st32(0x6055f46c, 0);
  st32(0x60575e04, 0);
  st8(0x6ea78812, 0);
  st32(img1, video);
  st32(reg - 8, video);
  st32(0x606065d0, video); // Last entry, not flipIdx.
  st32(img3, af);
  st16(0x6067c59a, 360);
  st16(0x60604754, 0x0201);
  st32(0x60605e70, 1000);
  st16(0x607147a8, 0x0302);
  dbgWrite(af, Buffer.alloc(size));
  dbgWrite(front, Buffer.alloc(size * 2, 0xa5));
  dbgWrite(name, Buffer.alloc(160));
  dbgWrite(name + 160, Buffer.from('Z')); // Non-entry beyond the table.
  dbgWrite(name, Buffer.from('A'));
  dbgWrite(name + 16, Buffer.from('B'));
}

function execute(pc, mode, stock = af, duringScan, settings) {
  R.fill(0);
  R[SP] = stack;
  R[PC] = pc;
  R[MDR] = 0x12345678;
  for (let i = 1; i < 8; i++) R[i] = 1000 + i;
  R[0] = stock;
  S.insns = 0;
  S.fault = null;
  S.limit = settings?.length === 7 ? 3e6 : 1e6;
  const end = pc === tick ? loader : resume;
  setBreakpoints([getter, end]);
  if (pc === commit && duringScan) {
    assert.equal(run(10000), RUN_LIMIT);
    duringScan();
  }
  const step = () => assert.equal(run(S.limit), RUN_BP, `${R[PC].toString(16)} ${JSON.stringify(S.fault)}`);
  step();
  if (mode !== undefined) {
    assert.deepEqual([R[PC], R[0], R[1], R[4]], [getter, 0x9481, 0, 0]);
    if (settings) readSettings(step, mode, settings, duringScan);
    else {
      R[PC] = R[MDR];
      R[SP] += 12;
      R[0] = mode;
      step();
    }
  }
  assert.deepEqual([R[PC], R[SP], R[2], R[3], R[6], R[7]], [end, stack, 1002, 1003, 1006, 1007]);
  if (pc === commit) {
    assert.deepEqual([R[MDR], R[1], R[4], R[5]], [0x12345678, 1001, 1004, 1005]);
    return ld32(reg) >>> 0;
  }
  return ld32(active) >>> 0;
}

// Run the actual row getter, including its bounds checks. Only the
// underlying parameter service returns fixture values.
function readSettings(step, mode, settings, duringDraw) {
  const seen = [];
  const aspect = 0x6e85e1dd;
  function reply(value, interrupt) {
    R[0] = value;
    setBreakpoints([R[MDR]]);
    step();
    setBreakpoints([getter, loader, aspect]);
    if (interrupt) {
      // After the last getter, stop inside the plane clear.
      assert.equal(run(10000), RUN_LIMIT);
      interrupt();
    }
    step();
  }
  reply(mode);
  while (R[PC] === getter || R[PC] === aspect) {
    if (R[PC] === aspect) {
      assert.equal(R[3], 392);
      assert.ok(!seen.includes(6));
      seen.push(6);
      reply(settings[6], duringDraw);
      continue;
    }
    const index = R[1] - 10728;
    assert.deepEqual([R[0], R[4]], [0x85d4, 0]);
    assert.ok(index >= 0 && index < Math.min(6, settings.length) && !seen.includes(index));
    seen.push(index);
    reply(settings[index]);
  }
  if (settings.length === 3) assert.deepEqual(seen.sort(), [0, 1, 2]);
  else {
    if (seen.length === 3 && seen.includes(6)) {
      assert.deepEqual(seen, [0, 2, 6], 'invalid position');
      assert.equal(ld32(active), 0);
      assert.notEqual(ld32(0x6034cb7c), 0);
      return;
    }
    const known = [video, 0xadb66300, 0xad986300].includes(ld32(img1) >>> 0);
    assert.equal(seen.includes(5), known, 'read zebra only for known video buffers');
    for (const index of [0, 2]) assert.ok(seen.includes(index));
    const focus = ld32(0x60575e04) >>> 0;
    const manual = Boolean(focus && bytes(focus + 5, 1)[0] === 1);
    assert.equal(seen.includes(1), manual);
    assert.equal(seen.includes(3), manual && known);
  }
}

if (binary) test('E085 overlay: draw only named modes and never overwrite the displayed plane', () => {
  init();
  assert.equal(execute(tick, 100), front);
  assert.equal(execute(commit), front);
  const a = bytes(front, size);
  assert.equal(a.filter(v => v === 1).length, 18 * 4);
  assert.equal(a.filter(v => v === 4).length, 16 * 18 - 18 * 4);
  assert.ok(a.every(v => v === 0 || v === 1 || v === 4));
  assert.deepEqual([...a.subarray(30 * 448 + 175, 30 * 448 + 185)], [4, 4, 1, 1, 1, 1, 1, 1, 4, 4]);
  assert.equal(execute(tick, 100), front);
  assert.equal(execute(tick, 101), back);
  assert.equal(execute(commit), back);
  assert.deepEqual(bytes(front, size), a);
  assert.notDeepEqual(bytes(back, size), a);
  for (const m of [0, 2, 99, 102, 109, 110, 255]) {
    assert.equal(execute(tick, m), 0);
    assert.equal(execute(commit), af);
  }
  dbgWrite(name + 144, Buffer.from('a'));
  assert.equal(execute(tick, 109), front);
  assert.deepEqual(bytes(front, size), a);
  // Simulate an AF frame taking the display before the pending A
  // has appeared. Preparing B must leave A intact.
  st32(reg, af);
  assert.equal(execute(tick, 101), back);
  assert.deepEqual(bytes(front, size), a);
  assert.equal(execute(commit), back);
  assert.equal(execute(tick, 100), front);
  assert.equal(execute(tick, 101), front);
  assert.deepEqual(bytes(back, size), bytes(front, size));
  // MOV withdrew the label while DISPLAY was checking the AF frame.
  assert.equal(execute(commit, undefined, af, () => st32(active, 0)), af);
});

if (binary) test('E085 overlay: a delayed SD name replaces the restored label once and stays within 15 characters', () => {
  init();
  assert.equal(execute(tick, 100), front);
  assert.equal(execute(commit), front);
  const old = bytes(front, size);
  dbgWrite(name, Buffer.from('abcdefghijklmnz!'));
  st8(0x6ea78812, 2);
  assert.equal(execute(tick, 100), front);
  st8(0x6ea78812, 3);
  assert.equal(execute(tick, 100), back);
  assert.deepEqual(bytes(front, size), old);
  assert.equal(execute(commit), back);
  assert.equal(execute(tick, 100), back);
  const plane = bytes(back, size);
  assert.equal(plane.filter(Boolean).length, (15 * 12 + 4) * 18);
  assert.deepEqual(plane.subarray(28 * 448 + 88, 28 * 448 + 272), Buffer.alloc(184, 4));
  assert.deepEqual(plane.subarray(30 * 448 + 91, 30 * 448 + 101), old.subarray(30 * 448 + 175, 30 * 448 + 185));
  assert.deepEqual(plane.subarray(30 * 448 + 259, 30 * 448 + 269), Buffer.alloc(10, 1));
  assert.equal(execute(tick, 101), front);
  assert.equal(execute(commit), front);
  assert.deepEqual(bytes(back, size), plane);
});

if (binary) test('E085 overlay: AF wins on the first and last visible pixels, not the stride padding', () => {
  init();
  execute(tick, 100);
  for (const offset of [0, 359, 448, 239 * 448 + 359]) {
    st8(af + offset, 2);
    const original = bytes(af, size);
    assert.equal(execute(commit), af);
    assert.deepEqual(bytes(af, size), original);
    st8(af + offset, 0);
  }
  for (const offset of [360, 447, size - 1]) st8(af + offset, 3);
  assert.equal(execute(commit), front);
  assert.equal(ld32(img3), af);
  for (const other of [0, af + 4, af + 1]) assert.equal(execute(commit, undefined, other), other);
  for (const other of [0, af + 1]) {
    st32(img3, other);
    assert.equal(execute(commit, undefined, other), other);
  }
  st32(img3, af);
  st16(0x6067c59a, 320);
  assert.equal(execute(commit), af);
  st16(0x6067c59a, 360);
  st32(active, front + 4);
  assert.equal(execute(commit), af);
  st32(active, front);
  st32(img1, 0);
  st32(reg - 8, 0);
  assert.equal(execute(commit), af);
  assert.equal(execute(tick), 0);
});

if (binary) test('E085 overlay: clean view, output, live state and displayed image checked again at commit', () => {
  init();
  for (const [address, value] of [[0x60604754, 2], [0x60604755, 1], [0x605aed0d, 8],
    [0x60605e70, -1], [0x607147a8, 4], [0x607147a9, 9], [0x607147a9, 2], [0x607147a9, 5],
    [img1, 0], [reg - 8, 0], [0x606065d0, 0]]) {
    st8(0x607147a9, 4);
    assert.equal(execute(tick, 100), front);
    const old = ld32(address & ~3);
    if (value < 0 || address === img1 || address === reg - 8 || address === 0x606065d0) st32(address, value);
    else st8(address, value);
    assert.equal(execute(commit), af, address.toString(16));
    assert.equal(execute(tick), 0, address.toString(16));
    st32(address & ~3, old);
  }
});

if (binary) test('E085 overlay: compare the final pixels, including damage from higher LCD layers', () => {
  init();
  const store = new Map([[reg - 16, 9], [0x9a900384, 0x8080fe], [0x9a900390, 0x808000],
    [0x9a900404, 0x0f80807f]]);
  const e = { r32: ld32, store, rd: (a, n) => bytes(a === tick ? tick : a === 0x40000000 + af ? af : a + 0x40000000, n) };
  const snap = { pixels: Buffer.alloc(720 * 480) };
  const names = ['LEICA M', 'PRO-MIST', 'ORANGE & TEAL', 'EVERYTHING', 'TRI-X 400', 'CINE 800', null, 'Portra 400'];
  for (const [i, label] of [...names, ...Array.from({ length: 6 }, (_, j) => `CUSTOM ${j + 1}`)].entries()) {
    const slot = i % 8;
    const text = Buffer.alloc(16);
    if (label) text.write(label);
    dbgWrite(name + slot * 16, text);
    if (i >= 8) st8(0x6ea78812, 63);
    execute(tick, 100 + slot);
    store.set(reg, execute(commit));
    checkLabel(e, snap, label);
    if (!label) continue;
    const shown = store.get(reg);
    store.set(reg, shown === front ? back : front);
    assert.throws(() => checkLabel(e, snap, label), /published plane/);
    store.set(reg, shown);
    st8(shown, 4);
    assert.throws(() => checkLabel(e, snap, label), /label area/);
    st8(shown, 0);
    const occlusion = 56 * 720 + 360;
    snap.pixels[occlusion] = 1;
    assert.throws(() => checkLabel(e, snap, label), /on LCD/);
    snap.pixels[occlusion] = 0;
  }
  st8(0x607147a9, 9);
  st32(img3, back);
  assert.throws(() => checkLabel(e, snap, null), /native AF shadow replaced/);
  st32(img3, af);
  assert.throws(() => checkLabel(e, snap, null), /label still published/);
  execute(tick);
  assert.throws(() => checkLabel(e, snap, null), /stale label/);
  store.set(reg - 16, 1);
  checkLabel(e, snap, null);
  store.set(reg - 16, 9);
  store.set(reg, execute(commit));
  checkLabel(e, snap, null);
});

const mf = 0x60105, meter = active + 8;

function chart(level, right, down) {
  const frame = Buffer.alloc(1600 * 480, 255);
  for (let y = 144; y < 336; y += 4) {
    for (let x = 232; x < 488; x += 4) {
      const at = 1600 * y + 2 * x;
      frame[at] = level;
      frame[at + 2] = right;
      frame[at + 1600] = down;
    }
  }
  return frame;
}

function meterPass(mode, best, level) {
  const address = execute(tick, mode);
  assert.ok(address === front || address === back);
  assert.equal(execute(commit), address);
  assert.equal(ld32(meter) & 0xffff, best);
  const data = bytes(address, size);
  const caption = createHash('sha256');
  for (let y = 0; y < 18; y++) {
    const row = (50 + y) * 448 + 150;
    caption.update(data.subarray(row - 40, row));
    const bar = Buffer.alloc(98, 4);
    if (y === 2 || y === 15) bar.fill(1);
    else if (y > 2 && y < 15) {
      bar.fill(1, 0, level + 1);
      bar[97] = 1;
    }
    assert.deepEqual(data.subarray(row, row + 98), bar, `bar row ${y}`);
  }
  assert.equal(caption.digest('hex'), '8e63bbdec16d729f6aae2564857d88613ae16826686feeebe1878725ce2553ae', 'REL');
  return data;
}

if (battery || process.env.E085_METER) test('E085 meter: MF samples the displayed luma every other tick, with decay and a floor', () => {
  init();
  st32(0x60575e04, mf - 5);
  st8(mf, 1);
  dbgWrite(video, chart(10, 10, 10));
  const empty = meterPass(2, 24, 0);
  assert.equal(empty.filter(Boolean).length, 140 * 18 + 4 * (14 * 3 * 2 - 9));
  const store = new Map([[reg - 16, 9], [reg, front], [0x9a900384, 0x8080fe],
    [0x9a900390, 0x808000], [0x9a900404, 0x0f80807f]]);
  const lcd = display({ store, rd: (a, n) => bytes(a + 0x40000000, n) }, Buffer.alloc(720 * 480));
  checkMeter(lcd, 0);
  assert.throws(() => checkMeter(lcd, 1), /bar row/);
  for (const [x, y, error] of [[220, 100, /REL/], [499, 135, /bar row/], [232, 144, /corner/], [487, 335, /corner/]]) {
    const at = 3 * (720 * y + x) + 2;
    lcd.rgb[at] ^= 1;
    assert.throws(() => checkMeter(lcd, 0), error);
    lcd.rgb[at] ^= 1;
  }
  const sharp = chart(0, 255, 255);
  dbgWrite(video, sharp);
  assert.deepEqual(meterPass(2, 24, 0), empty);
  meterPass(2, 1530, 96);
  assert.ok(bytes(video, sharp.length).equals(sharp));
  dbgWrite(video, chart(150, 50, 250));
  meterPass(2, 1530, 96);
  meterPass(2, 1483, 38);
  st8(mf, 0);
  assert.equal(execute(tick, 2), 0);
  assert.equal(execute(commit), af);
  st8(mf, 1);
  meterPass(2, 600, 96);
  st8(0x607147a9, 9);
  assert.equal(execute(tick), 0);
  st8(0x607147a9, 4);
  dbgWrite(video, chart(2, 0, 3));
  meterPass(2, 24, 36);
});

if (battery || process.env.E085_METER) test('E085 meter: the four corners and caption coexist with the film name and yield to AF', () => {
  init();
  st32(0x60575e04, mf - 5);
  st8(mf, 2);
  assert.equal(execute(tick, 100), front);
  const label = bytes(front, size);
  st8(mf, 1);
  for (const frame of [0xadb66300, 0xad986300, video]) {
    st32(img1, frame);
    st32(reg - 8, frame);
    st32(0x606065d0, frame);
    dbgWrite(frame, chart(200, 198, 199));
    const plane = meterPass(100, 24, 36);
    assert.deepEqual(plane.subarray(0, 50 * 448), label.subarray(0, 50 * 448));
    for (const [x, dx] of [[116, 1], [243, -1]]) {
      for (const [y, dy] of [[72, 1], [167, -1]]) {
        const pixel = (i, j) => plane[(y + dy * j) * 448 + x + dx * i];
        for (const [i, j, ink] of [[0, 0, 4], [1, 1, 1], [1, 12, 1], [12, 1, 1],
          [1, 13, 4], [13, 1, 4], [3, 3, 0], [1, 14, 0], [14, 1, 0]]) assert.equal(pixel(i, j), ink);
      }
    }
    st8(af + 120 * 448, 3);
    assert.equal(execute(commit), af);
    st8(af + 120 * 448, 0);
    assert.equal(execute(commit), ld32(active) >>> 0);
    st8(mf, 0);
    const noMeter = execute(tick, 100);
    assert.deepEqual(bytes(noMeter, size), label);
    st8(mf, 1);
  }
  for (const address of [img1, reg - 8, 0x606065d0]) st32(address, 0xada76000);
  assert.equal(execute(tick, 2), 0);
});

const adc = active + 12, enabled = active + 29, source = 0x6055f46c, level = 0x6055f46a;

function runPower(pc, end, raw = 0) {
  R.fill(0);
  R[PC] = pc;
  R[SP] = stack;
  R[0] = raw;
  R[1] = 123;
  R[2] = 456;
  R[3] = 789;
  S.insns = 0;
  S.fault = null;
  S.limit = 500;
  setBreakpoints([end]);
  assert.equal(run(S.limit), RUN_BP, `power hook at ${R[PC].toString(16)}: ${JSON.stringify(S.fault)}`);
  assert.deepEqual([R[PC], R[SP], R[1]], [end, stack, 123]);
}

function sample(raw, startup = false) {
  const sequence = ld32(adc) >>> 16;
  if (startup) {
    st32(stack + 8, 0x123402);
    runPower(tick + 0x80, 0x6e733de3, raw);
    assert.deepEqual([R[0], R[2], R[3], R[7]], [raw, 2, 789, raw]);
  } else {
    // The displaced source getter, including retf [],0.
    dbgWrite(0x6e734fcb, Buffer.from('fca868f45560de0000', 'hex'));
    st8(0x6055f468, 4);
    runPower(tick + 0xb0, 0x6e734376, raw);
    assert.deepEqual([R[0], R[2], R[3], R[MDR]], [4, 456, raw, tick + 0xd2]);
  }
  assert.equal(ld32(adc) >>> 0, ((sequence + 1) * 65536 + raw) >>> 0);
}

function icon(hidden) {
  const stub = 0x50000;
  dbgWrite(stub, Buffer.from(callBytes(stub, tick + 0xe0, 0x80, 8)));
  // A class getter returning the native battery class with ret [],4.
  dbgWrite(0x6e86b820, Buffer.from('2c0002df0004', 'hex'));
  if (hidden) {
    runPower(stub, stub + 7);
    assert.deepEqual([R[0], R[2]], [0, 456]);
  } else {
    dbgWrite(0x6ebc88cb, Buffer.from('df8008', 'hex'));
    runPower(stub, stub + 7);
    assert.deepEqual([R[0], R[2], R[MDR]], [512, 456, tick + 0x100]);
  }
}

const percentRasters = {
  100: 'bb2a04e8461d3fa6f8a026f1e4d656843713008619582d418389115d6ea75ac2',
  99: 'dc40c87448b35f3b4659c9f2b18bdd8fd71cbe53fec095710596ff0065328ddc',
  51: '2b0d6a983c4aa4379f55fae6beabeb60e75f8715a2adacafc982e739ae9f4788',
  50: '983b72b2fc39b5b62fda40ff491cb004d522af2bcf5b798f54ae60fc1c877125',
  25: 'ef22e5c753239337e2a5b27010578ec99bb2bdd122f931ed66c7005367f82fcd',
  1: '430e000457cb8e6bfdd6b8161e1dd45eef82cb0ed6bcda23018ce077c27de2e5',
};

function checkPercent(value) {
  const plane = execute(tick, 2);
  assert.equal(execute(commit), value ? plane : af);
  icon(Boolean(value));
  if (!value) return assert.equal(plane, 0);
  assert.ok(plane === front || plane === back);
  const pixels = bytes(plane, size);
  assert.equal(pixels.filter(Boolean).length, 52 * 18);
  const hash = createHash('sha256');
  for (let y = 6; y < 24; y++) hash.update(pixels.subarray(448 * y + 6, 448 * y + 58));
  assert.equal(hash.digest('hex'), percentRasters[value], `${value}%`);
}

if (battery) test('E085 battery: both ADC continuations, one median per new reading, no upward jumps', () => {
  init();
  st16(source, 512);
  st16(level, 75);
  st8(enabled, 1);
  checkPercent(0);
  st32(adc, 0xfffd0000);
  sample(0, true);
  checkPercent(0);
  sample(1024);
  checkPercent(0);
  sample(745, true);
  checkPercent(100);
  sample(552);
  checkPercent(100);
  checkPercent(100);
  sample(744);
  checkPercent(99);
  for (const [raw, expected] of [[650, 51], [649, 51], [745, 51], [600, 50], [599, 25],
    [1023, 25], [1023, 25], [0, 25], [1, 25], [552, 1]]) {
    sample(raw);
    checkPercent(expected);
  }
});

if (battery) test('E085 battery: stock icon on warnings, AF, disabled percentage and external power', () => {
  init();
  st16(level, 100);
  st16(source, 256);
  st8(enabled, 1);
  sample(920);
  checkPercent(0);
  st16(source, 1024);
  checkPercent(0);
  sample(649);
  checkPercent(50);
  for (const v of [1, 0, 257]) {
    st16(level, v);
    icon(false);
    checkPercent(0);
    st16(level, 50);
    checkPercent(50);
  }
  st8(af, 2);
  assert.equal(execute(commit), af);
  icon(false);
  st8(af, 0);
  checkPercent(50);
  for (const v of [0, 2]) {
    st8(enabled, v);
    checkPercent(0);
  }
  st8(enabled, 1);
  checkPercent(50);
  st16(source, 256);
  checkPercent(0);
  st16(source, 512);
  checkPercent(0);
  sample(600);
  checkPercent(25);
});

if (battery) test('E085 battery: ADC boundaries and simultaneous label, meter and percentage', () => {
  for (const [raw, value] of [[1, 1], [1023, 100], [65535, 0]]) {
    init();
    st16(source, 512);
    st16(level, 2);
    st8(enabled, 1);
    sample(raw, true);
    checkPercent(value);
  }
  sample(649);
  checkPercent(50);
  const percent = bytes(ld32(active) >>> 0, 28 * 448);
  st32(0x60575e04, mf - 5);
  st8(mf, 1);
  dbgWrite(video, chart(0, 255, 255));
  const data = meterPass(100, 1530, 96);
  assert.deepEqual(data.subarray(0, 28 * 448), percent);
  assert.equal(data.subarray(28 * 448, 46 * 448).filter(Boolean).length, 16 * 18);
  icon(true);
  st8(0x607147a9, 9);
  assert.equal(execute(tick), 0);
  assert.equal(execute(commit), af);
  icon(false);
});

function initRows(image, ops = JSON.parse(readFileSync(process.env.E085_MENU_OPS))) {
  init(image);
  addRegion({ base: 0x6e600000, size: 0x100000, kind: K_RAM, name: 'parameters', off: DRAM_OFF + 0xf00000 });
  dbgWrite(getter, Buffer.from([0xdf, 0xc0, 12]));
  for (const at of [0x6e85e1d8, 0x6ea71000])
    dbgWrite(at, Buffer.from(ops.find(op => op.at === at).new, 'hex'));
}

if (switches) test('E085 menu: independently switch battery, MF meter and film name through the row getter', () => {
  initRows(switches);
  st16(source, 512);
  st16(level, 100);
  sample(745, true);
  st32(0x60575e04, mf - 5);
  st8(mf, 1);
  dbgWrite(video, chart(0, 255, 255));
  const regions = [[0, 28], [50, 168], [28, 46]];
  const read = (plane, [first, end]) => bytes(plane + first * 448, (end - first) * 448);
  const draw = settings => execute(tick, 100, af, undefined, settings);
  const full = draw([1, 1, 1]);
  assert.equal(execute(commit), full);
  const reference = regions.map(region => read(full, region));
  assert.deepEqual(reference.map(p => p.filter(Boolean).length), [52 * 18, 2820, 16 * 18]);
  const percent = createHash('sha256');
  for (let y = 6; y < 24; y++) percent.update(reference[0].subarray(448 * y + 24, 448 * y + 76));
  assert.equal(percent.digest('hex'), percentRasters[100], 'percentage beside the native icon');
  const store = new Map([[reg - 16, 9], [reg, front], [0x9a900384, 0x8080fe], [0x9a900390, 0x808000]]);
  for (const mask of [0, 1, 2, 3, 4, 5, 6, 7, 0]) {
    const settings = [1, 2, 4].map(bit => Number(Boolean(mask & bit)));
    const plane = draw(settings);
    assert.equal(execute(commit), mask ? plane : af);
    icon(Boolean(mask & 1));
    assert.equal(ld32(meter) & 0xffff, mask & 2 ? 1530 : 0);
    if (mask === 6) {
      store.set(reg, plane);
      const lcd = display({ store, rd: (a, n) => bytes(a + 0x40000000, n) }, Buffer.alloc(720 * 480));
      checkMeter(lcd, 96, 16 * 18 * 4);
      assert.throws(() => checkMeter(lcd, 96), /footprint/);
      assert.throws(() => checkMeter(lcd, 96, 16 * 18 * 4 - 1), /footprint/);
    }
    if (!mask) {
      assert.equal(plane, 0);
      continue;
    }
    for (const [i, region] of regions.entries()) {
      const wanted = settings[i] ? reference[i] : Buffer.alloc(reference[i].length);
      assert.ok(read(plane, region).equals(wanted), `mask ${mask}, setting ${7040 + i}`);
    }
  }
  assert.equal(draw([2, 65535, 256]), 0);
  st8(0x607147a9, 9);
  assert.equal(execute(tick), 0);
  assert.equal(execute(commit), af);
});

function initMarks(image = marks, ops) {
  initRows(image, ops);
  dbgWrite(active + 32, Buffer.alloc(8));
  dbgWrite(0x6e85e1dd, Buffer.from([0xdf, 0xc0, 16]));
  addRegion({ base: 0x6e900000, size: 0x100000, kind: K_RAM, name: 'LCD tables', off: DRAM_OFF + 0x1000000 });
  for (const [i, [w, h]] of [[640, 480], [640, 426], [640, 360], [480, 480], [608, 480],
    [640, 320], [640, 236], [640, 274], [360, 480]].entries()) {
    st16(0x6e9e1e7a + i * 10, w);
    st16(0x6e9e1e7c + i * 10, h);
  }
  st32(0x60575e04, mf - 5);
  st8(mf, 1);
  for (let i = 0; i < 8; i++) st32(0x9a900380 + 4 * i, 0x808000 + i);
}

function initFrame(revision = 'frame') {
  const build = revision.startsWith('ten-') ? revision : `controls-${revision}`;
  const spec = JSON.parse(readFileSync(new URL(`../../builds/e-p3-v27-${build}.json`, import.meta.url)));
  const ops = spec.ops.filter(op => op.block === 0).map(op => ({ ...op, at: 0x6e601420 + Number(op.offset) }));
  initMarks(Buffer.from(ops.find(op => op.at === tick).new, 'hex'), ops);
  if (revision.startsWith('ten-')) {
    const figures = ops.find(op => op.at === 0x6ea6cd80);
    if (figures) dbgWrite(figures.at, Buffer.from(figures.new, 'hex'));
    for (const at of [0x6ea71900, 0x6ea71a00, 0x6ea71b00, 0x6ea71c00, 0x6ea73200])
      dbgWrite(at + 0x40000000, Buffer.from(ops.find(op => op.at === at).new, 'hex'));
  }
  return ops;
}

test('E085 battery: small outlined percentages leave the scene visible', () => {
  initFrame();
  st16(source, 512);
  st16(level, 100);
  const rasters = new Set();
  for (let value = 100; value >= 1; value--) {
    const raw = 552 + Math.ceil((value - 1) * 193 / 99);
    let plane;
    for (let i = 0; i < 3; i++) {
      sample(raw, value === 100 && !i);
      plane = execute(tick, 2, af, undefined, [1, 0, 0, 0, 0, 0, 1]);
      assert.equal(execute(commit), plane);
    }
    assert.equal(ld32(active + 4) >>> 24, value);
    const data = bytes(plane, size);
    if (value === 100 || value === 50) {
      const store = new Map([[reg, plane], [reg - 16, 8], [0x9a900384, 0x8080fe], [0x9a900390, 0x808000]]);
      const lcd = display({ store, rd: (a, n) => bytes(a + 0x40000000, n) }, Buffer.alloc(720 * 480));
      assert.equal(checkBattery(lcd.rgb, value, 'outlined'), lcd.stats.img3);
      lcd.rgb[3 * (64 * 720 + 30)] ^= 1;
      assert.throws(() => checkBattery(lcd.rgb, value, 'outlined'), /% on LCD/);
    }
    const white = [];
    for (const [i, ink] of data.entries()) {
      if (!ink) continue;
      const x = i % 448, y = Math.floor(i / 448);
      assert.ok(x >= 12 && x < 48 && y >= 28 && y < 40, 'battery outside the upper-left label');
      if (ink === 1) white.push(i);
      else {
        assert.equal(ink, 4);
        assert.ok([-448, -1, 1, 448].some(d => data[i + d] === 1), 'solid battery background');
      }
    }
    assert.equal(Math.min(...white.map(i => i % 448)), 13);
    const digits = String(value);
    const advance = [...digits].reduce((n, c) => n + ('469'.includes(c) ? 9 : 8), 0);
    assert.equal(Math.max(...white.map(i => i % 448)), 13 + advance + 7, `${value}% width`);
    assert.equal(Math.floor(white[0] / 448), 29);
    assert.equal(Math.floor(white.at(-1) / 448), 38);
    for (const i of white) for (const d of [-448, -1, 1, 448]) assert.ok(data[i + d], 'missing outline');
    rasters.add(white.join(','));
  }
  assert.equal(rasters.size, 100);
});

function countScreen() {
  const store = new Map([[reg, ld32(reg) >>> 0], [reg - 16, 8], [0x9a900384, 0x8080fe], [0x9a900390, 0x808000]]);
  return display({ store, rd: (a, n) => bytes(a + 0x40000000, n) }, Buffer.alloc(720 * 480));
}

test('E085 ten-slot labels: publish the selected name even when Picture Mode has not changed', () => {
  initFrame(process.env.E085_TFT_REFERENCE || 'ten-count');
  const draw = (mode, text, state) => {
    st8(0x607147a9, state);
    const plane = execute(tick, mode, af, undefined, [0, 0, 1, 0, 0, 0, 1]);
    assert.equal(execute(commit), plane || af);
    if (!text) return assert.equal(plane, 0);
    const { rgb, stats } = countScreen();
    assert.equal(checkFilmRow(rgb, text, 'count'), stats.img3);
    assert.throws(() => checkFilmRow(rgb, text === 'CUSTOM 1' ? 'CUSTOM 10' : 'CUSTOM 1', 'count'), /on LCD/);
  };
  for (let slot = 0; slot < 10; slot++)
    dbgWrite(0xaea73200 + 16 * slot, Buffer.from(`CUSTOM ${slot + 1}\0`));
  dbgWrite(name, Buffer.from('LEICA M\0'));
  draw(100, 'LEICA M', 3);
  st32(0xaea71900, 0xaea71b00);
  for (let slot = 0; slot < 10; slot++) {
    for (const state of [3, 4]) draw(100 + slot, `CUSTOM ${slot + 1}`, state);
  }
  draw(110, null, 3);
  draw(100, 'CUSTOM 1', 3);
  st32(0xaea71900, 0xaea71c00);
  draw(100, 'LEICA M', 3);
  draw(109, null, 4);
});

test('E085 count labels: percentage follows the remaining-shot numerals', () => {
  initFrame(process.env.E085_COUNT_REFERENCE || 'count');
  st16(source, 512);
  st16(level, 100);
  const seen = new Set();
  for (let value = 100; value >= 1; value--) {
    let plane;
    for (let i = 0; i < 3; i++) {
      sample(552 + Math.ceil((value - 1) * 193 / 99), value === 100 && !i);
      plane = execute(tick, 2, af, undefined, [1, 0, 0, 0, 0, 0, 1]);
      assert.equal(execute(commit), plane);
    }
    assert.equal(ld32(active + 4) >>> 24, value);
    const data = bytes(plane, size);
    const white = [];
    for (const [i, ink] of data.entries()) {
      if (!ink) continue;
      const x = i % 448, y = Math.floor(i / 448);
      assert.ok(x >= 12 && x < 48 && y >= 28 && y < 42, 'percentage outside battery gap');
      if (ink === 1) white.push(i);
      else {
        assert.equal(ink, 4);
        assert.ok([-448, -1, 1, 448].some(d => data[i + d] === 1), 'opaque background');
      }
    }
    assert.equal(Math.min(...white.map(i => i % 448)), 13);
    assert.equal(Math.floor(white[0] / 448), 29);
    assert.equal(Math.floor(white.at(-1) / 448), 40, 'use 12 doubled rows like the remaining-shot count');
    if (value === 100 || value === 50) {
      const { rgb, stats } = countScreen();
      assert.equal(checkBattery(rgb, value, 'count'), stats.img3);
      rgb[3 * (81 * 720 + 26)] ^= 1;
      assert.throws(() => checkBattery(rgb, value, 'count'), /% on LCD/);
    }
    seen.add(white.join(','));
  }
  assert.equal(seen.size, 100);
});

test('E085 count labels: INFO keeps the full filter name above the mode and left of the histogram', () => {
  initFrame(process.env.E085_COUNT_REFERENCE || 'count');
  // Supply all ten names for layout testing. The controls-only build
  // leaves the three native effects without a film label.
  const labels = ['LEICA M', 'PRO-MIST', 'ORANGE & TEAL', 'EVERYTHING', 'TRI-X 400',
    'CINE 800', 'Diorama', 'Portra 400', 'Gentle Sepia', 'Dramatic Tone'];
  const draw = (slot, state) => {
    st8(0x607147a9, state);
    const plane = state === 9 ? execute(tick) : execute(tick, 100 + slot, af, undefined, [0, 0, 1, 0, 0, 0, 1]);
    assert.equal(execute(commit), plane || af);
    return plane && bytes(plane, size);
  };
  for (const [slot, text] of labels.entries()) {
    dbgWrite(name + 16 * slot, Buffer.from(text + '\0'));
    const normal = draw(slot, 3);
    assert.ok(draw(slot, 4).equals(normal), `${text} moved when INFO showed the histogram`);
    assert.equal(draw(slot, 9), 0);
    assert.ok(draw(slot, 3).equals(normal), `${text} did not return after clean INFO`);
    const ink = [];
    for (const [i, pixel] of normal.entries()) {
      if (!pixel) continue;
      const x = i % 448, y = Math.floor(i / 448);
      assert.ok(x >= 6 && x < 92 && y >= 189 && y < 203, `${text} outside the single line beside histogram`);
      if (pixel === 1) ink.push(i);
    }
    assert.equal(Math.min(...ink.map(i => i % 448)), 7);
    assert.equal(Math.floor(ink[0] / 448), 190);
    assert.equal(Math.floor(ink.at(-1) / 448), 201);
    const { rgb, stats } = countScreen();
    assert.equal(checkFilmRow(rgb, text, 'count'), stats.img3);
    rgb[3 * (400 * 720 + 183)] ^= 1;
    assert.throws(() => checkFilmRow(rgb, text, 'count'), /on LCD/);
  }
});

function initCustomLabel() {
  const revision = process.env.E085_COUNT_REFERENCE || 'count';
  initFrame(revision);
  if (!revision.startsWith('ten-')) return name;
  // Exercise the published SD name, leaving the built-in slot untouched.
  st32(0xaea71900, 0xaea71b00);
  return 0xaea73200;
}

test('E085 count labels: toggles stay independent on both sides of the wrap boundary', () => {
  const slot = initCustomLabel();
  st16(source, 512);
  st16(level, 100);
  sample(745, true);
  const draw = (percent, film) => {
    const plane = execute(tick, 100, af, undefined, [percent, 0, film, 0, 0, 0, 1]);
    assert.equal(execute(commit), plane || af);
    return plane ? bytes(plane, size) : Buffer.alloc(size);
  };
  const batteryOnly = draw(1, 0);
  assert.ok(batteryOnly.some(Boolean));
  for (const [text, first, last] of [['DRAMATIC TONE', 189, 202], ['AAAAAAAAAAAW', 182, 208]]) {
    dbgWrite(slot, Buffer.from(text + '\0'));
    for (const state of [3, 4]) {
      st8(0x607147a9, state);
      const film = draw(0, 1);
      assert.equal(Math.floor(film.findIndex(Boolean) / 448), first);
      assert.equal(Math.floor(film.findLastIndex(Boolean) / 448), last);
      assert.ok(draw(1, 1).equals(film.map((ink, i) => ink || batteryOnly[i])));
      assert.ok(draw(1, 0).equals(batteryOnly));
      assert.ok(!draw(0, 0).some(Boolean));
    }
  }
});

test('E085 count labels: long names wrap and real stock icons take priority', () => {
  const slot = initCustomLabel();
  dbgWrite(slot, Buffer.from('W'.repeat(16))); // Ignore byte 16 even without a terminator.
  st8(0x607147a9, 4);
  const draw = () => {
    const plane = execute(tick, 100, af, undefined, [0, 0, 1, 0, 0, 0, 1]);
    assert.equal(execute(commit), plane);
    return bytes(plane, size);
  };
  const wrapped = draw();
  const white = [];
  for (const [i, ink] of wrapped.entries()) {
    if (!ink) continue;
    const x = i % 448, y = Math.floor(i / 448);
    assert.ok(x >= 6 && x < 92 && y >= 182 && y < 209);
    if (ink === 1) white.push(i);
  }
  for (const [row, n] of [[183, 8], [196, 7]]) {
    const xs = white.filter(i => Math.floor(i / 448) === row).map(i => i % 448);
    assert.deepEqual(xs, Array.from({ length: n }, (_, i) => [7, 8, 13, 14].map(x => x + 9 * i)).flat());
  }
  addRegion({ base: 0xae300000, size: 0x300000, kind: K_RAM, name: 'stock LCD', off: DRAM_OFF + 0x1100000 });
  for (const [bit, addr, base, pitch, clear] of [
    [1, reg + 12, 0xae3d4600, 896, 255],
    [2, reg + 8, 0xae51c800, 448, 255],
    [4, reg + 4, 0xae55e200, 448, 119],
  ]) {
    const start = base + 364 * pitch;
    dbgWrite(start, Buffer.alloc(54 * pitch, clear));
    st32(reg - 16, bit);
    st8(start + 16 * pitch + Math.floor(187 * pitch / 896), 0);
    for (const alias of [0, 0x40000000, 0x80000000]) {
      st32(addr, (base & 0x3fffffff) + alias);
      assert.ok(draw().equals(wrapped), 'histogram edge disturbed the name');
    }
    for (const offset of [pitch === 896 ? 8 : 4, 53 * pitch + (pitch === 896 ? 183 : 91)]) {
      st8(start + offset, 0);
      assert.ok(!draw().some(Boolean), 'stock icon must hide the name without moving it');
      assert.equal(bytes(start + offset, 1)[0], 0);
      st8(start + offset, clear);
      assert.ok(draw().equals(wrapped), 'stale name cache');
    }
    st32(addr, 0xdeadbeef);
    assert.ok(!draw().some(Boolean), 'unknown LCD address');
    st32(reg - 16, 0);
    assert.ok(draw().equals(wrapped));
  }
});

test('E085 film name: use the gap above the mode and yield to histogram INFO', () => {
  initFrame();
  for (let slot = 0; slot < 10; slot++) dbgWrite(name + 16 * slot, Buffer.from('ORANGE & TEAL\0'));
  const draw = (state, mode = 100) => {
    st8(0x607147a9, state);
    const plane = state === 9 ? execute(tick) : execute(tick, mode, af, undefined, [0, 0, 1, 0, 0, 0, 1]);
    assert.equal(execute(commit), plane || af);
    return plane && bytes(plane, size);
  };
  const normal = draw(3);
  assert.ok(normal.subarray(189 * 448, 201 * 448).some(Boolean), 'no name above mode');
  const histogram = draw(4);
  assert.ok(!histogram.subarray(189 * 448, 201 * 448).some(Boolean), 'name over histogram');
  assert.ok(histogram.subarray(44 * 448, 56 * 448).some(Boolean));
  assert.ok(draw(3).equals(normal));
  assert.equal(draw(9), 0);
  assert.ok(draw(3).equals(normal));

  // Keep the text constant to isolate collisions between slot and position
  // in the redraw key, including slot indices with the low bit already set.
  for (let mode = 100; mode < 110; mode++) {
    assert.ok(draw(3, mode).equals(normal), `normal view for ${mode}`);
    assert.ok(draw(4, mode).equals(histogram), `histogram fallback for ${mode}`);
    assert.ok(draw(3, mode).equals(normal), `restored view for ${mode}`);
  }

  // Only the stock layers change. An unchanged name must still move
  // immediately, even on a static scene with Zebra and peaking off.
  addRegion({ base: 0xae300000, size: 0x300000, kind: K_RAM, name: 'stock LCD', off: DRAM_OFF + 0x1100000 });
  for (const [bit, addr, pair, pitch, clear] of [
    [1, reg + 12, [0xae3d4600, 0xae457a00], 896, 255],
    [2, reg + 8, [0xae4dae00, 0xae51c800], 448, 255],
    [4, reg + 4, [0xae55e200, 0xae59fc00], 448, 119],
  ]) {
    for (const base of pair) {
      const start = base + 378 * pitch;
      dbgWrite(start, Buffer.alloc(24 * pitch, clear));
      st32(reg - 16, bit);
      for (const alias of [0, 0x40000000, 0x80000000]) {
        st32(addr, (base & 0x3fffffff) + alias);
        assert.ok(draw(3).equals(normal), `clear layer ${bit}, alias ${alias}`);
        for (const offset of [pitch === 896 ? 12 : 4, 11 * pitch + 45, 23 * pitch + (pitch === 896 ? 311 : 155)]) {
          st8(start + offset, 0);
          assert.ok(draw(3).equals(histogram), `occupied layer ${bit}, offset ${offset}`);
          assert.equal(bytes(start + offset, 1)[0], 0, 'stock pixels modified');
          st8(start + offset, clear);
          assert.ok(draw(3).equals(normal), 'name did not return after icon cleared');
        }
      }
      st32(addr, 0xdeadbeef);
      assert.ok(draw(3).equals(histogram), 'unknown stock address');
      st32(reg - 16, 0);
      assert.ok(draw(3).equals(normal), 'disabled layer');
    }
  }
});

test('E085 film name: outlined text in both positions clears native icons', () => {
  initFrame();
  st16(source, 512);
  st16(level, 100);
  sample(745, true);
  const draw = (percent, film) => {
    const plane = execute(tick, 100, af, undefined, [percent, 0, film, 0, 0, 0, 1]);
    assert.equal(execute(commit), plane);
    return bytes(plane, size);
  };
  const battery = draw(1, 0);
  for (const label of ['LEICA M', 'PRO-MIST', 'ORANGE & TEAL', 'EVERYTHING', 'TRI-X 400', 'CINE 800',
    'Portra 400', 'WWWWWWWWWWWWWWW']) {
    st8(0x607147a9, 3);
    dbgWrite(name, Buffer.from(label + '\0'));
    const both = draw(1, 1);
    const film = draw(0, 1);
    if (label.length < 15) {
      const store = new Map([[reg, ld32(reg) >>> 0], [reg - 16, 8], [0x9a900384, 0x8080fe], [0x9a900390, 0x808000]]);
      const screen = () => display({ store, rd: (a, n) => bytes(a + 0x40000000, n) }, Buffer.alloc(720 * 480));
      const lower = screen();
      assert.equal(checkFilmRow(lower.rgb, label, 'outlined'), lower.stats.img3);
      st8(0x607147a9, 4);
      draw(0, 1);
      store.set(reg, ld32(reg) >>> 0);
      const lcd = screen();
      assert.equal(checkFilmRow(lcd.rgb, label, 'outlined', true), lcd.stats.img3);
      const at = x => 3 * (111 * 720 + x);
      lcd.rgb.fill(0, at(26), at(62));
      for (const x of [25, 62]) {
        if (lcd.rgb[at(x)] === 40) lcd.rgb.fill(18, at(x), at(x + 1));
      }
      assert.equal(checkFilmRow(lcd.rgb, label, 'outlined', true), lcd.stats.img3);
      lcd.rgb[at(37)] ^= 1;
      assert.throws(() => checkFilmRow(lcd.rgb, label, 'outlined', true), /AF icon/);
      lcd.rgb[at(37)] ^= 1;
      lcd.rgb[3 * (90 * 720 + 30)] ^= 1;
      assert.throws(() => checkFilmRow(lcd.rgb, label, 'outlined', true), /on LCD/);
    }
    const white = [];
    for (const [i, ink] of film.entries()) {
      assert.equal(both[i], ink || battery[i]);
      if (!ink) continue;
      const x = i % 448, y = Math.floor(i / 448);
      assert.ok(x >= 6 && x < 156 && y >= 189 && y < 201, 'film name outside mode gap');
      if (ink === 1) white.push(i);
      else {
        assert.equal(ink, 4);
        assert.ok([-448, -1, 1, 448].some(d => film[i + d] === 1), 'black film panel');
      }
    }
    assert.equal(Math.min(...white.map(i => i % 448)), 7);
    if (label.length === 15) assert.equal(Math.max(...white.map(i => i % 448)), 154);
    assert.equal(Math.floor(white[0] / 448), 190);
    assert.equal(Math.floor(white.at(-1) / 448), 199);
    assert.ok(draw(1, 0).equals(battery), 'film switch left stale pixels');
  }
});

test('E085 focus frame: four sides close and reopen without disturbing the film name', () => {
  initFrame();
  dbgWrite(name, Buffer.from('ABCDEFGHIJKLMNO\0'));
  const store = new Map([[reg - 16, 8], [0x9a900384, 0x8080fe], [0x9a900390, 0x808000]]);
  const draw = (gauge, film) => {
    const plane = execute(tick, 100, af, undefined, [0, gauge, film, 0, 0, 0, 2]);
    assert.equal(execute(commit), plane);
    store.set(reg, plane);
    return display({ store, rd: (a, n) => bytes(a + 0x40000000, n) }, Buffer.alloc(720 * 480));
  };
  const original = draw(0, 1);
  const rows = lcd => lcd.rgb.subarray(378 * 2160, 402 * 2160);
  const labelPixels = checkFilmRow(original.rgb, 'ABCDEFGHIJKLMNO', 'outlined');
  assert.equal(original.stats.img3, labelPixels);
  // After the peak, 1470 / 1483 is just below full. Keep a gap on
  // every side until the next peak, even at the penultimate level.
  for (const [contrast, levels] of [[0, [0]], [255, [16, 32, 48, 64, 80, 96]],
    [245, [95]], [255, [96]], [0, [80, 64, 48, 32, 16, 0]]]) {
    dbgWrite(video, chart(0, contrast, contrast));
    for (const expected of levels) {
      const lcd = draw(1, 1);
      checkMeter(lcd, expected, labelPixels, true);
      assert.ok(Buffer.from(rows(lcd)).equals(rows(original)), 'film name moved');
      assert.ok(Buffer.from(draw(1, 1).rgb).equals(lcd.rgb), 'skipped sample changed the frame');
      if (expected === 96) for (const [x, y] of [[359, 146], [360, 333], [234, 239], [485, 240]]) {
        const at = 3 * (720 * y + x);
        lcd.rgb[at] ^= 1;
        assert.throws(() => checkMeter(lcd, expected, labelPixels, true), /focus frame/);
        lcd.rgb[at] ^= 1;
      }
    }
  }
  dbgWrite(video, chart(0, 255, 255));
  checkMeter(draw(1, 0), 16, 0, true);
  assert.ok(Buffer.from(draw(0, 1).rgb).equals(original.rgb), 'meter off restores the name');
  checkMeter(draw(1, 0), 16, 0, true);
});

test('E085 focus: skip only the shooting target with MF and the meter both enabled', () => {
  const ops = initFrame(process.env.E085_FOCUS_REFERENCE || 'smooth');
  const draw = 0x6f013471, native = 0x6efe31f0, target = 0xaf989e5c;
  addRegion({ base: 0x6f000000, size: 0x100000, kind: K_RAM, name: 'draw', off: DRAM_OFF + 0x1100000 });
  dbgWrite(draw, Buffer.from(ops.find(op => op.at === draw).new, 'hex'));
  const check = (layout, id, focus, setting, omit) => {
    st32(stack + 36, 0x50000);
    st32(0x50000, layout);
    st32(0x60575e04, focus === null ? 0 : mf - 5);
    st8(mf, focus ?? 1);
    const args = [7, 9, 23, 24, 0x54321, id, 29, 31];
    R.set(args);
    R[SP] = stack;
    R[PC] = draw;
    S.insns = 0;
    S.limit = 500;
    S.fault = null;
    setBreakpoints([getter, native, draw + 7]);
    assert.equal(run(500), RUN_BP);
    if (setting !== null) {
      assert.deepEqual([R[PC], R[0], R[1], R[4]], [getter, 0x85d4, 10729, 0]);
      R[0] = setting;
      R[1] = R[4] = R[5] = 0;
      setBreakpoints([native, draw + 7]);
      assert.equal(run(500), RUN_BP);
    }
    if (omit) {
      assert.deepEqual([R[PC], R[SP], R[2], R[3], R[6], R[7]], [draw + 7, stack, 23, 24, 29, 31]);
    } else {
      assert.deepEqual([R[PC], R[SP], R[0], R[1], R[4], R[5] >>> 0], [native, stack - 40, 7, 9, args[4], id]);
      assert.equal(ld32(stack) >>> 0, draw + 7);
    }
  };
  for (const layout of [0x6f16dc40, 0x6f176f5c, 0x6f17ba48]) {
    for (const setting of [0, 1, 2, 255]) check(layout, target, 1, setting, setting === 1);
    for (const focus of [null, 0, 2]) check(layout, target, focus, null, false);
    for (const id of [0, target - 4, target + 4]) check(layout, id, 1, null, false);
  }
  check(0x6f132e4c, target, 1, null, false);
});

test('E085 focus: a null native frame during HALF must not hide the MF meter', () => {
  const entry = 0x6e8904be, skip = 0x6e8904da, half = 0x60551932;
  // Replay the actual null check ahead of the DISPLAY store. Entering
  // commit directly would miss the branch that bypassed the entire hook.
  if (positionedMain) {
    initWindows();
    positionWindow(1, 568, 480, 36, 0);
  } else {
    const ops = initFrame(process.env.E085_FOCUS_REFERENCE || 'smooth');
    dbgWrite(entry, Buffer.from('70a000c819fc814000909a', 'hex'));
    for (const op of ops) if (op.at === entry || op.at === entry + 5)
      dbgWrite(op.at, Buffer.from(op.new, 'hex'));
  }
  const plane = execute(tick, 2, af, undefined, [0, 1, 0, positionedMain ? 1 : 0, 0, 0, 1]);
  assert.ok([front, back].includes(plane));
  const select = (native, expected, shown = plane, shadow = native) => {
    st32(img3, shadow);
    const input = native === shadow ? img3 : 0x40000;
    st32(input, native);
    st32(reg, shown);
    R.fill(0);
    R[PC] = entry;
    R[SP] = stack;
    R[MDR] = 1234;
    R.set([0, 11, 32, 33, input, 55, 66, 77]);
    S.insns = 0;
    S.limit = 1e6;
    S.fault = null;
    setBreakpoints([resume, skip, getter]);
    assert.equal(run(S.limit), RUN_BP);
    assert.equal(R[PC], expected ? resume : skip, 'DISPLAY branch');
    assert.deepEqual([R[SP], R[MDR], ...R.slice(1, 8)], [stack, 1234, 11, 32, 33, input, 55, 66, 77]);
    assert.equal(ld32(reg) >>> 0, expected || shown);
    assert.equal(ld32(img3) >>> 0, shadow, 'native pointer altered');
  };
  st8(half, 1);
  select(0, plane);
  select(0, 0, plane, af);
  select(0, 0, af);
  select(0, 0, 0);
  for (const pending of [front, back]) {
    st32(active, pending);
    for (const shown of [front, back]) {
      select(0, pending, shown);
      select(0, pending, shown & 0x3fffffff);
    }
  }
  st32(active, plane);
  select(af, plane);
  st8(af, 2);
  select(af, af);
  st8(af, 0);
  for (const [address, value] of [[half, 0], [half, 2], [mf, 0], [mf, 2],
    [active + 6, 0], [active + 6, 98], [0x607147a9, 9], [0x607147a8, 4],
    [0x605aed0d, 8], [0x60604755, 1], [0x6067c59a, 0]]) {
    const saved = bytes(address, 1)[0];
    st8(address, value);
    select(0, 0);
    st8(address, saved);
  }
  for (const [address, value] of [[active, 0], [active, af], [0x60575e04, 0], [reg - 8, video + 4]]) {
    const saved = ld32(address);
    st32(address, value);
    select(0, 0);
    st32(address, saved);
  }
  st8(0x605aed0d, 4);
  st8(0x607147a9, 4);
  st8(active + 6, 97);
  select(0, plane);
  if (positionedMain) {
    assert.equal(ld32(active + 32), 0x181);
    select(0, plane);
    st32(0x6034cb7c, 0);
    select(0, 0);
    st32(active + 32, 0);
  }

  // The native palette can reset while the AF buffer is withdrawn.
  // Restore the two marks for a held meter, then yield them to AF.
  const peak = 0x9a900394, zebra = 0x9a900398, black = 0x808000;
  const palette = () => [ld32(peak), ld32(zebra)];
  for (const [colour, ink] of [[1, 0xff544c], [2, 0x9400e1], [3, 0x8080ff], [0, black]]) {
    for (const limit of [3, 0]) {
      st32(active + 32, colour || limit ? 0x100 | colour | limit << 2 : 0);
      st32(peak, black);
      st32(zebra, black);
      st8(half, 0);
      select(0, 0);
      assert.deepEqual(palette(), [black, black]);
      st8(half, 1);
      select(0, plane);
      assert.deepEqual(palette(), [ink, limit ? 0xead469 : black], 'held MF colours');
      st8(af, 2);
      select(af, af);
      assert.deepEqual(palette(), [black, black], 'native AF colours');
      st8(af, 0);
    }
  }
  // An uncoloured meter must leave unrelated palette entries alone.
  st32(peak, 0x808005);
  st32(zebra, 0x808006);
  select(0, plane);
  assert.deepEqual(palette(), [0x808005, 0x808006]);
});

test('E085 focus: hold the closed frame through near-peak chatter and a dropped sample', () => {
  initFrame(process.env.E085_FOCUS_REFERENCE || 'smooth');
  const step = contrast => {
    dbgWrite(video, chart(0, contrast, contrast));
    for (let i = 0; i < 2; i++) {
      const plane = execute(tick, 2, af, undefined, [0, 1, 0, 0, 0, 0, 1]);
      assert.ok(plane === front || plane === back);
      assert.equal(execute(commit), plane);
      assert.equal(bytes(plane + 73 * 448 + 117, 1)[0], 1, 'corner blinked off');
    }
    return bytes(ld32(reg) >>> 0, size);
  };
  for (let i = 0; i < 8; i++) step(255);
  const full = step(255);
  assert.equal(full[73 * 448 + 179], 1);
  for (const c of [245, 245, 255, 245, 255, 0, 255, 255])
    assert.ok(step(c).equals(full), `frame reopened at ${c}`);
  for (const expected of [96, 84, 72, 60, 48, 36, 24, 12, 0]) {
    step(0);
    assert.equal(bytes(meter + 2, 1)[0], expected);
  }
  step(255);
  assert.equal(bytes(meter + 2, 1)[0], 0, 'false peak');
  for (const expected of [12, 24, 36, 48, 60, 72, 84, 96]) {
    step(255);
    assert.equal(bytes(meter + 2, 1)[0], expected);
  }
});

function renderMarks(peak, level, zebra, aspect = 1, widgets = 0) {
  const values = [widgets, widgets, widgets, peak, level, zebra, aspect];
  const plane = execute(tick, 100, af, undefined, values);
  assert.equal(execute(commit), plane || af);
  if (!plane) return null;
  assert.ok(plane === front || plane === back);
  return bytes(plane, size);
}

// MOV's positioned output at 6e8ad1d1, not the intermediate 4:3
// working rectangles at 6e9e1e78. Check the guest's own TFT registers.
const tftWindows = [
  // aspect, width, height, display x, display y
  [1, 568, 480, 36, 0], [3, 640, 404, 0, 38], [2, 640, 480, 0, 0],
  [4, 426, 480, 106, 0], [9, 320, 480, 160, 0], [5, 540, 480, 50, 0],
  [6, 640, 360, 0, 60], [8, 640, 308, 0, 86], [7, 640, 264, 0, 108],
];

function runWindow(start, end, regs = [], limit = 10000) {
  R.fill(0);
  R.set(regs);
  R[SP] = stack;
  R[PC] = start;
  S.insns = 0;
  S.fault = null;
  S.limit = limit;
  setBreakpoints([end]);
  assert.equal(run(S.limit), RUN_BP, `TFT at ${R[PC].toString(16)}: ${JSON.stringify(S.fault)}`);
  assert.equal(R[PC], end);
}

const positionedMain = process.env.E085_POSITION_MAIN;
function initWindows() {
  const main = readFileSync(positionedMain);
  assert.equal(main.length, ROM_LEN);
  const at = (start, end) => main.subarray(start - BASE, end - BASE);
  const rows = [[0x6e85e1d8, 0x6e85e1dd], [0x6ea71000, 0x6ea7115c]];
  initMarks(at(tick, tick + 4096), rows.map(([start, end]) => ({ at: start, new: at(start, end).toString('hex') })));
  for (const [start, end] of [[0x6e888900, 0x6e8ad1f0], [0x6e9d5000, 0x6e9e9050], [0x6ea6cd80, tick],
    [0x6ea74700, 0x6ea7503c], [0x6ea77020, 0x6ea77800], [0x6ea7c800, 0x6ea7e000]])
    dbgWrite(start, at(start, end));
  dbgWrite(0xaea71900, at(0x6ea71900, 0x6ea71d00));
  dbgWrite(name, at(name, name + 160));
  runWindow(0x6e88ebcc, 0x6e88ebfc); // DISPLAY record pointers
  st8(0x60604756, 1);
  st8(0x6034cbec, 1); // TFT scans full rows, not interlaced fields.
  st32(0x606065d0, 0); // MOV will publish video in flip entry zero.
}

function nativeCanvas() {
  initWindows();
  st32(0x606065d0, video);
  addRegion({ base: 0xae300000, size: 0x300000, kind: K_RAM, name: 'stock LCD', off: DRAM_OFF + 0x1100000 });
  const first = 0xae3d4600, second = 0xae457a00;
  dbgWrite(first, Buffer.alloc(896 * 600 * 2, 255));
  // The shooting mode tile below the film name is present in both
  // normal and histogram INFO. Model the GUI independently of MOV.
  for (const base of [first, second]) dbgWrite(base + 430 * 896 + 16, Buffer.alloc(24, 4));
  dbgWrite(0xae4dae00, Buffer.alloc(448 * 600 * 2, 255));
  dbgWrite(0xae55e200, Buffer.alloc(448 * 600 * 2, 119));
  st32(reg + 4, 0xae55e200);
  st32(reg + 8, 0xae4dae00);
  st32(reg + 12, first);
  st32(reg - 16, 15);
  // DISPLAY saves the current upload record at (sp) before any flips.
  const record = 0x60605294, colours = record + 1124;
  const palette = [0xf8080cb, 0xf808099, 0xf80804d, 0xf808000, 0x8808000, 0x4808000];
  for (const [i, v] of palette.entries()) {
    const offset = 4 * [4, 5, 6, 16, 17, 18][i];
    st32(colours + offset, v);
    st32(colours + 4 * (248 + i), 0x808001);
    st32(0x9a900400 + offset, v);
    st32(0x9a9007e0 + i * 4, 0x808001);
  }
  st16(source, 512);
  st16(level, 100);
  sample(745, true);
  const table = 0xaea73200;
  st32(0xaea71900, 0xaea71b00);
  const draw = (mode, percent, film) => {
    const plane = execute(tick, mode, af, undefined, [percent, 0, film, 0, 0, 0, 2]);
    assert.equal(execute(commit), plane || af);
    if (plane) assert.ok(!bytes(plane, size).some(Boolean), 'text on doubled layer');
  };
  const publish = () => {
    st32(stack, record);
    const regs = [0, 0, 32, 33, 0, 0, 66, 77];
    regs[MDR] = 0x12345678;
    st32(0x6034cbe8, 0x18273645);
    runWindow(0x6e89068d, 0x6e890693, regs, 500000);
    assert.deepEqual([R[SP], R[MDR], R[0], R[2], R[3], R[6], R[7]],
      [stack, 0x12345678, 0x18273645, 32, 33, 66, 77]);
    return Array.from({ length: 6 }, (_, i) => ld32(0x9a9007e0 + i * 4));
  };
  return { first, second, draw, publish, table, palette, colours };
}

function tile(base, x, y, width, height) {
  return Buffer.concat(Array.from({ length: height }, (_, row) => bytes(base + (y + row) * 896 + x, width)));
}

function nativeLCD(base, colours) {
  const store = new Map([[reg - 16, 1], ...colours.map((v, j) => [0x9a9007e0 + j * 4, v])]);
  return display({ store }, tile(base, 0, 0, 720, 480)).rgb;
}

const osdTests = positionedMain && readFileSync(positionedMain)[0x28f26d] === 0xdc;
if (osdTests) test('E085 native OSD: both labels use the current upload even with stale palette registers', () => {
  const { first, second, draw, publish, palette, colours } = nativeCanvas();
  st32(0xaea71900, 0xaea71a00);
  draw(102, 1, 1);
  const stock = bytes(colours, 1024);
  for (const address of [first, second]) {
    st32(reg + 12, address);
    dbgWrite(0x9a900400, Buffer.alloc(1024));
    const actual = publish();
    const counts = [tile(address, 12, 377, 172, 28), tile(address, 24, 55, 72, 28)]
      .map(buf => buf.filter(v => v >= 248 && v <= 253).length);
    assert.deepEqual(counts, [3015, 1337], 'ORANGE & TEAL and 100%');
    assert.deepEqual(actual, palette);
    assert.ok(bytes(colours, 1024).equals(stock));
  }
  st32(colours + 4 * 18, 0x5808000);
  assert.deepEqual(publish(), [...palette.slice(0, 5), 0x5808000]);
  st32(0x6067ca54, 1);
  assert.deepEqual(publish(), Array(6).fill(0x808001));
  // The last entry alone can be in use. No partial upload is safe,
  // even when the controller echoes six apparently free entries.
  st32(0x6067ca54, 0);
  st32(colours + 4 * 253, 0xf123456);
  assert.deepEqual(publish(), Array(6).fill(0x808001));
  assert.equal(bytes(0x6ea7501c, 1)[0], 0);
});

if (positionedMain) test('E085: blank shooting OSD withdraws both labels without a new INFO state', () => {
  const { first, second, palette, publish } = nativeCanvas();
  st32(0xaea71900, 0xaea71a00);
  function update(address, visible) {
    st32(reg + 12, address);
    st32(0x6067ca54, +!visible);
    dbgWrite(address + 430 * 896 + 16, Buffer.alloc(24, visible ? 4 : 255));
    const plane = execute(tick, 102, af, undefined, [1, 0, 1, 0, 0, 0, 8]);
    assert.equal(execute(commit), plane || af);
    const colours = osdTests && publish();
    const shown = (y, w, h) => osdTests
      ? tile(address, 12, y, w, h).some(v => v >= 248 && v <= 253)
      : !!plane && bytes(plane + 448 * (y / 2), 224 * h).some(Boolean);
    assert.deepEqual([shown(364, 172, 54), shown(54, 88, 30)], [visible, visible],
      `stock shooting OSD ${visible ? 'visible' : 'blank'}`);
    if (osdTests) {
      assert.deepEqual(colours, visible ? palette : Array(6).fill(0x808001), 'stock shooting OSD palette');
      assert.equal(bytes(0x6ea7501c, 1)[0], +visible);
    }
  }
  for (const visible of [true, false, true])
    for (const address of [first, second]) update(address, visible);
  // Timeout must also take effect if MOV hasn't prepared a new frame.
  if (osdTests) {
    st32(0x6067ca54, 1);
    assert.deepEqual(publish(), Array(6).fill(0x808001));
    assert.equal(bytes(0x6ea7501c, 1)[0], 0);
    st32(0x6067ca54, 0);
    assert.deepEqual(publish(), palette);
  }
});
// A single-line name has spare space above and below the letters.
// Alternate a stock pixel in that margin, then put it on the lettering.
// This is a controlled collision, not a recording of the owner's LCD.
if (positionedMain) test('E085: 21:9 ORANGE & TEAL ignores redraws outside its single line', () => {
  const { first, second, table, publish } = nativeCanvas();
  st32(0xaea71900, 0xaea71a00);
  st32(0x6034cb7c, 86 << 16);
  function redraw() {
    const plane = execute(tick, 102, af, undefined, [1, 0, 1, 0, 0, 0, 8]);
    assert.equal(execute(commit), plane);
    if (osdTests) {
      publish();
      return tile(first, 12, 377, 172, 28).filter(v => v >= 248 && v <= 253);
    }
    return bytes(plane + 189 * 448, 14 * 448).filter(Boolean);
  }
  const reference = redraw();
  assert.ok(reference.length > 0);
  for (const [base, pitch, x, blank] of [[first, 896, 18, 255],
    [0xae4dae00, 448, 9, 255], [0xae55e200, 448, 9, 119]]) {
    for (const y of [364, 376, 405, 417, 377, 380, 404]) {
      const addr = base + y * pitch + x;
      st8(addr, 4);
      const ink = redraw();
      assert.equal(bytes(addr, 1)[0], 4, 'stock ink was erased');
      if (y >= 377 && y < 405) assert.equal(ink.length, 0, 'stock icon must take priority');
      else assert.equal(ink.length, reference.length, `21:9 name blink on row ${y}`);
      st8(addr, blank);
      assert.ok(redraw().equals(reference));
    }
  }
  if (!osdTests) return;
  dbgWrite(table + 32, Buffer.from('W'.repeat(15) + '\0'));
  for (const [bank, wrapped] of [[0xaea71b00, true], [0xaea71a00, false]]) {
    st32(0xaea71900, bank);
    for (const address of [first, second]) {
      st32(reg + 12, address);
      redraw();
      for (const y of [364, 405])
        assert.equal(tile(address, 12, y, 172, 13).some(v => v !== 255), wrapped, 'stale wrapped name');
    }
  }
});

if (osdTests) test('E085 native OSD: counter values, independent switches and stock priority on both buffers', () => {
  const { first, second, draw, publish, table, palette, colours } = nativeCanvas();
  dbgWrite(table, Buffer.from('W'.repeat(16)));
  const battery = base => tile(base, 24, 55, 72, 28);
  const film = base => tile(base, 12, 364, 172, 54);
  const clear = buf => buf.every(v => v === 255);
  // With nothing to draw or withdraw, replay the displaced DISPLAY
  // load without entering the compositor or allocating a call frame.
  const sentinel = Buffer.alloc(96, 0x55);
  dbgWrite(stack - sentinel.length, sentinel);
  assert.deepEqual(publish(), Array(6).fill(0x808001));
  assert.ok(bytes(stack - sentinel.length, sentinel.length).equals(sentinel), 'idle display hook');
  draw(100, 1, 1);
  assert.deepEqual(publish(), palette);
  const wrapped = film(first), full = battery(first);
  assert.ok(!clear(full));
  // A one-row shift can leave both lines readable but clip the outline.
  // Compare the whole tile against the 8 + 7 resource glyphs.
  assert.equal(createHash('sha256').update(wrapped).digest('hex'),
    'e8ba9e9a541569c57338b4cab07da883d7c569386a59aa369bd84ba3fdea1322');
  for (const [line, n] of [[0, 8], [26, 7]]) {
    const row = wrapped.subarray((line + 6) * 172, (line + 7) * 172);
    assert.ok(!clear(row.subarray(19 * (n - 1))) && clear(row.subarray(19 * n)));
  }
  st32(reg + 12, second & 0x3fffffff);
  st32(reg + 8, 0xae4dae00 + 448 * 600);
  st32(reg + 4, 0xae55e200 + 448 * 600);
  publish();
  assert.ok(film(second).equals(wrapped) && battery(second).equals(full));
  st32(reg + 8, 0xae4dae00);
  st32(reg + 4, 0xae55e200);
  for (const [addr, blank] of [[second + 380 * 896 + 19, 255], [0xae4dae00 + 364 * 448 + 4, 255],
    [0xae55e200 + 417 * 448 + 91, 119]]) {
    for (const value of [0, 254]) {
      st8(addr, value);
      publish();
      assert.equal(bytes(addr, 1)[0], value);
      assert.ok(!film(second).some(v => v >= 248 && v <= 253));
      assert.ok(battery(second).equals(full));
      st8(addr, blank);
      publish();
      assert.ok(film(second).equals(wrapped));
    }
  }
  st32(reg + 12, 0xdeadbeef);
  assert.deepEqual(publish(), Array(6).fill(0x808001));
  st32(reg + 12, first);
  draw(100, 0, 1);
  publish();
  assert.ok(clear(battery(first)) && film(first).equals(wrapped));
  draw(100, 1, 0);
  publish();
  assert.ok(clear(film(first)) && battery(first).equals(full));
  st8(af, 2);
  assert.equal(execute(commit), af);
  assert.deepEqual(publish(), Array(6).fill(0x808001));
  assert.ok(clear(battery(first)));
  st8(af, 0);
  draw(100, 0, 0);
  st32(reg + 12, second);
  publish();
  assert.ok(clear(battery(second)) && clear(film(second)));
  st32(colours + 248 * 4, 0x0f123456);
  st32(0x9a9007e0, 0x0f123456);
  draw(100, 1, 1);
  assert.equal(publish()[0], 0x0f123456);
  assert.ok(clear(battery(second)) && clear(film(second)), 'occupied palette');
  st32(colours + 248 * 4, 0x808001);
  st32(0x9a9007e0, 0x808001);
  st32(reg + 8, 0xdeadbeef);
  publish();
  assert.ok(clear(battery(second)) && clear(film(second)), 'unknown lower layer');
  st32(reg + 8, 0xae4dae00);
  // Concatenated stock digit images, percent sign and transparent
  // padding, independently assembled row by row for 100% through 1%.
  const values = createHash('sha256');
  for (let value = 100; value; value--) {
    for (let j = 0; j < 3; j++) {
      sample(552 + Math.ceil((value - 1) * 193 / 99), false);
      draw(100, 1, 0);
    }
    const colours = publish();
    assert.equal(ld32(active + 4) >>> 24, value);
    values.update(battery(second));
    if (value === 100 || value === 50)
      assert.equal(checkBattery(nativeLCD(second, colours), value, 'native'), 0);
  }
  assert.equal(values.digest('hex'), '1ebf6972fa32e6d03ce78af93510e225622d785f8821b59fc7c1ec9ed3227fe8');
});

if (osdTests) test('E085 native OSD: all ten built-ins and SD names match the LCD beside the histogram', () => {
  const { first, draw, publish, table } = nativeCanvas();
  st8(0x607147a9, 4);
  const names = ['LEICA M', 'PRO-MIST', 'ORANGE & TEAL', 'EVERYTHING', 'TRI-X 400', 'CINE 800',
    'Diorama', 'Portra 400', 'Gentle Sepia', 'Dramatic Tone'];
  st8(first + 400 * 896 + 187, 4);
  function check(i, label) {
    draw(100 + i, 0, 1);
    const colours = publish();
    assert.equal(bytes(first + 400 * 896 + 187, 1)[0], 4);
    if (!label) return assert.ok(tile(first, 12, 364, 172, 54).every(v => v === 255));
    const rgb = nativeLCD(first, colours);
    assert.equal(checkFilmRow(rgb, label, 'native'), 0);
    rgb[3 * (380 * 720 + 14)] ^= 1;
    assert.throws(() => checkFilmRow(rgb, label, 'native'), /on LCD/);
  }
  // Three stock effects have picker names but no default shooting label.
  st32(0xaea71900, 0xaea71a00);
  for (const [i, label] of names.entries()) check(i, [6, 8, 9].includes(i) ? null : label);
  check(0, names[0]);
  st32(0xaea71900, 0xaea71b00);
  for (const [i, label] of names.entries()) {
    dbgWrite(table + 16 * i, Buffer.from(`CUSTOM ${i + 1}\0`));
    check(i, `CUSTOM ${i + 1}`);
  }
  // Also fit the three longer picker names when supplied in a LUT.
  for (const i of [6, 8, 9]) {
    dbgWrite(table + 16 * i, Buffer.from(names[i] + '\0'));
    check(i, names[i]);
  }
  st32(0xaea71900, 0xaea71c00);
  check(9, null);
  check(0, names[0]);
  st8(0x607147a9, 9);
  assert.equal(execute(tick), 0);
  assert.equal(execute(commit), af);
  assert.deepEqual(publish(), Array(6).fill(0x808001));
  assert.ok(tile(first, 12, 364, 172, 54).every(v => v === 255));
});

function positionWindow(code, w, h, x, y) {
  const job = 0x40000, panel = 0x41000;
  st32(panel, 3 | (2 << 16)); // 3:2 TFT
  st32(panel + 4, 1);
  st32(job + 16, video);
  st32(job + 96, 0x42000);
  st16(job + 142, 800);
  st16(job + 144, 600);
  st32(job + 152, -1);
  st32(job + 156, 640 | (480 << 16));
  runWindow(0x6e8acccb, 0x6e8accd0, [code - 1, 0, 0, 0, job, panel]);
  assert.deepEqual([ld32(job + 152), ld32(job + 156)], [0, w | (h << 16)], `scaler ${code}`);
  assert.deepEqual([ld32(0x606065b0) >>> 0, ld32(0x606065b4), ld32(0x606065b8)], [video, x, y]);
  // Follow MOV's flip through DISPLAY up to the end of img1 setup.
  runWindow(0x6e8a8715, 0x6e88f1ae);
  const horizontal = ld32(0x9a9000a4), vertical = ld32(0x9a9000a8);
  assert.equal(ld32(0x6034cb7c), x | (y << 16));
  assert.deepEqual([ld32(img1) >>> 0, horizontal >>> 16, vertical & 65535, horizontal & 65535, ld32(0x9a9000ac)],
    [video, 122 + x, 38 + y, 640 - x, 480 - y]);
}

function edgeChart(w, h) {
  // Textured padding should never light up. Two small targets sit at
  // equal distances from the centre, independent of aspect ratio.
  const frame = Buffer.alloc(1600 * 480, 128);
  for (let y = 0; y < 480; y++) {
    for (let x = 0; x < 800; x++) {
      const dx = x - w / 2, dy = y - h / 2;
      const target = Math.abs(Math.abs(dx) - 64) < 8 && Math.abs(dy) < 8;
      if (x >= w || y >= h || target) frame[1600 * y + 2 * x] = (x + y) % 2 ? 255 : 48;
    }
  }
  return frame;
}

if (positionedMain) test('E085: peaking follows the positioned TFT image through all nine aspects', () => {
  initWindows();
  const failures = [];
  for (const [code, w, h, x, y] of [...tftWindows, tftWindows[0]]) {
    positionWindow(code, w, h, x, y);
    dbgWrite(video, edgeChart(w, h));
    for (const [peak, zebra, ink] of [[1, 0, 5], [0, 1, 6]]) {
      const data = renderMarks(peak, 0, zebra, code);
      assert.ok(data, `no marks plane for aspect ${code}, ink ${ink}`);
      assert.equal(ld32(active + 32), (code << 8) | (x || y ? 0x80 : 0) | (zebra << 2) | peak);
      const counts = targetCounts(data, ink);
      if (!counts.left || !counts.right || counts.outside) failures.push({ code, ink, ...counts });
    }
  }
  assert.deepEqual(failures, [], 'misplaced or missing peaking or Zebra targets');
});

function targetCounts(data, colour) {
  let left = 0, right = 0, outside = 0;
  // The targets are 72 LCD pixels either side of centre. Allow one
  // four-pixel cell for rounding and adjacent edge samples.
  for (const [i, ink] of data.entries()) {
    if (ink !== colour) continue;
    const px = i % 448 * 2, py = Math.floor(i / 448) * 2;
    if (Math.abs(py - 240) > 12) outside++;
    else if (Math.abs(px - 288) <= 14) left++;
    else if (Math.abs(px - 432) <= 14) right++;
    else outside++;
  }
  return { left, right, outside };
}

if (positionedMain) test('E085: portrait padding cannot close the focus frame', () => {
  initWindows();
  positionWindow(9, 320, 480, 160, 0);
  const padding = edgeChart(320, 480), subject = Buffer.alloc(1600 * 480, 128);
  for (let row = 0; row < 480; row++) {
    padding.fill(128, row * 1600, row * 1600 + 640);
    // The leftmost 32 columns of the centred sampling window. A
    // centre based on 720 unscaled pixels would miss all of them.
    subject.fill(row % 2 ? 255 : 0, row * 1600 + 64, row * 1600 + 128);
  }
  const sample = () => {
    // Allow one median-filter sample, then eight steps of 12.
    for (let i = 0; i < 18; i++) {
      const plane = execute(tick, 2, af, undefined, [0, 1, 0, 0, 0, 0, 9]);
      assert.equal(execute(commit), plane);
    }
    return bytes(meter + 2, 1)[0];
  };
  dbgWrite(video, padding);
  assert.equal(sample(), 0, 'contrast in the unused columns');
  dbgWrite(video, subject);
  assert.equal(sample(), 96, 'contrast in the subject');
});

if (positionedMain) test('E085: discard stale marks on a flip and restore full-buffer sampling', () => {
  initWindows();
  const origin = 0x6034cb7c;
  positionWindow(1, 568, 480, 36, 0);
  dbgWrite(video, Buffer.alloc(1600 * 480, 128));
  st8(video + 240 * 1600 + 2 * 284, 255);
  const centre = 120 * 448 + 180;
  assert.equal(renderMarks(0, 0, 1, 1)?.[centre], 6);
  st32(origin, 0);
  assert.equal(execute(commit), af, 'DISPLAY changed before publication');
  st8(video + 240 * 1600 + 2 * 284, 128);
  st8(video + 240 * 1600 + 2 * 320, 255);
  assert.equal(renderMarks(0, 0, 1, 1)?.[centre], 6, 'same aspect, new placement');
  for (const invalid of [160, 38 << 16, 36 | (38 << 16), 65535, -1]) {
    st32(origin, invalid);
    assert.equal(renderMarks(1, 0, 1, 1), null);
  }
  st32(origin, 36);
  for (const code of [0, 2, 10, 65535]) assert.equal(renderMarks(1, 0, 1, code), null);
  st8(video + 240 * 1600 + 2 * 319, 255);
  st8(video - 2, 255); // Column 35 minus the 4:3 offset would underflow.
  st8(video + 6, 255);
  const restored = renderMarks(0, 0, 1, 1);
  assert.equal(restored?.[centre + 20], 6);
  assert.deepEqual([...restored.subarray(20, 24)], [0, 0, 6, 6]);
});

if (process.env.E085_BUS_MARKS) test('E085: LCD aliases protect the scanned plane and reject a different video frame', () => {
  initMarks();
  for (const alias of [0, 0x40000000, 0x80000000]) {
    st32(reg - 8, (video & 0x3fffffff) + alias);
    for (const shown of [front, back]) {
      st32(reg, (shown & 0x3fffffff) + alias);
      st32(active, 0);
      dbgWrite(shown, Buffer.alloc(size, 0x5a));
      renderMarks(1, 0, 3);
      assert.equal(ld32(reg) >>> 0, shown === front ? back : front);
      assert.ok(bytes(shown, size).every(v => v === 0x5a));
    }
    for (const wrong of [0, 0x2db66300, 0x2da76304, 0x0da76300]) {
      st32(reg - 8, wrong + alias);
      assert.equal(execute(commit), af);
      assert.equal(execute(tick), 0);
      st32(reg - 8, (video & 0x3fffffff) + alias);
      renderMarks(1, 0, 3);
    }
  }
});

if (process.env.E085_STEADY_MARKS) test('E085: only compatible complete planes stay published during a redraw', () => {
  initMarks();
  dbgWrite(video, Buffer.alloc(1600 * 480, 255));
  const original = renderMarks(0, 0, 1, 2);
  renderMarks(0, 0, 1, 2); // skipped pass
  for (const [aspect, expected] of [[2, front], [1, 0]]) {
    const current = ld32(reg) >>> 0, next = current === front ? back : front;
    let stopped = false;
    const result = execute(tick, 100, af, () => {
      stopped = true;
      assert.equal(ld32(active) >>> 0, expected);
      assert.ok(bytes(current, size).equals(original));
      assert.equal(bytes(next, 1)[0], 0);
      assert.notEqual(bytes(next + 239 * 448, 1)[0], 0, 'clear has not finished');
    }, [0, 0, 0, 0, 0, 1, aspect]);
    assert.ok(stopped);
    assert.equal(result, next);
    assert.equal(execute(commit), next);
  }
});

if (process.env.E085_STEADY_MARKS) test('E085: a late DISPLAY protects both planes and MOV retries after the flip', () => {
  initMarks();
  const draw = () => execute(tick, 100, af, undefined, [0, 0, 0, 0, 0, 1, 2]);
  const frame = Buffer.alloc(1600 * 480, 128);
  dbgWrite(video, frame);
  for (const [current, next] of [[front, back], [back, front]]) {
    assert.equal(draw(), current);
    assert.equal(execute(commit), current);
    const grey = bytes(current, size);
    assert.ok(grey.every(v => !v));
    st32(reg, current & 0x3fffffff);
    st8(video, 255);
    assert.equal(draw(), current, 'ordinary skipped pass');
    assert.equal(draw(), next);
    const clipped = bytes(next, size);
    assert.equal(clipped[0], 6);
    st8(video, 128);
    assert.equal(draw(), next);
    assert.equal(draw(), next, 'no free plane');
    assert.ok(bytes(current, size).equals(grey), 'scanned plane changed');
    assert.ok(bytes(next, size).equals(clipped), 'pending plane changed');
    assert.equal(execute(commit), next);
    assert.equal(draw(), current, 'retry immediately after the flip');
    assert.ok(bytes(current, size).equals(grey));
    assert.equal(execute(commit), current);
    st8(af, 2);
    assert.equal(execute(commit), af);
    assert.equal(draw(), current);
    assert.equal(draw(), next, 'AF visible, keep the pending plane intact');
    st8(af, 0);
    assert.equal(execute(commit), next);
    // Reset the skip phase with a different threshold.
    renderMarks(0, 0, 2, 2);
  }
});

if (process.env.E085_LIVE_MARKS) test('E085: HSSC permits marks but other mechanism states withdraw them', () => {
  initMarks();
  st8(video + 240 * 1600 + 2 * sampleX(400), 254);
  for (const state of [1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 16, 32, 64, 128, 255]) {
    st8(0x605aed0d, 4);
    assert.equal(renderMarks(1, 0, 3)[120 * 448 + 200], 6);
    st8(0x605aed0d, state);
    assert.equal(execute(commit), af);
    assert.equal(execute(tick), 0);
  }
  st8(0x605aed0d, 4);
  assert.ok(renderMarks(1, 0, 3));
  st8(af, 2);
  assert.equal(execute(commit), af);
  st8(af, 0);
  st8(0x607147a9, 9);
  assert.equal(execute(commit), af);
  assert.equal(execute(tick), 0);
});

if (marks) test('E085 marks: thresholds, colours, MF, stale frames and native AF priority', () => {
  initMarks();
  const centre = 240 * 1600 + 2 * sampleX(400), pixel = 120 * 448 + 200;
  const frame = Buffer.alloc(1600 * 480, 255);
  for (let i = 0; i < frame.length; i += 2) frame[i] = 40;
  const original = bytes(0x9a900380, 32);
  const peakInk = 0x9a900394, zebraInk = 0x9a900398;
  assert.ok(renderMarks(0, 0, 0) === null, 'all aids disabled');
  assert.deepEqual(bytes(0x9a900380, 32), original);
  for (const [colour, level, threshold, ink] of [[1, 0, 40, 0xff544c], [2, 1, 64, 0x9400e1], [3, 2, 24, 0x8080ff]]) {
    frame[centre + 2] = 40 + threshold - 11;
    frame[centre + 1600] = 30;
    dbgWrite(video, frame);
    const blank = renderMarks(colour, level, 0);
    assert.equal(ld32(active + 32), 0x100 + 16 * level + colour);
    assert.equal(blank.filter(Boolean).length, 0);
    const shown = ld32(reg) >>> 0;
    st8(video + centre + 2, 40 + threshold - 10);
    assert.deepEqual(renderMarks(colour, level, 0), blank, 'one skipped pass');
    const data = renderMarks(colour, level, 0);
    assert.equal(data.filter(Boolean).length, 4);
    for (const offset of [0, 1, 448, 449]) assert.equal(data[pixel + offset], 5);
    assert.deepEqual(bytes(shown, size), blank, 'displayed buffer was overwritten');
    assert.equal(ld32(peakInk), ink);
    assert.equal(ld32(zebraInk), 0x808000);
  }
  for (const [choice, limit] of [[1, 250], [2, 235], [3, 220]]) {
    for (let i = 0; i < 56; i++) st8(video + 240 * 1600 + 2 * sampleX(400 + 4 * i), 200 + i);
    const ramp = renderMarks(0, 0, choice);
    for (let i = 0; i < 56; i++) assert.equal(ramp[pixel + 2 * i], 200 + i >= limit ? 6 : 0);
    assert.equal(ld32(zebraInk), 0xead469);
    st8(video + centre, limit - 1);
    assert.equal(renderMarks(1, 0, choice)[pixel], 5);
    st8(video + centre, limit);
    assert.equal(renderMarks(0, 0, choice)[pixel], 6);
    assert.equal(renderMarks(1, 0, choice)[pixel], 6);
    assert.equal(ld32(zebraInk), 0xead469);
  }
  for (const focus of [0, 2]) {
    st8(mf, focus);
    assert.ok(renderMarks(1, 0, 0) === null, 'peaking outside MF');
    assert.equal(renderMarks(1, 0, 3)[pixel], 6);
  }
  st8(af + 239 * 448 + 359, 2);
  assert.equal(execute(commit), af);
  assert.equal(ld32(peakInk), 0x808000);
  assert.equal(ld32(zebraInk), 0x808000);
  assert.deepEqual(bytes(0x9a900380, 20), original.subarray(0, 20));
  assert.equal(ld32(0x9a90039c), 0x808007);
  st8(af + 239 * 448 + 359, 0);
  assert.equal(execute(commit), ld32(active) >>> 0);
  assert.equal(ld32(zebraInk), 0xead469);
  st8(mf, 1);
  for (const code of [0, 10]) assert.ok(renderMarks(1, 0, 1, code) === null, `invalid aspect ${code}`);
  assert.ok(renderMarks(4, 0, 4) === null, 'invalid aid settings');
  for (const addr of [0xadb66300, 0xad986300]) {
    for (const a of [img1, reg - 8, 0x606065d0]) st32(a, addr);
    dbgWrite(addr, Buffer.alloc(1600 * 480, 255));
    assert.equal(renderMarks(0, 0, 1)[pixel], 6);
    assert.ok(renderMarks(0, 0, 0) === null, 'zebra disabled');
  }
  st32(0x60575e04, 0);
  assert.ok(renderMarks(1, 0, 0) === null, 'no focus record');
  for (const a of [img1, reg - 8, 0x606065d0]) st32(a, 0xada76304);
  assert.ok(renderMarks(1, 0, 1) === null, 'unknown video frame');
});

if (marks) test('E085 marks: nine LCD crops, widget precedence and guard cells', () => {
  initMarks();
  dbgWrite(video, Buffer.alloc(1600 * 480, 240));
  assert.ok(renderMarks(0, 0, 1)?.equals(Buffer.alloc(size)));
  const crops = fitted
    ? [[1, 10, 0], [2, 0, 0], [3, 0, 10], [4, 30, 0], [5, 15, 0],
       [6, 0, 15], [7, 0, 27], [8, 0, 22], [9, 45, 0]]
    : [[1, 12, 2], [2, 12, 9], [3, 12, 17], [4, 32, 2], [5, 16, 2],
       [6, 12, 22], [7, 12, 33], [8, 12, 28], [9, 47, 2]];
  for (const [code, left, top] of crops) {
    const actual = renderMarks(0, 0, 2, code);
    const expected = Buffer.alloc(size);
    for (let y = 2 * top; y < 240 - 2 * top; y++)
      expected.fill(6, 448 * y + 2 * left, 448 * y + 360 - 2 * left);
    assert.ok(actual?.equals(expected), `crop ${code}`);
  }
  // The TFT fit is independent of the old 4:3 table. On older builds
  // a 42-pixel margin rounds up to 11 cells before the guard.
  st16(0x6e9e1e7a, 636);
  const row = renderMarks(0, 0, 2, 1).subarray(120 * 448, 120 * 448 + 360);
  assert.deepEqual(row, Buffer.alloc(360).fill(6, fitted ? 20 : 26, fitted ? 340 : 334));
  st16(0x6e9e1e7a, 640);
  st16(source, 512);
  st16(level, 100);
  sample(745, true);
  const plain = renderMarks(0, 0, 0, 1, 1);
  const combined = renderMarks(1, 0, 2, 1, 1);
  const widgets = process.env.E085_FRAME_MARKS ? 309 + 300 + 78 : 52 * 18 + 2820 + 16 * 18;
  assert.equal(plain.filter(Boolean).length, widgets);
  assert.ok(combined.every((v, i) => !plain[i] || v === plain[i]));
  assert.equal(combined[120 * 448 + 180], 6);
});

if (fitted) test('E085: all 180 Zebra columns sample the correct luma and keep peaking aligned', () => {
  initMarks();
  // One clipped sample and one adjacent edge per cell column. Alternate
  // rows distinguish the final active row from the start of the next one.
  const frame = Buffer.alloc(1600 * 480, 128);
  const expected = Buffer.alloc(size);
  for (let x = 0; x < 720; x += 4) {
    const y = x % 8 ? 476 : 0;
    const sample = Math.floor(x * 8 / 9);
    frame[y * 1600 + 2 * sample] = 250;
    frame[240 * 1600 + 2 * (sample + 1)] = 168;
    for (const offset of [0, 1, 448, 449]) {
      expected[y / 2 * 448 + x / 2 + offset] = 6;
      expected[120 * 448 + x / 2 + offset] = 5;
    }
  }
  dbgWrite(video, frame);
  assert.ok(renderMarks(1, 0, 1, 2).equals(expected), 'clipped cells and edges');
});
