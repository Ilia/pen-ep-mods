// Local positive and negative controls. Requires stock blocks from tools/oe.py unpack.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { checkFilmText, filmBody } from './e085/film-text.mjs';

const driver = fileURLToPath(new URL('./check_pen.mjs', import.meta.url));
function check(code, input, pass, args = []) {
  const result = spawnSync(process.execPath, [driver, code, ...args], { input, timeout: 20000, encoding: 'utf8' });
  assert.ifError(result.error);
  if (pass) {
    assert.equal(result.status, 0, result.stderr);
    assert.match(result.stdout, new RegExp(`PASS E${code}:`));
  } else {
    assert.equal(result.status, 1);
    assert.match(result.stderr, /AssertionError/);
    assert.doesNotMatch(result.stdout, /PASS/);
  }
  return result;
}

// Change one real guest input at a time, in memory only.
for (const [code, version, base, changes] of [
  ['070', '1302', 0x6f181420, [0x6f40e774 + 175 * 4, 0x6f40e774 + 401 * 4, 0x6f40e774 + 431 * 4, 0x6f5dee78]],
  ['085', '1600', 0x6e601420, [0x6e9b2b60 + 169 * 4, 0x6e9b2b60 + 392 * 4, 0x6e9b2b60 + 425 * 4, 0x6e9f7900,
    0x6e7656ff + 2, 0x6e7632a7 + 1, 0x6e7632ab + 1, 0x6e7632fd + 2, 0x6e967854 + 31,
    0x6e950d39, 0x6e950d4b, 0x6e967bf0, 0x6e967c30, 0x6e967e54, 0x6ea15362]],
  ['108', '1800', 0x7e101020, [0x7edf7bdc + 6, 0x7e22a023, 0x7e22a067, 0x7e796d64, 0x7e796d72]],
  ['126', '1100', 0x7d971020, [0x7e10aff3, 0x7e0919f2, 0x7e0919f1, 0x7e10b02e,
    ...[0x42, 0x89, 0x1b7, 0x327bcc + 270 * 4, 0x5e1650 + 44 * 4, 0x19fa10 + 10, 0x5ec39c + 6*4,
      0x8c8187, 0x901474, 0x4c42dd].map(offset => 0x7d971020 + offset)]],
]) {
  test(`E${code}: stock passes; altered guest data or dispatch fails`, () => {
    const main = readFileSync(new URL(`../build/OLY_E_${code}_${version}_0000_0000/b0.bin`, import.meta.url));
    check(code, main, true);
    if (code === '085') {
      const redirected = Buffer.from(main);
      const tone = 0x6e9677d4 - base;
      redirected.writeUInt32LE(main.readUInt32LE(tone + 4), tone);
      check(code, redirected, false);
    }
    for (const address of changes) {
      const damaged = Buffer.from(main);
      damaged[address - base] ^= 1;
      check(code, damaged, false);
    }
  });
}

test('E085: film contents distinguish misplaced 1.10 curves from corrected slots', () => {
  const stock = readFileSync(new URL('../build/OLY_E_085_1600_0000_0000/b0.bin', import.meta.url));
  const strict = ['--verify-looks'];
  assert.match(check('085', stock, true, strict).stdout, /table contents/);
  const main = Buffer.from(stock);
  const spec = JSON.parse(readFileSync(new URL('../builds/e-p3-no-ibis-films-v110.json', import.meta.url)));
  for (const op of spec.ops) if (op.block === 0) Buffer.from(op.new, 'hex').copy(main, Number(op.offset));
  const mismatch = /Y 71.*Y 80.*Y 73.*Y 82/s;
  assert.match(check('085', main, true).stderr, mismatch);
  assert.match(check('085', main, false, strict).stderr, mismatch);
  // Move the misplaced Pin Hole edit to Pale & Light in RAM only.
  const pale = 0x6e948e64 - 0x6e601420, pin = pale + 1024;
  main.copy(main, pale, pin, pin + 512);
  stock.copy(main, pin, pin, pin + 512);
  check('085', main, true, strict);
  main[0x6e944d30 - 0x6e601420 + 511] ^= 1;
  assert.match(check('085', main, false, strict).stderr, /RGB 85.*RGB 87/s);
});

