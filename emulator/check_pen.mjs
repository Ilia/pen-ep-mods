// Bounded MN10300 routine checks. stdin is the verified candidate's decoded MAIN.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import { checkReviewArea } from './review-area.mjs';
import { checkPreload } from './e085/preload.mjs';
import { checkOutputs } from './e085/exif-output.mjs';
import { checkLiveWindow } from './live-window.mjs';
import { checkVignette } from './e085/vignette.mjs';
import { checkLookParams } from './e085/look-params.mjs';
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

function serialize(p, marker, mode, core, record) {
  enter(p.exif, 36);
  if (record) dbgWrite(ctx, record);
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

function descriptionOffset(tiff, raw = false) {
  assert.equal(tiff.readUInt32LE(0), raw ? 0x4f524949 : 0x002a4949, 'TIFF output signature');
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

function controlsVersion() {
  const marker = main.toString('utf16le', 0x47dbe0, 0x47dbea);
  return ({ '%X.G\0': '1.G', '%X.H\0': '1.H', '%X.J\0': '1.J', '%X.K\0': '1.K',
    '%X.N\0': '1.N', '%X.R\0': '1.R', '%X.U\0': '1.U', '%X.X\0': '1.X', '%X.D\0': '1.D',
    '%X.Q\0': '1.Q' })[marker] ?? null;
}

function checkE085Exif(p, example) {
  const entry = Buffer.from(dbgRead(p.exif, 5));
  const stockEntry = Buffer.from('430c2c4949', 'hex');
  const jump = Buffer.from('dca32bfaff', 'hex');
  const installed = !entry.equals(stockEntry);
  if (controlsVersion() || main.toString('utf16le', 0x47dbe0, 0x47dbea) === '2.7\0\0') {
    assert.deepEqual(entry, stockEntry, 'combined EXIF prologue');
    assert.equal(example, -1, 'cannot overlay a fixture on an installed EXIF hook');
    addRegion({ base: 0, size: 0x10000, kind: K_RAM, off: DRAM_OFF + 0x1400000, name: 'core ID' });
    checkExif(p);
    return checkCombinedExif(p);
  }
  assert.equal(Buffer.from(dbgRead(0x6e8d8007, 6)).toString('hex'), '5c0cf16f5b10', 'unexpected output hook');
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
  const names = installed ? filmNames() : new Map([[102, 'Velvia'], [103, 'Tri-X'], [107, 'Portra 400']]);
  compareDescriptions(p, installed ? entry : jump, names);
  console.log(`PASS E085: 28 full TIFF comparisons with the ${installed ? 'installed' : 'example'} name hook`);
}

function filmNames() {
  return new Map([[100, 'LEICA M'], [101, 'PRO-MIST'], [102, 'ORANGE & TEAL'], [103, 'EVERYTHING'],
    [104, 'TRI-X 400'], [105, 'CINE 800'], [107, 'Portra 400']]);
}

function baselineDescription(p) {
  const original = Buffer.from('OLYMPUS DIGITAL CAMERA'.padEnd(31) + '\0');
  const stock = serialize(p, original);
  // A change elsewhere in the candidate serializer would otherwise
  // affect both sides of every comparison. Pin the stock 1.6 output.
  assert.equal(createHash('sha256').update(stock).digest('hex'),
    '22fed91319b0d59d1f9eb4aae5f3e2dd1273d1b78471a7a8188f1ead322cc2aa', 'stock TIFF baseline');
  const offset = descriptionOffset(stock);
  assert.deepEqual(stock.subarray(offset, offset + 32), original);
  return { stock, original, offset };
}

function compareDescriptions(p, entry, names) {
  const { stock, original, offset } = baselineDescription(p);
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

function checkCombinedExif(p) {
  const { original } = baselineDescription(p);
  // Execute the native call to the fixed-width copy, including its pad
  // and terminator, rather than assuming the injected template is right.
  enter(0x6e8d8512, 0);
  R[A0 + 3] = ctx;
  dbgWrite(ctx + p.description, Buffer.alloc(32, 0xa5));
  until(0x6e8d8526);
  assert.deepEqual(Buffer.from(dbgRead(ctx + p.description, 32)), original, 'E085 stock template');
  assert.deepEqual(Buffer.from(dbgRead(0x6e87a820, 32)), original, 'E085 description template');
  checkOutputs({ enter, until, stack, done, ctx, out, serialize, descriptionOffset }, p, filmNames(), original);
  console.log('PASS E085: native description template and 32 custom description controls');
  console.log('PASS E085: 36 prepared JPEG and RAW metadata comparisons');
  console.log('PASS E085: 28 full TIFF comparisons with the installed name hook, 18 brackets and 72 RAW Data Edit selections');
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
function checkE085Colour(mode, slot, films, portra, looks) {
  const gains = looks ? [256, 0, 256, 256, 256, 282, 245]
    : [281, 384, films ? 295 : 256, films ? 0 : 281, 281, 282, portra ? 245 : 281];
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
  if (looks && slot < 5) checkWheel(mode, slot, gains[slot]);
}

function checkWheel(mode, slot, gain) {
  // Compare the signed output of the guest's twelve stores with the
  // six-axis coefficients in the original E-P1 recipes, in ISP order.
  const wheels = [
    [18, 22, -28, -48, -24, -18, -4, 2, 4, 10, 4, -2],
    [-128, -128, -128, -128, -128, -128, 0, 0, 0, 0, 0, 0],
    [48, 45, 45, -72, 48, -29, -10, 10, 28, 14, 6, 10],
    [52, 48, -84, -72, -77, -8, -5, 3, 6, 14, 6, -4],
    [68, 36, 24, -44, 38, -16, -12, 8, 16, 10, 4, 6],
  ];
  assert.equal(ld32(0x6e950d30 + 4 * slot), gain * 65537, `gain pair ${mode}`);
  st32(stack + 4, out);
  dbgWrite(out, Buffer.alloc(24, 0x55));
  until(done);
  assert.deepEqual([R[SP], R[D0]], [stack, 1]);
  const values = Buffer.from(dbgRead(out, 24));
  assert.deepEqual(wheels[slot].map((_, i) => values.readInt16LE(i * 2)), wheels[slot], `wheel ${mode}`);
}

function luminance(mode, flag = 0, variant = 0) {
  enter(0x6e76564c, 12);
  R[D0 + 1] = variant;
  st8(stack + 4, flag);
  st8(stack + 8, mode);
  until(done);
  assert.equal(R[SP], stack);
  return R[A0];
}

function checkGrainy() {
  // Two of the three original tables are shared with other modes.
  for (const mode of [74, 83]) {
    for (const [flag, variant] of [[0, 1], [3, 0]]) {
      assert.equal(luminance(mode, flag, variant), 0x6ea7f200, `Grainy ${mode}:${flag}`);
    }
  }
  const shared = createHash('sha256');
  for (const address of [0x6e945e64, 0x6e946064, 0x6e94a864]) shared.update(dbgRead(address, 512));
  assert.equal(shared.digest('hex'), '55df59081114548bff7fb9a508b14d5773dad48ed44fba2e3b948a0dbbbeee0b',
    'shared luminance curves');
}

// Stock 1.6: every remaining switch entry, including both variants of
// Dramatic Tone. Compare both the selected addresses and all 256 samples.
function checkOtherCurves(cases) {
  const changed = new Set(cases.flatMap(([still, live]) => [still, live]));
  const other = createHash('sha256');
  for (let mode = 8; mode <= 146; mode++) {
    if (changed.has(mode)) continue;
    for (const [flag, variant] of [[0, 0], [0, 1], [3, 0]]) {
      const ptr = luminance(mode, flag, variant);
      assert.ok(ptr >= 0x6e940000 && ptr < 0x6e960000, `Y pointer ${mode}`);
      other.update(ptr.toString(16)).update(dbgRead(ptr, 512));
    }
  }
  assert.equal(other.digest('hex'), '81b09c39551ad98a5868f14b61ae2ef173545741b47faa267e4e0a4d06366fcf',
    'stock luminance outside the film slots');
}

// BODY 1.L uses only the stock processing stages. Guard the rule and
// dependency lookups, Drive (2073), all 42 rules including the separate
// last condition, Picture Mode dependencies and composite drive values.
// This checks the settings data, not whether a burst finishes writing.
function checkStockDrive() {
  const drive = createHash('sha256');
  for (const [at, length] of [
    [0x6e8fa4e8, 28], [0x6ea0bf04, 20], [0x6e9fd3a0, 8], [0x6e9ffc08, 2176],
    [0x6ea0c48c, 12], [0x6ea0c3a0, 26], [0x6ea159d0, 20], [0x6ea0e2c8, 32],
    [0x6ea0e9d8, 512], [0x6ea17938, 34],
  ]) drive.update(dbgRead(at, length));
  assert.equal(drive.digest('hex'), 'aec7c316d21308ad11a55b6a483833bd618d2fb395cead16a08d9023413b121b',
    'stock Drive rules and Picture Mode dependencies');
}

// Fingerprints of 256-entry Y curves and eight columns of RGB triples,
// in selector order. Compare with the intended slots, not patch offsets.
function lookDigests(films, portra, looks) {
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
  if (looks) {
    curves.splice(0, 6,
      '2a6bdbc3045f7122766a1a1647f247c9c74b33c988a050a7668bba35164c0a2c',
      'fdf32b217d9b6b64dfcd6a96cc5407a70a6f4dc659556f087bb26d763204ddd7',
      'a76a8c23458c2337420f1c3186ee4d4f9b6b33c036ca0dfe9333d7190f072bcf',
      '3a8dae59076f80d58b1e47f4e55dbc19fa4439777fd07a4b8b44e6c1f701d697',
      '0c745f84b1051bc0f0165ee201805b27e302d4cf8c663c428fb5db97caeca9c5',
      'ebaef70b61490c66117cdfc2117ac4bbc80f55637c4c813d26d399a4b080d158');
    tones[4] = tones[6] = tones[0];
  }
  return { curves, tones };
}

function checkWhiteBalance(colour) {
  for (const variant of [0, 1, 2, 3]) {
    const pale = variant === 2 ? [266, 221] : colour ? [276, 238] : [192, 276];
    const pin = variant === 2 ? [235, 282] : variant === 3 ? [311, 254] : colour ? [232, 284] : [250, 231];
    for (const [art, picture, [r, b]] of [
      [71, 2, pale], [80, 2, pale], [0, 102, pale], [73, 2, pin], [82, 2, pin], [0, 105, pin],
      [145, 2, [266, 221]], [146, 2, [266, 221]], [0, 110, [266, 221]],
      [69, 101, [256, 256]], [70, 100, [256, 256]], [74, 104, [256, 256]], [0, 2, [256, 256]],
    ]) {
      for (const [red, blue] of [[256, 256], [347, 516], [1023, 1023]]) {
        enter(0x6e76f869, 20);
        R[A0] = ctx;
        st32(ctx, out);
        st16(ctx + 8, art);
        st16(ctx + 10, picture);
        st8(ctx + 16, variant);
        const gains = [red, 263, 319, blue, 689];
        gains.forEach((value, i) => st16(out + 2 * i, value));
        until(done);
        assert.equal(R[SP], stack);
        gains[0] = Math.min(1023, red * r >> 8);
        gains[3] = Math.min(1023, blue * b >> 8);
        assert.deepEqual(gains.map((_, i) => ld16(out + 2 * i)), gains, `WB ${art}/${picture}:${variant}`);
      }
    }
  }
}

const stockMatrix = [273, -14, -3, -7, 266, -3, -7, -14, 277];
const monoMatrix = [102, 128, 26, 102, 128, 26, 102, 128, 26];
function readMatrix(address) {
  return Array.from({ length: 9 }, (_, i) => ld16(address + 2 * i) << 16 >> 16);
}

function checkMatrix(mode, flags, colour) {
  const identity = [256, 0, 0, 0, 256, 0, 0, 0, 256];
  const pop = mode === 70 || mode === 79;
  const other = mode === 102 || mode === 103;
  const pointer = flags ? 0 : pop ? 0x6e9506fa : other ? 0x6e95070c : 0;
  enter(0x6e76404d, 128);
  R[A0 + 3] = ctx;
  R[A0 + 2] = ctx + 24;
  R[D0 + 2] = out;
  st32(ctx + 20, flags);
  st8(ctx + 79, mode);
  identity.forEach((value, i) => st16(ctx + 24 + 2 * i, value));
  until(0x6e764123, 0x6e76411a);
  assert.equal(R[PC], pointer ? 0x6e76411a : 0x6e764123, `matrix dispatch ${mode}`);
  if (pointer) {
    assert.equal(R[A0 + 1], pointer, `matrix pointer ${mode}`);
    until(0x6e764123);
  }
  const expected = !pointer ? identity : pop && colour ? monoMatrix : stockMatrix;
  assert.deepEqual(readMatrix(R[A0 + 2]), expected, `matrix ${mode}`);
}

function checkShotRecord(colour) {
  enter(0x6e7538cd, 8);
  R[A0] = out;
  until(done);
  assert.equal(R[SP], stack);
  assert.equal(ld32(out), 0x4f494d43, 'CMIO header');
  assert.deepEqual([44, 46, 48, 50].map(i => ld16(out + i)),
    colour ? [276, 238, 232, 284] : [192, 276, 250, 231], 'CMIO WB');
  assert.deepEqual(readMatrix(out + 898), colour ? monoMatrix : stockMatrix, 'CMIO Pop Art');
  assert.deepEqual(readMatrix(out + 916), stockMatrix, 'CMIO duplicate');
}

// The still dispatcher also admits other modes with Add Soft Focus.
// Stop before the blur routine requests its processing buffers.
function checkSoftDispatch(mode, effect) {
  enter(0x6e8e1181, 4);
  R[A0] = ctx;
  st32(ctx + 76, ctx + 256);
  st8(ctx + 256 + 14947, mode);
  st8(ctx + 256 + 15591, effect);
  until(done, 0x6e8de8ef);
  const active = mode === 101 || effect === 1;
  assert.equal(R[PC], active ? 0x6e8de8ef : done, `Soft Focus dispatch ${mode}/${effect}`);
  if (active) {
    assert.deepEqual([R[D0 + 3], R[A0], R[SP]], [ctx, ctx + 76, stack - 136], 'Soft Focus job');
  } else {
    assert.deepEqual([R[D0], R[SP]], [0, stack], 'Soft Focus bypass');
  }
}

function checkBlend(live, mode, colour) {
  // Both still and live jobs have callers outside Soft Focus. Supply
  // a conflicting mode to the other path so reading it cannot pass.
  enter(live ? 0x6e8a1d78 : 0x6e8dea17, live ? 84 : 132);
  R[A0 + 2] = out;
  R[D0 + 3] = ctx;
  st32(ctx + 76, ctx + 256);
  st8(ctx + 256 + 14947, live ? 101 : mode);
  st8(ctx + 256 + 15591, 1);
  st8(0x606062a8, live ? mode : 69);
  st32(0x606101fc, ctx + 64);
  st16(ctx + 64, 640);
  st16(ctx + 66, 480);
  until(live ? 0x6e8a1dd9 : 0x6e8dea74);
  const job = live ? out : R[SP] + 76;
  const soft = live ? mode === 69 || mode === 78 : mode === 101;
  const sharp = colour && soft ? 218 : 150;
  assert.deepEqual([R[A0], ld16(job + 32), ld16(job + 34), ld8(job + 36), ld8(job + 37)],
    [job, sharp, 256 - sharp, 16, 0], `blend ${live ? 'live' : 'still'} ${mode}`);
}

function checkProcessing(colour) {
  addRegion({ base: 0x60610000, size: 0x10000, kind: K_RAM, off: DRAM_OFF + 0x1320000, name: 'shot' });
  checkWhiteBalance(colour);
  for (let mode = 0; mode < 256; mode++) {
    for (const flags of [0, 0x10000, 0x20000]) checkMatrix(mode, flags, colour);
    for (const effect of [0, 1, 2]) checkSoftDispatch(mode, effect);
    checkBlend(true, mode, colour);
    checkBlend(false, mode, colour);
  }
  checkShotRecord(colour);
  console.log('PASS E085: 156 WB, 768 matrix and 512 blend cases, CMIO shot record, 768 Soft Focus dispatches');
}

function checkMenuLayout(installed, moved) {
  const gui = 0x6f0df000 - 0x6e601420;
  for (const at of [0x2d3, 0x40d, 0x4b5, 0x627, 0x73e, 0x749, 0x992, 0xa85, 0xa94, 0xaf6])
    assert.equal(main.readUInt32LE(gui + at), installed ? 0x6ea75100 : 0x6f1daaac, 'E085 menu items');
  for (const at of [0x215, 0x2a0, 0x433, 0x4db, 0x782, 0xbb4])
    assert.equal(main.readUInt32LE(gui + at), installed ? 0x6ea75a00 : 0x60716328, 'E085 menu state');
  for (let i = 0; i < 10; i++)
    assert.equal(main.readUInt32LE(0x6f1dd200 - 0x6e601420 + 40 * i), installed ? 0x6ea75700 : 0x6f1dbb3c, 'E085 menu children');
  for (let i = 0; i < 3; i++)
    assert.equal(main.readUInt32LE(0x6f1e8c28 - 0x6e601420 + 4 * i), installed ? 0x6ea75c00 + 128 * i : 0, 'E085 menu choices');
  const sizes = moved ? [14, 6, 2, 19, 10, 2, 10, 7, 3, 6]
    : installed ? [14, 6, 2, 19, 9, 3, 10, 7, 3, 6] : [11, 6, 2, 16, 9, 3, 10, 7, 3, 6];
  const count = sizes.reduce((a, b) => a + b);
  for (const [i, size] of sizes.entries())
    assert.equal(main.readUInt16LE(0x6eaf9908 - 0x6e601420 + 2 * i), size, 'E085 menu tab size');
  assert.equal(main.readUInt16LE(gui + 0x21b), count * 2, 'E085 menu clear size');
  for (const at of [0x2bc, 0x3eb, 0x441, 0x49c, 0x4f0])
    assert.equal(main[gui + at], count - 1, 'E085 menu wrap');
  for (const at of [0x2c9, 0x457, 0x4fd])
    assert.equal(main[gui + at], count, 'E085 menu scan');
}

function menuTableDigest(ten, moved) {
  if (ten && main[0x6ea73816 - 0x6e601420] === 0xdc) {
    assert.equal(main.toString('hex', 0x18856a, 0x188570), 'dc76aa2e00cb', 'E085 first request');
    assert.equal(main.toString('hex', 0x2a0499, 0x2a049e), 'dc072c1d00', 'E085 Movie timer');
    return 'dd516de4048bc577e4cef208d5a48cd9823be6c83252df34387c07624a423f5f';
  }
  if (ten || ['1.H', '1.J', '1.K', '1.N', '1.R', '1.U', '1.X', '1.D', '1.Q'].includes(controlsVersion()))
    return 'f08fee661e860aa906a7347cb6316ca8fcfec2646c38adacce9580828242470d';
  return moved ? 'c2bdd53b4aec43ba28da0ee936f968d463fa92b2913ec0f0642e93567d226b8e'
    : 'bb266fe69898b45f2943f633f485c4f3280489d9e8cf3e80c19f5e2cd993577b';
}

function checkMenu(installed, moved, ten) {
  const base = 0x6e601420;
  for (const [at, original, jump] of [
    [0x6e733dde, 'f8ba08f1e3', 'dca2923300'],
    [0x6e734370, '83cd5a0c0000', 'dc408d3300cb'],
    [0x6ebc88c3, '08dd5c2fcaff0004', 'dc1d48eaffcbcbcb'],
    [0x6e85e1d8, '830042041f', 'dc282e2100'],
    [0x6e85e22a, 'f1e682004204', 'dc262e2100cb'],
    [0x6e8fa6b6, 'fac99201c4cb', 'dcea691700cb'],
    [0x6f0cb6bb, '5c085d0cdda85afdff0004', 'dc455b9affcbcbcbcbcbcb'],
    [0x6f0cb71c, 'cd2a00b010', 'dcb45b9aff'],
    [0x6f0cb723, 'cd7500b010', 'dcbd5b9aff'],
    [0x6f0cb731, 'cdb9000004', 'dcbf5b9aff'],
    [0x6efe8cb7, 'fcdc90173560', 'dc498aa8ffcb'],
  ]) {
    const bytes = main.toString('hex', at - base, at - base + original.length / 2);
    assert.equal(bytes, installed ? jump : original, `E085 menu hook ${at.toString(16)}`);
  }
  checkMenuLayout(installed, moved);
  if (!installed) return;
  for (const [start, end, digest] of [
    [0x6ea71000, 0x6ea7172a, ten ? 'a309b8dc6b01c75f4fcaf909de6dadd42c4505d5e89e421b214e30bb4e16c0ce'
      : moved && !controlsVersion() ? '022fd6549998a8d63377af4a72aea4b90de6a9a3f5830994a4edf48bcfeba4a6'
      : 'bae304ba5bf0dce743b341c60e0f9e099bd0ec75833574ceb3576d53a2dd3e5d'],
    [0x6ea75100, 0x6ea761c0, menuTableDigest(ten, moved)],
  ]) {
    const data = main.subarray(start - base, end - base);
    assert.equal(createHash('sha256').update(data).digest('hex'), digest, 'E085 menu code or tables');
  }
}

function checkPositionedOverlay(native) {
  const base = 0x6e601420;
  assert.equal(main.toString('hex', 0x6e89d232 - base, 0x6e89d249 - base),
    'fc82ae5f6060dd352edaff800888dd0069d8ff00008001', 'MOV timer publication');
  if (native) {
    assert.equal(main.toString('hex', 0x28f26d, 0x28f273), 'dc93691e00cb', 'E085 OSD commit');
    assert.deepEqual(main.subarray(0x473c10, 0x473c1c), Buffer.alloc(12), 'E085 OSD state');
    for (const [pc, size, digest] of [
      [0x6ea6cd80, 640 + 3993, '9d62b68866cde25352adb940150c9a1ead8c136e10d6f9b0376635c53a869c24'],
      [0x6ea74700, 2256, 'bd2dc8c533a8d8fa73c3d4643eefa599e9e65a55efa8dd29be7ce4e1d279059d'],
      [0x6ea7c800, 5604, 'f028e9d9439f1d0b2e70d9a34059e9220ff22963ca71ec7cb92bae72f59121fe'],
      [0x6ea77020, 1663, '08e5805391fc8031588d373c9f9a4ddea04b6b64178569b7fd938b9eeb95e18f'],
    ]) assert.equal(createHash('sha256').update(main.subarray(pc - base, pc - base + size)).digest('hex'),
      digest, `E085 OSD code or glyphs ${pc.toString(16)}`);
    return;
  }
  const linked = main.subarray(0x6ea6cd80 - base, 0x6ea6d000 - base + 4044);
  assert.equal(createHash('sha256').update(linked).digest('hex'),
    '15fdd8b825c4dd997ad8ddc50187ddb7d8828cdc671d1aadc29a305cec765077', 'E085 positioned overlay and figures');
}

function checkOverlay(installed, meter, menu, marks, combined, ten) {
  const store = main.toString('hex', 0x28f0a3, 0x28f0a9);
  assert.equal(store, installed ? 'dc51cb1d00cb' : 'fc814000909a', 'E085 overlay store');
  const prepare = main.toString('hex', 0x46bbe3, 0x46bbea);
  const native = ten && prepare === 'ddd00100000000';
  const positioned = native || (ten && prepare === 'ddc30200000000');
  const bankedCount = positioned || (ten && prepare === 'dd930200000000');
  const smooth = bankedCount || ['1.D', '1.Q'].includes(controlsVersion());
  assert.equal(main.toString('hex', 0x28f09e, 0x28f0a3),
    smooth ? 'dca2d91d00' : '70a000c819', 'E085 native frame input');
  assert.equal(main.toString('hex', 0xa12051, 0xa12058),
    smooth ? 'dd8fa9a5fff028' : 'dd7ffdfcfff028', 'E085 shooting target draw');
  if (!installed) return;
  if (bankedCount) checkSelector();
  if (positioned) {
    checkPositionedOverlay(native);
    assert.deepEqual(main.subarray(0x473be0, 0x473be0 + 44), Buffer.alloc(44), 'E085 overlay state');
    return;
  }
  checkEarlierOverlay(meter, menu, marks, combined, ten, bankedCount, smooth);
}

function checkEarlierOverlay(meter, menu, marks, combined, ten, bankedCount, smooth) {
  const [length, size, digest] = bankedCount
    ? [4030, 44, '9faf220e12aaf38caa1cf27f2899a8500e3d49f7d148ce1d7149ccca0a7bc006']
    : ten
    ? [3092, 40, 'e9afa1ac61880b35fce7d94087263dee49a347003319621683dc617f4dbf70f0']
    : combined
    ? [3088, 40, '8b9d387aca1a2cbae1b17d06480bce7fed9d4f88b01bb20385c8f7d4e1d6211b']
    : controlsVersion() === '1.Q'
    ? [4049, 44, '6e9ffed95472ce3b4045cf974405a32413cd3da538f2c9127bb99422c752b0a9']
    : smooth
    ? [3998, 44, 'efbeaa5243d11a11ed5cf99a88895d373212171a6fba05834ed45d2ef988b5f9']
    : controlsVersion() === '1.X'
    ? [3372, 40, '37eeaba83c446a54c9593be0867dd662f0ba2526cb5c0064943847f63bdaaf24']
    : ['1.N', '1.R', '1.U'].includes(controlsVersion())
    ? [3016, 40, '27ce977e9b99841a6362eb2404996b6ea0e7dfa898d8acd1d328a858612210ae']
    : controlsVersion() === '1.K'
    ? [2988, 40, '3b51651a742a3e37964fc6b567d6a49d4f3a30afa53ae8e542aab7fbf74268e1']
    : controlsVersion() === '1.J'
    ? [3040, 40, 'fa1bb66e4cd81ba95ed56b90eb1e7720598a40e9f2d51348f503da7befa5fb45']
    : controlsVersion() === '1.H'
    ? [3020, 40, '6b05f6e1fd1e666f9945c26a84cdcebfc17fc887d7665a86360b567c9410733e']
    : marks
    ? [3016, 40, '4355a7b29532bea9fcd40b590f5c42e438eb744801825cea80e6b32d6f2b6a69']
    : menu ? [2410, 32, 'e69e6ed32ef0862e6bec3d3960495c62244dd3cc0cd3b3f3c4549b212bc34acf']
    : meter ? [1776, 12, '37fc8ae05db890e88442014b8ed78d0d84ec2b8450d7d4afc5368a0aa30a79f0']
      : [1182, 8, '9d2dd76aa5745c9782243f6212e98cc4876b9cb8116c1d078f5a4a3f17c9e7b3'];
  const code = main.subarray(0x46bbe0, 0x46bbe0 + length);
  assert.equal(createHash('sha256').update(code).digest('hex'), digest, 'E085 overlay code');
  assert.deepEqual(main.subarray(0x473be0, 0x473be0 + size), Buffer.alloc(size), 'E085 overlay state');
}

function bankDigest(ten) {
  if (!ten) return 'b4d65f2497477a0b416a715ab0aac41b6e1c0c5acb4c5a3665d52aa9d1d0372f';
  // The archived 49-byte worker branches to exit instead of the retry
  // loop. Pin the entire bank in either case, including the unused tail.
  if (dbgRead(0x6ea7461d, 1)[0] === 9) return '9ed5c04e19c9a99d28b7806cfd3d5c837b9b92e2452ca6be773621964870be89';
  if (dbgRead(0x6ea73816, 1)[0] === 0xdc) return 'e2f2e5dc1ed02d87f4deb42b8abaa2e7604012a3ec6bc7f28863fa1e49469036';
  return dbgRead(0x6ea73c0b, 1)[0] === 0xdf
    ? 'eff2c89dde9810535d4a0e77a58f4eeb9d17c74bf7742d685ff68306b6ca4a2e'
    : '918fac441e6381cc53c57ffa82eed5fc52f378c2cbfc19c466a5cf5c76d150c0';
}

function checkBank(ten) {
  for (const [pc, bytes] of [
    [0x6e70a0b3, 'dd4da536000008'], [0x6e794786, ten ? 'ddb8f32d000004' : 'dd72f32d000004'],
    [0x6e89b153, ten ? 'dc2e8a1d00cb' : 'dce8891d00cb'],
    [0x6e8d9927, 'ddb99fe7ff0004'],
  ]) {
    assert.equal(Buffer.from(dbgRead(pc, bytes.length / 2)).toString('hex'), bytes, `E085 bank site ${pc.toString(16)}`);
  }
  for (const [pc, size, digest] of [
    [0x6ea71900, 0x2e00, bankDigest(ten)],
    [0x6ea77000, 14, '355bc552c61e5728df3339ba19b5eac1966e12e9bb54784b9af4a69c2d6eea71'],
    [0x6e87a700, 115, ten ? '95842d660e8f2302849f18cdf8d7b597faded27c46968e7bb0473c0e7ebf69cf'
      : '243ed2576984d69339d4a0141f98dc253b1c6fddf5f550e78e1e42e8b9bdfcd8'],
    ...(ten ? [
      [0x6ea6ca00, 510, '6bf063c7ea8d2182c190104969e694ca25a831f9aceb1723fcf8f9c7fd362dd1'],
      [0x6ea6e000, 8968, '212e1887d69b6d141bd43222d127c6a6ad8a7b42b8aeb0595c5a4f4deb4050a1'],
    ] : []),
    [0x6e87a840, 94, '777304b887d90b221281b1f26135217491d43ff8ec4332685f1d2ea833e01b25'],
  ]) {
    assert.equal(createHash('sha256').update(dbgRead(pc, size)).digest('hex'), digest, `E085 bank code ${pc.toString(16)}`);
  }
  if (ten) assert.ok(Buffer.from(dbgRead(0x6ea76200, 2944)).equals(Buffer.alloc(2944)), 'extra look rows');
}

function checkSelector() {
  assert.equal(Buffer.from(dbgRead(0x6f0703ef, 6)).toString('hex'), 'dc11c99fffcb', 'selector entry');
  assert.equal(createHash('sha256').update(dbgRead(0x6ea6cd00, 51)).digest('hex'),
    '30d32fb099d239362c17ee7fb59de5591c3066c7cc678b8327626388cda10c83', 'selector transition');
}

function checkNoReader() {
  const body = controlsVersion();
  if (['1.J', '1.K', '1.N', '1.R', '1.U', '1.X', '1.D', '1.Q'].includes(body)) checkSelector();
  for (const [at, bytes] of [
    [0x6e70a0b3, 'dd6574f1ff0008'], [0x6e89b153, 'fccc00000008'], [0x6e794786, 'ddcf3314000004'],
    [0x6ea78810, '000000'],
  ]) assert.equal(Buffer.from(dbgRead(at, bytes.length / 2)).toString('hex'), bytes, `${body} site ${at.toString(16)}`);
  assert.ok(!main.includes('C:\\LOOKS\\'), `${body} contains a LUT path`);
  for (const [at, size, digest] of [
    [0x6ea6ca00, 510, body !== '1.G' ? '6bf063c7ea8d2182c190104969e694ca25a831f9aceb1723fcf8f9c7fd362dd1'
      : '82e8c7319a961c36d5fcf778fa5e14a1f445ee77a5c2d1531ece9dd7e4e43102'],
    [0x6ea71900, 0x2e00, 'f80cde511df9c8e429a09ebd12811dc23d6981bb6c1e07b8833f5f33c6833034'],
    [0x6ea77000, 0x800, '1d5b8b10905aad33a6ffc148657d2200fb75327a211e67a4e2a34a24ab4b3d63'],
    [0x6ea6e000, 8968, '212e1887d69b6d141bd43222d127c6a6ad8a7b42b8aeb0595c5a4f4deb4050a1'],
    [0x6e87a700, 115, '5833a3e1112bcc3b987ae3e415d6fb9433687c9b10ebd785807558d78a8792de'],
    [0x6e87a840, 94, '777304b887d90b221281b1f26135217491d43ff8ec4332685f1d2ea833e01b25'],
  ]) assert.equal(createHash('sha256').update(dbgRead(at, size)).digest('hex'), digest, `${body} code ${at.toString(16)}`);
  console.log(`PASS E085: BODY ${body} built-ins only, MOV resume and corrected SCP badges`);
}

function checkLoader(installed, settings, overlay, combined, ten) {
  const call = main.toString('hex', 0x299b47, 0x299b50);
  const entry = overlay ? 'dc99201d00cbcbcbcb' : 'dc99c01d00cbcbcbcb';
  assert.equal(call, installed ? entry : '004208fca4705e6060', 'E085 loader entry');
  if (!installed) return;
  if (combined) return checkBank(ten);
  if (controlsVersion()) return checkNoReader();
  const code = main.subarray(0x475be0, 0x475be0 + (settings ? 1530 : 1474));
  const expected = settings ? '81786af45be225afbe180a3e3ad601da3cb408e37a65c9cf70d36d1b53f29767'
    : '1fd7b2c33367cebec42bbaf084f1b57a47423ea022e76fd61041e0135da0e8fe';
  assert.equal(createHash('sha256').update(code).digest('hex'), expected, 'E085 loader code');
  for (const [offset, n] of [[0x476fe0, 1028], [0x4773f0, 3], [0x4774e0, 264]]) {
    assert.ok(main.subarray(offset, offset + n).equals(Buffer.alloc(n)), 'E085 loader initial data');
  }
}

function checkStockExposure() {
  // MIN SHUTTER moves a native setting. Keep both the still-AE limit
  // calculation and the two program records exercised by auto-iso.test.
  for (const [offset, size, digest] of [
    [0x2729e6, 0x800, 'cf234c7285937764b4013d379a8633e17d4cfcb5e87a2f6b9893e9106f44839b'],
    [0x3c11a4, 84, '1a098e487f88c8e26abcd1ea5a677cc237a61c3539e27befc5802cdd4680e773'],
  ]) {
    const bytes = main.subarray(offset, offset + size);
    assert.equal(createHash('sha256').update(bytes).digest('hex'), digest, 'E085 stock exposure');
  }
}

function checkFacePriority(combined) {
  const frame = main.subarray(0x46b7e0, 0x46b7e0 + 135);
  if (combined) {
    assert.equal(createHash('sha256').update(frame).digest('hex'),
      'e5e6492e6bf7bd86659cf75907318da10ab0c889c8d0de26d776b22d983952ac', 'E085 Face Priority frame task');
  }
  for (const [offset, stock, replacement] of [
    [0x187313, 'a000c81d72', 'dccd442e00'],
    [0x187219, 'dd3287eaffc00c', 'ddc7220f00c00c'],
    [0x18723d, 'dd0e87eaffc00c', 'dda3220f00c00c'],
    [0x2cc41b, 'cdc502f058f1d1', 'dd0ed1faff8008'],
    [0x2cc662, 'cd7e00f058f1d8f1d1', 'ddc7cefaff8008cbcb'],
    [0x886f68, '74b8c06e', '23a9876e'],
    [0x8873fd, '4f', '39'],
  ]) {
    assert.equal(main.toString('hex', offset, offset + stock.length / 2), combined ? replacement : stock,
      `E085 Face Priority hook ${offset.toString(16)}`);
  }
  const stub = main.subarray(0x2794e0, 0x2794e0 + 122);
  assert.equal(createHash('sha256').update(stub).digest('hex'), combined
    ? 'd1ed268108922086aded3871d78e13af55693b327627d4948187f093594001ca'
    : 'c593b0fbba0e3135da92c2524e84539b4e068940f0f9f6fb41c97e3f31802dca', 'E085 Face Priority code');
}

function checkFilmHooks() {
  const marker = main.toString('utf16le', 0x47dbe0, 0x47dbea);
  const combined = marker === '2.7\0\0';
  const ten = main.includes('C:\\LOOKS\\ART10.LUT\0');
  if (ten) assert.ok(combined, 'ten-slot reader requires BODY 2.7');
  const controls = combined || !!controlsVersion();
  if (controls) checkStockExposure();
  checkFacePriority(controls);
  const marks = controls || marker === '%X.Z\0';
  const menu = marks || marker === '%X.B\0';
  const meter = menu || marker === '%X.M\0';
  const overlay = meter || marker === '%X.O\0';
  checkOverlay(overlay, meter, menu, marks, combined, ten);
  checkMenu(menu, controls, ten);
  const settings = overlay || marker === '%X.T\0';
  const loader = settings || marker === '%X.S\0';
  checkLoader(loader, settings, overlay, combined, ten);
  checkLookParams({ enter, until, ctx, stack }, settings, combined, ten);
  const vignette = loader || marker === '%X.V\0';
  checkVignette({ enter, until, ctx, out, stack }, vignette, combined, ten);
  const colour = vignette || marker === '%X.C\0';
  const looks = colour || marker === '%X.L\0';
  assert.equal(main.toString('hex', 0x2a0958, 0x2a095f), colour ? 'dd88d61d000000' : 'ddb9adeaff0000', 'live blend call');
  assert.equal(main.toString('hex', 0x2dd5f7, 0x2dd5fe), colour ? 'dd090a1a000000' : 'dd1ae1e6ff0000', 'still blend call');
  return { looks, colour, vignette };
}

function checkE085Art(verifyLooks) {
  const { looks, colour, vignette } = checkFilmHooks();
  const cases = [
    [69, 78, 0, 0x6e948a64], [70, 79, 0, 0x6e948c64],
    [71, 80, 4, 0x6e948e64], [72, 81, 6, 0x6e949064],
    [73, 82, 0, 0x6e949264], [74, 83, 0, looks ? 0x6ea7f200 : 0x6e945e64],
    [85, 87, 8, 0x6e949864],
  ];
  const label = main.toString('utf16le', 0x8feda0, 0x8fedac).split('\0')[0];
  const films = label === '%X.10', portra = looks || films || label === '%X.8' || label === '%X.9';
  const expected = lookDigests(films, portra, looks), mismatches = [];
  if (looks) {
    checkGrainy();
    checkStockDrive();
  }
  assert.deepEqual([...dbgRead(0x6ea15360, 10)], [70, 69, 71, 72, 74, 73, 86, 85, 91, 96], 'ART mode order');
  for (const [i, [still, live, slot, curve]] of cases.entries()) {
    for (const mode of [still, live]) {
      const selected = luminance(mode);
      assert.equal(selected, curve, `look curve ${mode}`);
      const y = createHash('sha256').update(dbgRead(selected, 512)).digest('hex');
      if (y !== expected.curves[i]) mismatches.push(`Y ${mode}`);
      const tones = createHash('sha256');
      for (let column = 0; column < 8; column++) checkE085Tone(mode, column, slot, tones);
      if (tones.digest('hex') !== expected.tones[slot]) mismatches.push(`RGB ${mode}`);
      checkE085Colour(mode, i, films, portra, looks);
    }
  }
  // Rebuilding an archived image still runs the selector gate. Report any
  // content discrepancy separately; the film regression requires an exact match.
  const strict = looks || verifyLooks;
  if (strict) {
    assert.deepEqual(mismatches, [], 'E085 film table mismatches');
    checkOtherCurves(cases);
    checkProcessing(colour);
    if (vignette) console.log('PASS E085: still and preview vignette maps, slot overrides and ART bracketing');
  }
  if (mismatches.length) console.error(`E085 film table mismatches: ${mismatches.join(', ')}`);
  return strict;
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
if (code === '085') checkPreload(main);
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
  addRegion({ base: 0x605e0000, size: 0x10000, kind: K_RAM, off: DRAM_OFF + 0x1320000, name: 'display' });
  checkLiveWindow({ enter, until, ctx, out }, code, false);
  checkReviewArea({ enter, until, ctx, out, stack, done }, code, false);
  console.log('PASS E108: 19 ART pages, 2 chroma selections, 2 peaking dispatches');
  console.log('PASS E108: live windows, both immediate review scalers and mode override');
} else {
  checkSettings(p);
  if (code === '085') {
    const choices = ld16(0x6ea170ac);
    assert.ok(choices === 5 || choices === 9, 'E085 aspect count');
    checkLiveWindow({ enter, until, ctx, out }, code, choices === 9);
    const combined = main.toString('utf16le', 0x47dbe0, 0x47dbea) === '2.7\0\0';
    if (combined) addRegion({ base: 0xae601420, size: main.length, kind: K_RAM, off: DRAM_OFF, name: 'uncached MAIN' });
    if (combined || controlsVersion()) assert.equal(choices, 9, 'combined aspect count');
    checkReviewArea({ enter, until, ctx, out, stack, done }, code, choices === 9, combined || !!controlsVersion());
    const strict = checkE085Art(process.argv.includes('--verify-looks'));
    checkE085Exif(p, process.argv.indexOf('--exif-example'));
    console.log('PASS E085: live windows, both immediate review scalers, multi-exposure review and overrides');
    console.log('PASS E085: 14 ART curve selections, 112 RGB tone selections, 14 saturation pairs and 14 six-axis dispatches');
    if (strict) console.log('PASS E085: selected Y and RGB table contents, 375 stock Y selections outside the film slots');
  } else checkExif(p);
  console.log(`PASS E${code}: 3 menu setting lookups, EXIF ImageDescription`);
}
