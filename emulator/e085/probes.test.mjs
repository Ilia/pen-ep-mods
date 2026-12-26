// E085 research fixtures. Only the emulator's copy of flash is modified.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { buildFat16 } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { STOCK } from '../check_e085_lv.mjs';
import { callBytes, jmpBytes } from './frames.mjs';
import { A, BASE, CALL, LV_ENTRY, callAt, openLab, runStart, startupChecks, stopAtIdle } from './lv.mjs';
import { capture, display, press } from './session.mjs';

const { E085_FN: fn, E085_CURVE: curve } = process.env;
const ctor = 0x6ea6d400, loader = 0x6ea6d800, slot = 0x6e948a64;

function patch({ fw, e }, address, data, original = Buffer.alloc(data.length, 0xff)) {
  const offset = address - BASE;
  assert.ok(original.equals(fw.rom.subarray(offset, offset + original.length)));
  fw.rom.set(data, offset);
  e.flash.write(fw.blocks[0].block.load + 32 + offset, data);
}

function start(lab) {
  assert.ok(lab.fw.stock);
  assert.equal(lab.e.r32(0x6e60190c), 0x6ea6c974);
  lab.e.w32(0x6e60190c, 0x6ea80000);
  const obs = runStart(lab);
  assert.deepEqual(startupChecks(obs).filter(([, ok]) => !ok), [], obs.message);
}

// Read the same parameter as the proposed stabiliser hook, without changing
// the type or skipping the original initialisation. The lab restores the
// saved RAM banks later than this call. Only committed flash counts here.
async function bootWithISRead(flashState, early, late) {
  const lab = await openLab(STOCK, { flashState });
  const { e, cpu } = lab;
  const site = 0x6e7094a5, init = 0x6e738c37, stub = 0x30200;
  const values = [];
  e.hook(0x6e70c20d, 'install early IS read', () => {
    assert.deepEqual([...e.rd(site, 7)], callBytes(site, init, 0, 4));
    e.wr(stub, [0x2c, 0x51, 0x31, 0x90, 0, 4, ...callBytes(stub + 6, A.getter, ...CALL.getter),
      ...jmpBytes(stub + 13, init)]);
    e.wr(site, callBytes(site, stub, 0, 4));
  });
  e.hook(stub + 13, 'IS at controller init', () => {
    assert.ok(!e.bankSaveSeen);
    values.push(cpu.R[0]);
  });
  const obs = runStart(lab);
  assert.deepEqual(startupChecks(obs).filter(([, ok]) => !ok), [], obs.message);
  assert.deepEqual(values, [early]);
  assert.equal(e.r16(0x60542368), 1);
  assert.ok(stopAtIdle(lab));
  checkIS(lab, late);
  return lab;
}

function checkIS(lab, expected) {
  const tag = callAt(lab, A.getter, CALL.getter, { 0: 0x3151, 1: 0, 4: 0 });
  const id = callAt(lab, A.info, CALL.info, { 0: 425 });
  assert.deepEqual([tag.ok, tag.d0, id.ok, id.d0], [true, expected, true, expected]);
}

if (process.env.E085_LV_INTEGRATION === '1') test('stock E085: IS at controller init follows committed flash, not the late RAM restore', async () => {
  let lab = await bootWithISRead(null, 0, 1);
  for (const [direction, next] of [['UP', 0], ['DOWN', 1]]) {
    for (const key of ['MENU', 'DOWN', 'RIGHT', 'DOWN', 'RIGHT', direction, 'OK', 'MENU']) press(lab, key);
    const snap = capture(lab);
    assert.deepEqual([snap.guiSuper, snap.guiState], [2, 3]);
    checkIS(lab, next);
    // The next boot writes the restored RAM through the guest's own bank
    // save. Remove the RAM snapshot before proving the flash-only result.
    lab = await bootWithISRead(lab.e.flashStateDoc(), 1 - next, next);
    const { flash } = lab.e.flashStateDoc();
    lab = await bootWithISRead({ flash }, next, next);
  }
});