function filmBlocks(build = 'films') {
  const blocks = [0, 1].map(i => readFileSync(new URL(`../build/OLY_E_085_1600_0000_0000/b${i}.bin`, import.meta.url)));
  const candidate = blocks.map(b => Buffer.from(b));
  const suffix = build ? `-${build}` : '';
  const spec = JSON.parse(readFileSync(new URL(`../builds/e-p3-v27${suffix}.json`, import.meta.url)));
  for (const { block, offset, new: hex, parts } of spec.ops) {
    const data = hex ? Buffer.from(hex, 'hex') : Buffer.concat(parts.map(p => p.hex ? Buffer.from(p.hex, 'hex')
      : blocks[block].subarray(Number(p.copy), Number(p.copy) + p.length)));
    data.copy(candidate[block], Number(offset));
  }
  return candidate;
}

test('E085: the film replay cannot skip English by damaging the BODY pointer', () => {
  for (const version of 'ZBMOTSVCLE') {
    const address = version === 'E' ? 0x6ef001c0 : 0x6ea7f000;
    const bytes = Buffer.from(`%X.${version}\0`, 'utf16le');
    const blend = Buffer.from('CVSTOMBZ'.includes(version) ? 'dd88d61d000000' : 'ddb9adeaff0000', 'hex');
    const site = Buffer.from('VSTOMBZ'.includes(version) ? 'dc15b62e00cb' : 'f1e8fa50eb3c', 'hex');
    const overlay = 'OMBZ'.includes(version);
    const wait = Buffer.from(overlay ? 'dc99201d00cbcbcbcb'
      : 'ST'.includes(version) ? 'dc99c01d00cbcbcbcb' : '004208fca4705e6060', 'hex');
    const store = Buffer.from(overlay ? 'dc51cb1d00cb' : 'fc814000909a', 'hex');
    const shot = Buffer.from('TOMBZ'.includes(version) ? 'dc2c3b2e00cbcbcbcb' : '900026633af16af052', 'hex');
    const live = Buffer.from('TOMBZ'.includes(version) ? 'dc5cb01d00cbcb' : 'f852509053f178', 'hex');
    const fields = new Map([[address, bytes], [0x6e8a1d78, blend], [0x6e79402b, site], [0x6e89af67, wait],
      [0x6e793cd4, shot], [0x6e89c7f0, live], [0x6e8904c3, store]]);
    const e = {
      r32: a => a === 0x6f058326 ? address : 0,
      rd: (at, n) => fields.get(at)?.subarray(0, n) ?? Buffer.alloc(n),
    };
    if (overlay) {
      const entry = Buffer.from({ O: 'ddd60000000000', M: 'dd470100000000', B: 'dd030200000000', Z: 'dd030200000000' }[version], 'hex');
      fields.set(0x6ea6d003, entry);
      if ('BZ'.includes(version)) {
        const prologue = Buffer.from(version === 'B' ? 'cff0f8fecc' : 'cff0f8febc', 'hex');
        fields.set(0x6ea6d206, prologue);
        prologue[4] ^= 0x70;
        assert.throws(() => filmBody(e), /film BODY marker/);
        prologue[4] ^= 0x70;
      }
      for (let i = 0; i < entry.length; i++) {
        entry[i] ^= 1;
        assert.throws(() => filmBody(e), /overlay prepare call/);
        entry[i] ^= 1;
      }
      fields.set(0x6e793cd4, Buffer.from('900026633af16af052', 'hex'));
      fields.set(0x6e89c7f0, Buffer.from('f852509053f178', 'hex'));
      assert.throws(() => filmBody(e), /overlay requires parameter hooks/);
      fields.set(0x6e793cd4, shot);
      fields.set(0x6e89c7f0, live);
    }
    assert.equal(filmBody(e), version);
    const combined = { ...e, r32: a => a === 0x6ee88388 ? 0x6e87a923 : e.r32(a) };
    if (version === 'Z') {
      assert.throws(() => filmBody(combined), /overlay prepare prologue/);
      fields.set(0x6ea6d206, Buffer.from('cff0f8feb4', 'hex'));
    }
    assert.throws(() => filmBody(combined), /BODY/);
    fields.set(address, Buffer.from('2.7\0\0', 'utf16le'));
    if (version === 'Z') assert.equal(filmBody(combined), 'Z');
    else assert.throws(() => filmBody(combined), /combined BODY requires shooting aids/);
    if (version === 'Z') fields.set(0x6ea6d206, Buffer.from('cff0f8febc', 'hex'));
    assert.throws(() => filmBody(e), /film BODY marker/);
    fields.set(address, bytes);
    for (let i = 0; i < store.length; i++) {
      store[i] ^= 1;
      assert.throws(() => filmBody(e), /overlay store/);
      store[i] ^= 1;
    }
    for (const field of [shot, live]) {
      for (let i = 0; i < field.length; i++) {
        field[i] ^= 1;
        assert.throws(() => filmBody(e), /parameter store/);
        field[i] ^= 1;
      }
    }
    for (let i = 0; i < wait.length; i++) {
      wait[i] ^= 1;
      assert.throws(() => filmBody(e), /loader entry|overlay store/);
      wait[i] ^= 1;
    }
    for (let i = 0; i < site.length; i++) {
      site[i] ^= 1;
      assert.throws(() => filmBody(e), /vignette hook/);
      site[i] ^= 1;
    }
    const other = version === 'E' ? 0x6ea7f000 : 0x6ef001c0;
    assert.throws(() => filmBody({ ...e, r32: () => other }), /film BODY marker/);
    for (const target of [0x6f188808, 0]) {
      // Even a copy of the right marker at a foreign address must fail.
      assert.throws(() => filmBody({ r32: () => target, rd: () => bytes }), /film BODY pointer/);
    }
    for (let i = 0; i < blend.length; i++) {
      blend[i] ^= 1;
      assert.throws(() => filmBody(e), /live blend call/);
      blend[i] ^= 1;
    }
    for (let i = 0; i < bytes.length; i++) {
      bytes[i] ^= 1;
      assert.throws(() => filmBody(e), /film BODY marker/);
      bytes[i] ^= 1;
    }
  }
});

