// Run from the code directory, with the shared reader on main.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { callBytes } from '../../build/lab/emulator/e085/frames.mjs';
import { start, checkWindow, checkLive } from '../../build/lab/emulator/e108/live.mjs';
import { press } from '../../build/lab/emulator/e108/menu.mjs';

const output = fileURLToPath(new URL(process.env.E108_TYPE_TEST === '1'
  ? '../../build/settings-type/' : '../../build/settings-scp/', import.meta.url));
const reader = 'firmware/camera/pen_camera.py';
const file = process.env.E108_ASPECT_IMAGE;
const image = file ? 'candidate' : 'stock';
const control = [9, 4, 2, 3];
const chosen = file ? [7, 8, 6, 5] : control;
const origin = {1:[0,0], 2:[0,27], 3:[0,60], 4:[80,0], 5:[16,0],
  6:[0,80], 7:[0,122], 8:[0,103], 9:[140,0]};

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

function compare(before, after, expected) {
  const path = `${after}-${before.split('/').at(-1)}.expect`;
  writeFileSync(path, JSON.stringify(expected));
  execFileSync('python3', ['-I', reader, 'check', before, after, '--expect', path], {stdio:'pipe'});
}

function snapshot(lab, name, id, previous, fast = false, natural = false) {
  const { e } = lab;
  const mode = natural ? [2, 0] : [104, 1];
  assert.deepEqual([e.r8(0x6042e294), e.r8(0x6041d7df), e.r8(0x605ea1e3),
    e.r8(0x605ea1e5), e.r8(e.r32(0x603b9f2c + 8 * 0x308))], [...mode, ...mode, id], name);
  const stem = output + image + '-' + name;
  writeFileSync(stem + '.txt', report(lab));
  const json = execFileSync('python3', ['-I', reader, 'snapshot', 'e-p5', stem + '.txt']);
  writeFileSync(stem + '.json', json);
  const row = n => [n, n, fast ? n : 1, 1, 0];
  const aspect = n => n === id ? [] : [{id:271, name:'Image Aspect', before:row(n), after:row(id)}];
  if (file) compare(output + 'stock-' + name + '.json', stem + '.json', aspect(previous));
  if (!natural) {
    const changes = fast ? [{id:111, name:'Picture Mode', before:[104,104,2,2,0], after:[104,104,104,2,0]}] : [];
    compare(output + image + '-art5.json', stem + '.json', changes.concat(aspect(1)));
  }
  console.log(image, name, id);
}

function restored(state, fast, id) {
  const lab = start({ file, fast, flashState:state });
  checkWindow(lab, [id, ...origin[id]]);
  if (!file) checkLive(lab, fast);
  else {
    // The frozen replay assumes preview acceleration on every modified MAIN.
    // Check the exact stock ART 5 cadence and the remaining display checks.
    assert.throws(() => checkLive(lab, fast), /missing image jobs/);
    const { trace, frames, e } = lab;
    const changes = trace.video.flatMap((v,i) => v !== trace.video[i-1] ? [i] : []);
    assert.deepEqual([frames.frames, trace.paints, trace.displays.length, changes.length],
      fast ? [201,102,112,44] : [192,96,102,46]);
    const last = changes.slice(-4);
    assert.equal(new Set(last.map(i => trace.video[i])).size, 3);
    const times = last.map(i => trace.displays[i]);
    for (let i = 1; i < times.length; i++) assert.ok(Math.abs(times[i]-times[i-1]-66.732) < 3);
    assert.ok(e.labMs() - times.at(-1) < 69.732);
    assert.equal(e.store.get(0x9a900030) & 0x21, 0x21);
    assert.ok(e.store.get(0x9a90004c));
    assert.deepEqual(e.errLog.filter(s => !s.includes('0x2a001001 from 7e23f485')), []);
  }
  return lab;
}

