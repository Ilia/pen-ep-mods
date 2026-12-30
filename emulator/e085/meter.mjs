import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

// Check the final 720x480 composite, including both pixels of every
// doubled sample. A foreground icon can obscure an intact img3.
export function checkMeter({ rgb, stats }, level, labelPixels = 0, compact = false) {
  assert.equal(stats.img3, (compact ? 7344 : 11280) + labelPixels, 'meter footprint');
  assert.ok(Number.isInteger(level) && level >= 0 && level <= 96, 'meter level');
  const [left, top, height, width] = compact ? [232, 48, 24, 56] : [220, 100, 36, 80];
  const caption = createHash('sha256');
  for (let y = 0; y < height; y++) {
    const at = 3 * (720 * (top + y) + left);
    const bar = at + width * 3;
    caption.update(rgb.subarray(at, bar));
    const row = Buffer.alloc(200 * 3);
    if (y >= 4 && y < height - 4) {
      row.fill(254, 0, 6 * (y < 6 || y >= height - 6 ? 98 : 1 + level));
      row.fill(254, 97 * 6, 98 * 6);
    }
    assert.ok(row.equals(rgb.subarray(bar, bar + row.length)), `meter bar row ${top + y}`);
  }
  // Compact reference: the stock E085 R, E and L masks sampled at img3 resolution.
  assert.equal(caption.digest('hex'), compact
    ? 'afb769d39ffbb19505287d15cc62a80a6e6bd8c775efae0e2aee0905f23da806'
    : 'f511349037e278356314529618fa3869d265a15a8cf0f6d65fac9ca519c5fb72', 'REL on LCD');
  for (const x of [232, 487]) for (const y of [144, 335]) checkCorner(rgb, x, y);
}

function checkCorner(rgb, x, y) {
  for (let i = 0; i < 28; i++) {
    for (let j = 0; j < 28; j++) {
      const short = Math.min(i, j), long = Math.max(i, j);
      if (short >= 6) continue;
      const ink = short >= 2 && short < 4 && long < 26 ? 254 : 0;
      const at = 3 * ((y < 240 ? y + j : y - j) * 720 + (x < 360 ? x + i : x - i));
      assert.ok(rgb[at] === ink && rgb[at + 1] === ink && rgb[at + 2] === ink, `meter corner ${x},${y} + ${i},${j}`);
    }
  }
}
