// #176: the E-P2's (E070 1.3) device blocks in om-emu's boot lab (third_party/om-emu src/boot/bootlab.mjs block). The E070 runs an
// E-PM2-family kernel and drivers on the E-P1's SoC, so the models take the E-PM2 lab's roles (e101dev.mjs) at the E-P1's register
// addresses (the E-P1 lab, build/ep1-lab dual/boot.mjs, names the same ones). Each fact is read on the E070 bytes (address given).
// A model is {read(a, size) -> value | undefined, write(a, value, size) -> true when handled}; the rest is plain storage.
import { osdEngine } from './e070osd.mjs';

export const IRQ = { VSYNC: 13, GIO_SHARED: 14, POST: 20, TIMER: 65, SYS_PORT: 104, ADC: 99, OSD: 98 };

// S-GIOIN's levels (pin id -> level): filled from the runs, released / absent = 1
export const PINS = [[0x3D, 1], [0x40, 1], [0x43, 1], [0x67, 1], [0x74, 1], [0x13, 1]];

// Plain storage blocks (H-PLAINREG), named by the code that uses them; 1 MiB each
export const PLAIN = [
  [0x98000000, '?'], [0x98200000, 'serial channel'], [0x98400000, 'serial channel 0'],
  [0x98600000, 'serial channel 1'], [0x98800000, 'serial channel'], [0x98A00000, 'serial channel'], [0x98C00000, 'serial channel'],
  [0x99000000, 'clock block (CPU 1 release at +0xf0, reset main 0x6F181642)'], [0x99400000, '?'], [0x99600000, '?'],
  [0x99A00000, 'boot control (CPU 1 entry at +0x140, 0x6F18162D)'], [0x99E00000, 'USB device'], [0x9A200000, '?'], [0x9A800000, '?'],
  [0x9AA00000, 'face detection'], [0x9AE00000, '?'], 
  [0x9B400000, 'stabiliser assist (0x6F23F918)'], 
  [0x9BA00000, 'PWM'], [0x9BC00000, '?'], [0x9C000000, '?'], [0x9C400000, '?'],
  [0x9C600000, '?'], [0x9D200000, '? (kernel init)'],
];

// 0x99C00000 the system controller: the E-PM2's 0x98E00000 device at the E-P1's address. +0xa4 the command word reads 0 (done at
// once, 0x6F2A3346); +0x00 bit 1 the retained power domain; +0x48 wake factors, write 1 to clear (bit 0 = factor 1,
// event 12, the ON/OFF button: the GUI's start 0x6F3DEA62 begins shooting for event 12 only and otherwise powers off, 0x6F3DEADF); +0x58 + 4k bit 31 port k's level, +0x50 the pending ports (IRQ 104).
// S-RTC (rtc: Unix seconds): +0x98 the seconds counter, +0x9c bits 5..14 milliseconds, +0x00 bits 2..7 = 42 'clock set' (0x6F2A3A04,
// 0x6F2A3973, as the E-PM2's 0x98E00098); without it the start asks for the date
export function systemController(lab, { wakeFactor = 1, ports = 0x1f, rtc = null } = {}) {
  const intc = lab.m.devices.intc, clock = lab.m.devices.clock, sys = { wake: wakeFactor, pend: 0 };
  let clk = null;
  if (rtc !== null) { clk = { base: rtc >>> 0, t0: 0 }; lab.store.set(0x99C00000, 42 << 2); }
  lab.ports = ports;
  lab.setPorts = (levels) => { sys.pend |= (lab.ports ^ levels) & 0x1f; lab.ports = levels; intc.setLine(IRQ.SYS_PORT, sys.pend !== 0); };
  return {
    read(a) {
      const o = a - 0x99C00000;
      if (o === 0xa4) return 0;
      if (o === 0x00) return ((lab.store.get(a) ?? 0) | 2) >>> 0;
      if (clk && o === 0x98) return (clk.base + Math.floor((clock.t - clk.t0) / 1e9)) >>> 0;
      if (clk && o === 0x9c) return ((Math.floor(clock.t / 1e6) % 1000) << 5) >>> 0;
      if (o === 0x48) return sys.wake;
      if (o === 0x50) return sys.pend;
      if (o >= 0x58 && o <= 0x68) return (((lab.ports >>> ((o - 0x58) >> 2)) & 1) << 31) >>> 0;
      return undefined;
    },
    write(a, v) {
      const o = a - 0x99C00000;
      if (clk && o === 0x98) { clk.base = v >>> 0; clk.t0 = clock.t; return true; }
      if (o === 0x48) { sys.wake &= ~v; return true; }
      if (o === 0x50) { sys.pend &= ~v; intc.setLine(IRQ.SYS_PORT, sys.pend !== 0); return true; }
      return false;
    },
  };
}

