// Run the installed MN10300 instructions. The image device does not
// generate pixels, so supply line YC and live YC at completion.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync, unlinkSync } from 'node:fs';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import '../../build/lab/emulator/e108/boot.mjs';
import { readBin } from '../../build/lab/third_party/om-emu/emu/host/boot.mjs';
import { R, S, PC, SP, MDR } from '../../build/lab/third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, setProbes, RUN_BP } from '../../build/lab/third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st8, st16, st32, ld32 }
  from '../../build/lab/third_party/om-emu/emu/src/core/mem.mjs';

const build = fileURLToPath(new URL('../../build/lab/build/', import.meta.url));
const file = process.env.E108_EDGES_IMAGE || build + 'e-p5-v27-edges/card/DCOLYMP/E1089999.BIN';
const main = Buffer.from(readBin(file, 'E108').rom);
const base = 0x7e101020, setting = 0x6042e4cd, job = 0x60202000, mode = job + 128;
const line = 0xb5bba900, length = 640 * 480 * 2, output = 0xb5e08880, sp = job + 1024;
const task = job + 256;
const values = [3, 4, 1, 2, 5, 6, 7, 8, 9, 10, 11, 12, 0, 13, 255];
const positive = new Set([1, 3, 4, 5, 7, 8, 9, 11, 12]);
const fields = [[mode, 0x80002], [task + 12, 0x7ffffff], [task + 36, output],
  [0xa087d1b0, output], [job, output], [job + 8, output], [job + 12, line],
  [0x605e919c, line], ...[24, 28, 36, 40].map(offset => [job + offset, 0x1e00280])];

function begin(pc, value) {
  R.fill(0);
  R[PC] = pc;
  R[SP] = sp;
  R[MDR] = job;
  st32(sp, job);
  st8(setting, value);
  S.insns = 0;
  S.fault = null;
}

function stop(...targets) {
  setBreakpoints(targets);
  S.limit = 6e6;
  assert.equal(run(S.limit), RUN_BP, `at ${R[PC].toString(16)}`);
  assert.ok(targets.includes(R[PC]));
}

function activation() {
  for (const value of values) {
    const white = positive.has(value);
    begin(0x7e9fc17f, value);
    R[0] = value;
    stop(0x7e9fc189, 0x7e9fc196);
    assert.equal(R[PC], white ? 0x7e9fc189 : 0x7e9fc196);
    if (white) assert.equal(R[4], 0x7ec47ca8);
    begin(0x7ea07544, value);
    R[0] = value;
    stop(0x7ea0754c);
    assert.equal(R[6], white ? 2 : 1);
    begin(0x7e3aa601, value);
    R[0] = 0xab00 | value;
    R[4] = mode;
    st32(mode, 0x11223344);
    stop(job);
    assert.deepEqual([R[0], ld32(mode)], [3, white ? 0x112233c9 : 0x112233ca]);
  }
}

function curves() {
  for (const v of values) {
    const target = [0x7e4500c0, 0x7e127800, 0x7e127c00][Math.floor((v-1)/4)] ?? 0x7e4500c0;
    for (const address of [0x7e4500c0, 0x7e4502c0, 0x7e44f8c0, 0x7e44fac0, 0x7e4482c0]) {
      begin(0x7e213da2, v);
      R[4] = 0x9c000000;
      R[6] = job;
      st32(job + 1452, address);
      stop(0x7e213daa);
      const expected = address < 0x7e4500c0 ? address : target + address - 0x7e4500c0;
      assert.deepEqual([R[4] >>> 0, R[5], ld32(job + 1452)], [0x9c005400, expected, address]);
    }
  }
}

function labels() {
  const names = ['Red', 'Yellow', 'White Low', 'Black Low', 'Red Low', 'Yellow Low',
    'White High', 'Black High', 'Red High', 'Yellow High',
    'The subject outline will appear\r\nred when peaking is running.',
    'The subject outline will appear\r\nyellow when peaking is running.'];
  for (let i = -1; i <= names.length; i++) {
    begin(0x7ea238f3, 1);
    R[SP] -= 8;
    R[2] = 0x1c000 + i*4;
    R[4] = job;
    st32(job + R[2], 0x12345678);
    stop(job);
    if (names[i]) {
      const name = Buffer.from(names[i] + '\0', 'utf16le');
      assert.ok(R[4] >= 0x7e127230 && R[4] + name.length <= 0x7e1273e8);
      assert.ok(name.equals(dbgRead(R[4], name.length)));
    } else assert.equal(R[4], 0x12345678);
  }
}

