// Camera finding 2026-12-26 (#134): four stray boxes over the picture while IMAGE ASPECT is selected in Live Control. The camera's own GUI
// draws Live Control in the lab; keys walk it: White Balance, IMAGE ASPECT through every value and round, PICTURE MODE through every
// value (P). The drawn plane (4-bit pixels, 320 x 240) is compared with a screen built from STOCK pixels only:
//   the strip's frame and arrows   stock's White Balance strip: the 7-place frame a list of more than 7 entries has (#134, #133 as E-P1 2.7)
//   the cells of stock's values    stock's own aspect / picture mode strip, selected or not
//   everything else                stock's screen of the same row
// New values (5:4 2:1 21:9 XPN, the six looks) must draw something of their own, each different, in the strip, the column cell and the
// label, and nothing anywhere else. Modelled: S-DIAL, the mode dial's value at 0x6F3BF9A0 (3 = P, 7 = iAUTO, 6 = M is the lab's own).
import { openLab } from './live.mjs';

export const DIAL = { P: 3, iAUTO: 7 }, W = 320, H = 240, WB = 11;             // WB: stock's White Balance list, 11 entries
const STEP = 39, X0 = 40, CELL = [-14, 24];                                     // the 7-place strip; a cell from its icon's x
// (the column between two cells is the selected neighbour's border: it comes from the frame shot)
const STRIP_Y = 207, LABEL = [178, 202, 60, 262], ICON = [210, 236, -11, 22];   // [y0, y1, x0, x1]; ICON's x from the icon's x
export const ASPECTS = ['4:3', '16:9', '3:2', '6:6', '5:4', '2:1', '21:9', 'XPN'];
export const MODES = ['1', '2', '3', '4', '5', 'M', 'C', 'ART1', 'ART2', 'ART3', 'ART4', 'ART5', 'ART6'];
// a row: its place in the column (y), its entries, how many of them stock has, stock's strip (first icon x, step), the walk's first entry
export const ROWS = {
  aspect: { y: 142, entries: ASPECTS, stock: 4, x: 89, step: 45, start: 0 },
  mode: { y: 30, entries: MODES, stock: 7, x: 40, step: 39, start: 2 },
};

// [name of the shot, key] from Live Control's opening, which selects White Balance
export function walk(mode) {
  const s = [['wb0', 'ok']];
  for (let i = 1; i <= WB; i++) s.push([`wb${i}`, 'right']);
  s.push(['-', 'down'], ['-', 'down'], ['aspect0', 'down']);
  for (let i = 1; i <= ASPECTS.length; i++) s.push([`aspect${i}`, 'right']);
  if (mode === 'P') {
    s.push(['-', 'up'], ['-', 'up'], ['-', 'up'], ['mode0', 'up']);
    for (let i = 1; i <= MODES.length; i++) s.push([`mode${i}`, 'right']);
  }
  return s;
}

export async function runLiveControl(bin, mode) {
  const lab = await openLab(bin), { e, cpu } = lab, shots = {};
  e.hook(0x6F3BF9A0, 'S-DIAL', () => { cpu.R[1] = cpu.R[3] = DIAL[mode]; });
  const plane = () => {
    const b = e.rd(((e.store.get(0x9BE00038) & 0x3fffffff) | 0x40000000) >>> 0, 480 * H), px = Buffer.alloc(W * H);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const v = b[y * 480 + (x >> 1)]; px[y * W + x] = x & 1 ? v >> 4 : v & 15; }
    return px;
  };
  let t = 2000;
  for (const [name, key] of walk(mode)) {
    e.at(t, () => e.press(key)); e.at(t + 60, () => e.release(key));
    if (name !== '-') e.at(t + 330, () => { shots[name] = plane().toString('base64'); });
    t += 400;
  }
  const r = e.run({ maxLabMs: t, maxMs: 3600_000 });
  return { mode, stop: r.why, shots };
}

const shot = (run, name) => Buffer.from(run.shots[name] ?? '', 'base64');
const inBox = (x, y, [y0, y1, x0, x1]) => y >= y0 && y < y1 && x >= x0 && x < x1;
const crop = (p, [y0, y1, x0, x1]) => Buffer.concat(Array.from({ length: y1 - y0 }, (_, i) => p.subarray((y0 + i) * W + x0, (y0 + i) * W + x1)));
const blank = (b) => b.every((v) => v === b[0]);
// the first entry shown when entry i of n is selected: the selection stays on the sixth place until the end of the list
export const firstShown = (i, n) => Math.min(Math.max(i - 5, 0), n - 7);
// stock's White Balance strip with the same arrows and the same selected place: no left arrow at the start, no right one at the end
export const frameShot = (i, n) => { const f = firstShown(i, n); return `wb${f === 0 ? i : f === n - 7 ? WB - n + i : 6}`; };

