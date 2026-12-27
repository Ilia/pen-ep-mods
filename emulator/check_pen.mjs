// Bounded MN10300 routine checks. stdin is the verified candidate's decoded MAIN.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { R, S, PC, SP, MDR, A0, D0 } from '../third_party/om-emu/emu/src/core/cpu.mjs';
import { run, setBreakpoints, RUN_BP } from '../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st8, st16, st32, ld8, ld16, ld32 } from '../third_party/om-emu/emu/src/core/mem.mjs';

const profiles = {
  '070': { base: 0x6f181420, length: 0x51ffc0, exif: 0x6f59364c, description: 1384,
    lookup: 0x6f373b41, stop: 0x6f373bc6, tag: D0, settings: [[175, 0x9481], [401, 0x30c1], [431, 0x3151]] },
  '085': { base: 0x6e601420, length: 0xd7ffc0, exif: 0x6e8d7b5d, description: 1448,
    lookup: 0x6e85e302, stop: 0x6e85e325, tag: D0 + 2, settings: [[169, 0x9481], [392, 0x3081], [425, 0x3151]] },
  '108': { base: 0x7e101020, length: 0xefffc0 },
  '126': { base: 0x7d971020, length: 0x11fffc0 },
};
const ctx = 0x60200000, out = 0x60220000, stack = 0x6025f000, done = 0x6025ff00;
const scratch = Buffer.alloc(0x60000);

// Enter with the caller's return address and an empty register save area.
function enter(pc, frame) {
  dbgWrite(ctx, scratch);
  R.fill(0);
  R[PC] = pc;
  R[SP] = stack - frame;
  R[MDR] = done;
  st32(stack, done);
  S.limit = 5e6;
  S.insns = 0;
  S.fault = null;
}

function until(pc, ...services) {
  setBreakpoints([pc, ...services]);
  const rc = run(S.limit);
  assert.equal(rc, RUN_BP, `stopped at ${R[PC].toString(16)}: ${JSON.stringify(S.fault)}`);
  if (!services.includes(R[PC])) assert.equal(R[PC], pc);
}

function checkExif(p) {
  enter(p.exif, 36);
  R[A0] = ctx;
  R[A0 + 1] = out;
  const marker = Buffer.from('PEN serializer fixture'.padEnd(31) + '\0');
  dbgWrite(ctx + p.description, marker);
  st32(ctx + 48, 20000);
  until(done);
  assert.equal(R[SP], stack);
  const tiff = Buffer.from(dbgRead(out, 0x20000));
  assert.equal(tiff.readUInt32LE(0), 0x002a4949);
  const ifd = tiff.readUInt32LE(4);
  const count = tiff.readUInt16LE(ifd);
  const descriptions = [];
  for (let i = 0; i < count; i++) {
    const pos = ifd + 2 + 12 * i;
    if (tiff.readUInt16LE(pos) !== 0x10e) continue;
    assert.equal(tiff.readUInt16LE(pos + 2), 2);
    assert.equal(tiff.readUInt32LE(pos + 4), 32);
    const offset = tiff.readUInt32LE(pos + 8);
    descriptions.push(tiff.subarray(offset, offset + 32));
  }
  assert.deepEqual(descriptions, [marker]);
}

function checkSettings(p) {
  for (const [id, tag] of p.settings) {
    enter(p.lookup, 0);
    R[D0] = id;
    until(p.stop); // after tag lookup, before use of the live parameter service
    assert.equal(R[p.tag], tag, `setting ${id}`);
  }
}

// The page builder reads three empty GUI payloads, then default settings. Stop
// after the four visible rows, before the notification and rendering services.
function artPage(selection, available) {
  const read = 0x7ea13b47, setting = 0x7eb4a177, rowsReady = 0x7eb2903f;
  enter(0x7eb28d11, 84);
  R[A0] = ctx;
  st32(ctx + 412, 0x7edf7bdc);
  st16(ctx + 416, selection);
  st32(ctx + 420, out);
  for (const id of available) st8(out + id, 1);
  const reads = [];
  // Bound host callbacks too: a broken return can re-enter a breakpoint
  // without advancing the guest instruction counter.
  for (let calls = 0; ; calls++) {
    until(rowsReady, read, setting);
    if (R[PC] === rowsReady) break;
    assert.ok(calls < 32, 'ART page did not finish its service calls');
    if (R[PC] === read) {
      reads.push([R[D0], R[D0 + 1], R[A0] - ctx]);
      R[SP] += 4;
    } else {
      st32(R[A0], 0);
      R[SP] += 12;
    }
    R[D0] = 0;
    R[PC] = R[MDR];
  }
  assert.deepEqual(reads, [[58, 188, 200], [0, 12, 388], [15, 12, 400]]);
  const page = Math.floor(available.indexOf(selection) / 4);
  const record = 0x7edf7908;
  assert.equal(ld16(ctx + 200), selection + 1);
  assert.equal(ld16(ctx + 202), ld16(record + 44 * selection + 4));
  assert.equal(ld16(ctx + 214), page);
  for (const [row, id] of available.slice(page * 4, page * 4 + 4).entries()) {
    const active = id === selection;
    assert.equal(ld16(ctx + 216 + row * 4), ld16(record + 44 * id + (active ? 8 : 6)));
    assert.equal(ld8(ctx + 218 + row * 4), active ? 2 : 1);
  }
}

