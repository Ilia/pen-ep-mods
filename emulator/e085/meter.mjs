import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

// Check the final 720x480 composite, including both pixels of every
// doubled sample. A foreground icon can obscure an intact img3.
export function checkMeter({ rgb, stats }, level, labelPixels = 0, frame = false) {
  assert.ok(Number.isInteger(level) && level >= 0 && level <= 96, 'meter level');
  if (frame) return checkFrame(rgb, stats.img3 - labelPixels, level);
  assert.equal(stats.img3, 11280 + labelPixels, 'meter footprint');
  const caption = createHash('sha256');
  for (let y = 100; y < 136; y++) {
    const at = 3 * (720 * y + 220);
    caption.update(rgb.subarray(at, at + 240));
    const row = Buffer.alloc(200 * 3);
    if (y >= 104 && y < 132) {
      row.fill(254, 0, 6 * (y < 106 || y >= 130 ? 98 : 1 + level));
      row.fill(254, 97 * 6, 98 * 6);
    }
    assert.ok(row.equals(rgb.subarray(at + 240, at + 840)), `meter bar row ${y}`);
  }
  assert.equal(caption.digest('hex'), 'f511349037e278356314529618fa3869d265a15a8cf0f6d65fac9ca519c5fb72', 'REL on LCD');
  for (const x of [232, 487]) for (const y of [144, 335]) checkCorner(rgb, x, y);
}

// Measure in LCD pixels. Inspect all four sides, including the midpoints
// where the two white strokes must meet only at the peak.
function checkFrame(rgb, pixels, level) {
  const horizontal = 28 + 2 * Math.floor(50 * level / 96);
  const vertical = 28 + 2 * Math.floor(34 * level / 96);
  assert.equal(pixels, 4 * (6 * (horizontal + vertical) - 36), 'focus frame footprint');
  for (let y = 0; y < 192; y++) {
    for (let x = 0; x < 256; x++) {
      const dx = Math.min(x, 255 - x), dy = Math.min(y, 191 - y);
      if (dx >= horizontal || dy >= vertical || Math.min(dx, dy) >= 6) continue;
      const end = level === 96 ? 0 : 2;
      const white = Math.min(dx, dy) >= 2 && Math.min(dx, dy) < 4 &&
        dx < horizontal - end && dy < vertical - end;
      const i = 3 * ((144 + y) * 720 + 232 + x);
      const ink = white ? 254 : 0;
      assert.ok(rgb[i] === ink && rgb[i + 1] === ink && rgb[i + 2] === ink, `focus frame ${x},${y}`);
    }
  }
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
