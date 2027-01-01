import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

export function combinedBody(e) {
  return e.r32(0x6ee88388) === 0x6e87a923;
}

export function checkNameSites(e) {
  const combined = combinedBody(e);
  const entry = Buffer.from(e.rd(0x6e8d7b5d, 5)).toString('hex');
  const output = Buffer.from(e.rd(0x6e8d8007, 6)).toString('hex');
  assert.equal(output, combined ? 'dcf926faffcb' : '5c0cf16f5b10', 'unexpected serializer output');
  if (!combined && entry === 'dca32bfaff') return true;
  assert.equal(entry, '430c2c4949', 'unexpected serializer entry');
  return combined;
}

// The EXIF-only build has stock labels. A damaged pointer on the
// combined build must not silently select that shorter replay.
export function filmBody(e) {
  const at = e.r32(0x6f058326);
  assert.ok(at === 0x6ef001c0 || at === 0x6ea7f000, 'film BODY pointer');
  const blend = Buffer.from(e.rd(0x6e8a1d78, 7)).toString('hex');
  const colour = blend === 'dd88d61d000000';
  if (!colour) assert.equal(blend, 'ddb9adeaff0000', 'unexpected live blend call');
  const site = Buffer.from(e.rd(0x6e79402b, 6)).toString('hex');
  const vignette = site === 'dc15b62e00cb';
  if (vignette) assert.ok(colour, 'vignette requires colour');
  else assert.equal(site, 'f1e8fa50eb3c', 'unexpected vignette hook');
  const wait = Buffer.from(e.rd(0x6e89af67, 9)).toString('hex');
  const overlay = wait === 'dc99201d00cbcbcbcb';
  const loader = overlay || wait === 'dc99c01d00cbcbcbcb';
  if (loader) assert.ok(vignette, 'loader requires vignette');
  else assert.equal(wait, '004208fca4705e6060', 'unexpected loader entry');
  const shot = Buffer.from(e.rd(0x6e793cd4, 9)).toString('hex');
  const settings = shot === 'dc2c3b2e00cbcbcbcb';
  if (settings) assert.ok(loader, 'parameter hooks require loader');
  else assert.equal(shot, '900026633af16af052', 'unexpected parameter store');
  assert.equal(Buffer.from(e.rd(0x6e89c7f0, 7)).toString('hex'),
    settings ? 'dc5cb01d00cbcb' : 'f852509053f178', 'live parameter store');
  assert.equal(Buffer.from(e.rd(0x6e8904c3, 6)).toString('hex'),
    overlay ? 'dc51cb1d00cb' : 'fc814000909a', 'overlay store');
  if (overlay) assert.ok(settings, 'overlay requires parameter hooks');
  const version = overlay ? overlayBody(e) : settings ? 'T' : loader ? 'S' : vignette ? 'V' : colour ? 'C' : at === 0x6ef001c0 ? 'E' : 'L';
  if (colour) assert.equal(at, 0x6ea7f000, 'film BODY marker');
  // Identify the combined installation independently of its BODY label.
  const combined = combinedBody(e);
  const marker = combined ? combinedMarker(version) : `%X.${version}\0`;
  assert.equal(Buffer.from(e.rd(at, 10)).toString('utf16le'), marker, 'film BODY marker');
  if (combined) return 'Z';
  return version;
}

function combinedMarker(version) {
  if (version === 'count') return '%X.Q\0';
  if (version === 'smooth') return '%X.D\0';
  if (version === 'frame') return '%X.X\0';
  if (version === 'bank') return '2.7\0\0';
  if (version === 'preview') return '%X.U\0';
  if (version === 'mist') return '%X.R\0';
  if (version === 'steady') return '%X.N\0';
  if (version === 'zebra') return '%X.K\0';
  if (version === 'display') return '%X.J\0';
  if (version === 'live') return '%X.H\0';
  assert.equal(version, 'Z', 'combined BODY requires shooting aids');
  return '%X.G\0';
}

// The revised controls use sentence case. Select the LCD references
// by the linked overlay, independently of the strings being tested.
const nativeCall = 'ddd00100000000';
const bankCalls = ['dd930200000000', 'ddc30200000000', nativeCall];

export function liveControls(e) {
  return ['dd070200000000', 'dd110200000000', ...bankCalls, 'dd950200000000', 'dd970200000000'].includes(Buffer.from(e.rd(0x6ea6d003, 7)).toString('hex'));
}