test('Peaking Settings: each choice has its own colour help, separate from the name', () => {
  load();
  const table = addr => main.readUInt32LE(addr - base) - base;
  const help = table(0x7ede1e70);
  for (let i = 0; i < 12; i++) {
    const id = main.readUInt16LE(help + i*24 + 4);
    assert.equal(main.readUInt32LE(help + i*24), i+1);
    assert.notEqual(id, main.readUInt16LE(table(0x7ede1e6c) + i*24 + 4));
    if (i % 4 < 2) {
      assert.equal(id, 2107 + i%4); // retain the localised Olympus strings
      continue;
    }
    const colour = i%4 === 2 ? 'red' : 'yellow';
    begin(0x7ea238f3, 1);
    R[SP] -= 8;
    R[2] = id*4;
    R[4] = job;
    stop(job);
    const text = `The subject outline will appear\r\n${colour} when peaking is running.\0`;
    assert.equal(Buffer.from(dbgRead(R[4], text.length*2)).toString('utf16le'), text);
  }
});

// Execute the firmware's own RGB fill up to (but excluding) allocation.
function nativePair(green) {
  begin(0x7e3baa9e, 1);
  R[4] = mode;
  dbgWrite(mode + 16, Buffer.from([255, green, 0]));
  stop(0x7e3bab0d);
  return R[2] >>> 0;
}

const source = Buffer.alloc(length + 8, 0x80);
// All 65,536 pairs of lumas, interleaved with varying chroma.
for (let i = 0; i < length / 4; i++) {
  source.writeUInt32LE(((i & 255) | ((i & 0xff00) << 8) | ((i * 0x10100) & 0xff00ff00)) >>> 0, 4+i*4);
}
source.writeUInt32LE(0xffffffff, length);

function render(v, effect, damaged = -1, invalid = null) {
  const data = Buffer.alloc(length + 8, Buffer.from([34, 140, 63, 113]));
  begin(0x7e407b94, v);
  dbgWrite(line - 4, source);
  dbgWrite(output - 4, data);
  st16(mode + 6, effect);
  R[2] = mode + 2;
  R[3] = task;
  R[7] = mode;
  st32(task + 32, job);
  fields.forEach(([addr, word], i) => st32(addr, i === damaged ? word + 4 : word));
  for (const ptr of [line, output]) {
    st32(ptr - 64, 0x12345678);
    st32(ptr - 40, ptr);
    st16(ptr - 34, ptr === line ? 2 : 11);
    st16(ptr - 32, 1);
  }
  if (invalid) invalid();
  const headers = [line, output].map(p => Buffer.from(dbgRead(p - 64, 64)));
  const before = Buffer.from(dbgRead(job, 320));
  stop(0x7e407b9c);
  const cost = S.insns;
  assert.deepEqual([R[0], R[2], R[3], R[4], R[6], R[7], R[SP]],
    [damaged === 0 ? 6 : 2, mode + 2, task, job, task + 32, mode, sp]);
  assert.ok(before.equals(dbgRead(job, 320)));
  assert.ok(headers.every((h, i) => h.equals(dbgRead([line, output][i] - 64, 64))));
  assert.ok(source.equals(dbgRead(line - 4, source.length)));
  if (!invalid && effect === 188 && damaged < 0 && [3, 4, 7, 8, 11, 12].includes(v)) {
    const pair = nativePair(v % 2 ? 0 : 255);
    const threshold = [31, 45, 17][(v-1) >> 2];
    for (let at = 4; at <= length; at += 4) {
      if (Math.max(source[at], source[at+2]) >= threshold) data.writeUInt32LE(pair, at);
    }
  }
  assert.ok(data.equals(dbgRead(output - 4, data.length)), `YC ${v}/${effect}/${damaged}`);
  return cost;
}

