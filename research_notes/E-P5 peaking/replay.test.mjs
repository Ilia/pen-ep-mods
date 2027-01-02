import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { callBytes } from '../../build/lab/emulator/e085/frames.mjs';
import { checkRun, stock } from '../../build/lab/emulator/e108/boot.mjs';
import { checkLive, checkWindow, start } from '../../build/lab/emulator/e108/live.mjs';
import { press } from '../../build/lab/emulator/e108/menu.mjs';
import { attachStill } from '../../build/lab/emulator/e108/still.mjs';
import { attachRawEngine } from '../../build/lab/emulator/e108/raw-engine.mjs';
import { checkFile, rawShot } from '../../build/lab/emulator/e108/raw-capture.mjs';
import { checkRecording } from '../../build/lab/emulator/e108/recording.mjs';
import { listFat } from '../../build/lab/third_party/om-emu/emu/src/boot/e101card.mjs';
import { setProbes } from '../../build/lab/third_party/om-emu/emu/src/core/interp.mjs';
import { setWatchpoints } from '../../build/lab/third_party/om-emu/emu/src/core/mem.mjs';

const build = fileURLToPath(new URL('../../build/lab/build/', import.meta.url));
const packed = name => build + `e-p5-v27-${name}/card/DCOLYMP/E1089999.BIN`;
const reports = build + 'reports/';
const reader = (...args) => execFileSync('python3', ['-I', 'firmware/camera/pen_camera.py', ...args]);
const english = 'MENU UP RIGHT DOWN RIGHT DOWN OK MENU';
const down = n => 'DOWN '.repeat(n);
const keys = (lab, sequence) => sequence.split(' ').forEach(k => press(lab, k));
const colour = (v, fast = false) => [v, v, fast ? v : 1, 1, 0];
const change = (id, name, before, after) => ({ id, name, before, after });
const pick = (from, to, fast = false) => change(570, 'Peaking Settings', colour(from, fast), colour(to, fast));
const off = [0, 0, 0, 0, 0], on = [1, 1, 0, 0, 0];

function boot(file, flashState, fast = true) {
  const lab = start({ file, flashState, fast });
  checkLive(lab, fast);
  return lab;
}

// Same native idle-core formatter as the second-window regression.
function report({ e, cpu: { R, SP, PC, PSW } }) {
  e.onIdle = () => 'stop';
  try {
    assert.equal(e.run({ maxLabMs: 200, maxMs: 60000 }).why, 'hook:idle');
  } finally { e.onIdle = null; }
  const base = 0x30000, stack = 0x3f000, saved = R.slice();
  const ram = Buffer.from(e.rd(base, stack - base + 64));
  const pos = e.console.length, writes = e.card.writes;
  assert.equal(Buffer.from(e.rd(0x7e34ce45, 16)).toString('hex'), '8078dda0aa000080084320fcdc125a4b');
  e.hook(base + 7, 'report', () => 'stop');
  try {
    e.wr(base, callBytes(base, 0x7e34ce45, 0xf0, 64));
    R[PC] = base;
    R[SP] = stack;
    R[PSW] &= ~0x800;
    assert.equal(e.run({ maxInsns: 10e6, maxMs: 60000 }).why, 'hook:report');
    assert.equal(R[SP], stack);
    assert.equal(e.card.writes, writes);
    return e.console.slice(pos);
  } finally {
    e.unhook(base + 7);
    R.set(saved);
    e.wr(base, ram);
  }
}

function compare(before, after, expected) {
  const path = after + (before.includes('stock-') ? '.stock.expected' : '.expected');
  writeFileSync(path, JSON.stringify(expected));
  reader('check', before, after, '--expect', path);
}

function snapshot(lab, path, mode, variant, aspect) {
  const { e } = lab;
  assert.equal(e.r8(e.r32(0x603b9f2c + 8*0x308)), aspect);
  assert.deepEqual([0x6042e294, 0x6041d7df, 0x605ea1e3, 0x605ea1e5].map(a => e.r8(a)),
    [mode, variant, mode, variant]);
  writeFileSync(path + '.txt', report(lab));
  const json = reader('snapshot', 'e-p5', path + '.txt');
  writeFileSync(path + '.json', json);
  const { settings } = JSON.parse(json);
  assert.equal(Object.keys(settings).length, 821);
  return settings;
}

function checkpoint(lab, image, name, value, assist, before, expected = [], baseline = value) {
  const { e } = lab;
  assert.deepEqual([0xe34, 0xe35].map(i => e.r8(e.r32(0x603b9f2c + 8*i))), [value, assist]);
  const path = reports + image + '-' + name;
  const settings = snapshot(lab, path, 2, 0, 1);
  assert.deepEqual(settings[570], colour(value, name === 'fast'));
  if (before) compare(before, path + '.json', expected);
  if (image !== 'stock') compare(reports + 'stock-' + name + '.json', path + '.json',
    baseline === value ? [] : [pick(baseline, value, name === 'fast')]);
  return path + '.json';
}