test(`E108 ${image}: complete settings, cancel, save and flash-only starts`, () => {
  mkdirSync(output, {recursive:true});
  const lab = start({file});
  checkLive(lab, true);
  const keys = sequence => sequence.split(' ').map(k => press(lab, k)).at(-1);
  snapshot(lab, 'idle', 1, 1, false, true);
  snapshot(lab, 'repeat', 1, 1, false, true);
  compare(output + image + '-idle.json', output + image + '-repeat.json', []);
  keys('MENU UP RIGHT DOWN RIGHT DOWN OK MENU');
  snapshot(lab, 'english', 1, 1, false, true);
  compare(output + image + '-repeat.json', output + image + '-english.json',
    [{id:1009, name:null, before:[0,0,0,0,0], after:[1,0,0,0,0]}]);
  keys('OK UP RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT OK');
  snapshot(lab, 'art5', 1, 1);
  compare(output + image + '-english.json', output + image + '-art5.json',
    [[111,2,104], [262,6,111], [295,9,111], [363,0,1]].map(([id, a, b]) => ({
      id, name:id === 111 ? 'Picture Mode' : null, before:[a,a,a,a,0], after:[b,b,a,a,0],
    })));
  const states = [];
  for (const [i, id] of chosen.entries()) {
    const popup = keys('MENU RIGHT UP UP RIGHT');
    const moved = keys('UP');
    assert.notEqual(moved, popup);
    keys('MENU MENU');
    snapshot(lab, `cancel${i}`, chosen[i-1] ?? 1, control[i-1] ?? 1);
    assert.equal(keys('MENU RIGHT UP UP RIGHT UP'), moved);
    keys('OK MENU');
    snapshot(lab, `save${i}`, id, control[i]);
    states.push(lab.e.flashStateDoc());
  }
  keys('MENU RIGHT UP UP RIGHT DOWN DOWN DOWN DOWN OK MENU');
  snapshot(lab, 'return', 1, 1);
  states.push(lab.e.flashStateDoc());
  for (const [i, state] of states.entries()) {
    const id = chosen[i] ?? 1;
    assert.equal(Buffer.from(state.ram.mode, 'base64').length, 0x20000);
    assert.equal(Buffer.from(state.ram.eerom, 'base64').length, 0x10000);
    const writer = restored(state, true, id);
    const {flash} = writer.e.flashStateDoc();
    assert.ok(flash.length);
    for (const fast of [true, false]) {
      const boot = restored({flash:structuredClone(flash)}, fast, id);
      snapshot(boot, `${fast ? 'fast' : 'ordinary'}${i}`, id, control[i] ?? 1, fast);
    }
  }
});

test(`E108 ${image}: direct SCP picker changes only Image Aspect`, () => {
  mkdirSync(output, {recursive:true});
  const lab = start({file});
  checkLive(lab, true);
  const keys = seq => seq.split(' ').map(k => press(lab, k)).at(-1);
  keys('MENU UP RIGHT DOWN RIGHT DOWN OK MENU MENU DOWN DOWN DOWN RIGHT ' +
    'DOWN DOWN DOWN RIGHT DOWN DOWN RIGHT DOWN RIGHT DOWN RIGHT DOWN OK OK MENU MENU OK DOWN DOWN INFO');
  snapshot(lab, 'panel', 1, 1, false, true);
  compare(output + image + '-english.json', output + image + '-panel.json',
    [[251,0,1], [262,6,271], [295,9,271], [332,5,2]].map(([id,a,b]) => ({
      id, name:null, before:[a,a,a,a,0], after:[b,b,a,a,0],
    })));
  for (const [i, id] of chosen.entries()) {
    const open = keys('OK');
    assert.notEqual(keys('LEFT'), open);
    keys('OK');
    const save = `panel-save${i}`;
    snapshot(lab, save, id, control[i], false, true);
    compare(output + image + '-panel.json', output + image + '-' + save + '.json',
      [{id:271, name:'Image Aspect', before:[1,1,1,1,0], after:[id,id,1,1,0]}]);
    keys('OK');
  }
  // MENU opens Shooting Menu 1 from the direct picker. It does not undo LEFT.
  keys('OK LEFT MENU MENU');
  const next = file ? 9 : 1;
  snapshot(lab, 'panel-menu', next, 1, false, true);
  compare(output + image + '-panel.json', output + image + '-panel-menu.json',
    file ? [{id:271, name:'Image Aspect', before:[1,1,1,1,0], after:[9,9,1,1,0]}] : []);
});
