// Watch the stock formatter and the actual GUI text submission. A marker
// in flash alone cannot establish which component the user sees change.
import assert from 'node:assert/strict';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { STOCK } from '../check_e085_lv.mjs';
import { boot, display, plane, press } from './session.mjs';

const image = process.env.E085_EXIF_IMAGE;
const format = 0x6f0584cd, draw = 0x6f058515;

async function firmwareScreen(file, modified) {
  const lab = await boot(file);
  const { e, cpu } = lab;
  for (const at of [0x6f0583a6, 0x6f05842a, 0x6f0584ae]) {
    assert.equal(e.r32(at), 0x6f188808, 'other component version format');
  }
  const body = modified ? 0x6ea7f000 : 0x6f188808;
  assert.equal(e.r32(0x6f058326), body);
  const calls = [];
  setProbes([format, draw], pc => {
    // The stock pointer is shared. Component zero is BODY even if
    // an attached accessory happens to have the same version string.
    if (cpu.R[3] !== 0) return;
    const sp = cpu.R[cpu.SP];
    const ptr = pc === format ? e.r32(sp + 4) : cpu.R[5];
    const text = Buffer.from(e.rd(ptr, 12)).toString('utf16le').split('\0')[0];
    if (pc === format) {
      // The BODY label is display-only. Its two native inputs must
      // still describe the original firmware, even on the 2.7 screen.
      assert.equal(cpu.R[4], cpu.R[2] + 928, 'native Firmware text buffer');
      calls.push([pc, ptr, text, cpu.R[4], e.r32(sp + 8), e.r32(sp + 12)]);
    } else {
      calls.push([pc, ptr, text]);
    }
  });
  try {
    for (const key of 'MENU DOWN DOWN DOWN RIGHT DOWN RIGHT DOWN OK DOWN DOWN DOWN DOWN RIGHT'.split(' ')) {
      press(lab, key);
    }
  } finally {
    setProbes([], null);
  }
  assert.ok(calls.length > 0, 'BODY version format call');
  for (let i = 0; i < calls.length; i += 2) {
    const dest = calls[i][3];
    assert.deepEqual(calls[i], [format, body, modified ? '2.7' : '%X.%X', dest, 1, 6]);
    assert.deepEqual(calls[i + 1], [draw, dest, modified ? '2.7' : '1.6']);
  }
  return Buffer.from(display(e, plane(e)).rgb);
}

if (image) test('E085: Setup shows BODY 2.7 and preserves the other component formats', async () => {
  const stock = await firmwareScreen(STOCK, false);
  const candidate = await firmwareScreen(image, true);
  assert.ok(!stock.equals(candidate), 'unchanged Firmware screen');
});