function commit(file, lab) {
  const writer = boot(file, lab.e.flashStateDoc());
  const { flash } = writer.e.flashStateDoc();
  assert.ok(flash.length);
  return flash;
}

function settings(file, image, count) {
  const lab = boot(file);
  keys(lab, english);
  const initial = checkpoint(lab, image, 'english', 1, 0);
  const idle = checkpoint(lab, image, 'idle', 1, 0, initial);
  keys(lab, `MENU UP UP RIGHT RIGHT ${down(6)}RIGHT DOWN RIGHT DOWN MENU`);
  const cancel = checkpoint(lab, image, 'cancel-assist', 1, 0, idle);
  keys(lab, 'RIGHT DOWN OK');
  const enabled = checkpoint(lab, image, 'assist', 1, 1, cancel, [
    change(571, 'MF Assist Peaking', off, on), change(572, null, off, on)]);
  keys(lab, `MENU MENU DOWN DOWN DOWN RIGHT ${down(12)}RIGHT`);
  const moved = press(lab, 'DOWN');
  assert.notEqual(moved, press(lab, 'UP'));
  assert.equal(moved, press(lab, 'DOWN'));
  press(lab, 'MENU');
  let previous = checkpoint(lab, image, 'cancel-colour', 1, 1, enabled);
  for (let n = 1; n < 12; n++) {
    keys(lab, 'RIGHT DOWN OK');
    previous = checkpoint(lab, image, `step${n}`, n % count + 1, 1, previous,
      [pick((n-1) % count + 1, n % count + 1)], n % 2 + 1);
  }
  keys(lab, 'MENU MENU');
  const flash = commit(file, lab);
  for (const fast of [true, false]) {
    const restart = boot(file, { flash: structuredClone(flash) }, fast);
    checkpoint(restart, image, fast ? 'fast' : 'ordinary', count, 1, previous, fast ? [
      change(570, 'Peaking Settings', colour(count), colour(count, true)),
      change(571, 'MF Assist Peaking', on, [1,1,1,0,0])] : [], 2);
  }
}

function reverse(file, image, count) {
  const lab = boot(file);
  keys(lab, english);
  // The picker is unavailable with both activation routes disabled.
  keys(lab, `MENU UP UP RIGHT DOWN RIGHT RIGHT RIGHT ${down(8)}OK MENU MENU`);
  keys(lab, `DOWN DOWN RIGHT ${down(12)}`.trim());
  const labels = new Set();
  setWatchpoints([{ lo: 0x7e127400, hi: 0x7e127430, kind: 1, id: 0 }], {
    log({ addr }) { labels.add(addr); },
  });
  try {
    keys(lab, `RIGHT ${down(11)}OK`);
  } finally { setWatchpoints([], null); }
  if (image === 'edges') assert.deepEqual(labels, new Set(Array.from({ length: 12 }, (_, i) => 0x7e127400 + i*4)));
  const picked = checkpoint(lab, image, 'first-colour', count, 0, reports + image + '-assigned.json',
    [pick(1, count)], 2);
  keys(lab, `MENU UP UP UP RIGHT ${down(6)}RIGHT DOWN RIGHT DOWN OK`);
  const enabled = checkpoint(lab, image, 'then-assist', count, 1, picked, [
    change(571, 'MF Assist Peaking', off, on)], 2);
  keys(lab, 'RIGHT DOWN OK');
  const disabled = checkpoint(lab, image, 'disable', count, 0, enabled, [
    change(571, 'MF Assist Peaking', on, off)], 2);
  keys(lab, `MENU MENU DOWN DOWN DOWN RIGHT ${down(12)}RIGHT DOWN OK MENU MENU`);
  const restored = checkpoint(lab, image, 'white', 1, 0, disabled, [pick(count, 1)]);
  compare(reports + image + '-assigned.json', restored, []);
}

