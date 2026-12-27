// Serial and DMA interface used by the E108 reset task. The camera sends
// five bytes at a time; the peripheral sends its status and command back
// during the first two bytes. Register 0x65 is read back after the load.
import assert from 'node:assert/strict';

function serial(state) {
  let index = 0, command, reply;
  const registers = new Map();
  return byte => {
    if (index === 0) {
      command = byte;
      const payload = registers.get(command) ?? [0, 0, 0];
      reply = [0x20, command, ...payload];
      if (command === 0x66 || command === 0x67) {
        const part = command === 0x66 ? state.sum : state.sum >>> 16;
        reply[2] = part & 255;
        reply[3] = (part >>> 8) & 255;
      }
      if (command & 0x80) registers.set(command & 127, [0, 0, 0]);
    } else if (index < 4 && (command & 0x80)) {
      registers.get(command & 127)[index - 1] = byte;
    }
    const out = reply[index];
    index = (index + 1) % 5;
    return out;
  };
}

// 0x7E14A47D sums big-endian words. Compute the peripheral side from
// the bytes on the DMA bus, independently of the guest's expected sum.
function upload(e, state) {
  const start = e.store.get(0x9a800034), size = e.store.get(0x9a80003c);
  assert.ok(size > 0 && size <= 0x18cc0 && size % 4 === 0, 'Alex DMA size');
  assert.equal(e.store.get(0x9a800038), start + size, 'Alex DMA end');
  assert.equal(e.store.get(0x9a800040), size, 'Alex DMA stride');
  const bytes = Buffer.from(e.rd(start, size));
  let sum = 0;
  for (let i = 0; i < size; i += 4) sum = (sum + bytes.readUInt32BE(i)) >>> 0;
  state.sum = sum;
  state.transfers.push([start, size, sum]);
}

export function attachAlex(e) {
  const state = { transfers: [], sum: 0 };
  const transfer = serial(state);
  const gio = e.blocks.get(0x9a1).dev, read = gio.read;
  gio.read = (a, ...args) => a === 0x9a100ca0 ? 16 : read(a, ...args);
  let rx = 0;
  e.blocks.get(0x986).dev = {
    read(a) {
      if (a === 0x9860000c) return 1;
      if (a === 0x98600008) return rx;
    },
    write(a, v) {
      if (a === 0x98600018) rx = transfer(v & 255);
    },
  };
  e.block(0x9a800000, 'Alex DMA', {
    read(a) {
      if (a === 0x9a800044 && state.transfers.length) return 0x30;
    },
    write(a, v) {
      if (a === 0x9a800030 && (v & 4)) upload(e, state);
    },
  });
  return state.transfers;
}
