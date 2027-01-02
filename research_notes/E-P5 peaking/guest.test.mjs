// Run the installed MN10300 instructions, including native RGB packing.
// The image device accepts register writes but does not generate pixels.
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
const sp = job + 1024, context = job + 4096, core = 0x9c000000;
const copyRGB = 0x7e1271ab, copyY = 0x7e127218;
const values = [3, 4, 1, 2, 5, 6, 7, 8, 9, 10, 11, 12, 0, 13, 255];
const positive = new Set([1, 3, 4, 5, 7, 8, 9, 11, 12]);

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
      stop(copyY);
      const expected = address < 0x7e4500c0 ? address : target + address - 0x7e4500c0;
      assert.deepEqual([R[4] >>> 0, R[5], ld32(job + 1452)], [0x9c005400, expected, address]);
    }
  }
}

function timingAndBase() {
  for (const v of values) {
    for (const [flag, rate, live, selected] of [
      [1, 15, 188, 188], [0, 15, 188, 188], [2, 55, 188, 188],
      [1, 55, 188, 188], [1, 15, 189, 188], [1, 15, 188, 189],
    ]) {
      begin(0x7e39f94d, v);
      R[0] = 0xab00 | flag;
      R[2] = rate;
      R[6] = 1;
      st8(0x605e8a20, live);
      st8(0xa087d195, selected);
      stop(0x7e39f954);
      const normal = positive.has(v) && rate === 15 && live === 188 && selected === 188;
      assert.deepEqual([R[2], R[6], R[SP]], [flag === 1 && !normal ? 85 : rate, 1, sp], `rate ${v}`);
    }
    const yc = 0xb5e08880;
    for (const [window, effect, type, input, current] of [
      [core, 188, 18, yc, yc], [core, 188, 18, yc - 64, yc - 64],
      [0x9e000000, 188, 18, yc, yc], [core, 189, 18, yc, yc],
      [core, 188, 21, yc, yc], [core, 188, 18, yc - 64, yc], [core, 188, 18, 0, 0],
    ]) {
      begin(0x7e213da2, v);
      R[2] = R[4] = window;
      R[6] = context;
      st32(sp + 36, job);
      st32(job, input);
      st8(job + 194, type);
      st8(0x605e8a20, effect);
      st32(0xa087d1b0, current);
      st32(context + 1452, 0x7e44f8c0);
      stop(copyY);
      const straight = positive.has(v) && window === core && effect === 188 && type === 18 && input && input === current;
      assert.deepEqual([R[4] >>> 0, R[5], ld32(context + 1452), R[SP]],
        [window + 0x5400, straight ? 0x7e4482c0 : 0x7e44f8c0, 0x7e44f8c0, sp], `base ${v}`);
    }
  }
}

test('live timing and straight base for White, Red and Yellow', () => {
  load();
  timingAndBase();
});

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
      assert.ok(R[4] >= 0x7e127430 && R[4] + name.length <= 0x7e1275e8);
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

// Use the stock three-pointer packer as an independent register oracle.
function nativeRGB(v) {
  begin(0x7e23198a, v);
  const ramp = job + 8192, zero = ramp + 512, result = zero + 512;
  const shift = [0, -14, 14][(v-1) >> 2];
  for (let i = 0; i < 256; i++) {
    const index = Math.max(0, Math.min(255, i + shift));
    st16(ramp + 2*i, main.readUInt16LE(0x7e4500c0 - base + 2*index));
    st16(zero + 2*i, 0);
  }
  st32(sp + 8, ramp);
  st32(sp + 16, v % 2 ? zero : ramp);
  st32(sp + 4, zero);
  st32(sp + 76, result);
  stop(0x7e231a69);
  return Buffer.from(dbgRead(result, 1024));
}

function render(v, damage) {
  const tint = !damage && [3, 4, 7, 8, 11, 12].includes(v);
  const expected = tint && nativeRGB(v);
  begin(0x7e213d71, v);
  R[2] = core;
  R[6] = context;
  st32(sp + 36, job);
  st32(job, 0xb5bba900);
  st32(0x605e919c, 0xb5bba900);
  st8(job + 194, 18);
  st8(0x605e8a20, 188);
  st32(0xa087abb8, 0x10001);
  st32(context + 1452, 0x7e4500c0);
  st32(context + 628, 0x30000102);
  st32(context + 704, 0x808001);
  damage?.();
  const window = R[2] >>> 0;
  st32(sp + 8, window);
  const before = Buffer.from(dbgRead(context, 2520));
  const registers = Buffer.alloc(0x6004, 0x55);
  dbgWrite(core, registers);
  stop(copyRGB, copyY);
  const cost = S.insns;
  assert.deepEqual([R[2] >>> 0, R[6], R[SP]], [window, context, sp]);
  assert.ok(before.equals(dbgRead(context, 2520)));
  if (tint) {
    assert.deepEqual([R[PC], R[4] >>> 0, R[5]], [copyY, core + 0x5400, 0x7e4482c0]);
    assert.equal(ld32(0xa087abb8), 0x10000);
    registers.writeUInt32LE(0x30001102, 0xc38);
    registers.writeUInt32LE(0, 0xc84);
    expected.copy(registers, 0x5c00);
  } else {
    assert.deepEqual([R[PC], R[0] >>> 0, R[5]], [copyRGB, window, 1496]);
  }
  assert.ok(registers.equals(dbgRead(core, registers.length)), `RGB job ${v}`);
  return cost;
}

