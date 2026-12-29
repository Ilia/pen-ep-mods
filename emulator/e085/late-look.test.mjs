// Delay only the LUT payload. Delaying every card request also delays the
// native directory scan and can prevent stock firmware from starting.
import assert from 'node:assert/strict';
import test from 'node:test';
import { buildFat16, listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { setWatchpoints } from '../../third_party/om-emu/emu/src/core/mem.mjs';
import { openLab, runStart, startupChecks } from './lv.mjs';
import { capture, press } from './session.mjs';

const image = process.env.E085_EXIF_IMAGE;
const ten = process.env.E085_TEN_IMAGE;
const state = 0xaea71900;
const snapshot = e => [0, 4, 8].map(i => e.r32(state + i));

function slowPayload(e, offset) {
  const post = e.post;
  const counts = { sent: 0, returned: 0 };
  e.post = (cb, desc, ...rest) => {
    if (cb === 0x6e7bf223 && !e.r8(desc + 73)) {
      const command = e.r32(desc + 36) & 63;
      const at = e.r32(desc + 40);
      if ((command === 17 || command === 18) && at >= offset && at < offset + 1024) {
        counts.sent++;
        return e.at(e.labMs() + 250, () => {
          counts.returned++;
          post(cb, desc, ...rest);
        });
      }
    }
    return post(cb, desc, ...rest);
  };
  return { counts, restore: () => { e.post = post; } };
}

function observeBank({ e, cpu }) {
  const events = [], stores = [], transfers = [];
  const wr = e.wr;
  e.wr = (a, data) => {
    const dest = (a & 0x3fffffff) | 0x40000000;
    if (dest < 0x6ea74700 && dest + data.length > 0x6ea71900 ||
        dest < 0x6ea76d80 && dest + data.length > 0x6ea76200) transfers.push([a >>> 0, data.length]);
    return wr.call(e, a, data);
  };
  const ranges = [0x6ea71900, state].flatMap(lo => [
    { lo, hi: lo + 0x2e00, kind: 2 }, { lo: lo + 0x4900, hi: lo + 0x5480, kind: 2 },
  ]);
  setWatchpoints(ranges, { log: r => stores.push([r.addr, r.size, r.value, r.pc]) });
  const sites = new Map([[0x6ea74600, 'reader'], [0x6ea7380f, 'open'], [0x6ea73823, 'read'],
    [0x6e89b159, 'through'], [0x6ea7382c, 'close'], [0x6ea73833, 'closed'], [0x6e621518, 'terminate']]);
  setProbes(sites.keys(), pc => {
    if (pc === 0x6e621518 && cpu.R[cpu.MDR] !== 0x6e70a0ba) return;
    if (pc === 0x6ea73833) assert.equal(cpu.R[0], 0, 'late close failed');
    events.push([sites.get(pc), snapshot(e)]);
  });
  return { events, stores, transfers, restore() {
    setWatchpoints([], null);
    setProbes([], null);
    e.wr = wr;
  } };
}

async function lateRead(firmware, slot, storePC) {
  const data = Buffer.alloc(722);
  data.write('LUT1');
  data[6] = 32;
  data.write('Late', 706);
  for (let i = 0; i < 256; i++) data.writeUInt16LE(i * 3, 16 + 2 * i);
  const name = `ART${slot}.LUT`;
  const { img, info } = buildFat16({ entries: [{ name: 'DCIM', dir: { entries: [] } },
    { name: 'LOOKS', dir: { entries: [{ name, data }] } }] });
  const file = listFat(img).find(f => f.path === `/LOOKS/${name}`);
  const lab = await openLab(firmware, { card: img });
  const { e } = lab;
  const slow = slowPayload(e, (info.dataStart + (file.cluster - 2) * info.spc) * 512);
  const trace = observeBank(lab);
  try {
    const obs = runStart(lab);
    assert.deepEqual(startupChecks(obs).filter(([, ok]) => !ok), [], obs.message);
    const first = [0xaea71a00, 0, 0], loading = [0xaea71a00, 1, 0], fallback = [0xaea71c00, 1, 0];
    const opens = Array.from({ length: slot }, () => ['open', loading]);
    assert.deepEqual(trace.events, [['reader', first], ...opens, ['read', loading], ['through', fallback],
      ['close', fallback], ['closed', fallback], ['terminate', fallback]]);
    assert.ok(slow.counts.sent > 0);
    assert.equal(slow.counts.sent, slow.counts.returned);
    assert.deepEqual(Buffer.from(e.rd(0xaea78400, data.length)), data);
    const stable = Buffer.from(e.rd(state, 0x2e00));
    const extra = Buffer.from(e.rd(0xaea76200, 2944));
    for (const key of ['MENU', 'MENU', 'HALF']) press(lab, key);
    assert.equal(capture(lab).guiSuper, 2);
    assert.ok(stable.equals(e.rd(state, stable.length)));
    assert.ok(extra.equals(e.rd(0xaea76200, extra.length)));
    assert.deepEqual(trace.transfers, [[0xae69e000, 0x3e2000]]);
    assert.deepEqual(trace.stores.map(row => row.slice(0, 3)), [[state + 4, 4, 1], [state, 4, fallback[0]]]);
    assert.equal(trace.stores[1][3], storePC);
    assert.equal(trace.events.filter(([kind]) => kind === 'open').length, slot);
  } finally {
    trace.restore();
    slow.restore();
  }
}

if (image) test('E085: late ART data closes after through-start without changing the selected bank',
  () => lateRead(image, 1, 0x6ea7407f));

if (ten) test('E085: late ART1 and ART10 reads close without replacing built-ins', async () => {
  await lateRead(ten, 1, 0x6ea740e7);
  await lateRead(ten, 10, 0x6ea740e7);
});