if (fn) test('E085 constructor pairs CUSTOM as OK only from shooting and opens Picture Mode', async () => {
  const lab = await openLab(STOCK);
  const { e, cpu } = lab;
  patch(lab, ctor, readFileSync(fn));
  const link = Buffer.alloc(4);
  link.writeUInt32LE(ctor);
  patch(lab, 0x6f1e9284, link, Buffer.from('6205066f', 'hex'));
  const chain = [];
  for (const pc of [ctor, 0x6e85bef9, 0x6f060562]) {
    e.hook(pc, 'constructor chain', () => {
      assert.ok(chain.length < 3, 'repeated constructor');
      chain.push(pc);
    });
  }
  start(lab);
  assert.deepEqual(chain, [ctor, 0x6e85bef9, 0x6f060562]);
  assert.deepEqual([e.r32(0x605fd608), e.r16(0x605fd60c)], [ctor + 0x23, 1]);
  const events = [];
  e.hook(0x6e85beeb, 'translated keys', () => {
    if (cpu.R[0] >>> 24 === 2) events.push(cpu.R[0]);
  });
  function key(name, code) {
    press(lab, name);
    assert.deepEqual(events.splice(0), [0x02000000 | code, 0x02010000 | code]);
  }
  key('CUSTOM', 4);
  assert.equal(e.run({ maxLabMs: 2000, maxMs: 60000 }).why, 'labtime');
  const panel = capture(lab);
  assert.deepEqual([panel.guiSuper, panel.guiState, panel.picture], [4, 2, 2]);
  const rgb = display(e, panel.pixels).rgb;
  assert.equal(createHash('sha256').update(rgb).digest('hex'), 'a250a4da536a66d52b03096ae1e22bde7d5ec5ce59bf482e230b236b01c68a98');
  for (const tag of [0x3162, 0x92b2]) {
    const value = callAt(lab, A.getter, CALL.getter, { 0: tag, 1: 0, 4: 0 });
    assert.ok(value.ok);
    assert.equal(value.d0, 169);
  }
  key('RIGHT', 8);
  assert.equal(capture(lab).picture, 3);
  key('OK', 4);
  key('MENU', 0x89);
  const menu = capture(lab);
  assert.equal(menu.guiSuper, 3);
  key('CUSTOM', 11);
  assert.equal(capture(lab).screen, menu.screen);
  key('MENU', 0x89);
  assert.equal(capture(lab).guiSuper, 2);
});

if (curve) for (const valid of [true, false]) {
  test(`E085: native card RPC ${valid ? 'loads all 256 samples' : 'rejects a falling last sample'}`, async () => {
    const data = Buffer.alloc(528);
    data.write('LUT1');
    for (let i = 0; i < 256; i++) data.writeUInt16LE(i * 4, 16 + i * 2);
    if (!valid) data.writeUInt16LE(0, 526);
    const { img } = buildFat16({ entries: [{ name: 'DCIM', dir: { entries: [] } },
      { name: 'LOOKS', dir: { entries: [{ name: 'ART2.LUT', data }] } }] });
    const lab = await openLab(STOCK, { card: img });
    const { e, fw } = lab;
    patch(lab, loader, readFileSync(curve));
    patch(lab, A.lvWait, Buffer.from(jmpBytes(A.lvWait, loader)), Buffer.from(LV_ENTRY, 'hex'));
    e.w32(0x30600, 0);
    const calls = [];
    for (const pc of [0x6e7b7518, 0x6e7b75d8, 0x6e7b7540]) {
      e.hook(pc, 'file RPC', () => { calls.push(pc); });
    }
    start(lab);
    assert.deepEqual(calls, [0x6e7b7518, 0x6e7b75d8, 0x6e7b7540]);
    assert.equal(e.r32(0x30600), 1);
    assert.ok(data.equals(e.rd(0x31000, data.length)));
    const expected = Buffer.from(fw.rom.subarray(slot - BASE - 512, slot - BASE + 1024));
    assert.ok(!expected.subarray(512, 1024).equals(data.subarray(16)));
    if (valid) data.copy(expected, 512, 16);
    assert.ok(expected.equals(e.rd(slot - 512, expected.length)), 'selected curve and both neighbours');
    // Run the stock still and live selectors. Reading the intended address
    // alone would miss a loader that wrote a different slot than ART2 uses.
    assert.ok(stopAtIdle(lab));
    const selected = [];
    e.hook(0x6e7658dc, 'Y selector return', () => { selected.push(lab.cpu.R[4] >>> 0); });
    for (const mode of [69, 78]) {
      e.w8(0x3f008, mode);
      const result = callAt(lab, 0x6e76564c, [0xc0, 12], { 0: 0, 1: 0, 4: 0, 5: 0 });
      assert.ok(result.ok, result.why);
    }
    assert.deepEqual(selected, [slot, slot]);
  });
}