// 0x99800000 the ADC (driver 0x6F2A15CF..): +0x04 start group A, status +0x18 (write 1 to clear, polled or IRQ 99); +0x24 start
// group B, status +0x20; both read 0 = not busy. Results +0x40.. one word per input (0x6F2A1AB0..): input 1 (+0x44) the battery,
// inputs 3 and 4 the key ladders (900 is beyond the last threshold: no key)
export function adc(lab) {
  const intc = lab.m.devices.intc, st = { a: 0, b: 0, enA: 0, enB: 0 };
  lab.adc = new Array(8).fill(0x200);
  lab.adc[1] = 900; lab.adc[3] = 900; lab.adc[4] = 900;
  const line = () => { intc.setLine(IRQ.ADC, (st.a & st.enA & 1) !== 0); intc.setLine(IRQ.ADC + 1, (st.b & st.enB & 1) !== 0); };
  return {
    read(a) {
      const o = a - 0x99800000;
      if (o === 0x04 || o === 0x24) return 0;
      if (o === 0x18) return st.a;
      if (o === 0x20) return st.b;
      if (o >= 0x40 && o < 0x60) return lab.adc[(o - 0x40) >> 2];
      return undefined;
    },
    write(a, v) {
      const o = a - 0x99800000;
      if (o === 0x04) { if (v & 1) { st.a = 1; line(); } return true; }
      if (o === 0x24) { if (v & 1) { st.b = 1; line(); } return true; }
      if (o === 0x14) { st.enA = v; line(); return false; }
      if (o === 0x1c) { st.enB = v; line(); return false; }
      if (o === 0x18) { st.a &= ~v; line(); return true; }
      if (o === 0x20) { st.b &= ~v; line(); return true; }
      return false;
    },
  };
}

// 0x99200000 the kernel's timer unit (tables 0x6F338FF4 / 0x6F338FB8): channels 0..4 ctl +0x00 + 4k (0x42 load, 0x82 run, 0 stop),
// reload +0x1c, IE +0x58, status +0x5c (write 1 to clear), IRQ 65 + k; channel 5 the free-running microsecond counter +0x50, which
// counts down from 0x3fffffff (0x6F2B0C23). A channel's period is the microseconds its set-up 0x6F2B0A77(d0 = k, a1 = us) was
// given (the reload holds clock counts of a clock tree this lab does not model, as S-GIOTIMER)
export function kernelTimer(lab) {
  const intc = lab.m.devices.intc, clock = lab.m.devices.clock;
  const t = lab.ktimer = { us: new Array(5).fill(1000), at: new Array(5).fill(Infinity), st: 0, ie: 0, fires: new Array(5).fill(0) };
  const lines = () => { for (let k = 0; k < 5; k++) intc.setLine(IRQ.TIMER + k, ((t.st & t.ie) >> k & 1) !== 0); };
  lab.hook(0x6F2B0A77, 'S-TIMER', () => { const r = lab.m.getRegs(), k = r[0] & 0xff; if (k < 5) t.us[k] = Math.max(1, r[5] >>> 0); });
  clock.add({
    next: () => Math.min(...t.at),
    fire: (at) => { for (let k = 0; k < 5; k++) if (t.at[k] === at) { t.at[k] = at + t.us[k] * 1000; t.st |= 1 << k; t.fires[k]++; } lines(); },
  });
  return {
    read(a) {
      const o = a - 0x99200000;
      if (o === 0x50) return (0x3fffffff - (Math.floor(clock.t / 1000) & 0x3fffffff)) >>> 0;
      if (o === 0x58) return t.ie;
      if (o === 0x5c) return t.st;
      return undefined;
    },
    write(a, v) {
      const o = a - 0x99200000;
      if (o < 0x14 && !(o & 3)) { const k = o >> 2; if (v & 0x80) { if (t.at[k] === Infinity) t.at[k] = clock.t + t.us[k] * 1000; } else t.at[k] = Infinity; return false; }
      if (o === 0x58) { t.ie = v & 0x1f; lines(); return true; }
      if (o === 0x5c) { t.st &= ~v; lines(); return true; }
      return false;
    },
  };
}