test('no frame scan: stock completion and bounded RGB upload', () => {
  load();
  assert.equal(main.subarray(0x7e407b94-base, 0x7e407b9c-base).toString('hex'), 'f0639a20f16ef002');
  const counts = [3, 4, 7, 8, 11, 12].map(v => render(v));
  console.log('RGB upload instructions, including guards', counts);
  assert.ok(Math.max(...counts) < 2500);
});

// Count both tables, including the native loops, for the two serial
// conversions. Test every word against the stock curves and RGB packer.
function tableCost(v, line, effect = 188, type = 18, window = core) {
  const tint = line && v !== 1;
  const rgb = tint ? nativeRGB(v) : Buffer.from(Array.from({ length: 1024 }, (_, i) => i & 255));
  const yc = line ? 0xb5bba900 : 0xb5e08880;
  begin(0x7e213d71, v);
  R[2] = window;
  R[6] = context;
  st32(sp + 8, window);
  st32(sp + 36, job);
  st32(job, yc);
  st32(line ? 0x605e919c : 0xa087d1b0, yc);
  st8(job + 194, type);
  st8(0x605e8a20, effect);
  st32(0xa087abb8, 0x10001);
  st32(context + 1452, line ? 0x7e4500c0 : 0x7e44f8c0);
  st32(context + 628, 0x30000102);
  st32(context + 704, line ? 0x808001 : 0);
  if (!tint) dbgWrite(context + 1496, rgb);
  const before = Buffer.from(dbgRead(context, 2520));
  const expected = Buffer.alloc(0x6004, 0x55);
  dbgWrite(window, expected);
  stop(0x7e213db8);
  const fast = effect === 188 && type === 18 && window === core;
  const curve = line && !tint ? 0x7e4500c0 : fast ? 0x7e4482c0 : 0x7e44f8c0;
  for (let i = 0; i < 256; i++) {
    expected.writeUInt32LE(main.readUInt16LE(curve - base + 2*i), 0x5400 + 4*i);
  }
  rgb.copy(expected, 0x5c00);
  if (tint) {
    expected.writeUInt32LE(0x30001102, 0xc38);
    expected.writeUInt32LE(0, 0xc84);
  }
  assert.ok(expected.equals(dbgRead(window, expected.length)), `table ${v} ${line}`);
  assert.ok(before.equals(dbgRead(context, 2520)));
  assert.deepEqual([R[1], R[2] >>> 0, R[4] >>> 0, R[5], R[6], R[SP], ld32(0xa087abb8)],
    [256, window, window + 0x5800, curve + 512, context, sp, 0x10000]);
  if (!fast) assert.ok(S.insns > 3300, 'non-peaking job must use stock loops');
  return S.insns;
}

function budget() {
  const totals = [1, 3, 4].map(v => tableCost(v, false) + tableCost(v, true));
  assert.ok(Math.max(...totals) < 3900, `base + line upload cost: ${totals}`);
  tableCost(1, false, 189);
  tableCost(1, false, 188, 21);
  tableCost(1, false, 188, 18, 0x9e000000);
  return totals;
}

function panelEntry() {
  for (const list of [0x7ec43dd8, 0x7ec43de4, 0x7ec43df0]) {
    for (const active of [0, 1, 2]) {
      begin(0x7e9f5224, 1);
      R[6] = list;
      st8(0x605e95c2, active);
      stop(0x7e9fc1b1, 0x7e9f5229);
      const keep = list === 0x7ec43de4 && active === 1;
      assert.deepEqual([R[PC], R[SP], R[6]],
        [keep ? 0x7e9f5229 : 0x7e9fc1b1, keep ? sp : sp - 4, list]);
    }
  }
}

test('only the OK list with live peaking skips cancellation', () => {
  load();
  panelEntry();
});

test('panning: bound both table uploads per live frame', () => {
  load();
  console.log('White/Red/Yellow paired upload instructions', budget());
});

function rendering() {
  for (const v of values) render(v);
  for (const damage of [
    () => { R[2] = 0x9e000000; },
    () => st32(context + 1452, 0x7e4502c0),
    () => st32(context + 628, 0x30001102),
    () => st32(context + 704, 0),
    () => st8(0xa087abba, 0),
    () => st8(0x605e8a20, 189),
    () => st8(job + 194, 21),
    () => { st32(job, 0); st32(0x605e919c, 0); },
    () => st32(job, 0xb5e08880),
  ]) render(3, damage);
}

function load() {
  initMemory(32 << 20);
  resetInterp();
  for (const [addr, size, offset] of [[base, main.length, 0], [0x60200000, 0x300000, 0x1000000],
    [0x605e8000, 8192, 0x1300000], [0xa087a000, 4096, 0x1310000],
    [0xa087d000, 4096, 0x1320000], [core, 0x7000, 0x1400000], [0x9e000000, 0x7000, 0x1410000]]) {
    addRegion({ base: addr, size, off: DRAM_OFF + offset, kind: K_RAM });
  }
  dbgWrite(base, main);
}

test('packed peaking hooks: activation, pass 12, names and native RGB packing', () => {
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
  timingAndBase();
  activation();
  curves();
  labels();
  rendering();
  budget();
  panelEntry();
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
    const check = pc < 0x7e126f62 ? activation : pc < 0x7e126f9d ? curves :
      pc < 0x7e1270fd ? rendering : pc < 0x7e127118 ? labels : pc < copyRGB ? timingAndBase :
      pc < 0x7e12727d ? budget : panelEntry;
    count++;
    st8(pc, invert[op]);
    try { check(); survivors.push(hex); }
    catch (e) { if (!(e instanceof assert.AssertionError)) throw e; }
    finally { st8(pc, main[pc - base]); }
  }
  assert.equal(count, 56);
  assert.deepEqual(survivors, []);
});