// Several trials have the same prepare call. Identify the linked code
// independently of the version string and any pixels under test.
function lcdRevision(e) {
  const digest = n => createHash('sha256').update(e.rd(0x6ea6d000, n)).digest('hex');
  const count = digest(4049) === '6e9ffed95472ce3b4045cf974405a32413cd3da538f2c9127bb99422c752b0a9'
    || digest(4044) === '15c8d8797ac8104070083cbda5896b20adcca1221dfb8e670f60a0990053acc1'
    || digest(4030) === '9faf220e12aaf38caa1cf27f2899a8500e3d49f7d148ce1d7149ccca0a7bc006';
  const native = digest(3993) === 'c1c4ca080cb6a539639cff6ba7239ac12095e9550013ff7a6233680f95d0809e';
  if (native || count || digest(3998) === 'efbeaa5243d11a11ed5cf99a88895d373212171a6fba05834ed45d2ef988b5f9') {
    assert.equal(Buffer.from(e.rd(0x6f013471, 7)).toString('hex'), 'dd8fa9a5fff028', 'MF bracket call');
    assert.equal(Buffer.from(e.rd(0x6e8904be, 5)).toString('hex'), 'dca2d91d00', 'MF layer branch');
    return native ? 'native' : count ? 'count' : 'smooth';
  }
  if (digest(3372) === '37eeaba83c446a54c9593be0867dd662f0ba2526cb5c0064943847f63bdaaf24') return 'frame';
  if (digest(3016) === '27ce977e9b99841a6362eb2404996b6ea0e7dfa898d8acd1d328a858612210ae') {
    if (e.r32(0x6e9e36e8) === 0x6e8a194b) return 'preview';
    return e.r32(0x6e9e36d4) === 0x6e8a194b ? 'mist' : 'steady';
  }
  if (digest(2988) === '3b51651a742a3e37964fc6b567d6a49d4f3a30afa53ae8e542aab7fbf74268e1') return 'zebra';
  return null;
}

export function lcdMarks(e) {
  return lcdRevision(e) !== null;
}

export function frameMeter(e) {
  return ['frame', 'smooth', 'count', 'native'].includes(lcdRevision(e));
}

export function smoothMeter(e) {
  return ['smooth', 'count', 'native'].includes(lcdRevision(e));
}

export function labelStyle(e) {
  const revision = lcdRevision(e);
  if (revision === 'count' || revision === 'native') return revision;
  return ['frame', 'smooth'].includes(revision) ? 'outlined' : 'boxed';
}

// The MOV and DISPLAY jumps are shared. Check the linked call to
// prepare independently of the version printed by the firmware.
function overlayBody(e) {
  const call = Buffer.from(e.rd(0x6ea6d003, 7)).toString('hex');
  if (bankCalls.includes(call)) {
    assert.equal(lcdRevision(e), call === nativeCall ? 'native' : 'count', 'banked label overlay');
    return 'bank';
  }
  if (call === 'dd110200000000' || call === 'dd950200000000' || call === 'dd970200000000') {
    const revision = lcdRevision(e);
    if (revision) return revision;
    assert.equal(createHash('sha256').update(e.rd(0x6ea6d000, 3040)).digest('hex'),
      'fa1bb66e4cd81ba95ed56b90eb1e7720598a40e9f2d51348f503da7befa5fb45', 'LCD bus overlay');
    return 'display';
  }
  if (call === 'dd070200000000') {
    const code = e.rd(0x6ea6d000, 3092);
    const bank = code[0x20e] === 0xb4;
    assert.equal(createHash('sha256').update(code.subarray(0, bank ? 3092 : 3020)).digest('hex'),
      bank ? 'e9afa1ac61880b35fce7d94087263dee49a347003319621683dc617f4dbf70f0'
        : '6b05f6e1fd1e666f9945c26a84cdcebfc17fc887d7665a86360b567c9410733e', 'live HSSC overlay');
    return bank ? 'bank' : 'live';
  }
  if (call === 'dd030200000000') {
    // B and Z enter prepare at the same address, with different stack frames.
    const entry = Buffer.from(e.rd(0x6ea6d206, 5)).toString('hex');
    if (entry === 'cff0f8febc') return 'Z';
    if (combinedBody(e) && entry === 'cff0f8feb4') return 'bank';
    assert.equal(entry, 'cff0f8fecc', 'overlay prepare prologue');
    return 'B';
  }
  if (call === 'dd470100000000') return 'M';
  assert.equal(call, 'ddd60000000000', 'overlay prepare call');
  return 'O';
}

// Follow the candidate's English text directory, including both the
// plain label and the separate resource with an ART icon prefix.
const labels = [
  [67, 597, '03F', 'LEICA M'], [68, 598, '041', 'PRO-MIST'],
  [66, 599, '042', 'ORANGE & TEAL'], [65, 600, '043', 'EVERYTHING'],
  [64, 601, '044', 'TRI-X 400'], [69, 602, '045', 'CINE 800'],
  [61, 603, '046', 'Diorama'], [60, 582, '047', 'Portra 400'],
  [63, 650, '048', 'Gentle Sepia'], [62, 583, '040', 'Dramatic Tone'],
];

export function checkFilmText(data) {
  const block = Buffer.from(data.buffer, data.byteOffset, data.byteLength);
  for (const [plain, icon, code, name] of labels) {
    for (const [id, label] of [[plain, name], [icon, `@A${code}@${name}`]]) {
      const at = block.readUInt32LE(0x59cd54 + 4 * id) - 0xaff7d000 + 0x58f3e0;
      const end = at + (label.length + 1) * 2;
      assert.ok(at >= 0x58f3e0 && at % 2 === 0 && end <= 0x59cd54, `English pointer ${id}`);
      assert.equal(block.toString('utf16le', at, end), label + '\0', `English text ${id}`);
    }
  }
}
