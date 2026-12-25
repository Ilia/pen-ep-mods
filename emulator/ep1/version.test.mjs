import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import test from 'node:test';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import { checkVersion, weightsAt } from './version.mjs';

const root = resolve(import.meta.dirname, '../..'), lab = resolve(root, 'build/ep1-lab/lab');
const stockFile = resolve(root, 'firmware/OLY_E_068_1402_0000_0000.BIN');
const present = existsSync(stockFile) && existsSync(lab);

test('#179: the self-check table is found once or refused', () => {
  const image = (...tables) => { const b = Buffer.alloc(0x1a4be0); for (const [at,...bytes] of tables) Buffer.from(bytes).copy(b,at); return b; };
  assert.equal(weightsAt(image([0x1a2f00,2,1,1,0x40])), 0x1a2f00);
  for (const bad of [image(), image([0x1a2f00,2,1,1,0x40],[0x1a3000,1,1,1,0x40]), image([0x100,2,1,1,0x40])])
    assert.throws(() => weightsAt(bad), /one self-check table/);
});

test('#179: the screen shows the digit the self-check computed; a wrong, failed or missing one is seen', {skip:!present}, async () => {
  process.env.OM3_REPO = lab; process.env.OM3_EMU = resolve(root, 'build/ep1-lab/core/emu');
  const load = path => import(pathToFileURL(resolve(lab, path)));
  const fw = await load('tools/emulator/dual/firmware.mjs'), {applyOps} = await load('firmware/ep1_patch.mjs');
  const core = await fw.loadCore(), stock = fw.readFirmware(stockFile);
  const main = name => applyOps(stock.blocks, JSON.parse(readFileSync(resolve(root, `builds/${name}.json`))).ops)[0];
  const six = main('e-p1-v27-overlays16'), seven = Buffer.from(six), at = weightsAt(six);
  assert.equal(at + 0x6f191420, 0x6f33506c);
  seven[at] = 2;
  assert.deepEqual(checkVersion(core, six, {expected:['2','6'], computed:true}), {idle:'2.5', digit:'6', body:'2.6', again:'2.?', wrong:'2.5'});
  assert.deepEqual(checkVersion(core, seven, {expected:['2','7'], computed:true}), {idle:'2.5', digit:'7', body:'2.7', again:'2.?', wrong:'2.8'});
  assert.deepEqual(checkVersion(core, main('e-p1-v26'), {expected:['2','6'], computed:false}), {idle:'2.5', digit:'6', body:'2.6', again:'2.6'});
  // a release with the digit of the beta, and the beta with the release's
  assert.throws(() => checkVersion(core, six, {expected:['2','7'], computed:true}), /'6', this build must show BODY 2\.7/);
  assert.throws(() => checkVersion(core, seven, {expected:['2','6'], computed:true}), /'7', this build must show BODY 2\.6/);
  assert.throws(() => checkVersion(core, seven, {expected:['3','7'], computed:true}), /FIRMWARE screen/);
  // the stub returns before it writes (movbu d0,(0xaf36da73) -> 6 x nop): the image's own 5 stays
  const silent = Buffer.from(seven);
  silent.fill(0xcb, 0x205e7, 0x205ed);
  assert.throws(() => checkVersion(core, silent, {expected:['2','7'], computed:true}), /'5', this build must show/);
  // a constant 7 instead of the computed digit would hide a failed self-check: `mov 0x37,d0` + nops over the call of sdk_init
  const constant = Buffer.from(seven);
  Buffer.from('8037cbcbcbcbcb','hex').copy(constant, 0x205e0);
  assert.throws(() => checkVersion(core, constant, {expected:['2','7'], computed:true}), /a failed self-check shows/);
});