test('E085: all ten English ART names and their icon variants must come from the directory', () => {
  const [, text] = filmBlocks();
  checkFilmText(text);
  for (const id of [60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 582, 583, 597, 598, 599, 600, 601, 602, 603, 650]) {
    const pointer = 0x59cd54 + id * 4;
    const start = text.readUInt32LE(pointer) - 0xaff7d000 + 0x58f3e0;
    for (const at of [start, pointer, pointer + 1, pointer + 2, pointer + 3]) {
      text[at] ^= 1;
      assert.throws(() => checkFilmText(text), new RegExp(`English (pointer|text) ${id}\\b`));
      text[at] ^= 1;
    }
  }
});

test('E085: BODY 1.L forces film content checks without the optional strict flag', () => {
  const [main] = filmBlocks();
  const { stdout } = check('085', main, true);
  assert.match(stdout, /28 full TIFF comparisons with the installed name hook/);
  assert.match(stdout, /375 stock Y selections/);
  const changes = [
    ...[0x6e8fa4ea, 0x6ea0bf0c, 0x6e9fd3a0, 0x6e9ffc0a, 0x6ea0010e, 0x6ea00487,
      0x6ea0c490, 0x6ea0c3b8, 0x6ea159d4, 0x6ea0e2cc, 0x6ea0ea18, 0x6ea1793a].map(at => [at, /stock Drive/]),
    [0x6e765724, /Grainy 74:3/], [0x6e765732, /Grainy 74:0/], [0x6e76573d, /look curve 74/],
    [0x6e945e64, /shared luminance/], [0x6e946064, /shared luminance/], [0x6e94a864, /shared luminance/],
    [0x6e7656e6, /stock luminance/], [0x6e946264, /stock luminance/], [0x6e7656e9, /Y pointer 8/],
    [0x6e93cf30, /RGB 71.*RGB 80/s], [0x6e93d330, /RGB 72.*RGB 81/s],
    [0x6e949864, /Y 85.*Y 87/s], [0x6ea7f200, /Y 74.*Y 83/s],
  ];
  for (let i = 0; i < 5; i++) {
    changes.push([0x6e948a64 + i * 512, new RegExp(`Y ${69+i}.*Y ${78+i}`, 's')],
      [0x6e950bc2 + 24*i, /wheel/], [0x6e950bce + 24*i, /wheel/],
      [0x6e950d30 + 4*i, /gain pair/], [0x6e950d32 + 4*i, /gain pair/]);
  }
  for (const [address, reason] of changes) {
    const broken = Buffer.from(main);
    broken[address - 0x6e601420] ^= 1;
    assert.match(check('085', broken, false).stderr, reason, address.toString(16));
  }
});