// Neither RGB trial should paint these words. The emulator does not draw ISP pixels.
function livePixels(e) {
  const line = 0xb5bba900, output = 0xb5e08880, last = 640*480*2 - 4;
  const neutral = 0x713f8c22;
  const samples = [0, 16, 17, 30, 31, 44, 45, 255];
  const dense = Buffer.alloc(last + 4, 255);
  let state = 'idle', frames = 0, startTime, elapsed = 0;
  return {
    irq(addr) {
      if (addr === 0x9e004424) {
        assert.equal(state, 'idle');
        assert.equal(e.store.get(0x9e004600), line);
        if (frames === 1) e.wr(line, dense);
        if (frames === 2) e.wr(line, Buffer.alloc(last + 4));
        samples.forEach((y, i) => e.w32(line + 4*i, (0xff00ff00 | (y << (i % 2 ? 16 : 0))) >>> 0));
        e.w32(line + last, 0x80ff8000);
        state = 'line';
      } else if (addr === 0x9c004024 && state === 'submitted') {
        assert.equal(e.store.get(0x9c004200), output);
        assert.equal(e.store.get(0x9c003cd0), 1280);
        for (const at of [last, 300000, ...samples.map((_, i) => i*4)]) e.w32(output + at, neutral);
        state = 'ready';
      }
    },
    step(pc) {
      if (pc === 0x7e407625) {
        assert.equal(state, 'line');
        assert.equal(e.r32(line + 16), 0xff00ff1f);
      } else if (pc === 0x7e407956) {
        assert.equal(state, 'line');
        state = 'submitted';
      } else if (pc === 0x7e407b94) {
        assert.equal(state, 'ready');
        startTime = e.labMs();
      } else if (pc === 0x7e407b9c) {
        assert.equal(state, 'ready');
        elapsed = Math.max(elapsed, e.labMs() - startTime);
        samples.forEach((_, i) => assert.equal(e.r32(output + i*4), neutral));
        assert.equal(e.r32(output + last), neutral);
        assert.equal(e.r32(line + last), 0x80ff8000);
        assert.equal(e.r32(output + 300000), neutral);
        frames++;
        state = 'idle';
      }
    },
    result() {
      assert.equal(state, 'idle');
      return { frames, elapsed };
    },
  };
}

// Stock uploads either an empty bank or the ordinary live RGB ramp,
// even when it disables gamma. Pin both from stock, before testing 2.B.
const emptyRGB = '5f70bf18a086007016e948b04aed3b82103a36bea41755b6cddfaf10ace3c6ef';
const liveRGB = 'e24e428f437bf5197c0458327ce3c91bf6efef24daa74904f5ceacbff8d788e1';

function isp(e, line, mask, tint, ramp, straight, black) {
  let rgb = [], y = [], controls = [], count = 0, enabled = false, restored = 0;
  let bases = 0;
  const identity = ramp.map((_, i) => Math.round(1023*i/255));
  const base = straight ? identity : ramp.map((_, i) =>
    Math.min(1023, Math.max(0, 4*i + (black ? 160 : -160))));
  return {
    write(addr, width, word) {
      if (addr === 0x9c000004) {
        rgb = []; y = []; controls = [];
      }
      for (const [base, table] of [[0x9c005c00, rgb], [0x9c005400, y]]) {
        if (addr >= base && addr < base + 1024) {
          assert.equal(width, 4);
          assert.equal(addr, base + 4*table.length);
          table.push(word);
        }
      }
      if (addr === 0x9c000c38 || addr === 0x9c000c84) controls.push([addr, word]);
      if (addr !== 0x9c000040 || word !== 0x01000000) return;
      const second = e.store.get(0x9c00409c) === line && e.store.get(0x9c004200) === mask;
      if (controls[0]?.[1] === 0x30000102 && controls[1]?.[1] === 0) {
        assert.equal(e.store.get(0x9c00409c), e.r32(0xa087d1b0));
        assert.deepEqual(y, base);
        assert.equal(bases++, count);
      }
      const override = controls.some(([a, v]) => a === 0x9c000c38 && v === 0x30001102);
      assert.equal(override, second && !!tint);
      if (!override && controls.length) {
        const digest = createHash('sha256').update(new Uint32Array(rgb)).digest('hex');
        assert.ok([emptyRGB, liveRGB].includes(digest), `unexpected native RGB ${digest}`);
        if (enabled) {
          assert.ok([0x30000102, 0x30001100].includes(controls[0][1]));
          if (controls[0][1] === 0x30001100) assert.equal(digest, liveRGB);
          restored++;
          enabled = false;
        }
      }
      if (!second) return;
      assert.equal(enabled, false, 'previous override carried into another line job');
      count++;
      assert.equal(bases, count);
      assert.deepEqual(controls, [[0x9c000c38, 0x30000102], [0x9c000c84, 0x808001],
        ...(tint ? [[0x9c000c84, 0], [0x9c000c38, 0x30001102]] : [])]);
      if (tint) assert.deepEqual(rgb, ramp.map(sample => sample*tint));
      assert.deepEqual(y, tint ? identity : ramp);
      enabled = !!tint;
    },
    finish(expected) {
      assert.equal(count, expected);
      assert.equal(bases, expected);
      // Fn Off can end the last frame without another core 0 RGB job.
      if (tint) assert.ok(restored >= count - 1);
    },
  };
}

// The key scan is asynchronous to the 60 Hz input. Count actual
// decisions, including those between Fn down and the Off request.
function checkCadence(straight, frames, rates, skips) {
  assert.equal(rates, frames);
  assert.ok(Math.abs(rates + skips - 42) <= 1, `${rates} processed, ${skips} skipped`);
  if (straight) assert.equal(skips, 0);
  else assert.equal(frames, 7);
}