// 0x9CE00000 GIO, as the E-PM2's 0x9A100000: one-shot timers +0x10 + 12k (table 0x6F3376F4: 0..9 share IRQ 14, 10..14 have 15..19),
// status +0xc4.. (write 1 to clear), enable +0xdc.. (table 0x6F3377A8); deferred-call triggers +0xf4 / +0xf8 / +0xfc = IRQ 20 / 21 / 22
// (0x6F2A53EB); the bit-search unit +0x110 -> +0x104 leading zeros, +0x108 trailing zeros (32: none)
// The keys: OK is pin 0x40 (port word +0x4c8, IRQ 51), the ladder on ADC input 3 with its edge pin 0x63 (port +0x634, IRQ 58); a port's
// edge enables are at +12, its status at +16 (write 1 to clear; bit 4 falling, bit 0 rising; descriptors 0x6F3347D0..). Ladder steps
// (thresholds 0x6F2E968C, codes 0x6F2E9600, the E-P1's): the middle of each. lab.press / lab.release only drive the electrical inputs;
// the camera debounces, decodes and queues the key itself
export const LADDER = { fn: 16, info: 66, k85: 134, k86: 204, k0e: 277, right: 357, left: 450, up: 556, down: 678 };
const PORTS = { ok: [0x4c8, 51], ladder: [0x634, 58] };
export function gio(lab) {
  const intc = lab.m.devices.intc, clock = lab.m.devices.clock;
  const gt = lab.gioTimers = { us: new Array(15).fill(1000), at: new Array(15).fill(Infinity), st: [0, 0, 0, 0, 0, 0], en: [0, 0, 0, 0, 0, 0] };
  const lines = () => { for (let g = 0; g < 6; g++) intc.setLine(IRQ.GIO_SHARED + g, (gt.st[g] & gt.en[g]) !== 0); };
  const port = { ok: 0, ladder: 0 }, reg = (o) => lab.store.get(0x9CE00000 + o) ?? 0;
  const portLines = () => { for (const [k, [o, irq]] of Object.entries(PORTS)) intc.setLine(irq, (port[k] & reg(o + 12)) !== 0); };
  const edge = (k, bit) => { port[k] |= bit; portLines(); };
  lab.press = (key) => {
    if (key === 'ok') { lab.pins.set(0x40, 0); edge('ok', 16); return; }
    if (!(key in LADDER)) throw new Error(`press: no key ${key}`);
    lab.adc[3] = LADDER[key]; edge('ladder', 1);
  };
  lab.release = (key) => { if (key === 'ok') { lab.pins.set(0x40, 1); edge('ok', 1); } else lab.adc[3] = 900; };
  lab.hook(0x6F2A803F, 'S-GIOTIMER', () => { const r = lab.m.getRegs(), k = r[0] & 0xffff; if (k < 15) gt.us[k] = lab.r32(r[4] >>> 0); });
  clock.add({
    next: () => Math.min(...gt.at),
    fire: (at) => { for (let k = 0; k < 15; k++) if (gt.at[k] === at) { gt.at[k] = Infinity; if (k < 10) gt.st[0] |= 1 << k; else gt.st[k - 9] |= 1; } lines(); },
  });
  return {
    read(a) {
      const o = a - 0x9CE00000;
      if (o >= 0xC4 && o <= 0xD8) return gt.st[(o - 0xC4) >> 2];
      if (o >= 0xDC && o <= 0xF0) return gt.en[(o - 0xDC) >> 2];
      for (const [k, [p]] of Object.entries(PORTS)) if (o === p + 16) return port[k];
      if (o === 0x104) return Math.clz32(lab.store.get(0x9CE00110) ?? 0);
      if (o === 0x108) { const v = lab.store.get(0x9CE00110) ?? 0; return v ? 31 - Math.clz32(v & -v) : 32; }
      return undefined;
    },
    write(a, v) {
      const o = a - 0x9CE00000;
      if (o >= 0x10 && o < 0xC4 && (o - 0x10) % 12 === 0) {
        const k = (o - 0x10) / 12;
        gt.at[k] = (v & 1) ? clock.t + Math.max(1, gt.us[k]) * 1000 : Infinity;
        return false;
      }
      for (const [k, [p]] of Object.entries(PORTS)) {
        if (o === p + 16) { port[k] &= ~v; portLines(); return true; }
        if (o === p + 12) { lab.store.set(a, v >>> 0); portLines(); return true; }
      }
      if (o >= 0xC4 && o <= 0xD8) { gt.st[(o - 0xC4) >> 2] &= ~v; lines(); return true; }
      if (o >= 0xDC && o <= 0xF0) { gt.en[(o - 0xDC) >> 2] = v >>> 0; lines(); return true; }
      if (o >= 0xF4 && o <= 0xFC) { intc.setLine(IRQ.POST + ((o - 0xF4) >> 2), (v & 1) !== 0); return false; }
      return false;
    },
  };
}

