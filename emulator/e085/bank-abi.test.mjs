// Interrupt the packed reader at guest file-service boundaries. The
// separate card replays exercise the real services and interrupt delivery.
import assert from 'node:assert/strict';
import test from 'node:test';
import { R, S, PC, PSW, SP, MDR } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgRead, dbgWrite, ld32, st8, st16, st32,
  setWatchpoints } from '../../third_party/om-emu/emu/src/core/mem.mjs';
import { resetInterp, run, setBreakpoints, setProbes, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { BASE, openLab } from './lv.mjs';
import { callBytes } from './frames.mjs';
import { checkExtraSlots } from './ten-slots.mjs';

const ten = Boolean(process.env.E085_TEN_IMAGE);
const image = process.env.E085_TEN_IMAGE || process.env.E085_EXIF_IMAGE;
const slots = ten ? 10 : 6, allSlots = (1 << slots) - 1;
const active = 0xaea71900, initial = 0xaea71a00, privateDir = 0xaea71b00, fallback = 0xaea71c00;
const collect = ten ? 0x6ea73c3b : 0x6ea73be3, choose = ten ? 0x6ea740b7 : 0x6ea7404f;
const counter = 0x98900074, mount = 0x6059c92c;
const stack = 0x6025f000, done = stack + 0x100, ctx = 0x60200000;
const open = 0x6e7b7518, read = 0x6e7b75d8, close = 0x6e7b7540;
const bytes = (at, n) => Buffer.from(dbgRead(at, n));
const ptr = at => ld32(at) >>> 0;
const coordinated = () => ten && bytes(0x6ea73816, 1)[0] === 0xdc;

function map(rom) {
  initMemory(32 << 20);
  resetInterp();
  for (const [base, size, offset] of [[BASE, rom.length, 0], [BASE + 0x40000000, rom.length, 0],
    [ctx, 0x60000, 0x1200000], [0x60500000, 0x200000, 0x1300000], [0x98900000, 0x10000, 0x1500000],
    [0x60300000, 0x100000, 0x1600000], [0xaff00000, 0x100000, 0x1700000], [0, 0x10000, 0x1800000]]) {
    addRegion({ base, size, off: DRAM_OFF + offset, kind: K_RAM, name: 'E085 bank' });
  }
  dbgWrite(BASE, rom);
  // Neither alias of any built-in table may be used for staging.
  const allowed = [[active, 12], [privateDir, ten ? 128 : 108], [0xaea72000, 4416], [0xaea73200, 16 * slots],
    [0xaea73300, 4 * slots], [0xaea73340, 4 * slots], [0xaea73400, 44 * slots]];
  if (ten) allowed.push([0xaea76200, 2944]);
  if (coordinated()) allowed.push([active + 12, 4], [0xaea760e6, 1], [0xaea760e8, 1], [0xaea760ea, 1]);
  const watches = [BASE, BASE + 0x40000000].map(lo => ({ lo, hi: lo + rom.length, kind: 2 }));
  // Probe the index before the resolver reads its ID tables.
  setProbes([ten ? 0x6ea74110 : 0x6ea740a7], () =>
    assert.ok((R[ten ? 1 : 5] >>> 0) < slots, 'read past English slots'));
  setWatchpoints(watches, {
    log({ addr, size }) {
      assert.ok(allowed.some(([lo, n]) => addr >= lo && addr + size <= lo + n), `unexpected store ${addr.toString(16)}`);
    },
  });
}

function enter(pc, sp = stack) {
  R.fill(0);
  R[PC] = pc;
  R[SP] = sp;
  R[MDR] = done;
  st32(sp, done);
  S.limit = 500000;
  S.insns = 0;
  S.fault = null;
}

function until(...pcs) {
  setBreakpoints(pcs);
  assert.equal(run(S.limit), RUN_BP, `${R[PC].toString(16)} ${JSON.stringify(S.fault)}`);
  assert.ok(pcs.includes(R[PC]));
  return R[PC];
}

function publish() {
  const saved = R.slice(), insns = S.insns;
  enter(choose, stack - 1024);
  until(done);
  assert.equal(R[SP], stack - 1024);
  R.set(saved);
  S.insns = insns;
}

function service(pc, slot, data, failed) {
  if (pc === open) {
    const path = `C:\\LOOKS\\ART${slot + 1}.LUT\0`;
    assert.equal(bytes(R[4], path.length).toString(), path);
    assert.equal(bytes(R[5], 2).toString(), 'r\0');
    R[4] = data ? 0x2200 + slot : 0;
    return 16;
  }
  if (pc === read) {
    assert.deepEqual([R[4] >>> 0, R[5], R[0], R[1]], [0xaea78400, 0x2200 + slot, 1, 1025]);
    dbgWrite(0xaea78400, data.subarray(0, 1025));
    R[0] = Math.min(1025, data.length);
    return 24;
  }
  assert.equal(R[4], 0x2200 + slot);
  R[0] = Number(failed);
  return 12;
}

function load(files, interrupt = () => {}, fail = -1, preemptAt) {
  enter(collect);
  const calls = [];
  let slot = -1;
  for (;;) {
    const pc = until(done, open, read, close);
    if (pc === done) break;
    assert.ok(calls.length < 3 * slots);
    if (pc === open) slot++;
    calls.push(pc);
    R[SP] += service(pc, slot, files[slot], slot === fail);
    assert.equal(ptr(active + 8), 0, 'early ready mask');
    interrupt(slot, pc);
    R[PC] = R[MDR];
    if (preemptAt && pc === close && slot === slots - 1) {
      assert.equal(until(preemptAt, done), preemptAt);
      publish();
      assert.deepEqual([ptr(active), ptr(active + 8)], [fallback, 0]);
    }
  }
  assert.equal(R[SP], stack);
  assert.deepEqual(calls, files.slice(0, slot + 1).flatMap(f => f ? [open, read, close] : [open]));
  return slot + 1;
}

const series = (at, stride, count, reg, index) =>
  Array.from({ length: count }, (_, i) => [at + i * stride, reg, index + i]);
const routes = [
  ...series(0x6e7656ed, 9, 5, 4, 0), [0x6e765722, 4, 5], [0x6e765730, 4, 5], [0x6e76573b, 4, 5],
  ...series(0x6e757a33, 24, 10, 4, 6),
  ...Array.from({ length: 5 }, (_, i) => [[0x6e764aa4 + 15 * i, 7, 6 + 2 * i],
    [0x6e764aaa + 15 * i, 6, 7 + 2 * i]]).flat(),
  ...series(0x6e757d88, 23, 5, 4, 16), ...series(0x6e764f26, 9, 5, 7, 16),
  [0x6e74ca77, 4, 21], [0x6e74ca80, 4, 22], [0x6e756e37, 5, 21], [0x6e756e4c, 6, 22],
  [0x6e75766b, 6, 23], [0x6e76407c, 5, 23], [0x6e87a753, 4, 24], [0x6ea7f60e, 4, 25],
  [0x6ea7f6ab, 4, 25], [0x6ea7f6d5, 5, 25], [0x6ea77811, 5, 26], [0x6ea77867, 5, 26],
];
if (ten) routes.push(...series(0x6e765744, 9, 3, 4, 27), [0x6e7657ad, 4, 30], [0x6e7657b8, 4, 31]);

function checkRoutes(directory) {
  for (const [i, [pc, reg, index]] of routes.entries()) {
    enter(pc);
    R[PSW] = 13;
    for (let n = 0; n < 8; n++) R[n] = n + 0x7777;
    const before = R.slice(0, 12);
    before[PC] = pc + 6;
    before[reg] = ptr(directory + 4 * index);
    const at = 0x6ea7383c + 14 * i;
    assert.equal(until(at - 1, at, at + 1), at);
    assert.equal(until(pc + 5, pc + 6), pc + 6);
    assert.deepEqual(R.slice(0, 12), before, `route ${pc.toString(16)}`);
  }
}

function fixture(i) {
  const b = Buffer.alloc(722);
  b.write('LUT1');
  b[6] = 63;
  for (let j = 0; j < 256; j++) b.writeUInt16LE(j * 3 + i, 16 + 2 * j);
  for (let j = 0; j < 12; j++) b.writeInt16LE(j - 6 + i, 528 + 2 * j);
  for (let j = 0; j < 9; j++) b.writeInt16LE(30 + i + j, 552 + 2 * j);
  b.writeUInt16LE(64 + i, 570);
  b.writeUInt16LE(1023 - i, 572);
  for (let j = 0; j < 64; j++) b.writeUInt16LE(1024 - j * (i + 1), 574 + j * 2);
  b.set([i % 8 - 3, i % 9 - 4, -1], 702);
  b.write(`Card ${i + 1}`, 706);
  return b;
}

function checkStill(files) {
  const record = Buffer.alloc(0x4000, 0xa5);
  for (const caller of [0x6eb5b571, 0x6eb5bb62, 0x6e794786]) {
    enter(caller);
    dbgWrite(ctx, record);
    R.set([101, 102, ctx, ctx + 0x8000, 103, 104], 2);
    until(0x6e8d7b55);
    assert.deepEqual([...R.slice(2, 8), R[MDR], R[SP]], [101, 102, ctx, ctx + 0x8000, 103, 104, caller + 7, stack - 4]);
    if (caller === 0x6e794786 && files) {
      const cmio = record.subarray(9532);
      files[2].copy(cmio, 44, 570, 574);
      files[5].copy(cmio, 48, 570, 574);
      files[0].copy(cmio, 898, 552, 570);
      for (const [i, slot] of [1, 0, 2, 3, 5].entries()) {
        files[slot].copy(cmio, 1324 + i * 24, 528, 552);
        cmio.writeUInt32LE(0x01000100, 1684 + 4 * i);
      }
    }
    assert.ok(bytes(ctx, record.length).equals(record), `changed record at ${caller.toString(16)}`);
  }
}

// Native language getter, including the saved register and both directory
// selectors. The icon labels and plain labels must change together.
function lookup(id) {
  const stub = ctx + 0x10000;
  enter(stub);
  dbgWrite(stub, Buffer.from(callBytes(stub, 0x6efe8caf, 128, 8)));
  R[0] = id;
  R[2] = 0x123456;
  until(stub + 7);
  assert.equal(R[SP], stack);
  assert.equal(R[2], 0x123456);
  return R[4] >>> 0;
}

function checkLanguage(block, mask, all = false) {
  const base = 0xaff7d000, english = 0xaff8a974;
  const plain = [67, 68, 66, 65, 64, 69, 61, 60, 63, 62];
  const decorated = [597, 598, 599, 600, 601, 602, 603, 582, 650, 583];
  const icons = ['03F', '041', '042', '043', '044', '045', '046', '047', '048', '040'];
  let found = 0;
  for (let i = 1; i <= 34; i++) {
    const start = block.readUInt32LE(16 * i) - 0x42700020;
    const data = block.subarray(start, start + block.readUInt32LE(16 * i + 4));
    const dir = data.readUInt32LE(0);
    if (dir === english) found++;
    else if (!all) continue;
    dbgWrite(base, data);
    st8(0x6034e130, i % 2);
    st32(0x60351790 + 4 * (i % 2), dir);
    for (let id = 0; id < 1356; id++) {
      const result = lookup(id | 0x10000);
      const slot = Math.max(decorated.indexOf(id), plain.indexOf(id));
      if (id >= 1341) assert.equal(result, 0xaea75e00 + 64 * (id - 1341));
      else if (dir === english && slot >= 0 && (mask & (1 << slot))) {
        const label = (id === plain[slot] ? '' : `@A${icons[slot]}@`) + `Card ${slot + 1}\0`;
        assert.equal(bytes(result, label.length * 2).toString('utf16le'), label);
      } else assert.equal(result, data.readUInt32LE(dir - base + 4 * id), `language ${i} ID ${id}`);
    }
    assert.ok(bytes(base, data.length).equals(data));
    if (dir === english) for (const id of [...plain.slice(0, slots), ...decorated.slice(0, slots)]) {
      const slot = Math.max(decorated.indexOf(id), plain.indexOf(id));
      const at = dir + 4 * id, old = ptr(at);
      st32(at, old + 4);
      for (const side of [plain[slot], decorated[slot]]) assert.equal(lookup(side), ptr(dir + 4 * side));
      st32(at, old);
    }
  }
  assert.equal(found, 1);
}

function workerRun(reset, steps, loads, mask = null) {
  const delay = 0x6e6214fc, terminate = 0x6e621518;
  reset();
  enter(0x6e70a0b3);
  for (const [i, [mounted, status = 0, published = false]] of steps.entries()) {
    assert.equal(until(delay, collect, terminate), delay);
    assert.equal(R[0], i ? 10 : 90);
    if (published) publish();
    st16(mount, mounted);
    R[0] = status;
    R[SP] += 8;
    R[PC] = R[MDR];
  }
  if (loads) {
    assert.equal(until(delay, collect, terminate), collect);
    assert.deepEqual([R[SP], R[MDR], ptr(R[SP])], [stack - 28, 0x6ea74625, 0x6ea74625], 'reader call frame');
    if (mask !== null) {
      st32(active + 4, 1);
      st32(active + 8, mask);
    }
    R[PC] = R[MDR];
  }
  assert.equal(until(delay, collect, terminate), terminate);
  assert.deepEqual([R[SP], R[MDR]], [stack - 8, 0x6e70a0ba]);
  assert.equal(ptr(active + 4), Number(mask !== null));
  if (coordinated()) {
    assert.equal(ptr(active + 12), 1);
    assert.equal(bytes(0xaea760ea, 1)[0], mask === null ? 49 : !mask ? 50 : mask & 512 ? 52 : 51);
  }
}

// Enter from the task that queues the first through-start, not MOV.
function checkRequest(reset, count, status, published = false) {
  reset();
  if (published) publish();
  enter(0x6e78998a);
  R[5] = 111;
  R[6] = 222;
  const delay = 0x6e6214fc, resume = 0x6e789990;
  for (let i = 0; i < count; i++) {
    assert.equal(until(delay, resume), delay);
    assert.deepEqual([R[0], R[SP]], [5, stack - 32]);
    R[0] = status;
    R[5] = 0;
    R[SP] += 8;
    R[PC] = R[MDR];
  }
  if (!status && count < 16) st32(active + 12, 1);
  assert.equal(until(delay, resume), resume);
  assert.deepEqual([R[SP], R[MDR], R[5], R[6], R[0]], [stack, done, 111, 222, bytes(0x6e697d34, 2).readUInt16LE()]);
  assert.equal(bytes(0xaea760e6, 1)[0], published ? 48 : status || count === 16 ? 49 : 50);
  assert.equal(ptr(active), published ? fallback : initial);
}

function checkWorker(reset) {
  workerRun(reset, [[2]], false);
  workerRun(reset, [[1, -1]], false);
  workerRun(reset, [[1]], true);
  // The archived readers branch directly to exit when no card is mounted.
  if (bytes(0x6ea7461d, 1)[0] === 9) return workerRun(reset, [[0]], false);
  const retries = coordinated() ? 30 : 12;
  workerRun(reset, Array(retries + 1).fill([0]), false);
  for (let i = 1; i <= retries; i++) workerRun(reset, [...Array(i).fill([0]), [1], [1]], true);
  if (coordinated()) {
    for (const mask of [0, 1, 511, 512, 1023]) workerRun(reset, [[1]], true, mask);
    for (let n = 0; n <= 16; n++) checkRequest(reset, n, 0);
    checkRequest(reset, 1, -1);
    checkRequest(reset, 0, 0, true);
  }
  workerRun(reset, [[0], [2]], false);
  workerRun(reset, [[0], [1, -1]], false);
  workerRun(reset, [[0], [1], [1, -1]], false);
  workerRun(reset, [[0], [1], [0]], false);
  workerRun(reset, [[0], [0, 0, true]], false);
  workerRun(reset, [[0, 0, true]], false);
}

function interruptions(files, reset, deadline) {
  for (const when of [open, read, close]) for (const slot of ten ? [0, 2, 5, 6, 7, 8, 9] : [0, 2, 5]) {
    for (const interrupt of [publish, () => st16(mount, 0), () => st32(counter, (1000 - deadline) & 0x3fffffff)]) {
      reset();
      assert.equal(load(files, (i, pc) => {
        if (i === slot && pc === when) interrupt();
      }), slot + 1);
      publish();
      assert.deepEqual([ptr(active), ptr(active + 8)], [fallback, 0]);
      st16(mount, 1);
      assert.equal(load(files), 0);
      publish();
      assert.equal(ptr(active), fallback);
    }
  }
}

function publicationRace(files, reset) {
  reset();
  publish();
  assert.equal(load(files), 0);
  assert.deepEqual([ptr(active), ptr(active + 4)], [fallback, 0], 'reader started after through-start');
  // Interrupt before the final cancellation check, then just before the
  // ready store. In the second case the mask can change, but no consumer
  // may switch banks, even on the next through-start.
  for (const [pc, ready] of [[ten ? 0x6ea7409f : 0x6ea74037, 0], [ten ? 0x6ea740ae : 0x6ea74046, allSlots]]) {
    reset();
    assert.equal(load(files, undefined, -1, pc), slots);
    assert.deepEqual([ptr(active), ptr(active + 8)], [fallback, ready]);
    publish();
    assert.equal(ptr(active), fallback);
    checkRoutes(fallback);
    checkStill(null);
  }
}

function lastSlot(lab, files, reset) {
  const file = files[9];
  const oversized = Buffer.concat([file, Buffer.alloc(1025 - file.length)]);
  const malformed = Buffer.from(file);
  malformed.writeUInt16LE(1024, 526);
  for (const [data, fail, mask] of [[file, -1, 512], [file, 9, 0], [file.subarray(0, 721), -1, 0],
    [oversized, -1, 0], [malformed, -1, 0], [null, -1, 0]]) {
    reset();
    const card = [...Array(9).fill(null), data];
    assert.equal(load(card, undefined, fail), 10);
    if (coordinated()) assert.equal(bytes(0xaea760e8, 1)[0], data ? 50 : 49);
    publish();
    assert.deepEqual([ptr(active), ptr(active + 8)], [mask ? privateDir : fallback, mask]);
    checkExtraSlots(lab, card, mask);
  }
}

function toneOnly(lab, files, reset, block) {
  reset();
  const card = files.map(file => {
    const curve = Buffer.from(file.subarray(0, 528));
    curve[6] = 0;
    return curve;
  });
  assert.equal(load(card), 10);
  publish();
  assert.deepEqual([ptr(active), ptr(active + 8)], [privateDir, 1023]);
  checkLanguage(block, 0);
  checkExtraSlots(lab, card, 1023);
}

const title = ten ? 'E085: 55 look routes, ten ART slots and 63 interrupted reads'
  : 'E085: 50 look routes, still and edit records and 27 interrupted reads';
if (image) test(title, async () => {
  const { fw } = await openLab(image, { card: null });
  assert.ok(!fw.stock);
  map(fw.rom);
  const deadline = coordinated() ? 240000 : ten && bytes(0x6ea73c0b, 4).readUInt32LE() === 139999 ? 140000 : 100000;
  const block = Buffer.from(fw.blocks[1].data);
  const clean = bytes(active, 0x1f00);
  const files = Array.from({ length: slots }, (_, i) => fixture(i));
  const extraRows = ten && bytes(0xaea76200, 2944);
  const lab = { enter, until, stack, done, ctx };
  function reset() {
    dbgWrite(active, clean);
    if (coordinated()) dbgWrite(0xaea760e6, Buffer.from('000', 'utf16le'));
    if (ten) dbgWrite(0xaea76200, extraRows);
    st16(mount, 1);
    st32(counter, 1000);
  }
  try {
    checkWorker(reset);
    reset();
    checkRoutes(initial);
    checkStill(null);
    assert.equal(load(files, (slot, pc) => {
      if (slot === slots - 1 && pc === close) st32(counter, (1001 - deadline) & 0x3fffffff);
    }), slots);
    assert.equal(ptr(active), initial);
    checkRoutes(initial);
    checkLanguage(block, 0);
    if (ten) checkExtraSlots(lab, files, 0);
    publish();
    assert.deepEqual([ptr(active), ptr(active + 8)], [privateDir, allSlots]);
    checkRoutes(privateDir);
    checkLanguage(block, allSlots, true);
    checkStill(files);
    if (ten) checkExtraSlots(lab, files, allSlots);
    const published = bytes(active, clean.length);
    st16(mount, 0);
    publish();
    assert.equal(load(files), 0);
    assert.deepEqual(bytes(active, clean.length), published);
    reset();
    const mixed = [files[0], null, files[2].subarray(0, 721), Buffer.concat([files[3], Buffer.alloc(303)]), files[4], files[5]];
    if (ten) mixed.push(null, files[7].subarray(0, 527), Buffer.alloc(1025), files[9]);
    const mask = ten ? 529 : 17;
    assert.equal(load(mixed, undefined, 5), slots);
    assert.equal(ptr(active + 8), mask);
    st16(mount, 0);
    publish();
    assert.equal(ptr(active), fallback);
    checkRoutes(fallback);
    checkLanguage(block, 0);
    checkStill(null);
    reset();
    assert.equal(load(mixed, undefined, 5), slots);
    publish();
    checkLanguage(block, mask);
    if (ten) {
      checkExtraSlots(lab, mixed, mask);
      lastSlot(lab, files, reset);
      toneOnly(lab, files, reset, block);
    }
    interruptions(files, reset, deadline);
    publicationRace(files, reset);
  } finally {
    setProbes([], null);
    setWatchpoints([], null);
  }
});
