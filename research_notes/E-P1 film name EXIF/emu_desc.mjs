// Run desc.bin (the ImageDescription stub) on om-emu's MN10300 core; every case is checked against a plain model.
//   node s1/emu_desc.mjs
import fs from 'node:fs';
const OM = '/Users/ilia/Source/firmware/camera/code/firmware/third_party/om-emu/emu/src/core/';
const mem = await import(OM + 'mem.mjs');
const cpu = await import(OM + 'cpu.mjs');
const it = await import(OM + 'interp.mjs');
const { initMemory, addRegion, K_RAM, DRAM_OFF, st8, st16, st32, ld8, ld16, ld32 } = mem;
const { R, A0, SP, PC, S, resetCpu } = cpu;
const stub = fs.readFileSync(new URL('desc.bin', import.meta.url));
initMemory(64 << 20);
const reg = (base, size, off) => addRegion({ base, size, kind: K_RAM, off: DRAM_OFF + off, name: 'r' + base.toString(16) });
reg(0x6F330000, 0x20000, 0x100000); reg(0x6F560000, 0x20000, 0x200000); reg(0x60200000, 0x10000, 0x300000);
reg(0xAFE80000, 0x100000, 0x400000); reg(0x60300000, 0x10000, 0x500000);
const CODE = 0x6F33A000, RET = 0x6F567156, CTX = 0x60200000, OUT = 0x60208000, SPV = 0x60300800, REC = 0xAFE90000;
stub.forEach((b, i) => st8(CODE + i, b));
const ENTRY = { 0: 0xAFE8F5D4, 1: 0xAFE8F604, 2: 0xAFE8F5F4, 3: 0xAFE8F614, 4: 0xAFE8F5E4, 5: 0xAFE8F624 };  // code - 69
const STOCK = 'OLYMPUS DIGITAL CAMERA';
const fieldStock = () => Array.from({ length: 32 }, (_, i) => i < STOCK.length ? STOCK.charCodeAt(i) : i === 31 ? 0 : 0x20);
const field = (s) => Array.from({ length: 32 }, (_, i) => i < s.length ? s[i] : i === 31 ? 0 : 0x20);
let bad = 0, n = 0;
const rec = (addr, u16) => { st16(addr, u16.length); st16(addr + 2, 1); u16.forEach((c, i) => st16(addr + 4 + 2 * i, c)); st16(addr + 4 + 2 * u16.length, 0); };
function run(label, code, u16 /* record chars or null */, want, slot = (code - 69) % 9) {
  for (let i = 0; i < 0x7000; i++) st8(CTX + i, 0xEE);
  fieldStock().forEach((b, i) => st8(CTX + 1384 + i, b));
  st16(CTX + 28216, code);
  if (u16) { rec(REC, u16); st32(ENTRY[slot], REC); }
  R.fill(0);
  R[A0] = CTX | 0; R[A0 + 1] = OUT | 0; R[SP] = SPV | 0; R[1] = 0x1234; R[0] = 0x55AA;   // d1, d0
  R[A0 + 2] = 0x11111111; R[A0 + 3] = 0x22222222; R[2] = 0x33333333; R[3] = 0x44444444;       // d2 d3 a2 a3: saved by the caller's frame
  R[PC] = CODE | 0; S.limit = 100000; S.insns = 0; S.fault = null;
  it.setBreakpoints([RET]);
  const rc = it.run(5000);
  const got = Array.from({ length: 32 }, (_, i) => ld8(CTX + 1384 + i));
  const around = [ld8(CTX + 1383), ld8(CTX + 1416)];
  let why = [];
  if (rc !== it.RUN_BP || (R[PC] >>> 0) !== RET) why.push(`stopped rc=${rc} pc=${(R[PC] >>> 0).toString(16)}`);
  if (JSON.stringify(got) !== JSON.stringify(want)) why.push(`field ${JSON.stringify(String.fromCharCode(...got))} want ${JSON.stringify(String.fromCharCode(...want))}`);
  if (around[0] !== 0xEE || around[1] !== 0xEE) why.push('wrote outside the field');
  if ((R[0] | 0) !== 0x4949) why.push('d0 != 0x4949');
  if ((R[1] | 0) !== 0x1234 || (R[A0] | 0) !== (CTX | 0) || (R[A0 + 1] | 0) !== (OUT | 0) || (R[SP] | 0) !== (SPV | 0)) why.push('d1/a0/a1/sp changed');
  if (ld32(SPV + 12) !== (CTX | 0)) why.push('(12,sp) not ctx');
  n++; if (why.length) { bad++; console.log('FAIL', label, why.join('; ')); } else console.log('ok  ', label);
}
const codes = (s) => [...s].map((c) => c.charCodeAt(0));
const asc = (s) => [...s].map((c) => c.charCodeAt(0));
run('stock, code 3 (P/A/S/M)', 3, null, fieldStock());
run('stock, code 68', 68, null, fieldStock());
run('stock, code 75', 75, null, fieldStock());
run('stock, code 77', 77, null, fieldStock());
run('stock, code 84', 84, null, fieldStock());
run('stock, code 0', 0, null, fieldStock());
run('stock, code 0xFFFF', 0xFFFF, null, fieldStock());
for (const c of [69, 70, 71, 72, 73, 74]) run(`code ${c} slot name`, c, asc('FILM' + c), field(asc('FILM' + c)));
for (const c of [78, 79, 80, 81, 82, 83]) run(`movie code ${c}`, c, asc('MOVIE' + c), field(asc('MOVIE' + c)));
run('1 char', 70, asc('X'), field(asc('X')));
run('15 chars (SD limit)', 71, asc('ABCDEFGHIJKLMNO'), field(asc('ABCDEFGHIJKLMNO')));
run('31 chars (largest accepted)', 72, asc('0123456789012345678901234567890'), field(asc('0123456789012345678901234567890')));
run('32 chars (refused: stock)', 72, asc('01234567890123456789012345678901'), fieldStock());
run('0 chars (stock)', 73, [], fieldStock());
run('non-ASCII char -> ?', 74, [0x41, 0xE9, 0x42, 0x7F, 0x1F, 0x4E00, 0x20], field(asc('A?B???') .concat([0x20])));
run('shorter name leaves no remains of the stock text', 70, asc('A'), field(asc('A')));
console.log(`${n - bad}/${n} ok`); process.exit(bad ? 1 : 0);