// 0x9BE00000 the display controller: enable +0x0c, status +0x10 (write 1 to clear), IRQ 13 (attach 0x6F5435DE); the two field bits
// in turn, one every 8.34 ms (A-FRAME; the E-P1 lab raises them the same way)
export function displayController(lab) {
  const intc = lab.m.devices.intc, v = lab.vsc = { inten: 0, intst: 0, next: 8341500, period: 8341500, frames: 0 };
  const line = () => intc.setLine(IRQ.VSYNC, (v.inten & v.intst) !== 0);
  lab.m.devices.clock.add({ next: () => v.next, fire: (at) => { v.next = at + v.period; v.intst |= 1 << (v.frames++ & 1); line(); if (lab.onFrame) lab.onFrame(v.frames); } });
  return {
    read(a) { if (a === 0x9BE0000C) return v.inten; if (a === 0x9BE00010) return v.intst; return undefined; },
    write(a, x) {
      if (a === 0x9BE0000C) { v.inten = x >>> 0; line(); return true; }
      if (a === 0x9BE00010) { v.intst &= ~x; line(); return true; }
      return false;
    },
  };
}

// 0x80000000 the NAND controller: a command written to 0x8001E440 is done at once: status 0x8001E482 bit 15 (0x8080 after a read),
// 0x8001E49C = 4 (the start's lock command 0x23, 0x6F18B422..0x6F18B457); erased maintenance pages read all ones. The data of every
// flash read, write and erase goes through the driver seams (S-FLASH*), not through this block
export function nand(lab) {
  let status = 0;
  lab.nandCommands = [];
  return {
    read(a) {
      if ((a >= 0x80000400 && a < 0x80000c00) || (a >= 0x80010020 && a < 0x80010060)) return 0xffffffff;
      if (a === 0x8001E482) return status;
      if (a === 0x8001E49C) return status ? 4 : 0;
      return undefined;
    },
    write(a, v) {
      if (a === 0x8001E440) { status = v === 0x23 ? 0x8000 : 0x8080; if (lab.nandCommands.length < 100) lab.nandCommands.push(v); }
      if (a === 0x8001E482 && v === 0) status = 0;
      return false;
    },
  };
}

