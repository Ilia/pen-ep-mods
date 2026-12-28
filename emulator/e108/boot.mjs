import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { MODELS } from '../../third_party/om-emu/emu/src/fw/models.mjs';
import { FACTS, PORTS } from '../../third_party/om-emu/emu/src/fw/ports.mjs';
import { attachAlex } from './alex.mjs';
import { checkPreload } from './preload.mjs';

const name = 'OLY_E_108_1800_0000_0000.BIN';
export const stock = fileURLToPath(new URL(`../../firmware/${name}`, import.meta.url));
const base = 0x7e101020;
const reset = [
  [0x7e1011dc, 0x402cf000, 0xbe110000, 0xb1800],
  [0x7e101201, 0x4074e000, 0xa02a9b40, 0x1c3e4],
  [0x7e101226, 0x410ec000, 0x7ef2d000, 0x18cc0],
  [0x7e101242, 0x4110a000, 0xbef4b000, 0x820],
];

// Register before importing the machine: its board is selected at load time.
MODELS.E108 = { ...MODELS.E101, name: 'E-P5', bin: name, image_base: base, rom_len: 0xefffc0,
  rom_sha256: 'dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df' };
FACTS.E108 = structuredClone(FACTS.E101);
FACTS.E108.board.vector_page = 0x7e110000;
PORTS.E108 = {};
process.env.OM_EMU_MODEL = 'E108';
const { BOARD } = await import('../../third_party/om-emu/emu/src/fw/board.mjs');
// 0x7E1386ED..0x7E138705 selects a byte at +0, +2, +4 or +6.
BOARD.isc = { base: 0x8fe00000, stride: 2, groups: 4 };
const { readBin } = await import('../../third_party/om-emu/emu/host/boot.mjs');
const { buildFat16 } = await import('../../third_party/om-emu/emu/src/boot/e101card.mjs');
const { createE108 } = await import('../../build/e108.mjs');
const cpu = await import('../../third_party/om-emu/emu/src/core/cpu.mjs');

function observeReset(e, fw) {
  const { R, MDR } = cpu;
  const hook = e.hooks.get(0x7e10187b), read = hook.fn;
  const copies = [];
  hook.fn = () => {
    const src = R[4] >>> 0, dst = R[5] >>> 0, n = R[1] >>> 0;
    const call = [R[MDR] >>> 0, src, dst, n];
    if (copies.length === reset.length) {
      assert.ok(!reset.some(row => row[1] === src), 'repeated E108 reset transfer');
      return read();
    }
    assert.deepEqual(call, reset[copies.length], 'E108 reset request');
    assert.equal(R[0], 0, 'E108 flash volume');
    assert.ok(e.rd(dst, n).every(byte => byte === 0), 'preloaded E108 reset bytes');
    read();
    const offset = src - 0x402c0020;
    assert.ok(Buffer.from(e.rd(dst, n)).equals(fw.rom.subarray(offset, offset + n)), 'E108 reset copy');
    copies.push(call);
  };
  return copies;
}

export function openLab({ file = stock, recovery = false, update, flashState = null, fast = false, sizeMiB,
  temperature = 560, reference = 512, battery = 745 } = {}) {
  const fw = readBin(file, 'E108');
  checkPreload(fw.rom);
  if (file === stock) assert.ok(fw.stock, 'unexpected E108 stock MAIN');
  const entries = [{ name: 'DCIM', dir: { entries: [] } }];
  if (update) entries.push({ name: 'DCOLYMP', dir: { entries: [{ name: 'E1089999.BIN', data: update }] } });
  const card = buildFat16({ entries }, { label: 'E108EMU', sizeMiB }).img;
  const e = createE108({ ...fw, card, flashState, fast, rtc: 1700000000 });
  // Logical ADC 4, physical input 0. The guest decides whether to start.
  e.adc[0] = battery;
  // Logical channels 34 and 41. The firmware compares their difference
  // against three thresholds. Equal midpoint samples signal overheating.
  e.adc[6] = temperature;
  e.adc[7] = reference;
  const main = fw.blocks.find(b => b.data === fw.rom);
  assert.ok(Buffer.from(e.rd(base - 32, 32)).equals(main.head), 'E108 MAIN header');
  // The E101 card attachment sets a different body's detect pin. E108
  // reads 0x3D and system port 2. Release the group 7 switches and both
  // video connectors. Only OK (0x35) changes for recovery.
  e.ports = 0x1a;
  e.pins = new Map([0x2d, 0x30, 0x31, 0x32, 0x34, 0x35, 0x36, 0x41, 0x42, 0xa0, 0xa1].map(pin => [pin, 1]));
  if (recovery) e.pins.set(0x35, 0);
  return { e, cpu, fw, copies: observeReset(e, fw), uploads: attachAlex(e) };
}

export function checkRun(e, stop) {
  assert.equal(stop.why, 'labtime', `E108 stopped: ${JSON.stringify(stop)}`);
  const cores = e.m.cores, second = cores.state();
  assert.ifError(cores.problem());
  assert.ok(second.started && second.insns > 0, 'E108 CPU 1 did not run');
  assert.equal(second.parked, null, 'E108 CPU 1 parked');
  assert.deepEqual(e.denied, [], 'E108 refused MMIO');
}

export function checkInitialisation({ e, copies, uploads }, stop) {
  checkRun(e, stop);
  assert.deepEqual(copies, reset);
  assert.deepEqual(uploads, [
    [0xbef2d000, 97472, 0x52c5acb8],
    [0xbef454c0, 2048, 0x6cece1ab],
    [0xbef44cc0, 2048, 0x047cc2a7],
  ]);
  assert.equal(e.r32(0x8ff00108), 0, 'Alex startup status');
  assert.doesNotMatch(e.console, /Alex .*Error|BC_FIRMUP_STATUS_COM1_ERROR|\[usr\]firmup|Damage ON/);
  assert.match(e.console, /CPU0![\s\S]*CPU1![\s\S]*Usr0[\s\S]*Usr1[\s\S]*Usr2[\s\S]*Usr3[\s\S]*Usr4[\s\S]*:-\)/);
  assert.ok(e.evLog.some(([, id]) => id === 7015), 'no E108 application media event');
  assert.ok(e.card.reads > 0, 'no E108 card reads');
  assert.equal(e.card.unknown.size, 0);
}

export function checkStartup(lab, stop) {
  checkInitialisation(lab, stop);
  assert.equal(lab.e.r16(0x6043f4a0), 0, 'E108 thermal state');
  assert.notEqual(lab.e.r32(0x606e48f0), 6, 'E108 heat warning');
  assert.ok(lab.e.r16(0x6043d7d6) > 1, 'E108 low battery');
}