function checkArt() {
  for (const available of [Array.from({ length: 13 }, (_, i) => i), [0, 1, 4, 7, 9, 12]]) {
    for (const selection of available) artPage(selection, available);
  }
  // First two ART modes resolve to distinct sets of six chroma pointers.
  for (const [mode, base] of [[69, 0x7e438a28], [70, 0x7e438a8a]]) {
    enter(0x7e229ff0, 36);
    R[A0] = out;
    st8(stack + 4, mode);
    until(done);
    for (const [i, delta] of [0, 16, 32, 49, 65, 81].entries()) {
      assert.equal(ld32(out + 4 * i), base + delta);
    }
  }
}

function checkPeaking() {
  for (const [op, slot, arg] of [[1, 212, 0xf0], [2, 208, 0]]) {
    enter(0x7e796d0f, 32);
    R[A0] = ctx;
    R[D0] = 0x10;
    R[D0 + 1] = op;
    st32(ctx + 636, out);
    const table = out + 256;
    st32(out, table);
    // calls (a1): colour available, no restriction; stop at controller dispatch.
    st32(table + 92, out + 512);
    st32(table + 96, out + 516);
    dbgWrite(out + 512, Buffer.from([0x80, 1, 0xf0, 0xfc, 0x00, 0xf0, 0xfc]));
    st32(table + 212, out + 1024 + 212);
    st32(table + 208, out + 1024 + 208);
    until(out + 1024 + slot);
    assert.equal(R[A0], out);
    assert.equal(R[D0], arg);
    if (op === 1) assert.equal(R[D0 + 1], 0x10);
  }
}

// E126 setPeakingInfo calls the controller directly. Exercise both writes
// and stop at the real return, without simulating the display.
function checkE126Peaking() {
  const updates = [];
  for (const [op, colour, mask] of [[1, 1, 0x12], [2, 0, 2]]) {
    enter(0x7e10afa3, 32);
    R[A0] = ctx;
    R[D0] = 0x10;
    R[D0 + 1] = op;
    st32(ctx + 632, out);
    st32(out + 388, 1);
    st32(out + 392, 2);
    until(done);
    assert.equal(R[SP], stack);
    assert.equal(R[D0], 1);
    assert.equal(ld32(out + 388), colour);
    assert.equal(ld32(out + 392), mask);
    updates.push({op, colour:ld32(out + 388), mask:ld32(out + 392)});
  }
  return updates;
}

const code = process.argv[2];
const p = profiles[code];
assert.ok(p, `unsupported PEN body E${code}`);
async function loadMain() {
  if (code !== '126' || !process.argv.includes('--stock')) return fs.readFileSync(0);
  const { MODELS } = await import('../third_party/om-emu/emu/src/fw/models.mjs');
  const { readBin } = await import('../third_party/om-emu/emu/host/boot.mjs');
  MODELS.E126 = {
    rom_len: p.length,
    rom_sha256: '14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd',
  };
  const file = new URL('../firmware/OLY_E_126_1100_0000_0000.BIN', import.meta.url);
  const fw = readBin(file, 'E126');
  assert.ok(fw.stock, 'E126 MAIN differs from stock firmware 1.1');
  return Buffer.from(fw.rom);
}
const main = await loadMain();
assert.equal(main.length, p.length);
initMemory(32 << 20);
addRegion({ base: p.base, size: main.length, kind: K_RAM, off: DRAM_OFF, name: 'MAIN' });
addRegion({ base: ctx, size: scratch.length, kind: K_RAM, off: DRAM_OFF + 0x1200000, name: 'fixture' });
addRegion({ base: 0x605f0000, size: 0x20000, kind: K_RAM, off: DRAM_OFF + 0x1300000, name: 'setting cache' });
dbgWrite(p.base, main);
if (code === '126') {
  const { replay } = await import('./epl8/replay.mjs');
  const peaking = checkE126Peaking();
  const report = {peaking, ...replay({ main, base: p.base, enter, until, ctx, out, done, stack })};
  const mismatches=report.framing.filter(row=>!row.matches);
  if (mismatches.length) {
    const message=`E126 320x240 framing mismatch: ${JSON.stringify(mismatches)}`;
    if (process.argv.includes('--check-framing')) assert.fail(message);
    console.error(message);
  }
  if (process.argv.includes('--json')) console.log(JSON.stringify(report, null, 2));
  else console.log('PASS E126: reset prefix, 2 peaking updates, size and 448x288 lookups, release, tone and EXIF replay');
} else if (code === '108') {
  checkArt();
  checkPeaking();
  console.log('PASS E108: 19 ART pages, 2 chroma selections, 2 peaking dispatches');
} else {
  checkSettings(p);
  checkExif(p);
  console.log(`PASS E${code}: 3 menu setting lookups, EXIF ImageDescription`);
}
