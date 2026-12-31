// The IMG handlers at 0x7E2113B7 and 0x7E21151E acknowledge both
// status registers and post the native event flags. No pixel processing.
import assert from 'node:assert/strict';

const menu = { bit: 0x01000000, id: 105, enable: 0x50, local: 0x4020 };
const mov = { bit: 0x04000000, id: 107, enable: 0x70, local: 0x4420 };

// The recording job at 0x7E211B93 starts several units together. Its
// image output uses the same IRQ 105 and local status as a menu paint.
function output(e, channels, command) {
  if (channels.includes(menu) && (command === 0x41000200 || command === 0x01000240)) {
    assert.deepEqual([e.store.get(0x99404000), e.store.get(0x99404004)],
      [203, 17], 'JPEG encoder not started');
    return menu;
  }
  return channels.find(({ bit }) => bit === command);
}

export function attachImage(e) {
  const irq = e.m.devices.intc;
  irq.drive(menu.id);
  irq.drive(mov.id);
  const counts = { started: 0, finished: 0 };
  // Both kernels install 0x7E208B56 on IRQ 107. Acknowledging one
  // window must not withdraw a pending completion from the other.
  const active = new Set();
  function signal(base, channel, high) {
    if (channel === mov) {
      if (high) active.add(base);
      else active.delete(base);
      high = active.size !== 0;
    }
    irq.setLine(channel.id, high);
  }
  e.blocks.get(0x9c0).dev = imageWindow(e, 0x9c000000, [menu, mov], counts, signal);
  e.block(0x9e000000, 'core 1 IMG', imageWindow(e, 0x9e000000, [mov], counts, signal));
  return counts;
}

function imageWindow(e, base, channels, counts, signal) {
  // A recording job and a MOV paint can be in flight at the same
  // time. Only a second submission to the same output is an overlap.
  let pending = 0, busy = 0;
  const ready = new Map(channels.map(({ local }) => [local + 4, 0]));
  function lines() {
    for (const channel of channels) signal(base, channel, !!(pending & e.store.get(base + channel.enable)));
  }
  function complete({ bit, local }) {
    busy &= ~bit;
    ready.set(local + 4, 1);
    if (e.store.get(base + local) & 1) pending |= bit;
    counts.finished++;
    lines();
  }
  return {
    read(a) {
      if (a === base + 0x48) return pending;
      return ready.get(a - base);
    },
    write(a, value, width) {
      const offset = a - base;
      if (channels.some(({ enable }) => offset === enable)) {
        e.store.set(a, value);
        lines();
      } else if (offset === 0x48) {
        pending &= ~value;
        lines();
      } else if (ready.has(offset)) {
        ready.set(offset, ready.get(offset) & ~value);
      } else if (offset === 0x40 && value) {
        const channel = output(e, channels, value);
        assert.ok(width === 4 && channel, 'unsupported IMG job');
        assert.equal(busy & channel.bit, 0, 'overlapping IMG job');
        busy |= channel.bit;
        counts.started++;
        e.at(e.labMs() + 1, () => complete(channel));
      } else return false;
      return true;
    },
  };
}

// The face task starts a search at 0x7E3D5ED9 and reads the count at
// +0x4004. An empty scene returns no faces. Reset cancels outstanding work.
export function attachFaces(e) {
  const irq = e.m.devices.intc;
  irq.drive(110);
  let job = 0, pending = false, enabled = false;
  const line = () => irq.setLine(110, enabled && pending);
  e.block(0x99600000, 'face detector', {
    read(a) {
      if (a === 0x99604004) return 0;
      if (a === 0x99600008) return Number(pending);
    },
    write(a, value) {
      if (a === 0x9960000c) enabled = !!(value & 1);
      else if (a === 0x99600008) pending = pending && !(value & 1);
      else if (a === 0x99600000 || a === 0x99600004) {
        pending = false;
        const ticket = ++job;
        if (a === 0x99600004 && value === 1) e.at(e.labMs() + 1, () => {
          if (ticket !== job) return;
          pending = true;
          line();
        });
      } else return;
      line();
    },
  });
}