test('E085: BODY 1.C scopes colour and blur to the intended slots in both paths', () => {
  const [main] = filmBlocks('colour');
  const result = check('085', main, true);
  assert.match(result.stdout, /156 WB, 768 matrix and 512 blend cases, CMIO shot record, 768 Soft Focus dispatches/);
  assert.match(result.stdout, /28 full TIFF comparisons/);
  assert.match(result.stdout, /375 stock Y selections/);
  const changes = [
    [0x6ea7f006, /live blend call/], [0x6e8a1d79, /live blend call/], [0x6e8dea18, /still blend call/],
    [0x6ea7f407, /blend live/], [0x6ea7f40b, /blend live/], [0x6ea7f40f, /blend live/],
    [0x6ea7f415, /blend live|blend still/], [0x6ea7f427, /blend still/], [0x6ea7f42a, /blend still/],
    [0x6e8e118a, /Soft Focus dispatch/], [0x6e8e1192, /Soft Focus dispatch/], [0x6e8de8ea, /Soft Focus job/],
    [0x6e76407e, /matrix pointer/], [0x6e764089, /matrix pointer/],
    // Keep halfword source addresses aligned so the guest copies the
    // wrong values rather than faulting before the record comparison.
    [0x6e75766d, /CMIO Pop Art/, 2], [0x6e757684, /CMIO duplicate/, 2], [0x6e756e39, /CMIO WB/, 2],
    [0x6ea7f200, /Y 74/],
  ];
  for (let i = 0; i < 20; i += 2) changes.push([0x6e95056c + i, /WB /]);
  for (let i = 0; i < 36; i += 2) changes.push([0x6e9506fa + i, /matrix /]);
  for (const [at, reason, mask = 1] of changes) {
    const broken = Buffer.from(main);
    broken[at - 0x6e601420] ^= mask;
    assert.match(check('085', broken, false).stderr, reason, at.toString(16));
  }
});

test('E085: BODY 1.V requires both vignette calls, shot hooks, tables and stock fallback', () => {
  const [main] = filmBlocks('vignette');
  assert.match(check('085', main, true).stdout, /still and preview vignette maps, six overrides and ART bracketing/);
  for (const at of [0x6ea7f006, 0x6e79402c, 0x6eb5badb, 0x6e8e2dbf, 0x6e8e61e5, 0x6e8ded24, 0x6e8dee44,
    0x6ea7f600, 0x6ea7f728, 0x6ea7fa3f, 0x6e93bba4]) {
    const broken = Buffer.from(main);
    broken[at - 0x6e601420] ^= 1;
    assert.match(check('085', broken, false).stderr, /vignette/, at.toString(16));
  }
});

test('E085: BODY 1.S requires the installed loader, empty state and all previous film edits', () => {
  const [main] = filmBlocks('sd');
  const { stdout } = check('085', main, true);
  assert.match(stdout, /still and preview vignette maps/);
  assert.match(stdout, /768 Soft Focus dispatches/);
  for (const at of [0x47dbe6, 0x299b48, 0x475be0, 0x475be0 + 1473, 0x476fe0, 0x4773f0, 0x4773f2, 0x4775e7]) {
    const broken = Buffer.from(main);
    broken[at] ^= 1;
    assert.match(check('085', broken, false).stderr, /E085 loader/);
  }
});

test('E085: BODY 1.T requires both parameter stores and per-slot defaults', () => {
  const [main] = filmBlocks('params');
  assert.match(check('085', main, true).stdout, /596 live and still parameter stores/);
  for (const at of [0x1928b4, 0x29b3d0, 0x4763e0, 0x47647b, 0x4775f0, 0x477607]) {
    const broken = Buffer.from(main);
    broken[at] ^= 1;
    assert.match(check('085', broken, false).stderr, /parameter (site|hooks|defaults)/);
  }
});

test('E085: BODY 1.O requires both overlay jumps, the linked image and clean state', () => {
  const [main] = filmBlocks('overlay');
  assert.match(check('085', main, true).stdout, /596 live and still parameter stores/);
  for (const at of [0x299b47, 0x28f0a3, 0x28f0a8, 0x46bbe0, 0x46bbe0 + 1181, 0x473be0, 0x473be7]) {
    const broken = Buffer.from(main);
    broken[at] ^= 1;
    assert.match(check('085', broken, false).stderr, /E085 (loader entry|overlay (store|code|state))/);
  }
});

test('E085: BODY 1.M requires the complete focus meter and reset state', () => {
  const [main] = filmBlocks('meter');
  assert.match(check('085', main, true).stdout, /596 live and still parameter stores/);
  for (const at of [0x47dbe6, 0x46bbe4, 0x46bbe0 + 1775, 0x473be8, 0x473beb]) {
    const broken = Buffer.from(main);
    broken[at] ^= 1;
    assert.match(check('085', broken, false).stderr, /E085 overlay (store|code|state)/);
  }
  main.write('%X.O\0', 0x47dbe0, 'utf16le');
  assert.match(check('085', main, false).stderr, /E085 overlay code/);
});