test('colour pass: average under six instructions per pair plus actual writes', () => {
  load();
  const saved = Buffer.from(source);
  const counts = [];
  try {
    for (const fill of [0, 255]) {
      source.fill(fill, 4, length + 4);
      counts.push(render(3, 188));
    }
  } finally { saved.copy(source); }
  console.log('flat/dense guest instructions', counts);
  assert.ok(counts[0] < 6*length/4);
  assert.ok(counts[1] < 7*length/4);
});

function rendering() {
  assert.deepEqual([nativePair(0), nativePair(255)], [0xff4c544c, 0x94e100e1]);
  for (const v of values) render(v, 188);
  for (const id of [187, 189, 190]) render(3, id);
  for (let i = 0; i < fields.length; i++) render(4, 188, i);
  for (const ptr of [line, output]) {
    for (const corrupt of [
      () => st32(ptr - 64, 0),
      () => st32(ptr - 40, ptr + 64),
      () => st16(ptr - 34, 1),
      () => st16(ptr - 32, 0),
    ]) render(3, 188, -1, corrupt);
    const other = ptr === line ? output : line;
    for (const addr of [0, 0xb3118200, 0xb6149d00, 0xffffffc0, ptr + 4, other, other - length, other + length]) {
      render(4, 188, -1, () => {
        for (const [field, value] of fields) if (value === ptr) st32(field, addr);
      });
    }
  }
}

function load() {
  initMemory(32 << 20);
  resetInterp();
  for (const [addr, size, offset] of [[base, main.length, 0], [0x60200000, 0x300000, 0x1000000],
    [0x605e9000, 4096, 0x1300000], [0xa087d000, 4096, 0x1310000],
    [line - 64, length + 68, 0x1400000], [output - 64, length + 68, 0x1500000]]) {
    addRegion({ base: addr, size, off: DRAM_OFF + offset, kind: K_RAM });
  }
  dbgWrite(base, main);
}

test('packed peaking hooks: activation, pass 12, names, native RGB fill and complete YC frames', () => {
  load();
  activation();
  curves();
  labels();
  rendering();
});

if (process.env.MUTATE_EDGES) test('invert each linked conditional branch individually', () => {
  load();
  const spec = JSON.parse(readFileSync(new URL('../../builds/e-p5-v27-edges.json', import.meta.url)));
  const code = Buffer.from(spec.ops.find(op => op.note === 'Peaking hooks').new, 'hex');
  const path = build + `hooks-${process.pid}.bin`;
  writeFileSync(path, code, { flag: 'wx' });
  let text;
  try {
    text = execFileSync(build + 'toolchain/bin/mn10300-elf-objdump',
      ['-D', '-b', 'binary', '-m', 'mn10300', '--no-show-raw-insn', '--adjust-vma=0x7e126f00', path], { encoding: 'utf8' });
  } finally { unlinkSync(path); }
  const missed = new Set(Array.from(text.matchAll(/^([0-9a-f]+):/gm), m => parseInt(m[1], 16)));
  const total = missed.size;
  setProbes([...missed], pc => missed.delete(pc));
  activation();
  curves();
  labels();
  rendering();
  setProbes([], null);
  console.log('linked instruction coverage', total - missed.size, '/', total);
  assert.deepEqual([...missed].map(x => x.toString(16)), []);
  const invert = { blt: 0xc2, bge: 0xc0, bgt: 0xc3, bhi: 0xc7, bls: 0xc5, beq: 0xc9, bne: 0xc8 };
  const survivors = [];
  let count = 0;
  for (const [, hex, op] of text.matchAll(/^([0-9a-f]+):.*?\s(b\w+)\s+0x/gm)) {
    if (op === 'bra') continue;
    assert.ok(op in invert, op);
    const pc = parseInt(hex, 16);
    const check = pc < 0x7e126f62 ? activation : pc < 0x7e126f9f ? curves :
      pc >= 0x7e1270ae && pc < 0x7e1270c9 ? labels : rendering;
    count++;
    st8(pc, invert[op]);
    try { check(); survivors.push(hex); }
    catch (e) { if (!(e instanceof assert.AssertionError)) throw e; }
    finally { st8(pc, main[pc - base]); }
  }
  assert.equal(count, 49);
  assert.deepEqual(survivors, []);
});
