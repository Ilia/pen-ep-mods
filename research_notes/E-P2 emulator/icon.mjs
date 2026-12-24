// #176 research: what draws the stock battery icon in live view, by switching off each of its two paths (the twins of #42 "As built: the
// stock icon itself"): node icon.mjs [none|picker|op|bits|both|mark]; prints the icon's pixels on both 4-bit planes and the plane switch.
//   picker  0x6F3A6721 answers 255 everywhere     op    op table entry 1's handler 0x6F38B3B1 draws nothing
//   bits    the icon-bits call at 0x6F3A825C gets 255    both  op + bits      mark  0x6F3A5374 answers 255
import { openLab } from '../../emulator/ep2/live.mjs';
for (const mode of process.argv.slice(2)) {
  const { spawnSync } = await import('node:child_process');
  if (process.env.ICON_CHILD === undefined) { process.stdout.write(spawnSync(process.execPath, [process.argv[1], mode], { encoding: 'utf8', env: { ...process.env, ICON_CHILD: '1' } }).stdout); continue; }
  const { e, cpu } = await openLab('firmware/OLY_E_070_1302_0000_0000.BIN', {}), n = { op: 0, bits: 0, picker: 0, mark: 0 };
  if (mode === 'picker') e.hook(0x6F3A6721, 'x', () => { n.picker++; e.ret(255); });
  if (mode === 'mark') e.hook(0x6F3A5374, 'x', () => { n.mark++; e.ret(255); });
  if (mode === 'op' || mode === 'both') e.hook(0x6F38B3B1, 'x', () => { n.op++; e.ret(0); });
  if (mode === 'bits' || mode === 'both') e.hook(0x6F3A8261, 'x', () => { n.bits++; cpu.R[0] = 255; });
  e.run({ maxLabMs: 1200, maxMs: 1e7 });
  const reg = (o) => ((e.store.get(0x9BE00000 + o) ?? 0) >>> 0), out = [];
  for (const o of [0x34, 0x38]) {
    const base = ((reg(o) & 0x3fffffff) | 0x40000000) >>> 0, c = {};
    for (let y = 2; y < 16; y++) for (const b of e.rd(base + y * 480 + 146, 13)) for (const p of [b & 15, b >> 4]) if (p) c[p] = (c[p] ?? 0) + 1;
    out.push(`+0x${o.toString(16)} ${reg(o).toString(16)} colours ${JSON.stringify(c)}`);
  }
  console.log(mode, JSON.stringify(n), 'display control', reg(0x20).toString(16), out.join(' | '), 'bitmaps', e.osd.bitmaps);
}
