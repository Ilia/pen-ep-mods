// #129 #130 #136 E5 / W4 on real live-view passes: an edge is kept in the camera's three frame buffers, the plane 0xAEDF0400 is watched
// while the mov task passes the hook site.
//   off   PEAKING and ZEBRA OFF: nothing of ours on the plane (stock's answer in every case)
//   peak  PEAKING ON, MF: marks (index 4 or 5) at the edge and nowhere else; the flat halves stay clean
//   zebra ZEBRA ON: marks (index 6 or 5) in the bright half only
// and in every case, once settled, no pixel changes during a pass (flicker), and the bytes beside the plane are untouched.
// Supplied: the settings (prm answers), MF in TAKEFCS_MF, the frame bytes (Y0 Y1 Cb Cr, 960 x 240 samples, pitch 3840: 3 samples a plane
// column). The exact cell rule is the build's own C model test (#129 S1); this checks the real path.
import { openLab, A, AIDS, CELLS } from './live.mjs';

export const EDGE = 160, REACH = 3, DARK = 60, BRIGHT = 245;              // plane column of the edge
export const TAGS = { peaking: 0x9A21, zebra: 0x81F1 };
// the marks body's region (#129: 0x6F354600-0x6F354DFF, 0xFF in stock): a build that fills it draws
export const hasMarks = (main) => main[0x6F354600 - 0x6F181420] !== 0xff;
// The edge lies 2 samples inside cell 80 (plane columns 160-161): the cell rule compares a cell's luma samples 0 and 3 (sa.S), so an edge
// exactly on a cell boundary is in no cell and is never marked (found on the first marks build, e-p2-v27-sdk, 2026-12-25)
export function frame() {
  const b = new Uint8Array(3840 * 240);
  for (let y = 0; y < 240; y++) for (let s = 0; s < 960; s += 2) {
    const o = y * 3840 + 4 * (s >> 1), v = s < EDGE * 3 + 2 ? DARK : BRIGHT;
    b[o] = v; b[o + 1] = v; b[o + 2] = 128; b[o + 3] = 128;
  }
  return b;
}
// what is on the plane: counts per index and the columns the marks span
export function survey(plane) {
  const counts = {}; let lo = 320, hi = -1;
  plane.forEach((v, i) => { if (!v) return; counts[v] = (counts[v] ?? 0) + 1; const x = i % 320; lo = Math.min(lo, x); hi = Math.max(hi, x); });
  return { counts, lo, hi };
}

export async function runMarks(bin, mode, { settleMs = 1100, passes = 3 } = {}) {
  const lab = await openLab(bin, {}), { e, cpu } = lab, prev = e.hooks.get(A.prmGet)?.fn;
  const want = { [TAGS.peaking]: mode === 'peak' ? 1 : 0, [TAGS.zebra]: mode === 'zebra' ? 2 : 0 };
  e.hook(A.prmGet, 'S-MARKS', (l, p) => { const t = cpu.R[0] & 0xffff; if (t in want) { e.ret(want[t]); return; } return prev?.(l, p); });
  const img = frame();
  let live = false, n = 0;
  e.hook(A.lvWait, 'marks-pass', () => { if (!live) return; n++; e.w8(CELLS.mf[0], mode === 'peak' ? 1 : 0); });
  e.run({ maxLabMs: settleMs, maxMs: 3600_000 });
  for (const k of [0, 4, 8]) e.wr(((e.r32(A.frames + k) & 0x3fffffff) | 0x40000000) >>> 0, img);
  const guard = () => Buffer.concat([e.rd(AIDS.plane - 64, 64), e.rd(AIDS.plane + AIDS.planeLen, 64)]), beside = guard();
  live = true;
  e.run({ maxLabMs: 200, maxMs: 3600_000 });                                 // settle on the planted frames
  const ref = Buffer.from(e.rd(AIDS.plane, AIDS.planeLen)), n0 = n;
  let samples = 0, changed = 0, why = 'limit';
  while (n < n0 + passes && why === 'limit' && samples < 20000) {
    why = e.run({ maxInsns: 1500, maxMs: 3600_000 }).why; samples++;
    if (!Buffer.from(e.rd(AIDS.plane, AIDS.planeLen)).equals(ref)) changed++;
  }
  return { mode, passes: n - n0, samples, changed, why, beside: guard().equals(beside), ...survey(ref), shown: e.r8(CELLS.shownKind[0]) };
}

// draws: the build has marks (its spec's switch); false: stock and builds without them must leave the plane empty
export function marksChecks(r, draws) {
  const idx = Object.keys(r.counts).map(Number), d = `${JSON.stringify(r.counts)} columns ${r.lo}-${r.hi}, ${r.passes} passes, ${r.samples} samples, ${r.changed} changed`;
  const place = !draws || r.mode === 'off' ? idx.length === 0
    : r.mode === 'peak' ? (r.counts[4] ?? 0) >= 100 && idx.every((i) => i === 4 || i === 5) && r.lo >= EDGE - REACH && r.hi <= EDGE + REACH
      : (r.counts[6] ?? 0) >= 1000 && idx.every((i) => i === 6 || i === 5) && r.lo >= EDGE - REACH;
  return [
    [`marks (${r.mode}): ${!draws || r.mode === 'off' ? 'plane empty' : 'at the planted edge or bright half only'}`, place, d],
    [`marks (${r.mode}): no pixel changes during a pass, nothing beside the plane`, r.why === 'limit' && r.passes >= 3 && r.changed === 0 && r.beside, ''],
  ];
}