function toggle({ e, cpu: { R } }, value, candidate) {
  const errors = new Map(e.errSeen), requests = [], video = [], curves = [];
  const black = candidate ? [2, 6, 10].includes(value) : value !== 1;
  const pixels = livePixels(e);
  const mask = 0xb58a7f00;
  const curve = [0x7e4500c0, 0x7e127800, 0x7e127c00][(value-1) >> 2] + (black ? 512 : 0);
  const shift = [0, -14, 14][(value-1) >> 2];
  const expectedTable = Array.from({ length: 256 }, (_, i) => {
    const index = Math.max(0, Math.min(255, (black ? 255-i : i) + shift));
    return e.r16(0x7e4500c0 + 2*index);
  });
  const tint = candidate && [3, 4, 7, 8, 11, 12].includes(value) ? (value % 2 ? 1 : 1025) : 0;
  const straight = candidate && !black;
  const checks = isp(e, 0xb5bba900, mask, tint, expectedTable, straight, black);
  let blends = 0, completed = 0, skips = 0, rates = 0;
  const upload = e.r8(0x7e9f5224) === 0xdc ? 0x7e127218 : 0x7e213daa;
  setProbes([0x7e70202a, 0x7e407774, 0x7e40777b, upload, 0x7e39f954, 0x7e3a325d,
    0x7e407625, 0x7e407956, 0x7e407b94, 0x7e407b9c], pc => {
    pixels.step(pc);
    if (pc === 0x7e3a325d) skips++;
    if (pc === 0x7e39f954 && e.r8(0x605e95c2) === 1) {
      assert.equal(R[2], straight ? 15 : 85);
      rates++;
    }
    if (pc === 0x7e70202a) requests.push(R[0]);
    if (pc === upload) {
      const cached = e.r32(R[6] + 1452);
      if (cached === (black ? 0x7e4502c0 : 0x7e4500c0)) {
        assert.equal(R[5], tint ? 0x7e4482c0 : curve);
      }
      if (cached === (black ? 0x7e44fac0 : 0x7e44f8c0)) {
        assert.equal(R[5], straight ? 0x7e4482c0 : cached);
      }
      curves.push(cached);
    }
    if (pc === 0x7e407774) {
      assert.equal(e.r16(R[6]), black ? 189 : 188);
      assert.equal(e.r32(R[7] + 4), mask);
      assert.equal(e.r32(R[7] + 32), black ? 0xf8000800 : 0x08000800);
      e.w32(mask, 0xc0666666);
    }
    if (pc === 0x7e40777b) {
      assert.equal(e.r32(mask), 0xc0666666);
      blends++;
    }
  });
  e.wHooks.set(0x9a900030, flags => {
    if ((flags & 0x21) === 0x21) video.push(e.store.get(0x9a900038));
  });
  e.mmioLog = (dir, addr, width, word) => {
    if (dir === 'w' && word === 1) pixels.irq(addr);
    if (dir === 'w' && addr >= 0x9c000000 && addr < 0x9c006000) checks.write(addr, width, word);
    if (dir === 'w' && addr === 0x9e004424 && word === 1) {
      assert.notEqual(requests.at(-1), 0);
      completed++;
    }
  };
  try {
    for (const request of [black ? 1 : 2, 0]) {
      e.pins.set(0x31, 0);
      e.at(e.labMs() + 100, () => e.pins.set(0x31, 1));
      checkRun(e, e.run({ maxLabMs: 700, maxInsns: 400e6, maxMs: 60000 }));
      assert.equal(requests.at(-1), request);
      assert.deepEqual(e.errSeen, errors);
      assert.ok(blends >= 2 && completed >= blends);
      assert.ok(new Set(video).size >= 2);
      video.length = 0;
    }
  } finally {
    e.wHooks.delete(0x9a900030);
    e.mmioLog = null;
    setProbes([], null);
  }
  assert.deepEqual(requests, [black ? 1 : 2, 0]);
  checks.finish(blends);
  assert.equal(curves.filter(x => x === (black ? 0x7e4502c0 : 0x7e4500c0)).length, blends);
  assert.equal(curves.filter(x => x === (black ? 0x7e44fac0 : 0x7e44f8c0)).length, blends);
  const { frames, elapsed } = pixels.result();
  assert.equal(frames, blends);
  if (tint) assert.ok(elapsed < 0.1);
  console.log({ value, blends, completed, frames, elapsed, rates, skips });
  assert.equal(completed, frames);
  checkCadence(straight, frames, rates, skips);
}

