// End-to-end: run the real Exif serialiser 0x6F567151 (stock or patched block 0) with the real block-1 text table,
// and read IFD0 ImageDescription back out of the TIFF it writes.   node emu_serialiser.mjs <block0.bin> <block1.bin>
import fs from 'node:fs';
const OM = '/Users/ilia/Source/firmware/camera/code/firmware/third_party/om-emu/emu/src/core/';
const mem = await import(OM + 'mem.mjs'); const cpu = await import(OM + 'cpu.mjs'); const it = await import(OM + 'interp.mjs');
const { initMemory, addRegion, K_RAM, DRAM_OFF, st8, st16, st32, ld8, ld16, ld32 } = mem;
const { R, A0, SP, PC, S } = cpu;
const r16 = (a) => ld8(a) | ld8(a + 1) << 8, r32 = (a) => (r16(a) | r16(a + 2) << 16) >>> 0;
const [b0, b1] = [fs.readFileSync(process.argv[2]), fs.readFileSync(process.argv[3])];
initMemory(64 << 20);
const reg = (base, size, off, name) => addRegion({ base, size, kind: K_RAM, off: DRAM_OFF + off, name });
reg(0x6F191420, b0.length, 0, 'b0'); reg(0xAFC6F920, b1.length, 0x600000, 'b1');
reg(0x60200000, 0x20000, 0x1500000, 'ctx'); reg(0x60300000, 0x20000, 0x1600000, 'misc');
b0.forEach((v, i) => st8(0x6F191420 + i, v)); b1.forEach((v, i) => st8(0xAFC6F920 + i, v));
const CTX = 0x60200000, OUT = 0x60300000, CALLER = 0x60318000, SPV = 0x6031F000, SDREC = 0x6031C000;
const STOCK = 'OLYMPUS DIGITAL CAMERA';
const fld = (s) => Array.from({ length: 32 }, (_, i) => i < s.length ? s.charCodeAt(i) : i === 31 ? 0 : 0x20);
let bad = 0, n = 0;
function run(label, type, code, want, sd) {
  for (let i = 0; i < 0x20000; i++) { st8(CTX + i, 0); st8(OUT + i, 0); }
  fld(STOCK).forEach((v, i) => st8(CTX + 1384 + i, v));
  st16(CTX + 28144, type); st16(CTX + 28216, code); st16(CTX + 28218, code);
  st32(CTX + 48, 20000);                                   // a plausible size for the ORF/JPEG-1 computed tags
  const ent = 0xAFE8F234 + 16 * 61, keep = ld32(ent);
  if (sd) { st16(SDREC, sd.length); st16(SDREC + 2, 1); [...sd].forEach((c, i) => st16(SDREC + 4 + 2 * i, c.charCodeAt(0))); st16(SDREC + 4 + 2 * sd.length, 0); st32(ent, SDREC); }
  const rel = (0x6F567151 - CALLER) >>> 0;                  // call 0x6F567151,[d2,d3,a2,a3],36
  [0xdd, rel & 255, rel >>> 8 & 255, rel >>> 16 & 255, rel >>> 24, 0xf0, 0x24].forEach((v, i) => st8(CALLER + i, v));
  R.fill(0); R[A0] = CTX; R[A0 + 1] = OUT; R[SP] = SPV; R[PC] = CALLER; S.limit = 5e6; S.insns = 0; S.fault = null;
  it.setBreakpoints([CALLER + 7]);
  const rc = it.run(5e6);
  if (sd) st32(ent, keep);
  if (process.env.DUMP) fs.writeFileSync(`${process.env.DUMP}/${label.replace(/[^a-z0-9]+/gi, '_')}.bin`, Uint8Array.from({ length: 0x8000 }, (_, i) => ld8(OUT + i)));
  const why = [];
  if (rc !== it.RUN_BP || (R[PC] >>> 0) !== CALLER + 7) why.push(`rc=${rc} pc=${(R[PC] >>> 0).toString(16)} fault=${S.fault}`);
  // TIFF: "II", 42, IFD0 offset; find tag 0x010E
  const ifd = r32(OUT + 4), cnt = r16(OUT + ifd); let got = null, c32 = null;
  for (let e = 0; e < cnt; e++) { const p = OUT + ifd + 2 + 12 * e; if (r16(p) === 0x10E) { c32 = [r16(p + 2), r32(p + 4)]; const v = r32(p + 8); got = Array.from({ length: 32 }, (_, i) => ld8(OUT + v + i)); } }
  if (r16(OUT) !== 0x4949) why.push('no II');
  if (!got) why.push(`no 0x10E in ${cnt} entries`);
  else {
    if (c32[0] !== 2 || c32[1] !== 32) why.push(`type/count ${c32}`);
    if (JSON.stringify(got) !== JSON.stringify(fld(want))) why.push(`got ${JSON.stringify(String.fromCharCode(...got))}`);
  }
  n++; if (why.length) { bad++; console.log('FAIL', label, why.join('; ')); } else console.log('ok  ', label, JSON.stringify(String.fromCharCode(...got)));
}
const P = process.argv[4] === 'stock';
const nm = { 69: 'SOFT FOCUS', 70: 'POP ART', 71: 'PALE&LIGHT COLOR', 72: 'LIGHT TONE', 73: 'PIN HOLE', 74: 'GRAINY FILM' };
for (const type of [0, 2, 1]) {
  run(`type ${type} code 3 (P)`, type, 3, STOCK);
  run(`type ${type} code 2`, type, 2, STOCK);
  for (const c of [69, 70, 71, 72, 73, 74]) run(`type ${type} code ${c}`, type, c, P ? STOCK : nm[c]);
  for (const c of [78, 83]) run(`type ${type} code ${c}`, type, c, P ? STOCK : nm[c - 9]);
  run(`type ${type} code 75`, type, 75, STOCK);
  run(`type ${type} code 70 SD name`, type, 70, P ? STOCK : 'KODAK 200', 'KODAK 200');
}
run('type 0 code 70 SD name with 0x7F/0x1F/~', 0, 70, P ? STOCK : 'A?B?~ ', 'A\x7fB\x1f~ ');
console.log(`${n - bad}/${n} ok`);
