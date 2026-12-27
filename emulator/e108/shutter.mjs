import assert from 'node:assert/strict';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { checkRun } from './boot.mjs';

const key = 0x7e1ccf76, request = 0x7e3548cc, reply = 0x7e354985;
const stats = 0x7e239943, serialize = 0x7e3e6e29, mov = 0x7e39f486;
const live = 0x7e3a76b4, primary = 0x7e73900e, secondary = 0x7e7390b0;

function geometry({ e, cpu: { R, SP } }, trace, pc) {
  if (pc === live) {
    trace.origins.push([24, 12, 14].map(n => e.r16(R[5] + n)));
  } else {
    const p = pc === primary ? e.r32(R[SP] + 4) : R[6];
    trace.review.push([pc, e.r32(p), e.r32(p + 4)]);
  }
}

function observe(lab, trace, probes) {
  const { e, cpu } = lab;
  const { R, SP } = cpu;
  const waiting = new Map();
  setProbes([key, request, reply, stats, serialize, mov, live, primary, secondary, ...probes.keys()], pc => {
    probes.get(pc)?.();
    if (pc === live || pc === primary || pc === secondary) return geometry(lab, trace, pc);
    if (pc === key) trace.order.push(R[0]);
    if (pc === request) {
      const queue = R[0] & 65535, msg = e.r32(R[SP] + 24);
      if (![88, 109, 113].includes(queue)) return;
      const id = e.r32(msg + 4), name = `${queue}/${e.r32(msg + 8).toString(16)}`;
      assert.ok(id && !waiting.has(id), 'invalid or reused shutter request ID');
      const events = queue === 88 ? trace.recording : trace.order;
      waiting.set(id, { name, events });
      events.push(name);
    }
    if (pc === reply) {
      const match = waiting.get(e.r32(R[4] + 4));
      if (match) match.events.push([match.name, e.r16(R[4])]);
    }
    if (pc === stats) trace.bins.push(Array.from({ length: 8 }, (_, i) => e.r16(R[4] + 12 + i * 2)));
    if (pc === serialize) {
      trace.order.push('EXIF');
      trace.recording.push('EXIF');
    }
    if (pc === mov && (R[0] & 1)) trace.wakes.push(e.labMs());
  });
}

function full(e, released) {
  e.pins.set(0xa0, Number(released));
  e.post(0x7e1ce8c3, released ? 0x7e423470 : 0x7e423464);
}

export function shutter(lab, probes = new Map()) {
  const { e } = lab, trace = { order: [], recording: [], bins: [], wakes: [], video: [], origins: [], review: [] };
  const start = e.labMs();
  e.wHooks.set(0x9a900030, flags => {
    if ((flags & 0x21) === 0x21) trace.video.push([e.labMs(), e.store.get(0x9a900038)]);
  });
  observe(lab, trace, probes);
  try {
    e.setPorts(e.ports & ~2);
    e.at(start + 400, () => full(e, false));
    e.at(start + 700, () => full(e, true));
    e.at(start + 850, () => e.setPorts(e.ports | 2));
    checkRun(e, e.run({ maxLabMs: 4500, maxInsns: 1e9, maxMs: 120000, clock() {
      const { user, system } = process.cpuUsage();
      return (user + system) / 1000;
    } }));
  } finally {
    setProbes([], null);
    e.wHooks.delete(0x9a900030);
  }
  return trace;
}