function button(file, image, count) {
  const lab = boot(file);
  keys(lab, english);
  keys(lab, `MENU UP UP RIGHT DOWN RIGHT RIGHT RIGHT ${down(8)}OK MENU MENU MENU`);
  const assigned = checkpoint(lab, image, 'assigned', 1, 0, reports + image + '-english.json', [
    change(47, null, [15132,15132,15132,15132,0], [572,572,15132,15132,0]), change(572, null, off, on)]);
  const flash = commit(file, lab);
  for (const fast of [true, false]) {
    const restored = boot(file, { flash: structuredClone(flash) }, fast);
    const path = fast ? 'fn-fast' : 'fn-ordinary';
    const before = checkpoint(restored, image, path, 1, 0, assigned);
    for (let value = 1; value <= count; value++) {
      // Isolate the consumer from the independently tested menu and persistence.
      restored.e.w8(0x6042e4cd, value);
      toggle(restored, value, image === 'edges');
    }
    restored.e.w8(0x6042e4cd, 1);
    checkpoint(restored, image, path + '-off', 1, 0, before);
  }
}

// The default lab skips the final video scaler. Supply the missing
// response byte at the service return, not a scaler or display request.
function videoPath({ e, cpu: { R, SP } }, tint, extra, straight) {
  const yc = 0xb5e08880 - extra, line = 0xb5bba900 - 2*extra, grey = 0x80408040;
  const banks = new Set(), errors = new Map(e.errSeen);
  const mask = 0xb58a7f00 - 2*extra;
  const checks = isp(e, line, mask, tint, Array.from({ length: 256 }, (_, i) =>
    e.r16((e.r8(0x6042e4cd) === 1 || tint ? 0x7e4500c0 : 0x7e4502c0) + 2*i)),
    straight, !tint && e.r8(0x6042e4cd) !== 1);
  let ready = 0, scaled = 0, submitted = 0, shown = 0, pending = 0;
  let rates = 0, skips = 0;
  setProbes([0x7e3a2a3e, 0x7e3a9e76, 0x7e3a3e7c, 0x7e407625, 0x7e407b94, 0x7e3a554d,
    0x7e39f954, 0x7e3a325d], pc => {
    if (pc === 0x7e3a325d) skips++;
    if (pc === 0x7e39f954 && e.r8(0x605e95c2) === 1) {
      assert.equal(R[2], straight ? 15 : 85);
      rates++;
    }
    // Increase just the requested sizes. Let the camera allocator
    // choose the new addresses and initialise the actual headers.
    if (pc === 0x7e3a2a3e || pc === 0x7e3a9e76) {
      assert.equal(R[0], pc === 0x7e3a2a3e ? 0x3f4800 : 0x96000);
      R[0] += extra;
    }
    if (pc === 0x7e3a3e7c && [188, 189].includes(e.r8(0x605e8a20))) {
      assert.deepEqual([251, 320].map(offset => e.r8(R[SP] + offset)), [0, 0]);
      e.w8(R[SP] + 320, 1);
    }
    if (pc === 0x7e407625) {
      assert.deepEqual([e.r32(0xa087d1b0), e.r32(0x605e919c)], [yc, line]);
      e.w32(line, 0x80ff8000);
      e.w32(line + 4, 0x80008000);
    }
    if (pc === 0x7e407b94) {
      e.w32(yc, grey);
      e.w32(yc + 4, grey);
      ready++;
    }
    if (pc === 0x7e3a554d) {
      const job = R[4];
      assert.equal(ready, scaled + 1);
      assert.deepEqual([e.r8(job + 194), e.r32(job), e.r16(job + 108), e.r16(job + 110)],
        [20, yc, 640, 480]);
      assert.deepEqual([e.r32(yc), e.r32(yc + 4)], [grey, grey]);
      assert.equal(pending, 0);
      pending = e.r32(job + 16);
      scaled++;
    }
  });
  e.mmioLog = (dir, addr, width, word) => {
    if (dir === 'w' && addr >= 0x9c000000 && addr < 0x9c006000) checks.write(addr, width, word);
    if (dir !== 'w' || !pending) return;
    if (addr === 0x9c004424 && word === 1) {
      assert.equal(e.store.get(0x9c00449c), yc);
      assert.equal(e.store.get(0x9c004600), pending);
      submitted++;
    }
    if (addr === 0x9a900038 && word === pending) {
      assert.equal(submitted, shown + 1);
      banks.add(word);
      shown++;
      pending = 0;
    }
  };
  try {
    for (let i = 0; i < 2; i++) {
      e.pins.set(0x31, 0);
      e.at(e.labMs() + 100, () => e.pins.set(0x31, 1));
      checkRun(e, e.run({ maxLabMs: 700, maxInsns: 400e6, maxMs: 60000 }));
      assert.deepEqual(e.errSeen, errors);
    }
  } finally {
    e.mmioLog = null;
    setProbes([], null);
  }
  console.log({ extra, tint, ready, scaled, submitted, shown, rates, skips });
  checkCadence(straight, ready, rates, skips);
  assert.deepEqual([scaled, submitted, shown], [ready, ready, ready]);
  checks.finish(ready);
  assert.deepEqual(banks, new Set([0xbd40e000, 0xbd58e000, 0xbd70e000]));
}

