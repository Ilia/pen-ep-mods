// #176: the film looks' SD loader (#131) on the running camera: LOOKS/ARTn.LUT files on a FAT16 card, read by the camera's own file
// service, reached from the live-view hook 0x6F559FF4 on real frame passes. Nothing is modelled but the card itself.
//   expected: every live pass calls the loader body 0x6F1B300C; each valid file's curve is in the camera's tables and its vignette in
//   the slot's record; a file that breaks the format (a gain above 1024, a falling curve) and a missing file leave the slot built in.
// Stock control: the same card, no loader: no file curve anywhere, no record.
import { openLab, runStart, A } from './live.mjs';
import { lookFile, tables } from './artvig.mjs';
import { BASE } from './lab.mjs';

export const SD_BODY = 0x6F1B300C, RECTAB = 0x6F1B3E84, TABLES = [0x6F2E0000, 0x6F338000];
export const RECTAB_SLOTS = [2, 1, 3, 4, 6, 5];               // RECTAB is by ART code 69..74

// a curve of its own per slot, so its place is found by content; valid slots 1, 2, 3 and 6, slot 4 absent, slot 5 invalid
export const curveOf = (slot) => Array.from({ length: 256 }, (_, i) => Math.min(1023, Math.round((i / 255) ** (0.6 + slot / 10) * 1000) + slot));
export function look(slot, { vignette = null, name = '', falling = false } = {}) {
  const b = lookFile({ vignette, name }), c = curveOf(slot);
  if (falling) c[200] = 5;
  c.forEach((v, i) => b.writeUInt16LE(v, 16 + 2 * i));
  return b;
}
export function files() {
  return { 1: look(1, { vignette: tables[1], name: 'VIG ONE' }), 2: look(2, { vignette: tables[2] }), 3: look(3, { name: 'PLAIN' }),
    5: look(5, { falling: true }), 6: look(6, { vignette: tables[6] }) };
}
export const VALID = [1, 2, 3, 6], VIGNETTE = [1, 2, 6];
export const cardTree = (f) => ({ entries: [{ name: 'LOOKS', dir: { entries: Object.entries(f).map(([n, data]) => ({ name: `ART${n}.LUT`, data: new Uint8Array(data) })) } }] });
export const hasLoader = (rom) => rom[SD_BODY - BASE] !== 0xff;

export function find(bytes, needle) {
  const out = [], b = Buffer.from(bytes);
  for (let i = b.indexOf(needle); i >= 0; i = b.indexOf(needle, i + 1)) out.push(i);
  return out;
}
export function record(vignette) {
  const r = Buffer.alloc(130);
  if (vignette) { r.writeUInt16LE(1); vignette.forEach((g, i) => r.writeUInt16LE(g, 2 + 2 * i)); }
  return r;
}

// one run: {loader, bodyHits, livePasses, curves: {slot: [addresses]}, records: {slot: hex}, errors, denied}
export async function runLooks(bin, { ms = 2500 } = {}) {
  const f = files(), lab = await openLab(bin, { ms, card: cardTree(f) }), { e } = lab, loader = hasLoader(lab.fw.rom);
  let bodyHits = 0;
  if (loader) e.hook(SD_BODY, 'sd-body', () => { bodyHits++; });
  const obs = runStart(lab), mem = e.rd(TABLES[0], TABLES[1] - TABLES[0]), out = { loader, bodyHits, passes: obs.waitEntries.length, obs, curves: {}, records: {}, cardReads: e.card.reads };
  for (const n of [1, 2, 3, 4, 5, 6]) {
    const c = Buffer.alloc(512); curveOf(n).forEach((v, i) => c.writeUInt16LE(v, 2 * i));
    out.curves[n] = find(mem, c).map((o) => TABLES[0] + o);
    if (loader) out.records[n] = Buffer.from(e.rd(e.r32(RECTAB + 4 * RECTAB_SLOTS.indexOf(n)), 130)).toString('hex');
  }
  return out;
}

export function looksChecks(r) {
  const live = r.obs.waitReturns.length, rows = [
    ['looks: the hook site returns on every pass with a card of look files', live > 50 && r.obs.waitReturns.every((x) => x.ok) && r.obs.backHits === r.passes, `${live} returns`],
    ['looks: the card is read, no new error-log code', r.cardReads > 0 && r.obs.denied === 0, `${r.cardReads} sectors`],
  ];
  if (!r.loader) return [...rows, ['looks (stock control): no file curve in the tables', Object.values(r.curves).every((l) => l.length === 0), '']];
  rows.push(['looks: every pass of the hook calls the loader body', r.bodyHits > 0 && r.passes - r.bodyHits <= 1, `${r.bodyHits} of ${r.passes}`]);
  for (const n of [1, 2, 3, 4, 5, 6]) {
    const want = VALID.includes(n);
    rows.push([`looks: ART ${n} ${want ? 'has its file\'s curve' : n === 4 ? 'without a file keeps its look' : 'with a falling curve keeps its look'}`, want ? r.curves[n].length >= 1 : r.curves[n].length === 0, r.curves[n].map((a) => a.toString(16)).join(' ')]);
    rows.push([`looks: ART ${n} vignette record`, r.records[n] === record(VIGNETTE.includes(n) ? tables[n] : null).toString('hex'), r.records[n]?.slice(0, 12) ?? '']);
  }
  return rows;
}
