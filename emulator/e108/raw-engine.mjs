// E108 1.8 encoder setup at 0x7E5C39AF. Model one strip, with a
// synthetic byte per pixel. The ISR owns the strip directory, capacity
// check and event reply. This device does not compress or transfer pixels.
import assert from 'node:assert/strict';

const base = 0x9a000000;
const setup = new Set([0, 4, 8, 0x44, 0x48, 0x80, 0x84, 0x88, 0x8c, 0x90, 0x94,
  0xc0, 0xc4, 0xc8, 0xcc, 0xd0, 0xd4, 0xd8, 0xdc, 0xe0, 0x100, 0x104, 0x108]);

export function attachRawEngine(e, { encodeError = false } = {}) {
  const irq = e.m.devices.intc;
  irq.drive(100);
  let status = 0, mask = 0, bytes = 0, pending;
  const notify = () => irq.setLine(100, Boolean(mask & status));

  function start() {
    const reg = offset => e.store.get(base + offset);
    assert.equal(reg(0), 0, 'RAW reset');
    assert.equal(reg(0xc0), 0, 'RAW decode unsupported');
    assert.equal(reg(0xc4), 7, 'expected 12-bit RAW');
    const width = reg(0x104) & 0xffff, height = reg(0x104) >>> 16;
    assert.ok(width && height && height === reg(0x108), 'expected one RAW strip');
    const pitch = Math.floor(width / 20);
    assert.equal(reg(0x88), pitch * 65537, 'RAW input pitch');
    assert.ok(!pending && !status, 'overlapping RAW encodes');
    const job = pending = {};
    e.at(e.labMs() + 5, () => {
      if (pending !== job) return;
      pending = undefined;
      bytes = encodeError ? 0 : width * height;
      status = encodeError ? 8 : 4;
      notify();
    });
  }

  e.block(base, 'E108 RAW encoder', {
    read(a, width, debug) {
      if (width === 4) {
        switch (a - base) {
          case 4: return status;
          case 8: return mask;
          case 0xc0: return undefined; // Read back the programmed direction.
          case 0x140: return bytes;
          case 0x16c: return 0;
        }
      }
      return e.deny('r', a, width, 0, debug);
    },
    write(a, value, width) {
      const offset = a - base;
      if (width !== 4 || !setup.has(offset)) return e.deny('w', a, width, value, false);
      if (offset === 0 && value) {
        pending = undefined;
        status = bytes = 0;
        notify();
      }
      if (offset === 4) {
        status &= ~value;
        notify();
        return true;
      }
      if (offset === 8) {
        mask = value;
        notify();
      }
      if (offset === 0x48 && value === 1) start();
    },
  });
}
