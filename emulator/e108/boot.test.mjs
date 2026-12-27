import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { checkInitialisation, checkRun, checkStartup, openLab, stock } from './boot.mjs';
import { attachFrames } from './frames.mjs';
import { checkPreload } from './preload.mjs';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { readBin } from '../../third_party/om-emu/emu/host/boot.mjs';

function run(e, maxLabMs = 2000) {
  return e.run({ maxLabMs, maxInsns: 2e9, maxMs: 120000, clock() {
    const { user, system } = process.cpuUsage();
    return (user + system) / 1000;
  } });
}

test('E108: stock reset copies MAIN, starts both kernels and delivers media events', () => {
  assert.equal(createHash('sha256').update(readFileSync(stock)).digest('hex'),
    'cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd');
  const lab = openLab();
  const stop = run(lab.e);
  checkStartup(lab, stop);
  assert.equal(lab.e.bcLog.filter(cmd => cmd === '5').length, 1);
  assert.equal(lab.e.r8(0x60545a1d), 1, 'body controller start acknowledged');
  assert.equal(lab.e.r8(0x7ef4c63f), 0, 'unused MAIN tail was preloaded');
  for (const [index, transfer] of lab.uploads.entries()) {
    const damaged = structuredClone(lab.uploads);
    damaged[index][2] = (transfer[2] ^ 1) >>> 0;
    assert.throws(() => checkStartup({ ...lab, uploads: damaged }, stop), assert.AssertionError);
  }
});

test('E108: no candidate changes before the first guest flash transfer', () => {
  const { fw } = openLab();
  const rom = Buffer.from(fw.rom);
  rom[0xefe0] ^= 1;
  checkPreload(rom);
  for (const offset of [0, 0x7400, 0xefdf]) {
    rom[offset] ^= 1;
    assert.throws(() => checkPreload(rom), /unverified E108 reset preload/);
    rom[offset] ^= 1;
  }
});

test('E108: command 5 alone delivers the extra controller callback, before completion', () => {
  const { e, cpu } = openLab();
  const request = 0x60039880, posts = [];
  e.post = (...args) => posts.push([...args, e.r8(request + 14)]);
  e.ret = status => assert.equal(status, 0);
  cpu.R[4] = request;
  for (const [command, aux, done, expected] of [
    [5, 0x7e2064eb, 0x7e206c58, [0x7e2064eb, 0x7e206c58]],
    [5, 0, 0x7e206c58, [0x7e206c58]],
    [0x23, 0x23, 0x7e202c43, [0x7e202c43]],
    [0x105, 0x7e2064eb, 0, []],
  ]) {
    e.w16(request + 12, command);
    e.w8(request + 14, 0xb8);
    e.w8(request + 15, 0x51);
    e.w32(request + 8, aux);
    e.w32(request, done);
    e.hooks.get(0x7e202ff9).fn();
    const status = command === 5 ? 0 : 0xb8;
    assert.deepEqual(posts.splice(0), expected.map(pc => [pc, request, 0, pc === done ? status : 0xb8]));
    assert.deepEqual([e.r16(request + 12), e.r8(request + 14), e.r8(request + 15)], [command, status, 0x51]);
  }
  assert.deepEqual(e.bcLog, ['5', '5', '23', '105']);
});

