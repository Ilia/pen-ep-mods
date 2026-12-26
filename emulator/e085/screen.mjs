// E085 rear display. The guest commits layer enables at 0x6e890565.
// A disabled layer can still have its old address in the controller.
const WIDTH = 720, HEIGHT = 480;

function palette(e, base, count, frames = false) {
  return Array.from({ length: count }, (_, i) => {
    const colour = e.store.get(base + i * 4) ?? 0;
    const y = colour & 255, cb = ((colour >>> 8) & 255) - 128, cr = ((colour >>> 16) & 255) - 128;
    const rgb = [y + 1.402 * cr, y - 0.344 * cb - 0.714 * cr, y + 1.772 * cb];
    // Unlike the OSD, the guest's img3 palette writer at 0x6e8906f6
    // supplies only YCbCr. Index zero clears the frame plane.
    const alpha = frames ? Number(i !== 0) : ((colour >>> 24) & 15) / 15;
    return { alpha, rgb: rgb.map(v => Math.min(255, Math.max(0, Math.trunc(v)))) };
  });
}

function overlay(frame, colours, indexAt) {
  let drawn = 0;
  for (let y = 0; y < HEIGHT; y++) {
    for (let x = 0; x < WIDTH; x++) {
      const colour = colours[indexAt(x, y)];
      if (!colour?.alpha) continue;
      const { alpha, rgb } = colour;
      drawn++;
      const offset = 3 * (y * WIDTH + x);
      for (let c = 0; c < 3; c++) {
        const j = offset + c;
        frame[j] = frame[j] * (1 - alpha) + rgb[c] * alpha;
      }
    }
  }
  return drawn;
}

function buffer(e, register, rows) {
  const address = e.store.get(register);
  return e.rd((address & 0x3fffffff) | 0x40000000, 448 * rows);
}

export function display(e, pixels) {
  const enabled = e.store.get(0x9a900030);
  const rgb = new Uint8Array(WIDTH * HEIGHT * 3).fill(e.videoRom != null ? 176 : 40);
  const stats = { img3: 0, p4a: 0, p4b: 0, p8: 0 };
  if (enabled & 8) {
    // Face and AF marks occupy 360 x 240 bytes, doubled on the TFT.
    const data = buffer(e, 0x9a900040, 240);
    stats.img3 = overlay(rgb, palette(e, 0x9a900380, 8, true), (x, y) => data[(y >> 1) * 448 + (x >> 1)]);
  }
  for (const [name, bit, address, base] of [['p4a', 4, 0x9a900044, 0x9a900300], ['p4b', 2, 0x9a900048, 0x9a900340]]) {
    if (!(enabled & bit)) continue;
    const data = buffer(e, address, HEIGHT);
    stats[name] = overlay(rgb, palette(e, base, 16), (x, y) => {
      const byte = data[y * 448 + (x >> 1)];
      return x & 1 ? byte >> 4 : byte & 15;
    });
  }
  // E085 uses all 256 entries. In particular 0xff clears the overlay,
  // whereas 0x7f can be opaque.
  if (enabled & 1) stats.p8 = overlay(rgb, palette(e, 0x9a900400, 256), (x, y) => pixels[y * WIDTH + x]);
  return { rgb, w: WIDTH, h: HEIGHT, stats };
}
