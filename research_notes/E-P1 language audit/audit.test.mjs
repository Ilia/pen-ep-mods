// Tests of audit.mjs on a synthetic block 1 (two packs) and block 0.   node --test "research_notes/E-P1 language audit/audit.test.mjs"
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { B1, BANK, ENGLISH, FLASH1, LOOK_TEXTS, audit, editedTexts, fixedReader, inRam, packView, packs } from './audit.mjs';

const ENG_START = 0x1000, PACK = 0x32000;
// block 1: directory rows 0 (ENU, at its RAM place as on the camera) and 1 (XXX); each pack {id, code, ..., +16 table}
function block1({other = {}, editText} = {}) {
  const b = Buffer.alloc(ENG_START + 2 * PACK + 0x100);
  const pack = (row, start, id, code, table, fill) => {
    b.writeUInt32LE(FLASH1 + start, 16 * (row + 2)); b.writeUInt32LE(PACK, 16 * (row + 2) + 4);
    b.writeUInt32LE(id, start); b.write(code, start + 4, 'latin1'); b.writeUInt32LE(table, start + 16);
    fill(start);
  };
  const rec = (start, a, s) => { const o = start + a - BANK; b.writeUInt16LE(s.length, o); b.writeUInt16LE(1, o + 2); [...s].forEach((c, i) => b.writeUInt16LE(c.charCodeAt(0), o + 4 + 2 * i)); };
  pack(0, ENG_START, 1, 'ENU', ENGLISH, start => LOOK_TEXTS.concat(500).forEach((t, i) => {
    const a = BANK + 0x100 + 0x40 * i;
    b.writeUInt32LE(a, start + ENGLISH + 16 * t - BANK); rec(start, a, editText && t === 500 ? editText : 'LOOK' + t);
  }));
  pack(1, ENG_START + PACK, 0, 'XXX', BANK + 0x2000, start => {
    LOOK_TEXTS.forEach((t, i) => b.writeUInt32LE(other[t] ?? 0x76777f52, start + ENGLISH + 16 * t - BANK));
    const a = BANK + 0x3000; b.writeUInt32LE(a, start + 0x2000 + 16 * 500); rec(start, a, 'OTHER500');
    rec(start, BANK + 0x400, 'SWEDISH');
  });
  return b;
}
// the English pack must sit at its RAM address in block 1 for editedTexts (ENGLISH - B1): put it there
function placed(b) {
  const out = Buffer.alloc(ENGLISH - B1 + 0x2000 + 0x40000);
  const at = ENGLISH - B1 - (ENGLISH - BANK);
  b.copy(out, 0, 0, ENG_START);
  b.copy(out, at, ENG_START, ENG_START + PACK);
  b.copy(out, at + PACK, ENG_START + PACK, ENG_START + 2 * PACK);
  out.writeUInt32LE(FLASH1 + at, 32); out.writeUInt32LE(FLASH1 + at + PACK, 48);
  return out;
}

test('inRam: the emulator\'s map', () => {
  assert.ok(inRam(0x60000000) && inRam(0xafe8f234) && inRam(0x16) && inRam(0x47000010));
  assert.ok(!inRam(0x76777f52) && !inRam(0x00490045) && !inRam(0x13333333) && !inRam(0x47010000));
});

test('packs and packView read the directory and records', () => {
  const b = block1(), list = packs(b);
  assert.deepEqual(list.map(p => [p.code, p.table === ENGLISH]), [['ENU', true], ['XXX', false]]);
  const v = packView(b, list[1]);
  assert.equal(v.u32(BANK - 4), null);
  assert.equal(v.u16(BANK + PACK), null);
  assert.deepEqual(v.text(BANK + 0x3000), {n:8, text:'OTHER500'});
  assert.deepEqual(v.text(BANK + 0x3001), {where:'odd'});
  assert.deepEqual(v.text(BANK - 0x10), {where:'outside the pack'});
  b.writeUInt16LE(10, ENG_START + 2 * PACK - 8);
  assert.equal(v.text(BANK + PACK - 8).where, 'runs past the pack');
});

test('fixedReader: each verdict of the stub and the screen', () => {
  const b = block1({other:{58:0x76777f52, 61:0xff515cff, 60:BANK + 0x400, 62:0x67130102, 59:BANK + 0x401, 63:BANK + 0x3000}});
  const v = packView(b, packs(b)[1]);
  const r = t => fixedReader(v, t);
  assert.deepEqual([r(58).stub, r(58).screen], ['fault (bus)', 'fault (bus)']);
  assert.deepEqual([r(61).stub, r(61).screen], ['fault (misaligned)', 'fault (bus)']);
  assert.deepEqual([r(60).stub, r(60).screen], ['writes "SWEDISH"', 'byte reads, in the pack n 7: draws']);
  assert.deepEqual([r(62).stub, r(62).screen], ['reads RAM outside the pack', 'reads RAM outside the pack']);
  assert.match(r(59).stub, /misaligned/); assert.match(r(59).screen, /odd/);
  b.writeUInt16LE(0, ENG_START + PACK + 0x400);
  assert.deepEqual([r(60).stub, r(60).screen], ['writes nothing', 'byte reads, in the pack: nothing']);
  const short = {...packs(b)[1], length:0x100};
  assert.match(fixedReader(packView(b, short), 58).stub, /past the pack/);
});

test('editedTexts and audit: an edited record, the signal, the loader compare', () => {
  const stock = placed(block1()), built = placed(block1({editText:'PEAKING'}));
  const b0 = Buffer.alloc(16);
  const e = editedTexts(stock, built, b0, 600);
  assert.deepEqual(e.map(x => [x.text, x.stock, x.now]), [[500, 'LOOK500', 'PEAKING']]);
  const sameStock = placed(block1({other:{58:BANK + 0x100}}));          // XXX holds the English pointer of text 58 there
  const r = audit([b0, stock], [b0, sameStock]);
  assert.deepEqual(r.signalUnique, ['ENU']);
  assert.deepEqual(r.packs[1].loaderWrites, [58]);
  assert.equal(r.packs[0].readers[0].stub, 'writes "LOOK58"');
  const r2 = audit([b0, stock], [b0, built]);
  assert.deepEqual([r2.packs[0].shows[500], r2.packs[1].shows[500]], ['PEAKING', 'OTHER500']);
  // a table pointer into block 0 (the #89 labels) is followed there
  const moved = Buffer.from(built), b0l = Buffer.alloc(0x100);
  b0l.writeUInt16LE(3, 0x10); b0l.writeUInt16LE(1, 0x12); b0l.write('F\0O\0O\0', 0x14, 'latin1');
  moved.writeUInt32LE(0xaf191430, ENGLISH - B1 + 16 * 500);
  assert.deepEqual(editedTexts(stock, moved, b0l, 600).map(x => x.now), ['FOO']);
});
