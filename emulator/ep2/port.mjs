// #174: port a source of the pinned E-P1 lab (build/ep1-lab, Nostalgia-OM 8ca4f8f) to the E-P2 by rewriting its E068
// address literals with a checked table, in memory only (the lab checkout stays clean). Every 8-digit literal in E068
// code or DRAM must have a row: a missing row refuses the port, so no E068 address can run on E070 unnoticed.
import assert from 'node:assert/strict';

const E068 = { base: 0x6f191420, length: 0x51ffc0 };
export const isE068 = (v) => (v >= E068.base && v < E068.base + E068.length) ||
  (v >= 0x60000000 && v < 0x70000000) || (v >= 0xa0000000 && v < 0xb0000000);
const hex = (v) => '0x' + (v >>> 0).toString(16).padStart(8, '0');

// table: Map E068 value -> E070 value (both numbers); keep: Set of E068 values that are the same on both bodies, each
// with its evidence in the spec. `RESET + 0x...` expressions become absolute E070 addresses.
export function portSource(src, table, keep = new Set(), reset = E068.base) {
  const used = new Set(), missing = new Set();
  const map = (v) => {
    if (table.has(v)) { used.add(v); return table.get(v); }
    if (!keep.has(v) && isE068(v)) missing.add(hex(v));
    return v;
  };
  const lines = src.split('\n').map((line) => {
    const cut = line.indexOf('//'), code = cut < 0 ? line : line.slice(0, cut), rest = cut < 0 ? '' : line.slice(cut);
    // one pass, so a rewritten value is never looked up again
    return code.replace(/\bRESET \+ 0x([0-9a-fA-F]+)\b|\b0x([0-9a-fA-F]{8})\b/g, (m, off, v) => {
      if (off !== undefined) return hex(map(reset + parseInt(off, 16)));
      const value = parseInt(v, 16) >>> 0, out = map(value);
      return out === value ? m : hex(out);
    }) + rest;
  });
  assert.deepEqual([...missing], [], 'E068 addresses without an E070 row');
  return { source: lines.join('\n'), used };
}

// Replace one exact text of the pinned source, refusing drift (the text must occur exactly `count` times).
export function replaceExact(src, from, to, count = 1) {
  assert.equal(src.split(from).length - 1, count, `pinned text: ${from.slice(0, 60)}`);
  return src.split(from).join(to);
}
