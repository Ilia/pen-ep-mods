import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { checkAspectHooks, checkExtendedBody } from './aspect-hooks.mjs';
import { frameMeter, labelStyle, liveControls, smoothMeter } from './film-text.mjs';

test('E085: the extended BODY label and installed serializer must agree', () => {
  const overlayCode = suffix => {
    const name = suffix.startsWith('ten') ? suffix : `controls-${suffix}`;
    const spec = JSON.parse(readFileSync(new URL(`../../builds/e-p3-v27-${name}.json`, import.meta.url)));
    return Buffer.from(spec.ops.find(op => op.block === 0 && Number(op.offset) === 0x46bbe0).new, 'hex');
  };
  const revisions = { H: overlayCode('live'), J: overlayCode('display'), K: overlayCode('zebra'), N: overlayCode('steady') };
  revisions.R = revisions.N;
  revisions.U = revisions.N;
  revisions.X = overlayCode('frame');
  revisions.D = overlayCode('smooth');
  revisions.Q = overlayCode('count');
  revisions.ten = overlayCode('ten');
  revisions.latest = overlayCode('ten-count');
  revisions.position = overlayCode('ten-position');
  revisions.native = overlayCode('ten-native');
  for (const image of [...'WLCVSTOMBZGHJKNRUXDQ', '2.7', 'ten', 'latest', 'position', 'native']) checkRevision(image);

  function checkRevision(image) {
    const bankedCount = ['latest', 'position', 'native'].includes(image);
    const version = image === 'ten' || bankedCount ? '2.7' : image;
    const linked = revisions[image] ?? revisions.H;
    const combined = ['2.7', 'G', 'H', 'J', 'K', 'N', 'R', 'U', 'X', 'D', 'Q'].includes(version);
    const label = combined ? 'Z' : version;
    const entry = combined || label === 'W' ? '430c2c4949' : 'dca32bfaff';
    const output = Buffer.from(combined ? 'dcf926faffcb' : '5c0cf16f5b10', 'hex');
    const bytes = Buffer.from(entry, 'hex');
    const blend = Buffer.from('CVSTOMBZ'.includes(label) ? 'dd88d61d000000' : 'ddb9adeaff0000', 'hex');
    const site = Buffer.from('VSTOMBZ'.includes(label) ? 'dc15b62e00cb' : 'f1e8fa50eb3c', 'hex');
    const overlay = 'OMBZ'.includes(label);
    const wait = Buffer.from(overlay ? 'dc99201d00cbcbcbcb'
      : 'ST'.includes(label) ? 'dc99c01d00cbcbcbcb' : '004208fca4705e6060', 'hex');
    const store = Buffer.from(overlay ? 'dc51cb1d00cb' : 'fc814000909a', 'hex');
    const prepare = revisions[image] ? linked.subarray(3, 10)
      : Buffer.from({ O: 'ddd60000000000', M: 'dd470100000000', B: 'dd030200000000', Z: 'dd030200000000' }[label] ?? '', 'hex');
    const prologue = Buffer.from({ B: 'cff0f8fecc', G: 'cff0f8febc', Z: 'cff0f8febc', '2.7': 'cff0f8feb4' }[image] ?? '', 'hex');
    const shot = Buffer.from('TOMBZ'.includes(label) ? 'dc2c3b2e00cbcbcbcb' : '900026633af16af052', 'hex');
    const live = Buffer.from('TOMBZ'.includes(label) ? 'dc5cb01d00cbcb' : 'f852509053f178', 'hex');
    const marker = Buffer.from(version === '2.7' ? '2.7\0\0' : `%X.${version}\0`, 'utf16le');
    const smooth = version === 'D' || version === 'Q' || bankedCount;
    const bracket = Buffer.from(smooth ? 'dd8fa9a5fff028' : 'dd7ffdfcfff028', 'hex');
    const frameInput = Buffer.from(smooth ? 'dca2d91d00' : '70a000c819', 'hex');
    const e = {
      r32: a => a === 0x6e9e36d4 && ['R', 'U', 'X'].includes(version) ? 0x6e8a194b
        : a === 0x6e9e36e8 && ['U', 'X'].includes(version) ? 0x6e8a194b
        : a === 0x6f058326 ? 0x6ea7f000 : combined && a === 0x6ee88388 ? 0x6e87a923 : 0,
      rd: (a, n) => new Map([[0x6ea7f000, marker], [0x6e8d7b5d, bytes], [0x6e8d8007, output],
        [0x6e8a1d78, blend], [0x6e79402b, site], [0x6e89af67, wait],
        [0x6e793cd4, shot], [0x6e89c7f0, live], [0x6e8904c3, store], [0x6ea6d003, prepare],
        [0x6f013471, bracket], [0x6e8904be, frameInput], [0x6ea6d000, linked], [0x6ea6d206, prologue]]).get(a).subarray(0, n),
    };
    checkExtendedBody(e);
    assert.equal(liveControls(e), !!revisions[image]);
    assert.equal(frameMeter(e), version === 'X' || smooth);
    assert.equal(smoothMeter(e), smooth);
    assert.equal(labelStyle(e), image === 'native' ? 'native' : style(version, bankedCount));
    if (smooth) {
      bracket[1] ^= 1;
      assert.throws(() => checkExtendedBody(e), /MF bracket call/);
      bracket[1] ^= 1;
      frameInput[1] ^= 1;
      assert.throws(() => checkExtendedBody(e), /MF layer branch/);
      frameInput[1] ^= 1;
    }
    if (revisions[image]) checkLinked(e, linked, marker, image, bankedCount, version);
    rejectChanges(e, [bytes, output, marker, prepare, prologue]);
  }

  function style(version, bankedCount) {
    if (version === 'Q' || bankedCount) return 'count';
    return ['X', 'D'].includes(version) ? 'outlined' : 'boxed';
  }

  function checkLinked(e, linked, marker, image, bankedCount, version) {
    for (const at of [0x20e, linked.length - 1]) {
      linked[at] ^= 1;
      assert.throws(() => checkExtendedBody(e), /overlay/);
      linked[at] ^= 1;
    }
    marker.write(bankedCount ? '%X.Q\0' : image === 'ten' ? '%X.H\0' : '%X.G\0', 'utf16le');
    assert.throws(() => checkExtendedBody(e), /film BODY marker/);
    marker.write(version === '2.7' ? '2.7\0\0' : `%X.${version}\0`, 'utf16le');
  }

  function rejectChanges(e, fields) {
    for (const field of fields) {
      for (let i = 0; i < field.length; i++) {
        field[i] ^= 1;
        assert.throws(() => checkExtendedBody(e), { code: 'ERR_ASSERTION' });
        field[i] ^= 1;
      }
    }
    assert.throws(() => checkExtendedBody({ ...e, r32: () => 0x6ef001c0 }), { code: 'ERR_ASSERTION' });
  }
});

test('E085: an incomplete aspect window cannot fall back to the five-cell replay', () => {
  const sites = [
    [0x6f0b7357, 'f1e2001da1', 'dca9759cff'],
    [0x6f0b35cf, '5f142309f043', 'dca1b39cffcb'],
    [0x6f0c0eba, '5f102309f043', 'dcd6da9bffcb'],
    [0x6effbbe9, '5804a001c815', 'dcc72ea8ffcb'],
    [0x6f0468a0, 'a002c822a004', 'dc4082a3ffcb'],
    [0x6ea7e3e2, '5c0cfcd8a7', 'dc5e060000'],
  ];
  const memory = new Map();
  const e = { rd: (pc, n) => memory.get(pc).subarray(0, n) };
  for (const version of [1, 2]) {
    for (const row of sites) memory.set(row[0], Buffer.from(row[version], 'hex'));
    assert.equal(checkAspectHooks(e), version === 2);
    for (const [pc] of sites) {
      const bytes = memory.get(pc);
      for (let i = 0; i < bytes.length; i++) {
        bytes[i] ^= 1;
        assert.throws(() => checkAspectHooks(e), /aspect hook/);
        bytes[i] ^= 1;
      }
    }
  }
});
