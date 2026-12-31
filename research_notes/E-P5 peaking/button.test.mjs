// Run from the code directory with the frozen E108 lab (see the second IMG spec).
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { callBytes } from '../../build/lab/emulator/e085/frames.mjs';
import { checkRun, stock } from '../../build/lab/emulator/e108/boot.mjs';
import { checkLive, start } from '../../build/lab/emulator/e108/live.mjs';
import { press } from '../../build/lab/emulator/e108/menu.mjs';
import { setProbes } from '../../build/lab/third_party/om-emu/emu/src/core/interp.mjs';

const build = fileURLToPath(new URL('../../build/lab/build/', import.meta.url));
const draft = build + 'e-p5-v27-colours/card/DCOLYMP/E1089999.BIN';
const reports = build + 'fn-reports/';
const reader = (...args) => execFileSync('python3', ['-I', 'firmware/camera/pen_camera.py', ...args]);
const assignment = [
  { id: 47, name: null, before: [15132,15132,15132,15132,0], after: [572,572,15132,15132,0] },
  { id: 572, name: null, before: [0,0,0,0,0], after: [1,1,0,0,0] },
];

// Call stock getmodeinfo on the idle core. Restore the scratch stack and registers.
function report({ e, cpu: { R, SP, PC, PSW } }) {
  e.onIdle = () => 'stop';
  try {
    assert.equal(e.run({ maxLabMs: 200, maxMs: 60000 }).why, 'hook:idle');
  } finally {
    e.onIdle = null;
  }
  const base = 0x30000, stack = 0x3f000;
  const saved = R.slice(), ram = Buffer.from(e.rd(base, stack - base + 64));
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

function checkpoint(lab, image, name, before, changes = []) {
  const { e } = lab;
  const fn = ['english', 'cancel'].includes(name) ? 15132 : 572;
  assert.deepEqual([0x6042bb98, 0x6042bb9a, 0x6042bb9c, 0x6042bba4, 0x6042bba6,
    0x6042bba8, 0x6042bbaa].map(a => e.r16(a)), [fn, 44, 2268, 2255, 2075, 85, 16]);
  assert.deepEqual([0xe34, 0xe35, 0x308].map(i => e.r8(e.r32(0x603b9f2c + 8*i))), [1, 0, 1]);
  assert.deepEqual([0x6042e294, 0x6041d7df, 0x605ea1e3, 0x605ea1e5].map(a => e.r8(a)), [2, 0, 2, 0]);
  const path = reports + image + '-' + name;
  writeFileSync(path + '.txt', report(lab));
  writeFileSync(path + '.json', reader('snapshot', 'e-p5', path + '.txt'));
  if (before) {
    writeFileSync(path + '.expected', JSON.stringify(changes));
    reader('check', before, path + '.json', '--expect', path + '.expected');
  }
  if (image === 'draft') reader('check', reports + 'stock-' + name + '.json', path + '.json');
  return path + '.json';
}

function toggle({ e, cpu: { R } }, on) {
  const video = [], operations = [];
  const errors = new Map(e.errSeen);
  setProbes([0x7e70202a], () => operations.push(['request', R[0]]));
  e.wHooks.set(0x9a900030, flags => {
    if ((flags & 0x21) === 0x21) video.push([e.labMs(), e.store.get(0x9a900038)]);
  });
  e.mmioLog = (dir, address, width, value) => {
    if (dir !== 'w') return;
    if (address === 0x9e000040 || (address === 0x9e000048 && value === 0x04000000) ||
        address === 0x9e004424) operations.push([e.m.devices.intc.cur, address, width, value]);
  };
  try {
    e.pins.set(0x31, 0);
    e.at(e.labMs() + 100, () => e.pins.set(0x31, 1));
    checkRun(e, e.run({ maxLabMs: 1200, maxInsns: 450e6, maxMs: 60000 }));
  } finally {
    e.mmioLog = null;
    e.wHooks.delete(0x9a900030);
    setProbes([], null);
  }
  assert.deepEqual(e.errSeen, errors);
  const job = [[1, 0x9e000040, 4, 0x04000000], [1, 0x9e000048, 4, 0x04000000], [1, 0x9e004424, 4, 1]];
  // With the idle report between presses, one more stock frame finishes
  // while the key is debouncing. No work may follow the controller's Off.
  assert.deepEqual(operations, on
    ? [['request', 2], ...Array(12).fill(job).flat()]
    : [...job, ['request', 0]]);
  assert.equal(e.store.get(0x9a900030) & 0x21, 0x21);
  assert.ok(video.length && video.every(([, ptr]) => ptr));
  assert.ok(e.labMs() - video.at(-1)[0] < 150, 'stale display');
  if (!on) assert.ok(new Set(video.filter(([t]) => e.labMs() - t < 100).map(([, p]) => p)).size >= 2);
}

function boot(file, flashState, fast = true) {
  const lab = start({ file, flashState, fast });
  checkLive(lab, fast);
  return lab;
}

function replay(file, image) {
  const lab = boot(file);
  const keys = path => path.split(' ').forEach(key => press(lab, key));
  keys('MENU UP RIGHT DOWN RIGHT DOWN OK MENU');
  const english = checkpoint(lab, image, 'english');
  const down = 'DOWN '.repeat(8);
  keys(`MENU UP UP RIGHT DOWN RIGHT RIGHT RIGHT ${down}MENU`);
  const cancel = checkpoint(lab, image, 'cancel', english);
  keys(`RIGHT ${down}OK MENU MENU MENU`);
  const assigned = checkpoint(lab, image, 'assigned', cancel, assignment);
  const writer = boot(file, lab.e.flashStateDoc());
  const { flash } = writer.e.flashStateDoc();
  assert.ok(flash.length);
  for (const fast of [true, false]) {
    const restored = boot(file, { flash: structuredClone(flash) }, fast);
    const path = fast ? 'fast' : 'ordinary';
    const restart = checkpoint(restored, image, path, assigned);
    toggle(restored, true);
    const on = checkpoint(restored, image, path + '-on', restart);
    toggle(restored, false);
    checkpoint(restored, image, path + '-off', on);
  }
}

for (const [image, file, digest] of [
  ['stock', stock, 'cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd'],
  ['draft', draft, 'fd9999ba2ceca801b3bf5ccdbdd419fc997a2a117a12438f931ca71a196c2799'],
]) {
  test(`E108 ${image}: Fn peaking starts and stops core 1 jobs after both flash-only starts`, () => {
    mkdirSync(reports, { recursive: true });
    assert.equal(createHash('sha256').update(readFileSync(file)).digest('hex'), digest);
    replay(file, image);
  });
}