test('E085: BODY 1.B requires all menu and battery hooks and clean state', () => {
  const [main] = filmBlocks('menu');
  assert.match(check('085', main, true).stdout, /596 live and still parameter stores/);
  for (const at of [0x6e733dde, 0x6e734375, 0x6ebc88ca, 0x6e85e1d8, 0x6e85e22a, 0x6e8fa6b6,
    0x6f0cb6bb, 0x6f0cb71c, 0x6f0cb723, 0x6f0cb731, 0x6efe8cb7, 0x6ea71000, 0x6ea71729,
    0x6ea75100, 0x6ea761bf, 0x6ea6d000 + 2409, 0x6ea7501f, 0x6f0dfaf6, 0x6f0dfbb4,
    0x6f1dd368, 0x6f1e8c30, 0x6eaf990e, 0x6f0df21b, 0x6f0df441, 0x6f0df4fd]) {
    const broken = Buffer.from(main);
    broken[at - 0x6e601420] ^= 1;
    assert.match(check('085', broken, false).stderr, /E085 (menu|overlay)/);
  }
  const [meter] = filmBlocks('meter');
  const site = 0x6e733dde - 0x6e601420;
  main.copy(meter, site, site, site + 5);
  assert.match(check('085', meter, false).stderr, /E085 menu hook/);
});

test('E085: BODY 1.Z requires the marks pass, menu and extended clean state', () => {
  const [main] = filmBlocks('sa');
  assert.match(check('085', main, true).stdout, /596 live and still parameter stores/);
  for (const at of [0x6e85e1d8, 0x6ea6d206, 0x6ea6d000 + 3015, 0x6ea75020, 0x6ea75027]) {
    const broken = Buffer.from(main);
    broken[at - 0x6e601420] ^= 1;
    assert.match(check('085', broken, false).stderr, /E085 (menu hook|overlay (code|state))/);
  }
  main.write('%X.B\0', 0x47dbe0, 'utf16le');
  assert.match(check('085', main, false).stderr, /E085 overlay code/);
});

test('E085: native label checks reject missing code, glyphs, stale ownership and a lost timer edit', () => {
  const [main] = filmBlocks('ten-native');
  assert.match(check('085', main, true).stdout, /652 live and still parameter stores/);
  for (const address of [0x6e89068d, 0x6e890692, 0x6ea6cd80, 0x6ea6d204, 0x6ea74700, 0x6ea74fcf,
    0x6ea75030, 0x6ea7503b, 0x6ea77020, 0x6ea775a9, 0x6ea7769e, 0x6ea7c800, 0x6ea7dde3, 0x6e89d232]) {
    const broken = Buffer.from(main);
    broken[address - 0x6e601420] ^= 1;
    assert.match(check('085', broken, false).stderr, /E085 OSD|MOV timer publication/);
  }
});

test('E085: reader status requires the complete menu, sender and Movie timer', () => {
  const [main] = filmBlocks('ten-retest');
  assert.match(check('085', main, true).stdout, /652 live and still parameter stores/);
  const [previous] = filmBlocks('ten-scan');
  assert.match(check('085', previous, true).stdout, /652 live and still parameter stores/);
  for (const [address, reason] of [[0x6e78998a, /first request/], [0x6e8a18bd, /Movie timer/],
    [0x6ea760ea, /menu code or tables/], [0x6ea744c0, /bank code/], [0x6ea7464f, /bank code/]]) {
    const broken = Buffer.from(main);
    broken[address - 0x6e601420] ^= 1;
    assert.match(check('085', broken, false).stderr, reason);
  }
  const help = 0x6ea760c0 - 0x6e601420;
  previous.copy(main, help, help, help + 64);
  assert.match(check('085', main, false).stderr, /menu code or tables/);
});

