// The E085 lab has no physical stabiliser. Check what the guest sends to
// the controller and what the GUI sees, including a simulated damage bit.
import assert from 'node:assert/strict';
import test from 'node:test';
import { STOCK } from '../check_e085_lv.mjs';
import { A, CALL, callAt, openLab, runStart, startupChecks, stopAtIdle } from './lv.mjs';
import { capture, press } from './session.mjs';

const image = process.env.E085_IS_IMAGE;
const type = 0x60542368, damage = 0x6055f505, command = 0x6055f5d0;

async function start(file, flashState, expectedType) {
  const lab = await openLab(file, { flashState });
  const { e } = lab;
  const seen = [];
  e.hook(0x6e738c37, 'controller init', () => { seen.push(e.r16(type)); });
  const obs = runStart(lab);
  assert.deepEqual(startupChecks(obs).filter(([, ok]) => !ok), [], obs.message);
  assert.deepEqual(seen, [expectedType]);
  assert.equal(e.r16(type), expectedType);
  assert.equal(e.bcLog.length, expectedType ? 7 : 0);
  assert.ok(stopAtIdle(lab));
  return lab;
}

function invoke(lab, fn, form, args = {}) {
  const result = callAt(lab, fn, form, args);
  assert.ok(result.ok, result.why);
  return result.d0;
}

function status(lab, off, modified) {
  const { e } = lab;
  const before = e.r8(damage);
  try {
    e.w8(damage, 0);
    const clean = invoke(lab, 0x6e867574, [0xc0, 12]);
    assert.equal(clean & 0x8000, 0);
    e.w8(damage, 1);
    assert.equal(invoke(lab, 0x6e867574, [0xc0, 12]), modified && off ? clean : clean | 0x8000, 'GUI damage flag');
    assert.equal(e.r8(damage), 1);
  } finally { e.w8(damage, before); }
}

function checkMask(lab, off) {
  // The GUI only displays a subset of the bits. Observe the raw status
  // before that conversion to catch a mask that also clears another bit.
  const { e, cpu } = lab;
  const raw = [];
  e.hook(0x6e739389, 'all status bits set', () => e.ret(0xffff));
  e.hook(0x6e86758a, 'before GUI conversion', () => { raw.push(cpu.R[0]); });
  try {
    invoke(lab, 0x6e867574, [0xc0, 12]);
    assert.deepEqual(raw, [off ? 0x7fff : 0xffff]);
  } finally {
    e.unhook(0x6e739389);
    e.unhook(0x6e86758a);
  }
}

function request(lab, disabled, fault) {
  const { e, cpu } = lab;
  const packet = 0x30700, callback = 0x30800;
  const calls = [];
  e.w32(packet + 4, callback);
  e.w32(packet + 12, packet + 16);
  e.w32(packet + 16, 0x12345678);
  e.w8(command, 0);
  e.w8(damage, fault);
  e.hook(callback, 'request reply', () => { calls.push(cpu.R[0]); e.ret(0); });
  e.hook(0x6e739c65, 'controller send', () => { calls.push('send'); e.ret(0); });
  assert.equal(invoke(lab, 0x6e738fce, [0, 4], { 4: packet }), 0);
  if (disabled || fault === 2) {
    assert.deepEqual(calls, [0x8202]);
    assert.equal(e.r8(command), 0);
  } else {
    assert.deepEqual(calls, ['send']);
    assert.equal(e.r8(command), 37);
    assert.equal(e.r32(command + 4), 0x12345678);
  }
}

function select(lab, key, expected) {
  for (const name of ['MENU', 'DOWN', 'RIGHT', 'DOWN', 'RIGHT', key, 'OK', 'MENU']) press(lab, name);
  assert.equal(capture(lab).guiSuper, 2);
  assert.equal(invoke(lab, A.info, CALL.info, { 0: 425 }), expected);
  assert.equal(invoke(lab, A.getter, CALL.getter, { 0: 0x3151, 1: 0, 4: 0 }), expected);
}

if (image) test('E085: committed IS controls startup, current IS controls the icon, boot type controls request 30', async () => {
  // Let stock commit each RAM snapshot. Do not inject a setting at the
  // candidate hook: it must read the bank that was present at reset.
  let stock = await start(STOCK, null, 1);
  for (const [key, setting] of [['UP', 0], ['DOWN', 1], ['DOWN', 2], ['DOWN', 3]]) {
    select(stock, key, setting);
    status(stock, setting === 0, false);
    stock = await start(STOCK, stock.e.flashStateDoc(), 1);
    const { flash } = stock.e.flashStateDoc();
    const off = setting === 0;
    const lab = await start(image, { flash }, off ? 0 : 1);
    assert.equal(invoke(lab, A.info, CALL.info, { 0: 425 }), setting);
    status(lab, off, true);
    checkMask(lab, off);
    if (setting <= 1) {
      select(lab, off ? 'DOWN' : 'UP', off ? 1 : 0);
      status(lab, !off, true);
      assert.equal(lab.e.r16(type), off ? 0 : 1);
    }
    for (const fault of [0, 1, 2]) request(lab, off, fault);
    // om-emu has one active machine per process.
    if (setting !== 3) stock = await start(STOCK, { flash }, 1);
  }
});
