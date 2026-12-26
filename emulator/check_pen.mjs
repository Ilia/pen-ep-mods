// Bounded MN10300 routine checks. stdin is the verified candidate's decoded MAIN.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import { R, S, PC, SP, MDR, A0, D0 } from '../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../third_party/om-emu/emu/src/core/interp.mjs';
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

function serialize(p, marker, mode, core) {
  enter(p.exif, 36);
  R[A0] = ctx;
  R[A0 + 1] = out;
  dbgWrite(ctx + p.description, marker);
  st32(ctx + 48, 20000);
  if (mode !== undefined) {
    // The E085 name hook asks for the current Picture Mode on CPU 0.
    // Model the getter only. The guest must index the table and pad the name.
    st32(0x8050, core);
    until(done, 0x6e630d6b);
    assert.equal(R[PC], core === 0 ? 0x6e630d6b : done, 'EXIF core guard');
    if (core === 0) {
      assert.deepEqual([R[D0], R[D0 + 1], R[A0]], [0x9481, 0, 0], 'EXIF Picture Mode getter');
      R[D0] = mode;
      R[SP] += 12;
      R[PC] = R[MDR];
    }
  }
  until(done);
  assert.equal(R[SP], stack);
  return Buffer.from(dbgRead(out, 0x20000));
}

function descriptionOffset(tiff) {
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
    assert.ok(offset + 32 <= tiff.length);
    descriptions.push(offset);
  }
  assert.equal(descriptions.length, 1);
  return descriptions[0];
}

function checkExif(p) {
  const marker = Buffer.from('PEN serializer fixture'.padEnd(31) + '\0');
  const tiff = serialize(p, marker);
  const offset = descriptionOffset(tiff);
  assert.deepEqual(tiff.subarray(offset, offset + 32), marker);
}

function checkE085Exif(p, example) {
  const entry = Buffer.from(dbgRead(p.exif, 5));
  const stockEntry = Buffer.from('430c2c4949', 'hex');
  const jump = Buffer.from('dca32bfaff', 'hex');
  const installed = !entry.equals(stockEntry);
  if (installed) {
    assert.deepEqual(entry, jump, 'EXIF hook destination');
    assert.equal(example, -1, 'cannot overlay a fixture on an installed EXIF hook');
    // Run the original prologue once for the baseline. The comparison
    // below executes the candidate's own jump, code and name table.
    dbgWrite(p.exif, stockEntry);
  }
  checkExif(p);
  if (!installed && example === -1) return;
  if (!installed) {
    const stub = fs.readFileSync(process.argv[example + 1]);
    assert.equal(stub.length, 0x120);
    dbgWrite(0x6e87a700, stub);
  }
  const names = installed
    ? new Map([[100, 'LEICA M'], [101, 'PRO-MIST'], [102, 'ORANGE & TEAL'], [103, 'EVERYTHING'],
      [104, 'TRI-X 400'], [105, 'CINE 800'], [107, 'Portra 400']])
    : new Map([[102, 'Velvia'], [103, 'Tri-X'], [107, 'Portra 400']]);
  compareDescriptions(p, installed ? entry : jump, names);
  console.log(`PASS E085: 28 full TIFF comparisons with the ${installed ? 'installed' : 'example'} name hook`);
}

function compareDescriptions(p, entry, names) {
  const original = Buffer.from('OLYMPUS DIGITAL CAMERA'.padEnd(31) + '\0');
  const stock = serialize(p, original);
  // A change elsewhere in the candidate serializer would otherwise
  // affect both sides of every comparison. Pin the stock 1.6 output.
  assert.equal(createHash('sha256').update(stock).digest('hex'),
    '22fed91319b0d59d1f9eb4aae5f3e2dd1273d1b78471a7a8188f1ead322cc2aa', 'stock TIFF baseline');
  const offset = descriptionOffset(stock);
  assert.deepEqual(stock.subarray(offset, offset + 32), original);
  // Keep the core ID page distinct from the serializer scratch region.
  addRegion({ base: 0, size: 0x10000, kind: K_RAM, off: DRAM_OFF + 0x1400000, name: 'core ID' });
  dbgWrite(p.exif, entry);
  for (const core of [0, 1]) {
    for (const mode of [2, 7, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110]) {
      const expected = Buffer.from(stock);
      if (!core && names.has(mode)) expected.write(names.get(mode).padEnd(31) + '\0', offset, 'ascii');
      const actual = serialize(p, original, mode, core);
      assert.equal(ld32(ctx + 0x8050), 0, 'core ID overlaps the fixture');
      assert.ok(actual.equals(expected), `TIFF differs for core ${core}, mode ${mode}`);
    }
  }
}