test('E085: both review scalers must use the new ratios independently of playback', () => {
  const [main] = filmBlocks('');
  const base = 0x6e601420;
  const stock = readFileSync(new URL('../build/OLY_E_085_1600_0000_0000/b0.bin', import.meta.url));
  assert.match(check('085', main, true).stdout, /both immediate review scalers/);
  for (const [table, field, path] of [[0x6e9e1e78, 4, 'dimensions'], [0x6e9e1e78, 8, 'primary'],
    [0x6e9e1fa0, 8, 'secondary']]) {
    const damaged = Buffer.from(main);
    const at = table - base + 6 * 10 + field;
    damaged.writeUInt16LE(stock.readUInt16LE(at), at);
    assert.match(check('085', damaged, false).stderr, new RegExp(`live window 7 ${path}`));
  }
  for (const [table, path] of [[0x6eea695c, 'primary'], [0x6eea6984, 'secondary'], [0x6eea6934, 'multi']]) {
    for (const id of [6, 7, 8]) {
      // A single old branch recreates the E-PL8 failure: the live mask,
      // playback limits and dimensions saved in the file are all correct.
      const at = table - base + 4 * id;
      const damaged = Buffer.from(main);
      damaged.writeUInt32LE(stock.readUInt32LE(at), at);
      assert.match(check('085', damaged, false).stderr, new RegExp(`immediate review ${id} ${path}`));
      if (id !== 6) {
        const stub = main.readUInt32LE(at) - base;
        const rounded = Buffer.from(main);
        rounded.writeUInt16LE(id === 7 ? 240 : 272, stub + 4);
        assert.match(check('085', rounded, false).stderr, new RegExp(`immediate review ${id} ${path}`));
      }
    }
  }
});

test('E108: the two review paths preserve the five selectable stock aspects', () => {
  const main = readFileSync(new URL('../build/OLY_E_108_1800_0000_0000/b0.bin', import.meta.url));
  assert.match(check('108', main, true).stdout, /both immediate review scalers/);
  for (const [table, field, path] of [[0x7e4f1ae0, 2, 'dimensions'], [0x7e4f1ae0, 6, 'primary'],
    [0x7e4f1be2, 6, 'secondary']]) {
    const damaged = Buffer.from(main);
    damaged[table - 0x7e101020 + 8 * 10 + field] ^= 1;
    assert.match(check('108', damaged, false).stderr, new RegExp(`live window 9 ${path}`));
  }
  for (const [table, path] of [[0x7e93b2e8, 'primary'], [0x7e93b310, 'secondary']]) {
    const at = table - 0x7e101020;
    const damaged = Buffer.from(main);
    damaged.writeUInt32LE(main.readUInt32LE(at + 4), at + 9 * 4);
    assert.match(check('108', damaged, false).stderr, new RegExp(`immediate review 9 ${path}`));
  }
});

test('E085: BODY 2.7 requires Face Priority, moved MIN SHUTTER and the full marks pass', () => {
  const [main] = filmBlocks('');
  const { stdout } = check('085', main, true);
  assert.match(stdout, /596 live and still parameter stores/);
  assert.match(stdout, /32 custom description controls/);
  assert.match(stdout, /36 prepared JPEG and RAW metadata comparisons/);
  assert.match(stdout, /18 brackets and 72 RAW Data Edit selections/);
  for (const at of [0x6e873e59, 0x6e8740e9, 0x6e8742c2, 0x6e874583, 0x6e9c25c4, 0x6e9c25ee]) {
    const broken = Buffer.from(main);
    broken[at - 0x6e601420] ^= 1;
    assert.match(check('085', broken, false).stderr, /E085 stock exposure/);
  }
  for (const at of [0x6e788639, 0x6e78865d, 0x6ee88388, 0x6ee8881d, 0x6e87a900, 0x6e87a948,
    0x6e788733, 0x6e788737, 0x6ea6cc00, 0x6ea6cc86,
    0x6e87a949, 0x6e87a979, 0x6e8cd83b, 0x6e8cd841, 0x6e8cda82, 0x6e8cda8a,
    0x6eaf9910, 0x6eaf9912, 0x6ea75100 + 48 * 16, 0x6ea75700 + 48 * 8, 0x6ea6d000 + 3087, 0x6ea75027]) {
    const broken = Buffer.from(main);
    broken[at - 0x6e601420] ^= 1;
    assert.match(check('085', broken, false).stderr, /E085 (menu|Face Priority|overlay)/);
  }
  const [previous] = filmBlocks('sa');
  // Restore the older review dimensions as well, to isolate the face guard.
  previous.copy(main, 0x47cca0, 0x47cca0, 0x47ccff);
  main.write('%X.Z\0', 0x47dbe0, 'utf16le');
  assert.match(check('085', main, false).stderr, /E085 Face Priority/);
});

