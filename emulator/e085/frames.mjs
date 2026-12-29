// E085 1.6: model the mechanism and face detector interrupts, not the
// TAKE_FUNC reply. The firmware still owns queue 113 and the whole MOV loop.
import assert from 'node:assert/strict';

// MN10300 relative call and jump, measured from the opcode.
export function callBytes(at, target, regs, frame) {
  const rel = (target - at) | 0;
  return [0xdd, rel & 255, (rel >>> 8) & 255, (rel >>> 16) & 255, (rel >>> 24) & 255, regs, frame];
}
export function jmpBytes(at, target) {
  const rel = (target - at) | 0;
  return [0xdc, rel & 255, (rel >>> 8) & 255, (rel >>> 16) & 255, (rel >>> 24) & 255];
}

// The deferred-call ring carries a packet in a0 and status in d0. Mechanism
// callbacks also need the 32-bit event bit in d1. Give each event its own pad.
function event(e, at, callback, bit) {
  e.wr(at, [0xfc, 0xcd, bit & 255, bit >>> 8 & 255, bit >>> 16 & 255, bit >>> 24, ...jmpBytes(at + 6, callback)]);
}

// The asynchronous block callback checks two response words (6e7bf26e
// and 6e7bf278). The card model supplies R1 at +44 only. Initialise the
// second response before issuing the command: otherwise a recycled record
// can report an old error. Leave the card's actual reply and status intact.
function blockTransfers(e) {
  const issue = e.sdCmd;
  if (!issue) return;
  e.sdCmd = (record, ...args) => {
    if (e.r32(record + 8) === 0x6e7bf223) e.w32(record + 48, 0);
    return issue(record, ...args);
  };
}

// Still exposures, no lens. The sequencer's interrupt order and spacing
// are model inputs. The firmware owns the state transitions and card IO.
function stillCamera(e, cpu) {
  // Register storage only: the guest loads JPEG tables but the lab has no
  // encoder. Files can contain valid metadata without compressed pixels.
  e.block(0x99400000, 'JPEG registers');
  // As at S-ROLC (6e8f54cc), the exponent extraction shifts away the
  // incoming carry immediately after rol. Do not relax any other flags.
  for (const pc of [0x6e8f54b9, 0x6e8f54c1]) {
    e.hook(pc, 'multiply exponent', () => { cpu.R[cpu.UNDEF] &= ~cpu.C; });
  }
  let ready, pause;
  function notify(packet, callback, bits, base) {
    for (const [i, bit] of bits.entries()) {
      const pad = base + 16 * i;
      event(e, pad, callback, bit);
      e.at(e.labMs() + 1 + 2 * i, () => e.post(pad, packet));
    }
  }
  return {
    submit(packet, cb, mask) {
      const primary = e.r32(packet + 40);
      if (primary === 0x6e792dd7 && cb === 0x6e792db4 && mask === 0x440000) {
        assert.equal(ready, undefined, 'overlapping still preparations');
        ready = packet;
        notify(packet, cb, [0x400000, 0x40000], 0x11c00);
        return true;
      }
      // StlEnd2 reuses the take packet and mask with primary 6e7930da.
      // Repeating secondary interrupts there causes 0x25000e06.
      if (primary === 0x6e792f12 && cb === 0x6e792f2e && mask === 0x2144c080) {
        notify(packet, cb, [0x20000000, 0x80, 0x400000, 0x40000, 0x4000, 0x1000000, 0x8000], 0x11c20);
      }
      // Between sequential exposures the guest expects events 18 and 19
      // from a different packet. It does not pause live view again here.
      if (primary === 0x6e7931d0 && cb === 0x6e79317e && mask === 0x440000) {
        notify(packet, cb, [0x400000, 0x40000], 0x11ca0);
      }
      return false; // S-CAM supplies the ordinary one-frame completion.
    },
    request(message) {
      if (ready !== undefined && e.r32(message + 8) === 0x1b) pause = e.r32(message + 4);
    },
    reply(id, status) {
      if (pause !== id || status !== 0) return;
      const packet = ready;
      ready = pause = undefined;
      // Wait for the actual pause, which takes longer on the first shot.
      e.at(e.labMs() + 16.683, () => e.post(0x6e792dd7, packet));
    },
  };
}

