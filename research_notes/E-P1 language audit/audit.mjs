// #164: what a non-English camera language meets in an E-P1 build, from the bytes. Block 1 holds every language pack the camera has
// (34, directory at its start: row r at 16*(r+2) = {flash address, length}); the camera copies the chosen one to 0xAFE5F100 (V: the lab's
// start-up, flash read length = pack length, for ja/en/zh-CN/zh-TW). Packs are pre-relocated for that base, so what any fixed address
// in the language RAM holds in each language is readable here without running the camera. Reports, for a build:
//   1. the header word (base + 16, the pack's own text table) of each pack: only English may hold 0xAFE8F234 (the guard's signal);
//   2. what the fixed-address readers get in each pack: the film-name EXIF stub (halfword loads), #17's film_name (byte loads), the
//      SD loader's compare (it writes only where the word equals the stock English pointer);
//   3. every English text the build edits (record or table entry), and what each pack shows for it (its own record).
//   node "research_notes/E-P1 language audit/audit.mjs" <build name>... [--json FILE]
import { readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

export const BANK = 0xafe5f100, ENGLISH = 0xafe8f234, B1 = 0xafc6f920, B0 = 0x6f191420, FLASH1 = 0x40700020;
export const LOOK_TEXTS = [58, 61, 60, 62, 59, 63];             // codes 69..74 (desc.s table order)
// the emulator's RAM (boot.mjs: 256 MiB at 0x60000000 and 0xA0000000, 64 KiB at 0, 64 KiB at 0x47000000); the camera's bus is U
export const inRam = p => (p >>> 28 === 6 || p >>> 28 === 10) || (p >>> 0) < 0x10000 || ((p - 0x47000000) >>> 0) < 0x10000;

export function packs(b1) {
  const out = [];
  for (let row = 0; ; row++) {
    const at = 16 * (row + 2), start = b1.readUInt32LE(at) - FLASH1, length = b1.readUInt32LE(at + 4);
    if (!b1.readUInt32LE(at) || start < 0 || start + length > b1.length) break;
    out.push({row, start, length, id:b1.readUInt32LE(start), code:b1.toString('latin1', start + 4, start + 7),
      table:b1.readUInt32LE(start + 16) >>> 0});
  }
  return out;
}

// a view of one pack as it lies in RAM from BANK on
export function packView(b1, pack) {
  const buf = b1.subarray(pack.start, pack.start + pack.length);
  const has = (a, n) => (a >>> 0) >= BANK && (a >>> 0) + n <= BANK + pack.length;
  return {
    has,
    u16: a => has(a, 2) ? buf.readUInt16LE((a >>> 0) - BANK) : null,
    u32: a => has(a, 4) ? buf.readUInt32LE((a >>> 0) - BANK) >>> 0 : null,
    text(a) {                      // a record {u16 n, u16 1, n x UTF-16}, or why not
      a >>>= 0;
      if (!has(a, 4)) return {where:'outside the pack'};
      if (a & 1) return {where:'odd'};
      const n = buf.readUInt16LE(a - BANK);
      if (!has(a, 4 + 2 * n)) return {n, where:'runs past the pack'};
      return {n, text:String.fromCharCode(...Array.from({length:n}, (_, i) => buf.readUInt16LE(a - BANK + 4 + 2 * i)))};
    },
  };
}

// What each reader of entry `text` of the fixed English table meets in one pack (I for the camera where the RAM content is not the pack)
export function fixedReader(view, text) {
  const p = view.u32(ENGLISH + 16 * text);
  if (p === null) return {p:null, stub:'entry past the pack: stale RAM (U)', screen:'entry past the pack: stale RAM (U)'};
  const rec = view.has(p, 4) ? view.text(p) : null;
  const named = r => r && r.text !== undefined && r.n >= 1 && r.n <= 31;
  // om-emu tests alignment before the map (ld16: fault 3 first), as the run of textlang-run.mjs shows for 0xFF515CFF
  const stub = p & 1 ? 'fault (misaligned)' : !inRam(p) ? 'fault (bus)' :
    rec ? (named(rec) ? `writes ${JSON.stringify(rec.text)}` : rec.n === undefined || rec.n === 0 || rec.n > 31 ? 'writes nothing' : rec.where) :
    'reads RAM outside the pack';
  const screen = !inRam(p) ? 'fault (bus)' : view.has(p, 4) ?
    (() => { const n = view.u16((p & ~1) >>> 0); return 'byte reads, in the pack' + (p & 1 ? ' (odd)' : n >= 1 && n <= 31 ? ` n ${n}: draws` : ': nothing'); })() :
    'reads RAM outside the pack';
  return {p, stub, screen};
}

// English texts the build edits: a table entry pointer changed, or a byte of the record it points to
export function editedTexts(stock1, built1, built0, count = 3000) {
  const tab = ENGLISH - B1, out = [];
  const where = (b, p) => {
    const c = ((p & 0x0fffffff) | 0x60000000) - B0;
    return (p >>> 0) >= B1 && (p >>> 0) < B1 + b.length ? [b, p - B1] : c >= 0 && c < built0.length ? [built0, c] : null;
  };
  const rec = (b, o) => { const n = b.readUInt16LE(o); return String.fromCharCode(...Array.from({length:n}, (_, i) => b.readUInt16LE(o + 4 + 2 * i))); };
  for (let i = 0; i < count; i++) {
    const was = stock1.readUInt32LE(tab + 16 * i) >>> 0, now = built1.readUInt32LE(tab + 16 * i) >>> 0;
    const w = where(built1, now);
    if (!w) continue;
    const [b, o] = w, n = b.readUInt16LE(o);
    let hit = was !== now;
    if (b === built1) for (let k = o; k < o + 6 + 2 * n && !hit; k++) hit = stock1[k] !== built1[k];
    if (hit) out.push({text:i, stock:rec(stock1, was - B1), now:rec(b, o), entry:now});
  }
  return out;
}

export function audit(stock, built) {
  const list = packs(built[1]);
  const edited = editedTexts(stock[1], built[1], built[0]);
  const english = list.find(p => p.code === 'ENU');
  const stockPtr = LOOK_TEXTS.map(t => stock[1].readUInt32LE(ENGLISH - B1 + 16 * t) >>> 0);
  const rows = list.map(pack => {
    const v = packView(built[1], pack);
    return {
      code:pack.code, id:pack.id, table:pack.table, length:pack.length, signal:pack.table === ENGLISH,
      readers:LOOK_TEXTS.map(t => ({text:t, ...fixedReader(v, t)})),
      loaderWrites:LOOK_TEXTS.filter((t, i) => v.u32(ENGLISH + 16 * t) === stockPtr[i]),
      shows:Object.fromEntries(edited.map(e => {
        const r = v.text(v.u32(pack.table + 16 * e.text) ?? 0);
        return [e.text, pack === english ? e.now : r.text ?? `<${r.where}>`];
      })),
    };
  });
  return {packs:rows, edited, signalUnique:rows.filter(r => r.signal).map(r => r.code)};
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const args = process.argv.slice(2), json = args.includes('--json') ? args[args.indexOf('--json') + 1] : null;
  const names = args.filter((a, i) => !a.startsWith('--') && args[i - 1] !== '--json');
  const root = resolve(import.meta.dirname, '../..'), lab = join(root, 'build/ep1-lab/lab');
  const fw = await import(pathToFileURL(join(lab, 'tools/emulator/dual/firmware.mjs')));
  const {applyOps} = await import(pathToFileURL(join(lab, 'firmware/ep1_patch.mjs')));
  const stock = fw.readFirmware(join(root, 'firmware/OLY_E_068_1402_0000_0000.BIN')).blocks;
  const all = {};
  for (const name of names) {
    const spec = JSON.parse(readFileSync(join(root, 'builds', name + '.json')));
    const r = all[name] = audit(stock, applyOps(stock, spec.ops));
    console.log(`\n## ${name}\n\n${r.packs.length} packs; header word 0x${ENGLISH.toString(16)} only in: ${r.signalUnique.join(', ')}`);
    console.log(`edited English texts: ${r.edited.map(e => `${e.text} ${JSON.stringify(e.stock)} -> ${JSON.stringify(e.now)}`).join('; ')}`);
    console.log(`\n| pack | EXIF stub, codes 69..74 | screen | SD loader writes |\n|---|---|---|---|`);
    for (const p of r.packs) {
      const s = p.readers.map(x => x.stub).join(' / '), c = p.readers.map(x => x.screen.replace('byte reads, in the pack', 'pack')).join(' / ');
      console.log(`| ${p.code} | ${s} | ${c} | ${p.code === 'ENU' ? 'its names (English)' : p.loaderWrites.length ? 'YES ' + p.loaderWrites : 'nothing'} |`);
    }
    console.log(`\n| pack | ${r.edited.map(e => e.text).join(' | ')} |\n|---|${r.edited.map(() => '---').join('|')}|`);
    for (const p of r.packs) console.log(`| ${p.code} | ${r.edited.map(e => String(p.shows[e.text]).replace(/\r.*/s, '…').replace(/\|/g, '/')).join(' | ')} |`);
  }
  if (json) writeFileSync(json, JSON.stringify(all, null, 1));
}
