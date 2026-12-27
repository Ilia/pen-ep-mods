// The IMG handlers at 0x7E2113B7 and 0x7E21151E acknowledge both
// status registers and post the native event flags. No pixel processing.
import assert from 'node:assert/strict';

const start = 0x9c000040, status = 0x9c000048;
const channels = [
  { bit: 0x01000000, id: 105, enable: 0x9c000050, local: 0x9c004020 },
  { bit: 0x04000000, id: 107, enable: 0x9c000070, local: 0x9c004420 },
];

// The recording job at 0x7E211B93 starts several units together. Its
// image output uses the same IRQ 105 and local status as a menu paint.
function output(e, command) {
  if (command === 0x41000200 || command === 0x01000240) {
    assert.deepEqual([e.store.get(0x99404000), e.store.get(0x99404004)],
      [203, 17], 'JPEG encoder not started');
    return channels[0];
  }
  return channels.find(({ bit }) => bit === command);
}

export function attachImage(e) {
  const irq = e.m.devices.intc;
  for (const { id } of channels) irq.drive(id);
  // A recording job and a MOV paint can be in flight at the same
  // time. Only a second submission to the same output is an overlap.
  let pending = 0, busy = 0;
  const ready = new Map(channels.map(({ local }) => [local + 4, 0]));
  const counts = { started: 0, finished: 0 };
  function lines() {
    for (const { id, enable } of channels) irq.setLine(id, !!(pending & e.store.get(enable)));
  }
  function complete({ bit, local }) {
    busy &= ~bit;
    ready.set(local + 4, 1);
    if (e.store.get(local) & 1) pending |= bit;
    counts.finished++;
    lines();
  }
  e.blocks.get(0x9c0).dev = {
    read(a) {
      if (a === status) return pending;
      return ready.get(a);
    },
    write(a, value, width) {
      if (channels.some(({ enable }) => a === enable)) {
        e.store.set(a, value);
        lines();
      } else if (a === status) {
        pending &= ~value;
        lines();
      } else if (ready.has(a)) {
        ready.set(a, ready.get(a) & ~value);
      } else if (a === start && value) {
        const channel = output(e, value);
        assert.ok(width === 4 && channel, 'unsupported IMG job');
        assert.equal(busy & channel.bit, 0, 'overlapping IMG job');
        busy |= channel.bit;
        counts.started++;
        e.at(e.labMs() + 1, () => complete(channel));
      } else return false;
      return true;
    },
  };
  return counts;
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
