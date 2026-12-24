// #42 icon check logic without an emulator; the replay itself runs in check_e068.mjs on the lab core.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { hidden, sites, states, stockBits, stockLevel, stockPicture, unhook } from './batticon.mjs';

const rec = {image:1390, image75:1391, colours:[255,1,4,2], colours75:[255,1,4,3]};

test('stock level: nothing off battery power, a full pack in mode 1 only with the power-on flag', () => {
  for (const l of [100,75,50,1]) { assert.equal(stockLevel(256,l,0,1),255); assert.equal(stockLevel(0x300,l,0,0),l); }
  assert.deepEqual([[1,0],[1,1],[0,0],[0,1]].map(([mode,on]) => stockLevel(512,100,mode,on)), [255,100,100,100]);
  assert.equal(stockLevel(512,0,0,1),255);
});
test('stock pictures: 75 has its own, every other level draws the first; only 100 and 75 set colours', () => {
  assert.deepEqual(stockPicture(100,rec), [1390,[255,1,4,2]]);
  assert.deepEqual(stockPicture(75,rec), [1391,[255,1,4,3]]);
  for (const l of [50,1,255]) assert.deepEqual(stockPicture(l,rec), [1390,[255,255,255,255]]);
});
test('stock icon bits', () => assert.deepEqual([100,75,50,1,255].map(stockBits), [[0x83,0],[0x81,0],[0,0x81],[0,0],[0,0]]));
test('hidden only with the hooks, the row ON and out of the warning band', () => {
  const all = [...states()];
  assert.equal(all.length, 3*5*4*2*2);
  assert.ok(all.every(s => !hidden(false,s.row,s.l)));
  assert.deepEqual([...new Set(all.filter(s => hidden(true,s.row,s.l)).map(s => `${s.row}:${s.l}`))], ['1:100','1:75','1:50','1:0']);
});
test('unhook puts back one hook and refuses an image without it', () => {
  const image = Buffer.alloc(0x400000), at = sites.bits[0]-0x6f191420;
  const out = unhook(image,'bits');
  assert.equal(out.toString('hex',at,at+5), sites.bits[1]);
  assert.equal(image[at], 0);
  assert.throws(() => unhook(out,'bits'), /no bits hook/);
});