test('E085: BODY 2.7 rejects an absent or unguarded name hook and damaged templates', () => {
  const [main] = filmBlocks('');
  const [previous] = filmBlocks('sa');
  for (const [at, bytes, reason] of [
    [0x2d673d, Buffer.from('dca32bfaff', 'hex'), /combined EXIF prologue/],
    [0x2d6be7, Buffer.from('5c0cf16f5b10', 'hex'), /missing combined EXIF hook/],
    [0x2792e0, previous.subarray(0x2792e0, 0x279360), /E085 bank code/],
    [0x279400, Buffer.from('X'), /E085 description template/],
    [0x27941f, Buffer.from([1]), /E085 description template/],
    [0x279420, Buffer.from([0]), /E085 bank code/],
    [0x6e70a0b3 - 0x6e601420, Buffer.alloc(7), /E085 bank site/],
    [0x6e794786 - 0x6e601420, Buffer.alloc(7), /E085 bank site/],
    [0x6e89b153 - 0x6e601420, Buffer.alloc(6), /E085 bank site/],
    [0x6ea71900 - 0x6e601420, Buffer.alloc(4), /E085 bank code/],
    [0x6ea74608 - 0x6e601420, Buffer.from([1]), /E085 bank code/],
    [0x6e9f9f72 - 0x6e601420, Buffer.from('X'), /E085 stock template/],
    [0x6e8dd092 - 0x6e601420, Buffer.from([3]), /ART constructor 100/],
    [0x6e8e2cbe - 0x6e601420, Buffer.alloc(3, 0xcb), /ART reset 100/],
    [0x6e8e2d01 - 0x6e601420, Buffer.alloc(5, 0xcb), /ART output 100/],
    [0x6e8e262a - 0x6e601420, Buffer.from([1]), /output type/],
    [0x6e8e2695 - 0x6e601420, Buffer.from([0x56]), /output ISP mode/],
    [0x6e8d7b82 - 0x6e601420, Buffer.from([0x53]), /TIFF output signature/],
    // Both formats use these descriptors, so the pinned JPEG fails first.
    [0x6e9f8a3c - 0x6e601420, Buffer.from([0x48]), /stock TIFF baseline/],
    [0x6e9f8a78 - 0x6e601420, Buffer.from([0xd6]), /stock TIFF baseline/],
    // Redirect only the RAW directory entries to neighbouring descriptors.
    [0x6e9f9964 - 0x6e601420, Buffer.from([0x30]), /tag 2020/],
    [0x6e9f9a94 - 0x6e601420, Buffer.from([0x40]), /tag 529/],
    [0x6e9f9aa8 - 0x6e601420, Buffer.from([0x7c]), /tag 52f/],
    // Change a RAW-only tag outside the two ART fields.
    [0x6e9f8764 - 0x6e601420, Buffer.from([0x34]), /stock prepared output baseline/],
  ]) {
    const broken = Buffer.from(main);
    bytes.copy(broken, at);
    const result = spawnSync(process.execPath, [driver, '085'], { input: broken, timeout: 20000, encoding: 'utf8' });
    assert.ifError(result.error);
    assert.equal(result.status, 1);
    assert.match(result.stderr, reason);
  }
});