function checkSettings(p) {
  for (const [id, tag] of p.settings) {
    enter(p.lookup, 0);
    R[D0] = id;
    until(p.stop); // after tag lookup, before use of the live parameter service
    assert.equal(R[p.tag], tag, `setting ${id}`);
  }
}

// E085: run the selectors, not just the tables. The built-in film ports may
// replace a curve in place, but each mode still has to select the right slot.
function checkE085Tone(mode, column, slot, tones) {
  enter(0x6e763291, 20);
  R[A0] = out;
  R[A0 + 1] = out + 4;
  R[D0 + 1] = column % 2;
  st8(stack + 8, [0, 0x80, 7, 4][column >> 1]);
  st8(stack + 12, mode);
  st32(stack + 16, out + 8);
  until(done);
  assert.equal(R[SP], stack);
  // Independent E085 stock layout: four banks of 18 curves, 512 bytes
  // each. The last look uses interleaved RGB triples in both variants.
  const bank = 0x6e93c730 + (column >> 1) * 0x2400;
  for (let channel = 0; channel < 3; channel++) {
    const pointer = ld32(out + 4 * channel);
    const index = slot + (slot === 8 ? 3 * (column % 2) + channel : column % 2);
    assert.equal(pointer, bank + index * 512, `tone ${mode}:${column}:${channel}`);
    tones.update(dbgRead(pointer, 512));
  }
}

// Stock 1.6 and the three film builds have different colour settings. Use
// the BODY label to choose the contract, never the tables being probed.
function checkE085Colour(mode, slot, films, portra) {
  const gains = [281, 384, films ? 295 : 256, films ? 0 : 281, 281, 282, portra ? 245 : 281];
  // Run the saturation lookup and its separate Cb/Cr scaling operations.
  enter(0x6e764ede, 20);
  R[A0] = out;
  R[A0 + 1] = out + 2;
  R[D0] = 1;
  R[D0 + 1] = mode;
  until(done);
  assert.equal(R[SP], stack);
  assert.deepEqual([ld16(out), ld16(out + 2)], [144, 182].map(scale => gains[slot] * scale >> 8), `saturation ${mode}`);

  // Enter after the cache check. Verify the actual dispatch, stopping
  // before the Cross Process path needs a live image or a settings cache.
  const neutral = 0x6e764c4b;
  const target = [0x6e764aa4, 0x6e764ab3, films ? neutral : 0x6e764ac2,
    films ? neutral : 0x6e764ad1, 0x6e764ae0, neutral, 0x6e764afe][slot];
  enter(0x6e76486d, 108);
  st8(R[SP] + 17, mode);
  until(0x6e7648b0, neutral);
  assert.equal(R[PC] === neutral ? neutral : R[A0], target, `six-axis ${mode}`);
}

// Fingerprints of 256-entry Y curves and eight columns of RGB triples,
// in selector order. Compare with the intended slots, not patch offsets.
function lookDigests(films, portra) {
  const film = '76f69fe0a6600ea815a48595f8f970a08ea06a1933cc63870c0ed2e4b7d8a8e7';
  const curves = [
    '092d98fe9c61882ebe461c5bff00317e7ba4fc2012abfcd471912b3aee84c99a',
    '593c956071ec3e30e372e4b4d859e3eafd26849d54cc6bd4b9a4e72eceb2dd2f',
    films ? film : '67486543fccf326dde0059e969b9f689c7539c2ef00d64df05c9077ed06d9032',
    films ? film : '0d2b9360efbdeb446348528aca8b99142edb1c28005034cd78f2263e7b15eeb9',
    '50aeece2b6b96717c4535162eaf4d51817325436575902b039d11a89033dc153',
    '8ef45d7de8746b48e7b04fe690d045885cde1c1e62d03fefd3304f50281a538a',
    portra ? film : '6c5af2c1f7ff357a28c12b6d983f4111cad0616dfa1be0cda8a1bdceed104f78',
  ];
  const tones = {
    0: '1628cbc85bc39435a5e72d6f9a57558f1337339f680683adde62b4e33508d3c6',
    4: films ? '8eca3ed3bfdde8492febdc32224a5667bf8bb453ac9c4a383913e1bfefabd6cb' : 'd75b4054bc8315695a1df74b4b8a9e55fe2e959c41d75e653792e1b7e439523c',
    6: films ? '1e65bd441734b8b1f94797f68631d66ee604df8e58e2d09e294a98e9fa62d30f' : 'd56a7459a611851e56ee15a033514c4038611b40c374498b4e4c6dc21bf00aaa',
    8: portra ? 'd5eb54221316fc5285d22fac5d967b4e7163715b32127ca7a1d151f77c8336ce' : 'd781a111bc2fbe33ac325629c9190918b8a352a0eebfcb35f67d9c10976b1edd',
  };
  return { curves, tones };
}

