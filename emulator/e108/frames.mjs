// E108 mechanism interrupts. The guest owns the start request, MOV task
// and reply. Deferred calls supply a0 and d0, so each pad sets d1 before
// branching to the callback installed by the firmware.
import assert from 'node:assert/strict';
import { callBytes, jmpBytes } from '../e085/frames.mjs';
import { attachFaces, attachImage } from './image.mjs';

const live = 0x7e266958, focus = 0x7e2b397e;

function pads(e) {
  for (const [i, bit] of [0x2000, 0x8000, 0x400, 0x800].entries()) {
    const at = 0x11900 + 16 * i;
    e.wr(at, [0xfc, 0xcd, bit & 255, bit >> 8, 0, 0, ...jmpBytes(at + 6, i < 2 ? live : focus)]);
  }
}

// The no-lens path still requests a sync cycle change. Sequencer event
// 57 calls 0x7E1FAE88 at 0x7E311D83. Let that routine clear the busy
// flag, and let the original callback signal the waiting task.
function lensSync(e, cpu) {
  const callback = 0x7e37ab3c;
  const check = () => assert.deepEqual([e.r8(0x60533ade), e.r32(0x60533ac8)],
    [1, callback], 'no matching lens sync request');
  e.wr(0x11b00, [0xf8, 0xfe, 0xfc, ...callBytes(0x11b03, 0x7e1fae88, 0xa0, 20),
    0xf8, 0xfe, 4, 0xf0, 0xfc]);
  e.hook(callback, 'lens sync', () => {
    assert.ok([0x7e1fadf5, 0x7e1fae85].includes(cpu.R[cpu.MDR]), 'unexpected lens sync caller');
    check();
    e.at(e.labMs() + 1, () => {
      check();
      e.post(0x11b00);
    });
  });
}

function focusDriver(e, cpu) {
  let active = 0;
  function frame(packet) {
    e.at(e.labMs() + 16, () => e.post(0x11920, packet));
    e.at(e.labMs() + 16.45, () => e.post(0x11930, packet));
  }
  // The 0x400 callback submits a separate command 8, not the original
  // request. In state 1 the subsequent 0x800 handler acknowledges stop.
  e.hook(0x7e2b3c6e, 'focus stopped', () => {
    assert.equal(cpu.R[3] >>> 0, active);
    e.post(e.r32(active + 40), active);
    active = 0;
  });
  return (cmd, packet) => {
    if (cmd === 7 && e.r32(packet + 44) === focus) {
      assert.equal(active, 0, 'overlapping AF jobs');
      assert.deepEqual([e.r32(packet + 40), e.r32(packet + 48)], [0x7e2b3e30, 0xc00]);
      active = packet;
      frame(active);
      return true;
    }
    if (cmd === 8 && cpu.R[cpu.MDR] === 0x7e2b2e04) {
      // Three synchronous getters also submit this command. Only the
      // 0x400 handler returns to 0x7E2B3BEA (12 + 20 byte call frames).
      if (e.r32(cpu.R[cpu.SP] + 32) !== 0x7e2b3bea) return false;
      assert.ok(active, 'AF update without a request');
      if (e.r8(0x60580c44) !== 1) frame(active);
    }
    return false;
  };
}

export function attachFrames({ e, cpu }) {
  attachFaces(e);
  const image = attachImage(e);
  pads(e);
  lensSync(e, cpu);
  const af = focusDriver(e, cpu);
  const stats = { image, starts: 0, frames: 0, stops: 0 };
  let stream = 0;
  const cam = e.hooks.get(0x7e2f89d2), send = cam.fn;
  cam.fn = (...args) => {
    const packet = cpu.R[4] >>> 0, cmd = e.r16(packet);
    if (af(cmd, packet)) return e.ret(0);
    if (cmd === 7 && e.r32(packet + 44) === live) {
      assert.equal(stream, 0, 'overlapping live streams');
      assert.deepEqual([e.r32(packet + 40), e.r32(packet + 48)], [0x7e266949, 0x0809a0c0]);
      stream = packet;
      stats.starts++;
    }
    return send(...args);
  };
  e.onFrame = () => {
    if (!stream) return;
    e.post(0x11900, stream);
    e.post(0x11910, stream);
    stats.frames++;
  };
  e.hook(0x7e266935, 'stop live view', () => {
    stream = 0;
    stats.stops++;
  });
  return stats;
}