function display(file, image, count, relocate = false) {
  for (const steps of [0, 2, 3]) {
    const lab = boot(file);
    keys(lab, english);
    keys(lab, `MENU UP UP RIGHT DOWN RIGHT RIGHT RIGHT ${down(8)}OK MENU MENU`);
    keys(lab, `DOWN DOWN RIGHT ${down(12)}RIGHT ${down(steps)}OK MENU MENU`);
    const value = steps % count + 1, baseline = steps % 2 + 1;
    const name = (relocate ? 'relocated' : 'video') + steps;
    const before = checkpoint(lab, image, name, value, 0, reports + image + '-assigned.json',
      value === 1 ? [] : [pick(1, value)], baseline);
    const tint = image === 'edges' && steps !== 0 ? (steps === 2 ? 1 : 1025) : 0;
    videoPath(lab, tint, relocate ? (steps === 3 ? 2 : 1) * 0xc4a80 : 0, image === 'edges');
    checkpoint(lab, image, name + '-off', value, 0, before, [], baseline);
  }
}

function relocated(file, image, count) {
  display(file, image, count, true);
}

function capture(file, image, count, white = false) {
  const lab = start({ file, sizeMiB: 240 });
  checkLive(lab, true);
  const { e } = lab;
  attachStill(lab);
  attachRawEngine(e);
  keys(lab, 'OK DOWN DOWN DOWN LEFT LEFT LEFT LEFT LEFT OK OK UP UP UP UP OK');
  keys(lab, english);
  keys(lab, `MENU UP UP RIGHT DOWN RIGHT RIGHT RIGHT ${down(8)}OK MENU MENU`);
  assert.equal(e.r16(0x6042bb98), 572);
  const steps = white ? 0 : 2;
  keys(lab, `DOWN DOWN RIGHT ${down(12)}RIGHT ${down(steps)}OK MENU MENU`);
  const value = steps % count + 1;
  const prefix = white ? 'white-' : '';
  const before = checkpoint(lab, image, prefix + 'ready', value, 0, null, [], 1);
  const errors = new Map(e.errSeen);
  let blends = 0, tints = 0, rates = 0;
  setProbes([0x7e407774, 0x7e39f954], pc => {
    if (pc === 0x7e407774) blends++;
    if (pc === 0x7e39f954 && e.r8(0x605e95c2) === 1) {
      assert.equal(lab.cpu.R[2], image === 'edges' ? 15 : 85);
      rates++;
    }
  });
  e.mmioLog = (dir, addr, width, word) => {
    if (dir === 'w' && addr === 0x9c000c38 && word === 0x30001102) tints++;
  };
  try {
    e.pins.set(0x31, 0);
    e.at(e.labMs() + 100, () => e.pins.set(0x31, 1));
    checkRun(e, e.run({ maxLabMs: 700, maxInsns: 400e6, maxMs: 60000 }));
  } finally {
    e.mmioLog = null;
    setProbes([], null);
  }
  assert.ok(blends > 0);
  if (image === 'edges') assert.ok(rates >= 40 && Math.abs(rates - blends) <= 1);
  assert.equal(tints, image === 'edges' && !white ? blends : 0);
  const active = checkpoint(lab, image, prefix + 'active', value, 0, before, [], 1);
  const events = [];
  const { trace, records } = rawShot(lab, 2, false, new Map([
    [0x7e1270d6, () => events.push('rgb')],
    [0x7e407774, () => events.push('blend')],
    [0x7e1ccf76, () => events.push(lab.cpu.R[0])],
    [0x7e3e6e29, () => events.push('writer')],
  ]));
  assert.deepEqual(events.slice(events.indexOf(0x02000101), events.indexOf(0x02010100) + 1),
    [0x02000101, 'writer', 'writer', 0x02010101, 0x02010100]);
  // With peaking active stock sends another request at half-press and
  // on release. Require both replies before checking the normal sequence.
  const order = trace.order.slice();
  for (const i of [18, 1]) assert.deepEqual(order.splice(i, 2), ['113/1d', ['113/1d', 0]]);
  checkRecording({ ...trace, order }, 0, e.labMs(), true);
  assert.deepEqual(e.errSeen, errors);
  const files = listFat(e.card.img).filter(f => /\.(JPG|ORF)$/.test(f.path));
  assert.deepEqual(files.map(f => f.path.slice(-3)), ['ORF', 'JPG']);
  const hashes = files.map((f, i) => checkFile(f, records[i], 0, false));
  // Confirming White immediately has a separate stock reference from
  // pressing Down twice, even though both select White on stock.
  if (white) assert.deepEqual(hashes, [
    'ae36660a760b7f455a06441e2effa7b2836e6be3e1e1bfe8b1c7d003b0046d2c',
    'f65f50f9c74521921a5200824aa7882133a91e6953016fa5e142369308cde01f']);
  // The shorter uploads on 2.E reproduce the two-Down stock files.
  else assert.deepEqual(hashes, [
    'd9961d30946b2ce35e06859ec66c57a39b9c1a26b1b8b1279fadefd39393b060',
    'ef2731b943b52949432d9b58a7373b070d68b1ebfa5dc44917ecc5a113fbf384']);
  checkpoint(lab, image, prefix + 'shot', value, 0, active, [], 1);
}

