// #131 check logic on synthetic records; the replay itself runs in artvig-run.mjs on the lab core.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { breakImage, base, checkStill, checkVignette, ratioOf, slotOf, stills, tables } from './artvig.mjs';

const OBJ = 0x60530000, IMAGE = 0x61e2d260;
const byId = id => stills.find(s => s.id === id);
const shot = (s, over = {}) => {
  const view = {corner:tables[slotOf[s.code]][24] / 1024 * 200, centre:200, chroma:true};
  return {code:s.code, table:0x6f1b3a02, tableFor:0x6f1b3a02, image:IMAGE, status:0, done:true, build:[4032, 3024, 4032, 3024], texture:s.grain ?? 0,
    blendSaw:[true], order:[...(s.map === 'new' ? ['clear'] : []), 'build', 'apply', 'write-back', 'preview'], dither:s.map === 'new' ? 2000 : 0,
    after:view, previews:[{a0:OBJ, ...view}], key:[s.code, 17, s.aspect ?? 1], insns:1000, state:'s', ...over};
};
const stockShot = (s, over = {}) => ({...shot(s), order:['develop', 'preview'], dither:0, insns:1000 + (s.extra ?? 0), ...over});

test('look tables: Q10, flat centre, non-increasing, a corner per slot', () => {
  for (const t of Object.values(tables)) {
    assert.equal(t.length, 64);
    assert.deepEqual(t.slice(0, 3), [1024, 1024, 1024]);
    assert.ok(t.every((g, i) => g >= 0 && g <= 1024 && (i === 0 || g <= t[i - 1])));
  }
  assert.equal(new Set(Object.values(tables).map(t => t[24])).size, 6);
});

test('the stills cover all six slots on, the four stock-buffered codes, both grain cases', () => {
  assert.deepEqual([...new Set(stills.filter(s => s.on).map(s => slotOf[s.code]))].sort(), [1, 2, 3, 4, 5, 6]);
  for (const c of [69, 74, 78, 83]) assert.ok(stills.some(s => s.code === c && s.on));
  assert.deepEqual(stills.filter(s => s.code === 74).map(s => [s.on, s.grain]), [[0, 1], [0, 0], [1, 1], [1, 1]]);
});

test('a vignette still passes only with its table, order, picture and map state', () => {
  for (const s of stills.filter(x => x.on)) checkStill(s, shot(s), {});
  const s = byId('art5-again');
  for (const [over, why] of [[{order:['develop', 'preview']}, /not applied/], [{table:1}, /slot's table/], [{status:1}, /status/], [{done:false}, /done/],
    [{image:0xa1e2d260}, /cached alias/], [{order:['clear', 'build', 'apply', 'preview', 'write-back']}, /order/], [{after:{corner:100, centre:199, chroma:true}}, /centre/],
    [{after:{corner:100, centre:200, chroma:false}}, /chroma/], [{after:{corner:200, centre:200, chroma:true}}, /photo/],
    [{previews:[{a0:0, corner:100, centre:200}]}, /one preview/], [{previews:[{a0:OBJ, corner:200, centre:200}]}, /preview: corner/],
    [{build:[2016, 1512, 2016, 1512]}, /4032 x 3024/], [{order:['build', 'apply', 'write-back', 'preview'], dither:0}, /map/]])
    assert.throws(() => checkVignette(s, shot(s, over)), why);
});

test('key and grain: a stale key, a missing texture or the map read as grain fail', () => {
  const s = byId('art5-again');
  assert.throws(() => checkStill(s, shot(s, {key:[69, 17, 1]}), {}), /key/);
  assert.throws(() => checkStill(s, shot(s, {texture:0}), {}), /grain textures/);
  assert.throws(() => checkStill(s, shot(s, {blendSaw:[false]}), {}), /grain blend/);
});

test('a slot without a vignette is stock (ART 2 / 5) or takes the direct path', () => {
  const s = byId('art2-off'), ctl = stockShot(s, {insns:1000});
  checkStill(s, stockShot(s), ctl);
  for (const [over, why] of [[{order:['apply']}, /vignette code ran/], [{previews:[]}, /preview/], [{state:'t'}, /memory/], [{insns:1000}, /gates/]])
    assert.throws(() => checkStill(s, stockShot(s, over), ctl), why);
  const d = byId('art1-off');
  checkStill(d, stockShot(d, {order:[]}), {});
  assert.throws(() => checkStill(d, stockShot(d), {}), /direct path/);
});

test('breakImage changes the named bytes and refuses an image already broken', () => {
  const main = Buffer.alloc(0x6f5a0000 - base);
  const bad = breakImage(main, 'texture');
  assert.equal(bad.subarray(0x6f59d0cd - base, 0x6f59d0d5 - base).toString('hex'), 'a04ac812a053c80e');
  assert.throws(() => breakImage(bad, 'texture'), /already broken/);
  main[0x6f59cbae - base] = 0xdc;
  assert.equal(breakImage(main, 'plain').readInt32LE(0x6f59cbaf - base), -20);
  assert.equal(breakImage(main, 'key')[0x6f59cf50 + 9 - base], 0xca);
});

test('ratioOf', () => assert.equal(ratioOf({corner:50, centre:200}), 0.25));
