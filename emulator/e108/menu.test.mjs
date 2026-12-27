import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { checkRun } from './boot.mjs';
import { checkLive, start } from './live.mjs';
import { panel, press } from './menu.mjs';

const shooting = 'd5b2e7d8e9aaf240bfe74d176bbe25611f56dc1af31b057db2b4a4c0bfc0de45';
const menu1 = 'c28b81d3e24e60cc14f52ba42280b799ab50a9076dcc5aa9ce300e936f454cf7';
const menu2 = '42ec789e1788fa59eeb3b452ec1361c95610a0667b97e42bb81a3785ec5f7c3b';
const drive = 'cf7f39306780c857e6e76dce47f407d47a967b9dafbafea4766e9e1f3187b906';
const remote = '7620ea599abf5640785f7675e28d50103267b67c608f506e286cd2870d4ed22d';
const help = 'f1ca073fb42485031e8cf024e83258376c846d3a26a6a86cf2c320977a1876d5';
const wide = 'aea341ca8a0323a8d94095406fff69a15cdd8ce5b991a45fb91671c01cb118f9';

function boot(flashState) {
  const lab = start({ flashState });
  checkLive(lab, true);
  return lab;
}

// The shooting icons can come back over a frozen frame. Require native
// MOV wakes and fresh video commits after the return key has settled.
function resumed({ e, cpu, frames }) {
  assert.equal(e.r8(0x60533ade), 0, 'lens sync still busy');
  assert.deepEqual([frames.starts, frames.stops], [2, 1]);
  const before = frames.frames, errors = new Map(e.errSeen);
  const video = new Set();
  let wakes = 0;
  e.wHooks.set(0x9a900030, flags => {
    if ((flags & 0x21) === 0x21) video.add(e.store.get(0x9a900038));
  });
  setProbes([0x7e39f486], () => {
    if (cpu.R[0] & 1) wakes++;
  });
  try {
    checkRun(e, e.run({ maxLabMs: 100, maxInsns: 80e6 }));
  } finally {
    setProbes([], null);
    e.wHooks.delete(0x9a900030);
  }
  assert.ok(wakes >= 5 && wakes <= 7, `resumed MOV wakes: ${wakes}`);
  assert.ok(Math.abs(wakes - (frames.frames - before)) <= 1);
  assert.ok(video.size >= 2 && [...video].every(Boolean), 'resumed video buffers');
  assert.equal(e.store.get(0x9a900030) & 0x21, 0x21);
  assert.deepEqual(e.errSeen, errors);
}

test('E108: stale or empty screen memory cannot stand in for a displayed menu', () => {
  const store = new Map([[0x9a900030, 1], [0x9a9000e0, 0x1402d0], [0x9a9000e8, 480],
    [0x9a90004c, 0xbdf57600], [0x9a900600, 0x0f8080fe], [0x9a900044, 0xbe09f800]]);
  const data = new Uint8Array(896 * 480).fill(255);
  const e = { store, rd(a, n) {
    assert.deepEqual([a, n], [0x7df57600, data.length]);
    return data;
  } };
  assert.throws(() => panel(e), /empty/);
  data[719] = 0;
  const expected = Buffer.alloc(720 * 480 * 3, 40);
  expected.fill(254, 719 * 3, 720 * 3);
  assert.equal(panel(e), createHash('sha256').update(expected).digest('hex'));
  for (const [a, value, reason] of [[0x9a900030, 0x20, /disabled/],
    [0x9a9000e0, 719, /width/], [0x9a9000e8, 479, /height/]]) {
    const changed = new Map(store).set(a, value);
    assert.throws(() => panel({ ...e, store: changed }), reason);
  }
});

test('E108: MENU, INFO, four directions and OK draw the inspected stock panels', () => {
  const lab = boot();
  assert.equal(panel(lab.e), shooting);
  for (const [key, expected] of [
    ['MENU', menu1], ['INFO', help], ['INFO', menu1], ['DOWN', menu2],
    ['RIGHT', drive], ['UP', remote], ['LEFT', menu2], ['OK', drive],
    ['MENU', shooting],
  ]) assert.equal(press(lab, key), expected, key);
  resumed(lab);
});

test('E108: 16:9 JPEG sizes, aspect row and shooting icon survive a flash-only restart', () => {
  const lab = boot();
  for (const [key, expected] of [
    ['MENU', menu1],
    ['RIGHT', 'b6800ea8ad08d3f41e0a208412b14285097fb843e3befe87900252de5c235e65'],
    ['UP', '0b3555e41984e6cbde2ecd1664456ae232b122ec94d7ef9ae3b0f3830e3109bc'],
    ['UP', 'd2eb27f1c75a3eece3b807f99f5473d8d1aae55318bcda8cb3bbe1dea3371dcb'],
    ['RIGHT', '4bb9a323ed172fe76b3cc561b157e72fad48be7a497bca8ff55fc54a1a2cef17'],
    ['DOWN', '6e2236f0072f5b30e4f255f4855cb15ebb05aef71b233f83d76226636572e4a2'],
    ['OK', '0b844f0871ea0e97b2012baca14d2e71cdb7b4373af69c8d87c73d8db2cbdc87'],
    ['MENU', wide],
  ]) assert.equal(press(lab, key), expected, key);
  resumed(lab);
  // Let the boot-time bank writer commit the RAM snapshot once.
  const saved = boot(lab.e.flashStateDoc());
  assert.equal(panel(saved.e), wide);
  const { flash } = saved.e.flashStateDoc();
  assert.ok(flash.length > 0);
  const restored = boot({ flash });
  assert.equal(panel(restored.e), wide);
  assert.equal(press(restored, 'MENU'), '40843b440c8c1eedf2d1cf67c030a2475bf025ca622434bf1bcf4f30372b12f1');
});
