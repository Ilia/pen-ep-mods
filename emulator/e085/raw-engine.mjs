// E085 1.6, one 4080×3040 strip. Supply a synthetic byte count (one
// byte per pixel) and IRQ 100. There is no RAW compressor or pixel DMA.
// The guest ISR reads the size, checks capacity and signals the writer.
import assert from 'node:assert/strict';

const base = 0x9a000000;
const writable = new Set([0, 4, 8, 0x44, 0x48, 0x84, 0x88, 0x8c, 0x90, 0x94,
  0xc0, 0xc4, 0xc8, 0xcc, 0xd0, 0xd4, 0xd8, 0xdc, 0xe0, 0x100, 0x104, 0x108]);

export function attachRawEngine(e, { encodeError = false } = {}) {
  const irq = e.m.devices.intc;
  irq.drive(100);
  let status = 0, mask = 0, size = 0, pending;
  const line = () => irq.setLine(100, Boolean(status & mask));

  function start() {
    const get = offset => e.store.get(base + offset);
    assert.equal(get(0), 0, 'RAW engine in reset');
    assert.equal(get(0xc0), 0, 'unsupported RAW direction');
    assert.equal(get(0x104), (3040 << 16) | 4080, 'RAW sensor window');
    assert.equal(get(0x108), 3040, 'RAW strip height');
    assert.ok(!pending && !status, 'overlapping RAW jobs');
    const job = pending = {};
    e.at(e.labMs() + 5, () => {
      if (job !== pending) return;
      pending = undefined;
      size = encodeError ? 0 : 4080 * 3040;
      status = encodeError ? 8 : 4;
      line();
    });
  }

  e.block(base, 'E085 RAW encoder', {
    read(a, width, debug) {
      if (width === 4) {
        switch (a - base) {
          case 4: return status;
          case 8: return mask;
          case 0xc0: return undefined; // Stored by the driver's setup.
          case 0x140: return size;
          case 0x16c: return 0;
        }
      }
      return e.deny('r', a, width, 0, debug);
    },
    write(a, value, width) {
      const offset = a - base;
      if (width !== 4 || !writable.has(offset)) return e.deny('w', a, width, value, false);
      if (offset === 0 && value) {
        pending = undefined;
        status = size = 0;
        line();
      }
      if (offset === 4) {
        status &= ~value;
        line();
        return true;
      }
      if (offset === 8) {
        mask = value;
        line();
      }
      if (offset === 0x48 && value === 1) start();
    },
  });
}