test('E108: sensor and reference ADC inputs select normal startup or the native heat warning', () => {
  for (const [temperature, reference, hot] of [[560, 512, false], [512, 512, true], [560, 536, true]]) {
    const lab = openLab({ temperature, reference });
    const { e, cpu } = lab, samples = [], states = [], warnings = [], commands = [];
    const { R, SP } = cpu;
    setProbes([0x7e14c143, 0x7ea03458, 0x7ea03c68, 0x7e3548cc], pc => {
      if (pc === 0x7e14c143) samples.push([R[3], R[2], ...[4, 6, 8].map(n => e.r16(R[SP] + n))]);
      if (pc === 0x7ea03458) states.push(R[0]);
      if (pc === 0x7ea03c68) warnings.push(e.r32(0x606e48f0));
      if (pc === 0x7e3548cc && (R[0] & 65535) === 113) commands.push(e.r32(e.r32(R[SP] + 24) + 8));
    });
    try {
      const stop = run(e);
      if (hot) {
        checkInitialisation(lab, stop);
        assert.throws(() => checkStartup(lab, stop), /thermal state/);
      } else checkStartup(lab, stop);
    } finally {
      setProbes([], null);
    }
    assert.deepEqual(samples, [[temperature, reference, 24, 27, 37]]);
    assert.equal(e.r16(0x6043f4a0), hot ? 4 : 0);
    assert.deepEqual([...new Set(states)], [hot ? 3 : 1]);
    assert.deepEqual(warnings, hot ? [6] : []);
    assert.deepEqual(commands, hot ? [] : [0]);
    if (hot) {
      const plane = e.store.get(0x9a90004c);
      assert.equal(plane, 0xbdf57600);
      assert.equal(createHash('sha256').update(e.rd(plane, 896 * 480)).digest('hex').slice(0, 12), 'a99c6b1dc41a');
    }
  }
});

test('E108: held OK with no update exits recovery without a firmware write', () => {
  const { e, copies } = openLab({ recovery: true });
  checkRun(e, run(e));
  assert.equal(copies.length, 4);
  assert.match(e.console, /\[usr\]firmup[\s\S]*mount_ok[\s\S]*ld_img_st 00000E0C[\s\S]*exit[\s\S]*Usr4/);
  assert.doesNotMatch(e.console, /Binary file Hakken|DeSecramble|TYPE_FIRMUP_WRITE/);
  assert.ok(e.card.reads > 0);
  assert.equal(e.card.unknown.size, 0);
  assert.ok(e.flashWrites.every(([a, bytes]) => a + bytes.length <= 0x402c0000));
});

test('E108: native battery warning and a stream without a lens reply both fail startup', () => {
  for (const battery of [512, 745]) {
    const lab = openLab({ battery, fast: true });
    const { e, cpu } = lab, inputs = [], levels = [], streams = [];
    if (battery === 512) e.pins.set(0x22, 1);
    const frames = attachFrames(lab);
    assert.equal(e.hooks.has(0x7e1422f5), false);
    setProbes([0x7e1422f5, 0x7e141dc7, 0x7e26692a], pc => {
      if (pc === 0x7e1422f5) inputs.push(cpu.R[0]);
      if (pc === 0x7e141dc7) levels.push(cpu.R[0]);
      if (pc === 0x7e26692a) streams.push(e.labMs());
    });
    try {
      const stop = run(e, 3500);
      checkRun(e, stop);
      assert.deepEqual([...new Set(inputs)], [battery]);
      if (battery === 512) {
        checkInitialisation(lab, stop);
        assert.deepEqual(streams, []);
        assert.equal(frames.frames, 0);
        assert.equal(e.store.get(0x9a900030), 7, 'warning OSD without video');
        assert.deepEqual(levels, [1]);
        assert.ok(e.errLog.some(line => line.includes('0x1d001009 from 7e141e55')));
        assert.throws(() => checkStartup(lab, stop), /low battery/);
      } else {
        // Fast start can already deliver video while waiting for the lens.
        assert.equal(streams.length, 1);
        assert.equal(frames.frames, 201);
        assert.equal(e.store.get(0x9a900030), 32, 'video without shooting OSD');
        assert.match(e.console, /Usr4/);
        assert.doesNotMatch(e.console, /:-\)/);
        assert.throws(() => checkStartup(lab, stop), /CPU0!/);
        assert.equal(e.r16(0x6043d7d6), 50);
        assert.equal(levels[0], 50);
        assert.equal(e.r32(0x60545a30), 1, 'lens still pending');
      }
    } finally {
      setProbes([], null);
    }
  }
});