function whiteCapture(file, image, count) {
  capture(file, image, count, true);
}

const previousDigest = '56b04694bcc60bd3f5281bff4e71d02caad6246858b7686d2bc97ebc954e455c';
const candidateDigest = '5517d7efd64999a31288bf67d5a54087489e84bc87533fcdc4820d56ed819611';
for (const [image, file, count, digest] of [
  ['stock', stock, 2, 'cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd'],
  ['colours', packed('colours'), 4, 'fd9999ba2ceca801b3bf5ccdbdd419fc997a2a117a12438f931ca71a196c2799'],
  ['edges', packed('edges'), 12, candidateDigest],
]) {
  for (const replay of [settings, button, reverse, capture, whiteCapture, display, relocated]) test(`${image} ${replay.name}`, () => {
    mkdirSync(reports, { recursive: true });
    assert.equal(createHash('sha256').update(readFileSync(file)).digest('hex'), digest);
    replay(file, image, count);
  });
}

// The earlier film trial has a different ART bank. Keep the
// stored selection, not its processing recipe, through the upgrade.
const prior = process.env.E108_PRIOR;
if (prior) test('BODY 1.Y flash: retain ART 1, variant and portrait framing', () => {
  assert.equal(createHash('sha256').update(readFileSync(prior)).digest('hex'),
    'daeaeae72051ed1db70b1316d066f516790484a2a547d695a7f6bccb8db10717');
  assert.equal(createHash('sha256').update(readFileSync(packed('edges'))).digest('hex'), candidateDigest);
  mkdirSync(reports, { recursive: true });
  const lab = boot(prior);
  keys(lab, english);
  keys(lab, `MENU UP UP RIGHT DOWN RIGHT RIGHT RIGHT ${down(8)}OK MENU MENU MENU`);
  keys(lab, 'OK UP RIGHT RIGHT RIGHT RIGHT RIGHT OK OK DOWN DOWN DOWN LEFT OK');
  const flash = commit(prior, lab);
  for (const fast of [true, false]) {
    const prefix = reports + (fast ? 'fast-' : 'ordinary-');
    for (const [name, file] of [['prior', prior], ['edges', packed('edges')]]) {
      const restored = boot(file, { flash: structuredClone(flash) }, fast);
      checkWindow(restored, [9, 140, 0]);
      assert.equal(restored.e.r16(0x6042bb98), 572);
      const rows = snapshot(restored, prefix + name, 100, 1, 9);
      assert.deepEqual(rows[570], colour(1));
      assert.deepEqual(rows[571], off);
      if (name === 'edges') compare(prefix + 'prior.json', prefix + 'edges.json', []);
    }
  }
});

const trial = process.env.E108_TRIAL;
if (trial) for (const value of [1, 12]) test(`BODY 2.D flash: ${value === 1 ? 'White' : 'Yellow High'} and Fn`, () => {
  assert.equal(createHash('sha256').update(readFileSync(trial)).digest('hex'), previousDigest);
  assert.equal(createHash('sha256').update(readFileSync(packed('edges'))).digest('hex'), candidateDigest);
  mkdirSync(reports, { recursive: true });
  const lab = boot(trial);
  keys(lab, english);
  keys(lab, `MENU UP UP RIGHT DOWN RIGHT RIGHT RIGHT ${down(8)}OK MENU MENU`);
  keys(lab, `DOWN DOWN RIGHT ${down(12)}RIGHT ${down(value - 1)}OK MENU MENU`);
  const flash = commit(trial, lab);
  for (const fast of [true, false]) {
    const prefix = reports + `trial-${value}-` + (fast ? 'fast-' : 'ordinary-');
    for (const [name, file] of [['old', trial], ['new', packed('edges')]]) {
      const restored = boot(file, { flash: structuredClone(flash) }, fast);
      assert.equal(restored.e.r16(0x6042bb98), 572);
      const path = prefix + name;
      const rows = snapshot(restored, path, 2, 0, 1);
      assert.deepEqual(rows[570], colour(value, fast));
      assert.deepEqual(rows[571], off);
      toggle(restored, value, true);
      snapshot(restored, path + '-off', 2, 0, 1);
      compare(path + '.json', path + '-off.json', []);
      if (name === 'new') {
        for (const end of ['.json', '-off.json']) compare(prefix + 'old' + end, path + end, []);
      }
    }
  }
});