function checkE085Art(verifyLooks) {
  const cases = [
    [69, 78, 0, 0x6e948a64], [70, 79, 0, 0x6e948c64],
    [71, 80, 4, 0x6e948e64], [72, 81, 6, 0x6e949064],
    [73, 82, 0, 0x6e949264], [74, 83, 0, 0x6e945e64],
    [85, 87, 8, 0x6e949864],
  ];
  const label = main.toString('utf16le', 0x8feda0, 0x8fedac).split('\0')[0];
  const films = label === '%X.10', portra = films || label === '%X.8' || label === '%X.9';
  const expected = lookDigests(films, portra), mismatches = [];
  assert.deepEqual([...dbgRead(0x6ea15360, 10)], [70, 69, 71, 72, 74, 73, 86, 85, 91, 96], 'ART mode order');
  for (const [i, [still, live, slot, curve]] of cases.entries()) {
    for (const mode of [still, live]) {
      enter(0x6e76564c, 12);
      st8(stack + 8, mode);
      until(done);
      assert.equal(R[SP], stack);
      assert.equal(R[A0], curve, `look curve ${mode}`);
      const y = createHash('sha256').update(dbgRead(R[A0], 512)).digest('hex');
      if (y !== expected.curves[i]) mismatches.push(`Y ${mode}`);
      const tones = createHash('sha256');
      for (let column = 0; column < 8; column++) checkE085Tone(mode, column, slot, tones);
      if (tones.digest('hex') !== expected.tones[slot]) mismatches.push(`RGB ${mode}`);
      checkE085Colour(mode, i, films, portra);
    }
  }
  // Rebuilding an archived image still runs the selector gate. Report any
  // content discrepancy separately; the film regression requires an exact match.
  if (verifyLooks) assert.deepEqual(mismatches, [], 'E085 film table mismatches');
  if (mismatches.length) console.error(`E085 film table mismatches: ${mismatches.join(', ')}`);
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
resetInterp(); // Install the decode-cache invalidator before patching an already-run routine.
addRegion({ base: p.base, size: main.length, kind: K_RAM, off: DRAM_OFF, name: 'MAIN' });
addRegion({ base: ctx, size: scratch.length, kind: K_RAM, off: DRAM_OFF + 0x1200000, name: 'fixture' });
addRegion({ base: 0x605f0000, size: 0x20000, kind: K_RAM, off: DRAM_OFF + 0x1300000, name: 'setting cache' });
dbgWrite(p.base, main);
if (code === '126') {
  const { replay } = await import('./epl8/replay.mjs');
  const peaking = checkE126Peaking();
  const report = {peaking, ...replay({ main, base: p.base, enter, until, ctx, out, done, stack })};
  if (process.argv.includes('--json')) console.log(JSON.stringify(report, null, 2));
  else console.log('PASS E126: reset prefix, 2 peaking updates, crop, release, tone and EXIF replay');
} else if (code === '108') {
  checkArt();
  checkPeaking();
  console.log('PASS E108: 19 ART pages, 2 chroma selections, 2 peaking dispatches');
} else {
  checkSettings(p);
  if (code === '085') {
    const verifyLooks = process.argv.includes('--verify-looks');
    checkE085Art(verifyLooks);
    checkE085Exif(p, process.argv.indexOf('--exif-example'));
    console.log('PASS E085: 14 ART curve selections, 112 RGB tone selections, 14 saturation pairs and 14 six-axis dispatches');
    if (verifyLooks) console.log('PASS E085: selected Y and RGB table contents');
  } else checkExif(p);
  console.log(`PASS E${code}: 3 menu setting lookups, EXIF ImageDescription`);
}