// The camera front end, as the E-P1 lab models it (build/ep1-lab dual/boot.mjs board()): only completion edges and frame edges, no
// sensor, statistics or image data. FRAME: one frame edge each A-FRAME while the frame unit runs.
//   0x9AC00000 the sequencer: +0x200 bit 0 starts a sequence, done at once: status +0x30 bit 16, IRQ 6 by enable +0x40; +0x12c bit 16
//     asks for a view change: status bit 6, IRQ 4 by enable +0x38; the frame unit +0x100 bit 0: status bits 0..5 by enable +0x34,
//     IRQ 3 each frame (ISRs 0x6F293929 / 0x6F293975 / 0x6F293A0F; status write 1 to clear)
//   0x9B000000 and 0x9B200000 the statistics units: enable +0x0c / +0x08, status +0x14 / +0x0c, raised at the frame edge, IRQ 8 / 9
//   0x9B600000 the image engine: enable +0x0c, status +0x14; bit 2 finished at once, IRQ 95 (ISR 0x6F1F4445)
//   0x9B800000 the mechanism: +0xb0 bit 0, the home sensor, high (rest position)
export const FRAME_NS = 16683000;
export function frontEnd(lab) {
  const intc = lab.m.devices.intc, clock = lab.m.devices.clock;
  const f = lab.front = { seq: 0, statA: 0, statB: 0, img: 0, next: FRAME_NS, frames: 0, starts: 0, views: 0, jobs: 0, bases: [] };
  const reg = (a) => lab.store.get(a) ?? 0;
  const lines = () => {
    intc.setLine(3, (f.seq & reg(0x9AC00034) & 0x3f) !== 0);
    intc.setLine(4, (f.seq & reg(0x9AC00038) & 0x40) !== 0);
    intc.setLine(6, (f.seq & reg(0x9AC00040) & 0x10000) !== 0);
    intc.setLine(8, (f.statA & reg(0x9B00000C) & 0x1ff) !== 0);
    intc.setLine(9, (f.statB & reg(0x9B200008) & 0x1a) !== 0);
    intc.setLine(95, (f.img & reg(0x9B60000C) & 4) !== 0);
  };
  clock.add({ next: () => f.next, fire: (at) => {
    f.next = at + FRAME_NS;
    if (!(reg(0x9AC00100) & 1)) return;
    f.frames++; f.seq |= reg(0x9AC00034) & 0x3f; f.statA |= reg(0x9B00000C) & 0x1ff; f.statB |= reg(0x9B200008) & 0x1a; lines();
  } });
  // a register block with write-1-to-clear status words and a hook on plain writes
  const unit = (base, status, onWrite = () => {}, reads = {}) => ({
    read: (a) => { const o = a - base; return o in status ? f[status[o]] >>> 0 : reads[o]?.(a); },
    write: (a, v) => {
      const o = a - base;
      if (o in status) { f[status[o]] &= ~v; lines(); return true; }
      lab.store.set((a & ~3) >>> 0, v >>> 0); onWrite(o, v); lines(); return true;
    },
  });
  lab.block(0x9AC00000, 'camera sequencer', unit(0x9AC00000, { 0x30: 'seq' }, (o, v) => {
    if (o === 0x200 && (v & 1)) { f.starts++; f.seq |= 0x10000; }
    if (o === 0x12c && (v & 0x10000)) { f.views++; f.seq |= 0x40; }
  }));
  lab.block(0x9B000000, 'image statistics A', unit(0x9B000000, { 0x14: 'statA' }));
  lab.block(0x9B200000, 'image statistics B', unit(0x9B200000, { 0x0c: 'statB' }));
  lab.block(0x9B600000, 'image engine', unit(0x9B600000, { 0x14: 'img' }, (o, v) => { if (o === 0x0c && (v & 4)) { f.jobs++; f.img |= 4; } }));
  lab.block(0x9B800000, 'mechanism timing unit (0x6F1C8F36)', { read: (a) => (a === 0x9B8000B0 ? (reg(a) | 1) >>> 0 : undefined), write: () => false });
}

export function addDevices(lab, { rtc = null } = {}) {
  frontEnd(lab);
  lab.block(0x80000000, 'NAND controller', nand(lab));
  // S-FLASHID: the NAND ID read 0x6F19C544 -> maker << 16 | device; without a known chip (0xEC0005 / 14 / 15 / 24 / 25,
  // 0x6F19B509) every settings-bank write fails with 0x3101. A-FLASHID: 0xEC0024 (which of the five the camera has is not known;
  // the value only picks a mode word the flash seams do not use)
  lab.hook(0x6F19C544, 'S-FLASHID', () => lab.ret(0xEC0024));
  // the serial console's port: transmit slot free (+0x1c); the characters are taken at putchar (S-CONSOLE)
  lab.takeOver(0x98E00000, 'console serial port', { read: (a) => (a === 0x98E0001C ? 1 : undefined), write: () => false });
  lab.block(0x99C00000, 'system controller', systemController(lab, { rtc }));
  lab.block(0x99800000, 'ADC', adc(lab));
  lab.block(0x99200000, 'kernel timer', kernelTimer(lab));
  lab.block(0x9A000000, 'SD host', { read: (a) => (a === 0x9A00203C ? ((lab.store.get(a) ?? 0) | 0x2000) >>> 0 : undefined), write: () => false });
  lab.block(0x9CE00000, 'GIO', gio(lab));
  lab.block(0x9BE00000, 'display controller', displayController(lab));
  lab.block(0x9CC00000, 'OSD draw engine', osdEngine(lab));
  for (const [base, name] of PLAIN) lab.block(base, name);
}