// Run the real button scans, including an Off control and the main MENU.
// The active flag alone could outlive the renderer, so require new blends.
function quickPanel(lab, keep, value) {
  const { e } = lab;
  const panel = press(lab, 'OK');
  press(lab, 'OK');
  assert.equal(e.r8(0x605e95c2), 0);
  press(lab, 'FN');
  assert.equal(e.r8(0x605e95c2), 1);
  assert.equal(press(lab, 'OK'), panel);
  const opened = e.r8(0x605e95c2);
  assert.notEqual(press(lab, 'LEFT'), panel);
  press(lab, 'RIGHT');
  assert.notEqual(press(lab, 'OK'), panel);
  assert.deepEqual([opened, e.r8(0x605e95c2)], keep ? [1, 1] : [0, 0], 'Fn state across OK');
  const blends = [];
  setProbes([0x7e407774], () => blends.push(e.r16(lab.cpu.R[6])));
  try {
    checkRun(e, e.run({ maxLabMs: 300, maxInsns: 200e6, maxMs: 60000 }));
  } finally { setProbes([], null); }
  if (keep) {
    assert.ok(blends.length >= 2);
    assert.deepEqual(new Set(blends), new Set([value === 2 ? 189 : 188]));
  } else assert.equal(blends.length, 0);
  press(lab, 'FN');
  assert.equal(e.r8(0x605e95c2), keep ? 0 : 1);
  if (keep) press(lab, 'FN');
  assert.equal(e.r8(0x605e95c2), 1);
  press(lab, 'MENU');
  press(lab, 'MENU');
  assert.equal(e.r8(0x605e95c2), 0);
  assert.equal(e.r8(0x6042e4cd), value);
}

if (trial) test('Fn survives OK panel and the next Fn still turns it off', () => {
  mkdirSync(reports, { recursive: true });
  const candidate = process.env.E108_EDGES_IMAGE || packed('edges');
  assert.equal(createHash('sha256').update(readFileSync(trial)).digest('hex'), previousDigest);
  assert.equal(createHash('sha256').update(readFileSync(candidate)).digest('hex'),
    candidate === trial ? previousDigest : candidateDigest);
  const lab = boot(trial);
  keys(lab, english);
  keys(lab, `MENU UP UP RIGHT DOWN RIGHT RIGHT RIGHT ${down(8)}OK MENU MENU MENU`);
  const flash = commit(trial, lab);
  for (const fast of [true, false]) {
    const prefix = reports + `panel-${fast ? 'fast' : 'ordinary'}-`;
    for (const [name, file] of [['stock', stock], ['old', trial], ['new', candidate]]) {
      const restored = boot(file, { flash: structuredClone(flash) }, fast);
      const path = prefix + name;
      snapshot(restored, path, 2, 0, 1);
      for (const value of name === 'stock' ? [1, 2] : [1, 2, 3, 12]) {
        restored.e.w8(0x6042e4cd, value);
        quickPanel(restored, name === 'new', value);
      }
      restored.e.w8(0x6042e4cd, 1);
      snapshot(restored, path + '-after', 2, 0, 1);
      compare(path + '.json', path + '-after.json', []);
      if (name !== 'stock') compare(prefix + 'stock.json', path + '.json', []);
    }
  }
});

if (trial) test('OK commits Picture Mode with Fn peaking active', () => {
  mkdirSync(reports, { recursive: true });
  const lab = boot(trial);
  keys(lab, english);
  keys(lab, `MENU UP UP RIGHT DOWN RIGHT RIGHT RIGHT ${down(8)}OK MENU MENU MENU`);
  const flash = commit(trial, lab);
  for (const [name, file, digest] of [
    ['old', trial, previousDigest], ['new', packed('edges'), candidateDigest],
  ]) {
    assert.equal(createHash('sha256').update(readFileSync(file)).digest('hex'), digest);
    const restored = boot(file, { flash: structuredClone(flash) });
    const path = reports + 'picture-' + name;
    keys(restored, 'FN');
    assert.equal(restored.e.r8(0x605e95c2), 1);
    snapshot(restored, path, 2, 0, 1);
    keys(restored, 'OK UP RIGHT OK');
    assert.equal(restored.e.r8(0x605e95c2), Number(name === 'new'));
    snapshot(restored, path + '-confirmed', 3, 0, 1);
    compare(path + '.json', path + '-confirmed.json', [
      change(111, 'Picture Mode', [2,2,2,2,0], [3,3,2,2,0]),
      change(262, null, [6,6,6,6,0], [111,111,6,6,0]),
      change(295, null, [9,9,9,9,0], [111,111,9,9,0]),
    ]);
    if (name === 'new') {
      for (const end of ['.json', '-confirmed.json']) compare(reports + 'picture-old' + end, path + end, []);
    }
  }
});