const exifStub = process.env.E085_EXIF_STUB;
if (exifStub) test('E085: EXIF example changes only the selected CPU 0 descriptions', t => {
  const stock = readFileSync(new URL('../build/OLY_E_085_1600_0000_0000/b0.bin', import.meta.url));
  assert.match(check('085', stock, true, ['--exif-example', exifStub]).stdout, /28 full TIFF comparisons/);
  const dir = mkdtempSync(join(tmpdir(), 'ep3-exif-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const file = join(dir, 'stub.bin');
  for (const [offset, error] of [[0x08, /core guard/], [0x0d, /Picture Mode getter/],
    [0x4b, /core 0, mode 102/], [0x80, /core 0, mode 100/], [0xa0, /core 0, mode 102/],
    [0xf0, /core 0, mode 107/], [0x110, /core 0, mode 109/]]) {
    const stub = readFileSync(exifStub);
    stub[offset] ^= 1;
    writeFileSync(file, stub);
    assert.match(check('085', stock, false, ['--exif-example', file]).stderr, error);
  }
});

test('E085: the installed EXIF hook must use the seven intended slots and leave other modes alone', () => {
  const main = readFileSync(new URL('../build/OLY_E_085_1600_0000_0000/b0.bin', import.meta.url));
  const spec = JSON.parse(readFileSync(new URL('../builds/e-p3-v27-exif.json', import.meta.url)));
  for (const op of spec.ops) Buffer.from(op.new, 'hex').copy(main, Number(op.offset));
  assert.match(check('085', main, true).stdout, /28 full TIFF comparisons with the installed name hook/);
  assert.match(check('085', main, false, ['--exif-example', 'missing']).stderr, /cannot overlay/);
  for (const [at, reason] of [[0x6e9f7918 - 0x6e601420, /stock TIFF baseline/],
    [0x2d673e, /hook destination/], [0x2792e8, /core guard/],
    [0x2792ed, /Picture Mode getter/], [0x27932b, /core 0, mode 100/],
    ...Array.from({ length: 10 }, (_, i) => [0x279360 + 16 * i, new RegExp(`core 0, mode ${100 + i}`)])]) {
    const broken = Buffer.from(main);
    broken[at] ^= 1;
    assert.match(check('085', broken, false).stderr, reason);
  }
});

test('unknown profiles and incomplete images are refused', () => {
  check('999', Buffer.alloc(16), false);
  check('085', Buffer.alloc(16), false);
  check('126', Buffer.alloc(16), false);
});

test('E126 stock container reaches the SRAM copy and returns the reference settings and sizes', () => {
  const result = spawnSync(process.execPath, [driver,'126','--stock','--json'], {
    encoding:'utf8', timeout:20000,
  });
  assert.equal(result.status, 0, result.stderr);
  const data = JSON.parse(result.stdout);
  assert.equal(data.hash, '14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd');
  assert.equal(data.reset.stop, 0x7d9712a3);
  assert.equal(data.reset.instructions, 10192);
  assert.equal(data.reset.applicationStarted, false);
  assert.deepEqual(data.peaking, [{op:1,colour:1,mask:18},{op:2,colour:0,mask:2}]);
  assert.equal(data.defaults[270], 1);
  assert.deepEqual(data.crops[4].sizes[0], [4320,3456]);
  assert.deepEqual(data.crops[8].window, [252,288,3,4,98,0]);
  assert.equal(data.framing.length,9);
  assert.ok(data.framing.every(row=>row.matches));
  assert.deepEqual(data.framing[2],{id:3,width:320,height:180,left:0,top:30,matches:true});
  assert.deepEqual(data.framing[4],{id:5,width:300,height:240,left:10,top:0,matches:true});
  assert.equal(data.tones[0][3], 1763);
  assert.equal(data.exif[2].count, 24);
});

test('E126 framing rejects stale dimensions and off-centre rectangles independently of menu sizes',()=>{
  const main=readFileSync(new URL('../build/OLY_E_126_1100_0000_0000/b0.bin',import.meta.url));
  for(const [id,values] of [[6,[278,240,21,0]],[7,[288,236,16,2]],[8,[320,228,1,6]],[3,[320,180,0,31]]]) {
    const input=Buffer.from(main);
    values.forEach((v,i)=>input.writeUInt16LE(v,0x5ec3c4+10*id+2+2*i));
    const result=spawnSync(process.execPath,[driver,'126','--check-framing'],{input,encoding:'utf8',timeout:20000});
    assert.equal(result.status,1);
    assert.match(result.stderr,new RegExp(`framing mismatch: .*"id":${id},`));
  }
});

const updater = version => new URL(`../build/e-pl8-v27-crops-display-${version}/card/DCOLYMP/E1269999.BIN`, import.meta.url);
test('E126 immediate review fits both areas and preserves the mode override', {
  skip: !existsSync(updater(3)) || !existsSync(updater(4)),
}, async () => {
  const { readBin } = await import('../third_party/om-emu/emu/host/boot.mjs');
  const { MODELS } = await import('../third_party/om-emu/emu/src/fw/models.mjs');
  MODELS.E126 = {rom_len:0x11fffc0};
  const [before, after] = [3,4].map(version => {
    const input = readBin(fileURLToPath(updater(version)), 'E126').rom;
    const result = spawnSync(process.execPath, [driver,'126','--json','--check-framing'],
      {input, encoding:'utf8', timeout:20000});
    assert.equal(result.status, 0, result.stderr);
    return JSON.parse(result.stdout).review;
  });
  assert.deepEqual(before[7].full, [576,480]);
  assert.deepEqual(before[7].secondary, [576,480]);
  assert.deepEqual(before[7].display, [576,436]);
  const sizes = [[640,436,480],[640,436,480],[640,387,426],[640,327,360],[480,436,480],
    [600,436,480],[640,290,320],[640,214,236],[640,249,274],[360,436,480],[640,436,480],[640,436,480]];
  for (const [i,[width,h,full]] of sizes.entries()) {
    const id = i === 11 ? 255 : i;
    assert.deepEqual(after[i], {id, display:[width,h], full:[width,full],
      secondary:[width,full], override:[640,436]});
    if (![6,7,8].includes(id)) assert.deepEqual(after[i], before[i]);
  }
});
