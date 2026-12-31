// Run the installed MN10300 instructions. The image device does not
// generate pixels, so supply a mask explicitly at the blend boundary.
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
const file = build + 'e-p5-v27-edges/card/DCOLYMP/E1089999.BIN';
const main = readBin(file, 'E108').rom;
const base = 0x7e101020, setting = 0x6042e4cd, job = 0x60202000, mode = job + 128;
const mask = 0xb58a7f00, length = 640 * 480 * 4, output = 0xb5a31400, sp = job + 1024;
const values = [3, 4, 1, 2, 5, 6, 7, 8, 9, 10, 11, 12, 0, 13, 255];
const positive = new Set([1, 3, 4, 5, 7, 8, 9, 11, 12]);
const layout = [output, mask, output, 2, 0, 0x2800280, 0x28001e0, 0x1e00280, 0x8000800, 0x310];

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
    'White High', 'Black High', 'Red High', 'Yellow High'];
  for (let i = -1; i <= 10; i++) {
    begin(0x7ea238f3, 1);
    R[SP] -= 8;
    R[2] = 0x1c000 + i*4;
    R[4] = job;
    st32(job + R[2], 0x12345678);
    stop(job);
    if (names[i]) {
      const name = Buffer.from(names[i] + '\0', 'utf16le');
      assert.ok(R[4] >= 0x7e127128 && R[4] + name.length <= 0x7e1271e2);
      assert.ok(name.equals(dbgRead(R[4], name.length)));
    } else assert.equal(R[4], 0x12345678);
  }
}

function blend(v, effect, damaged = -1) {
  const data = Buffer.alloc(length + 8);
  for (const [at, word] of [[0, 0x99999999], [4, 0xc0555555], [8, 0x11070707],
    [12, 0x55331122], [16, 0x88224444], [length, 0xffffffff], [length+4, 0x77777777]]) {
    data.writeUInt32LE(word, at);
  }
  begin(0x7e407774, v);
  dbgWrite(mask - 4, data);
  st16(mode, effect);
  R[6] = mode;
  R[7] = job;
  R[2] = output;
  layout.forEach((word, i) => st32(job + i*4, i === damaged ? word + 4 : word));
  const before = dbgRead(job, 40);
  stop(0x7e40777b);
  assert.deepEqual([R[0], R[2] >>> 0, R[4], R[6], R[7], R[SP]], [0x7e559295, output, job, mode, job, sp]);
  assert.deepEqual(dbgRead(job, 40), before);
  if (effect === 188 && damaged < 0 && [3, 4, 7, 8, 11, 12].includes(v)) {
    for (const at of [4, 8, length]) data.fill(0, at + (v % 2 ? 1 : 2), at + 3);
  }
  assert.ok(data.equals(dbgRead(mask - 4, data.length)), `mask ${v}/${effect}/${damaged}`);
}

function rendering() {
  for (const v of values) blend(v, 188);
  for (const id of [187, 189, 190]) blend(3, id);
  for (let i = 0; i < layout.length; i++) blend(4, 188, i);
}

function load() {
  initMemory(32 << 20);
  resetInterp();
  for (const [addr, size, offset] of [[base, main.length, 0], [0x60200000, 0x300000, 0x1000000],
    [mask - 4, length + 8, 0x1400000]]) {
    addRegion({ base: addr, size, off: DRAM_OFF + offset, kind: K_RAM });
  }
  dbgWrite(base, main);
}

test('packed peaking hooks: native activation, pass 12, names, complete masks and guard words', () => {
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
  const invert = { blt: 0xc2, bge: 0xc0, bgt: 0xc3, bls: 0xc5, beq: 0xc9, bne: 0xc8 };
  const survivors = [];
  let count = 0;
  for (const [, hex, op] of text.matchAll(/^([0-9a-f]+):.*?\s(b\w+)\s+0x/gm)) {
    if (op === 'bra') continue;
    assert.ok(op in invert, op);
    const pc = parseInt(hex, 16);
    const check = pc < 0x7e126f62 ? activation : pc < 0x7e126f9f ? curves : pc < 0x7e127067 ? rendering : labels;
    count++;
    st8(pc, invert[op]);
    try { check(); survivors.push(hex); }
    catch (e) { if (!(e instanceof assert.AssertionError)) throw e; }
    finally { st8(pc, main[pc - base]); }
  }
  assert.equal(count, 34);
  assert.deepEqual(survivors, []);
});