function updateFromCard(file, target, damaged) {
  const update = readFileSync(target);
  if (damaged) update[update.length - 5] ^= 1;
  const { e, fw, copies } = openLab({ file, recovery: true, update });
  const next = readBin(target, 'E108');
  assert.equal(next.stock, target === stock);
  const before = fw.blocks.map(({ block, head, data }) => {
    const bytes = Buffer.concat([head, data]);
    // For the stock-to-stock control, force a visible change in each
    // block. Leave the installed firmware intact for real transitions.
    if (file === target) {
      bytes[bytes.length - 1] ^= 1;
      e.flash.write(block.load + bytes.length - 1, bytes.subarray(-1));
    }
    return bytes;
  });
  checkRun(e, run(e, 6000));
  assert.equal(copies.length, 4);
  assert.match(e.console, /\[usr\]firmup[\s\S]*mount_ok[\s\S]*read file_size = 02AC0000[\s\S]*Owariyade/);
  assert.equal(e.card.unknown.size, 0);
  if (damaged) {
    assert.match(e.console, /FIRMUP_CARD_USR_ERROR 00003211/);
    assert.doesNotMatch(e.console, /TYPE_FIRMUP_WRITE/);
    assert.ok(e.flashWrites.every(([a, bytes]) => a + bytes.length <= 0x402c0000));
  } else {
    assert.doesNotMatch(e.console, /checksum_error|Shippai/);
    assert.deepEqual(Array.from(e.console.matchAll(/TYPE_FIRMUP_WRITE_(\w+)/g), m => m[1]),
      ['FRAME', 'ARTFIL', 'OSD', 'USR', 'OK']);
  }
  assert.equal(before.length, 4);
  assert.equal(next.blocks.length, 4);
  for (const [i, { block, head, data }] of next.blocks.entries()) {
    assert.equal(block.load, fw.blocks[i].block.load);
    const expected = damaged ? before[i] : Buffer.concat([head, data]);
    assert.ok(Buffer.from(e.flash.read(block.load, expected.length)).equals(expected), `flash block ${i}`);
  }
}

test('E108: held OK checks every block before writing and restores all four from the card', () => {
  for (const damaged of [true, false]) updateFromCard(stock, stock, damaged);
});

const candidate = process.env.E108_STILLS_IMAGE;
if (candidate) test('E108: stock installs the candidate, rollback restores stock and damage prevents writes', () => {
  updateFromCard(stock, candidate, true);
  updateFromCard(stock, candidate, false);
  updateFromCard(candidate, stock, false);
});

test('E108: reject preloaded RAM and damage to the last byte of a reset transfer', () => {
  const first = openLab();
  first.e.w8(0xbe1c17ff, 1);
  assert.throws(() => run(first.e), /preloaded E108 reset bytes/);
  const last = openLab();
  const end = 0x4110a81f;
  last.e.flash.write(end, Uint8Array.of(last.e.flash.read(end, 1)[0] ^ 1));
  assert.throws(() => run(last.e), /E108 reset copy/);
  assert.equal(last.copies.length, 3);
});

test('E108: a late stop, a secondary fault or refused I/O invalidates a boot', () => {
  const state = { started: true, insns: 1, parked: null };
  const e = { m: { cores: { state: () => state, problem: () => null } }, denied: [] };
  const end = { why: 'labtime' };
  checkRun(e, end);
  assert.throws(() => checkRun(e, { why: 'fault' }), /stopped/);
  for (const fault of [{ started: false }, { insns: 0 }, { parked: 'fault' }]) {
    const cores = { ...e.m.cores, state: () => ({ ...state, ...fault }) };
    assert.throws(() => checkRun({ ...e, m: { cores } }, end), /CPU 1/);
  }
  assert.throws(() => checkRun({ ...e, denied: [['r', 0x90000000]] }, end), /refused MMIO/);
  e.m.cores.problem = () => new Error('late fault');
  assert.throws(() => checkRun(e, end), /late fault/);
});
