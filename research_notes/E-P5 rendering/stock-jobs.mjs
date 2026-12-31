// Stock ART 10–12 request two IMG paths outside the frozen replay.
// Supply only completion and the empty-scene histogram. Neither the
// selection, processing arguments nor any settings are supplied here.
import assert from 'node:assert/strict';

function primary(e, irq) {
  const dev = e.blocks.get(0x9c0).dev;
  const { read, write } = dev;
  irq.drive(108);
  let pending = 0, busy = false;
  dev.read = a => a === 0x9c000048 ? read(a) | pending : read(a);
  dev.write = (a, v, w) => {
    if (a === 0x9c000048 && (pending & v)) {
      pending &= ~v;
      irq.setLine(108,!!pending);
    }
    if (a !== 0x9c000040 || ![0x2800,0x5000].includes(v)) return write(a,v,w);
    assert.deepEqual([w, busy, pending, e.store.get(0x9c000080)], [4,false,0,v]);
    busy = true;
    e.at(e.labMs()+1, () => {
      busy = false;
      pending = v;
      irq.setLine(108,true);
    });
    return true;
  };
}

function secondary(e, irq) {
  let pending = 0, ready = 0, busy = false;
  e.block(0x9e000000, 'CPU 1 IMG', {
    read(a) {
      if (a === 0x9e000048) return pending;
      if (a === 0x9e004424) return ready;
    },
    write(a,v,w) {
      if (a === 0x9e000048) {
        pending &= ~v;
        irq.setLine(107,!!pending);
      } else if (a === 0x9e004424) {
        ready &= ~v;
      } else if (a === 0x9e000040 && v) {
        assert.deepEqual([w,busy,pending,v,e.store.get(0x9e000070)], [4,false,0,0x04000000,v]);
        assert.ok(irq.level[1][107]);
        busy = true;
        e.at(e.labMs()+1, () => {
          busy = false;
          ready = 1;
          pending = v;
          irq.setLine(107,true);
        });
      } else return false;
      return true;
    },
  });
}

export function stockJobs({e,cpu:{R}}) {
  const irq = e.m.devices.intc;
  primary(e,irq);
  secondary(e,irq);
  e.hook(0x7e239941, 'live saturation histogram', () => {
    const p = R[4];
    if (e.rd(p+12,16).some(Boolean)) return;
    assert.ok([0x604c35b4,0x604c3588,0x604c373c,0x604c3768,0x604c3710].includes(p), p.toString(16));
    e.w16(p+12,4096);
  });
}