function faceDetector(e) {
  // IRQ 110 registered at 6e8cc77f. Empty scene: no detections at +4004.
  // A reset or abort cancels a pending job. The guest ISR acknowledges +8.
  const irq = e.m.devices.intc;
  irq.drive(110);
  let job = 0;
  e.block(0x99600000, 'face detector', {
    read() {},
    write(addr, value) {
      if (addr === 0x99600008 && (value & 1)) irq.setLine(110, false);
      if (addr === 0x99600000 || addr === 0x99600004) {
        const ticket = ++job;
        irq.setLine(110, false);
        if (addr === 0x99600004 && value === 1) {
          e.at(e.labMs() + 1, () => { if (ticket === job) irq.setLine(110, true); });
        }
      }
    },
  });
}

function autofocus(e, packet) {
  // The AF driver resubmits the same packet as command 8 from its 0x400
  // callback. 0x800 wakes the statistics task. Finish only on stop (state 1).
  e.at(e.labMs() + 16, () => e.post(0x11920, packet));
  e.at(e.labMs() + 16.45, () => e.post(0x11930, packet));
}

// The metering task reads the fifth statistics plane (6e87d804..6e87d900).
// After HALF, the allocator can recycle a buffer containing 0xffffffff.
// Default to darkness. In the uniform-scene replay each stop of gain
// doubles the sample; a stop of shutter or aperture halves it. The
// reference level is synthetic, not a calibration of the E-P3 sensor.
function exposureRow(e, packet, brightness) {
  const row = Buffer.alloc(18 * 4);
  if (brightness === undefined) return row;
  const settings = e.r32(packet + 4);
  assert.ok(settings && Number.isFinite(brightness), 'invalid AE request');
  const [tv, sv, av] = [2, 4, 6].map(i => (e.r16(settings + i) << 16 >> 16) / 256);
  const value = Math.min(8191, Math.round(400 * 2 ** (brightness + sv - tv - av)));
  for (let i = 0; i < row.length; i += 4) row.writeUInt32LE(value, i);
  return row;
}

function exposureFrame(e, packet, brightness) {
  const descriptor = e.r32(packet + 12);
  if (descriptor) {
    const base = e.r32(descriptor + 16);
    assert.deepEqual([e.r16(descriptor + 28), e.r16(descriptor + 30)], [18, 18], 'AE grid');
    assert.ok(base >= 0xa0000000 && base + 0x2d00 <= 0xb0000000, 'AE DMA outside DRAM');
    const row = exposureRow(e, packet, brightness);
    for (let y = 0; y < 18; y++) e.wr(base + (4 * 18 + y) * 32 * 4, row);
  }
  e.post(0x6e8787c1, packet, 0);
}