// stock's shot of a row with entry `v` selected (or, not selected, one with another entry selected)
const stockShot = (row, v, selected) => `${row}${(((selected ? v : v + 3) - ROWS[row].start) % ROWS[row].stock + ROWS[row].stock) % ROWS[row].stock}`;

// the expected screen for step i of a row's walk: want[pixel], -1 = a new value's own drawing (its boxes in `own`)
export function expected(stock, row, i) {
  const r = ROWS[row], n = r.entries.length, v = (r.start + i) % n, first = firstShown(v, n), known = v < r.stock;
  const want = Int16Array.from(shot(stock, `${row}${i}`)), frame = shot(stock, frameShot(v, n)), own = {};
  const COLUMN = [r.y, r.y + 29, 275, W];
  const fill = ([y0, y1, x0, x1], from) => { for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) want[y * W + x] = from(x, y); };
  fill([STRIP_Y, H, 0, W], (x, y) => frame[y * W + x]);
  for (let k = 0; k < 7; k++) {
    const e = first + k, sel = e === v, src = e < r.stock ? e : 0, p = shot(stock, stockShot(row, src, sel)), at = X0 + STEP * k, from = r.x + r.step * src;
    fill([STRIP_Y, H, at + CELL[0], at + CELL[1]], (x, y) => p[y * W + from + x - at]);
    if (e >= r.stock) { const box = [ICON[0], ICON[1], at + ICON[2], at + ICON[3]]; fill(box, () => -1); own[`${r.entries[e]}${sel ? ' selected' : ''}`] = box; }
  }
  const p = known ? shot(stock, stockShot(row, v, true)) : null;
  for (const [name, box] of [['label', LABEL], ['column', COLUMN]]) {
    fill(box, (x, y) => (known ? p[y * W + x] : -1));
    if (!known) own[name] = box;
  }
  return { want, own, value: r.entries[v] };
}

// '' or what is wrong with one screen
export function screenFault(p, { want, own }) {
  if (p.length !== W * H) return 'no screen';
  let n = 0, x0 = W, x1 = 0, y0 = H, y1 = 0;
  for (let i = 0; i < want.length; i++) if (want[i] >= 0 && p[i] !== want[i]) { const x = i % W, y = (i - x) / W; n++; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  if (n) return `${n} wrong pixels in x ${x0}-${x1}, y ${y0}-${y1}`;
  const empty = Object.entries(own).filter(([, box]) => blank(crop(p, box))).map(([k]) => k);
  return empty.length ? `nothing drawn for ${empty.join(', ')}` : '';
}

// does the image give a row more entries than stock? then it is judged as designed, else it must be stock's screens
const longer = (run, row) => Object.keys(run.shots).some((k) => k.startsWith(row)) && !shot(run, `${row}${ROWS[row].stock}`).equals(shot(run, `${row}0`)) && !crop(shot(run, `${row}${ROWS[row].stock}`), LABEL).equals(crop(shot(run, `${row}0`), LABEL));

export function liveControlChecks(run, stock) {
  const rows = [], bad = [];
  for (let i = 0; i <= WB; i++) if (!shot(run, `wb${i}`).equals(shot(stock, `wb${i}`))) bad.push(i);
  rows.push([`Live Control (${run.mode}): White Balance screens as stock`, run.stop === 'labtime' && shot(run, 'wb0').length === W * H && !bad.length, `${WB + 1} screens${bad.length ? `, differ: ${bad.join(' ')}` : ''}`]);
  for (const [row, title] of [['aspect', 'IMAGE ASPECT'], ['mode', 'PICTURE MODE']]) {
    if (!stock.shots[`${row}0`]) continue;
    const n = ROWS[row].entries.length, ours = longer(run, row), faults = [], seen = new Map();
    for (let i = 0; i <= n; i++) {
      const p = shot(run, `${row}${i}`);
      if (!ours) { if (!p.equals(shot(stock, `${row}${i}`))) faults.push(`step ${i}: not stock's screen`); continue; }
      const w = expected(stock, row, i), f = screenFault(p, w);
      if (f) faults.push(`${w.value}: ${f}`);
      if (w.own.label) seen.set(w.value, crop(p, w.own.label).toString('hex') + crop(p, w.own.column).toString('hex'));
    }
    if (new Set(seen.values()).size !== seen.size) faults.push('two new values look the same');
    rows.push([`Live Control (${run.mode}): ${title} ${ours ? `${n} values, the strip as designed, nothing else drawn` : 'as stock'}`, !faults.length, faults.length ? `${faults.length} faults: ${faults[0]}` : `${n + 1} screens`]);
  }
  return rows;
}
