// #113 check logic on synthetic records; the replay itself runs in check_e068.mjs / artvig-run.mjs on the lab core.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { breakImage, checkBytes, checkStill, checkVignette, controlFor, ranges, stills, tables } from './artvig.mjs';

const base = 0x6f191420, OBJ = 0x60330000;
const shot = (slot, over = {}) => {
  const want = tables[slot][24] / 1024 * 200;
  const view = {corner:want, centre:200, chroma:true};
  return {code:{2:69, 5:74, 6:73}[slot], apply:1, build:[4032, 3024, 4032, 3024], table:0x6f1b3ac2, tableFor:0x6f1b3ac2, status:0, done:true,
    after:view, previews:[{a0:OBJ, ...view}], clears:[0], dither:2000, texture:slot === 5 ? 1 : 0, key:[{2:69, 5:74, 6:73}[slot], 17, 1],
    insns:1000, state:'s', ...over};
};
const still = id => stills.find(s => s.id === id);

test('the look tables: Q10, flat centre, non-increasing, distinct corners', () => {
  for (const t of Object.values(tables)) {
    assert.equal(t.length, 64);
    assert.deepEqual(t.slice(0, 3), [1024, 1024, 1024]);
    assert.ok(t.every((g, i) => g >= 0 && g <= 1024 && (i === 0 || g <= t[i - 1])));
  }
  assert.deepEqual(Object.values(tables).map(t => t[24]), [47, 512, 256]);
});

test('the stills: no-vignette ones first, both codes of each slot, an enable value other than 1', () => {
  assert.deepEqual(stills.slice(0, 2).map(s => s.on), [0, 0]);
  assert.deepEqual([...new Set(stills.map(s => s.code))].sort(), [69, 73, 74, 78, 83]);
  assert.ok(stills.some(s => s.on > 1));
  assert.equal(stills.find(s => s.id === 'art6-cached').code, stills[stills.findIndex(s => s.id === 'art6-cached') - 1].code);
});

test('a vignette still passes only with the slot table on photo and preview, luma only', () => {
  for (const slot of [2, 5, 6]) checkVignette(shot(slot), slot);
  const fails = [
    [{apply:0}, /vignette not applied/], [{build:null}, /vignette not applied/], [{table:0x6f1b3d02}, /slot's table/],
    [{status:1}, /1/], [{done:false}, /done/], [{after:{corner:9.18, centre:199, chroma:true}}, /centre/],
    [{after:{corner:9.18, centre:200, chroma:false}}, /chroma/], [{after:{corner:20, centre:200, chroma:true}}, /photo/],
    [{previews:[]}, /one preview/], [{previews:[{a0:0, corner:9.18, centre:200}]}, /object/],
    [{previews:[{a0:OBJ, corner:200, centre:200}]}, /preview/],
  ];
  for (const [over, why] of fails) assert.throws(() => checkVignette(shot(2, over), 2), why, JSON.stringify(over));
});

test('a still without a vignette must be the stock path plus five gate instructions, same memory and preview', () => {
  const s = still('art2-none'), ctl = shot(2, {apply:0, key:[69, 17, 1]});
  checkStill(s, {...ctl, insns:1005}, ctl);
  assert.throws(() => checkStill(s, {...ctl, insns:1000}, ctl), /stock path plus the gate/);
  assert.throws(() => checkStill(s, {...ctl, insns:1005, state:'t'}, ctl), /memory/);
  assert.throws(() => checkStill(s, {...ctl, insns:1005, apply:1}, ctl), /vignette code ran/);
  assert.throws(() => checkStill(s, {...ctl, insns:1005, previews:[]}, ctl), /preview/);
  assert.throws(() => checkStill(s, {...ctl, insns:1005, key:[0, 65535, 0]}, ctl), /map key/);
});

test('ART 2 / ART 5 rebuild from a cleared header at 4032 x 3024; ART 5 makes its grain every time', () => {
  checkStill(still('art2'), shot(2), null);
  checkStill(still('art5'), shot(5), null);
  assert.throws(() => checkStill(still('art2'), shot(2, {clears:[]}), null), /cleared header/);
  assert.throws(() => checkStill(still('art2'), shot(2, {clears:[5]}), null), /cleared header/);
  assert.throws(() => checkStill(still('art2'), shot(2, {dither:0}), null), /cleared header/);
  assert.throws(() => checkStill(still('art2'), shot(2, {build:[1280, 960, 1280, 960]}), null), /4032 x 3024/);
  assert.throws(() => checkStill(still('art5'), shot(5, {texture:0}), null), /grain/);
});

test('Pin Hole reuses the map only after a Pin Hole still with the same key', () => {
  checkStill(still('art6-after-art2'), shot(6), null);
  checkStill(still('art6-cached'), shot(6, {clears:[], dither:0}), null);
  assert.throws(() => checkStill(still('art6-after-art5'), shot(6, {clears:[], dither:0}), null), /reused/);
  assert.throws(() => checkStill(still('art6-cached'), shot(6), null), /rebuilt/);
});

test('the bytes may change only inside the #113 runs', () => {
  const ctl = Buffer.alloc(0x400000, 0xff), cand = Buffer.from(ctl);
  assert.throws(() => checkBytes(cand, ctl), /no #113 bytes/);
  for (const [a, n] of ranges) cand.fill(0, a - base, a - base + n);
  assert.equal(checkBytes(cand, ctl), 64);
  cand[ranges[0][0] - base + 54] = 0;
  assert.throws(() => checkBytes(cand, ctl), /0x6f1b3fc8 changed/);
  assert.throws(() => checkBytes(cand.subarray(1), ctl));
});

test('the broken images: the gate flipped, the plain jmp of rc1-rc3; refused on an image without the gate', () => {
  const img = Buffer.alloc(0x400000);
  img[0x6f1b3f9a - base] = 0xc9;
  assert.equal(breakImage(img, 'gate')[0x6f1b3f9a - base], 0xc8);
  assert.equal(breakImage(img, 'plain').toString('hex', 0x6f56f89a - base, 0x6f56f89f - base), 'dce446c4ff');
  assert.equal(img[0x6f1b3f9a - base], 0xc9, 'the original is left alone');
  assert.throws(() => breakImage(Buffer.alloc(0x400000), 'gate'), /not a #113 gate/);
});

test('the control is the candidate without #113, and the #113 bytes must be the camera-passed ones', () => {
  const before = Buffer.alloc(0x400000, 0xff), passed = Buffer.from(before);
  for (const [a, n] of ranges) passed.fill(7, a - base, a - base + n);
  const cand = Buffer.from(passed);
  cand[100] = 1;                                                                 // something else the later build adds
  const ctl = controlFor(cand, before, passed);
  assert.equal(ctl[100], 1);
  assert.equal(checkBytes(cand, ctl), 64);
  assert.equal(cand[ranges[0][0] - base], 7, 'the candidate is left alone');
  cand[ranges[1][0] - base] = 8;
  assert.throws(() => controlFor(cand, before, passed), /not the camera-passed ones/);
});