export function attachFrames(e, cpu) {
  faceDetector(e);
  blockTransfers(e);
  const still = stillCamera(e, cpu);
  event(e, 0x11900, 0x6e78bab9, 0x2000);
  event(e, 0x11910, 0x6e78bab9, 0x8000);
  event(e, 0x11920, 0x6e7d4840, 0x400);
  event(e, 0x11930, 0x6e7d4840, 0x800);
  // The idle loop can deliver both IRQs in one time step. Wait for the
  // guest's 0x800 handler to see state 1 (stop acknowledged by 0x400)
  // before posting completion. A third timer can run before either ISR.
  e.hook(0x6e7d4abe, 'AF stopped', () => {
    const packet = e.r32(cpu.R[cpu.SP] + 12);
    e.post(e.r32(packet + 40), packet);
  });
  const stats = { starts: 0, frames: 0, commands: 0, af: 0, requests: 0, replies: 0 };
  const cam = e.hooks.get(0x6e818246), submit = cam.fn;
  let stream = 0;
  cam.fn = (...args) => {
    const packet = cpu.R[4] >>> 0, cmd = e.r16(packet);
    if (cmd === 7) stats.commands++;
    // S-CAM only completes commands up to 0x7f. E085 allocates one of
    // two 408-byte records for 0x86 at 6e877817. Its own callback clears
    // byte 406; without it the third exposure fails with 0x0e000003.
    if (cmd === 0x86 && e.r32(packet + 40) === 0x6e8787ed) {
      e.post(0x6e8787ed, packet);
      return e.ret(0);
    }
    // The synchronous AF query passes two uninitialised output buffers on
    // the caller's stack. Report a stationary, absent lens. Otherwise the
    // next start reads an old pointer as its mode at 6e7d3aed (0x0f002004).
    if (cmd === 8 && cpu.R[cpu.MDR] === 0x6e7d3a07) {
      const position = e.r32(packet + 4), mode = e.r32(packet + 8);
      for (const offset of [2, 4, 6]) e.w16(position + offset, 0);
      e.w32(mode, 0);
      e.w16(mode + 6, 0);
      e.w16(mode + 8, 0);
      return e.ret(0);
    }
    if (cmd === 7 || cmd === 8) {
      const cb = e.r32(packet + 44), mask = e.r32(packet + 48);
      if (cmd === 7 && e.r32(packet + 40) === 0x6e8787c1) {
        const brightness = stats.brightness;
        e.at(e.labMs() + 16.683, () => exposureFrame(e, packet, brightness));
        return e.ret(0);
      }
      if (cmd === 7 && still.submit(packet, cb, mask)) return e.ret(0);
      if (cb === 0x6e7d4840 && mask === 0xc00) {
        stats.af++;
        autofocus(e, packet);
        return e.ret(0);
      }
      if (cmd === 7 && cb === 0x6e78bab9 && (mask & 0xa000) === 0xa000) {
        assert.equal(stream, 0, 'overlapping live streams');
        stream = packet;
        stats.starts++;
      }
    }
    return submit(...args);
  };
  e.onFrame = () => {
    if (!stream) return;
    // Each simulated sensor frame starts valid. The guest can still mark
    // it invalid at 6e78a739 while stopping. Without a fresh response the
    // recycled packet keeps that bit and MOV skips the restart at 6e89adaa.
    const status = e.r32(stream + 28) + 258;
    e.w16(status, e.r16(status) & 0x7fff);
    e.post(0x11900, stream);
    e.post(0x11910, stream);
    stats.frames++;
  };
  e.hook(0x6e78ba9f, 'stream stop', () => { stream = 0; });

  // The no-lens body still requests a sync cycle change. Deliver the same
  // completion as sequencer event 57 (6e82ac4b) after the sync callback.
  e.wr(0x11b00, [0xf8, 0xfe, 0xfc, ...callBytes(0x11b03, 0x6e7329bf, 0, 12), 0xf8, 0xfe, 4, 0xf0, 0xfc]);
  e.hook(0x6e87e38b, 'lens sync request', () => e.at(e.labMs() + 1, () => e.post(0x11b00)));

  // Match the guest's actual reply record by event ID, not log position.
  const api = e.hooks.get(0x6e85ccc6), send = api.fn;
  let pending;
  api.fn = (...args) => {
    const message = e.r32(cpu.R[cpu.SP] + 24);
    const queue = cpu.R[0] & 0xffff;
    if (queue === 113) still.request(message);
    if (queue === 113 && e.r32(message + 8) === 0x19) {
      assert.equal(pending, undefined, 'overlapping live requests');
      pending = e.r32(message + 4);
      stats.requests++;
    }
    return send(...args);
  };
  e.hook(0x6e85cd82, 'API reply record', () => {
    const record = cpu.R[7] >>> 0;
    const id = e.r32(record + 4), status = e.r16(record);
    still.reply(id, status);
    if (pending === id) {
      // The guest consumes the first matching reply even on error. A
      // later success with the same event ID cannot rescue this start.
      pending = undefined;
      assert.equal(status, 0, `live-view start event ${id.toString(16)}`);
      stats.replies++;
    }
  });
  return stats;
}
