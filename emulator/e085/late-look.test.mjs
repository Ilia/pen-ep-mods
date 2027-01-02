// Distinguish a late mount, competition with the native scan and a late
// payload. Only inject delays into the virtual card's reply path.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { buildFat16, listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { cardDevice, openCardFs } from '../../third_party/om-emu/emu/src/lab/cardfs.mjs';
import { openVolume } from '../../third_party/om-emu/emu/refs/volume.mjs';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { setWatchpoints } from '../../third_party/om-emu/emu/src/core/mem.mjs';
import { openLab, runStart, startupChecks } from './lv.mjs';
import { capture, display, enableAid, plane, press, selectEnglish } from './session.mjs';
import { attachRawEngine } from './raw-engine.mjs';
import { checkRawFile, rawShot } from './raw-capture.mjs';
import { checkLabel } from './overlay.mjs';
import { attachSdxc, populatedCard, trialLooks, verifyCard } from './sdxc.mjs';

const image = process.env.E085_EXIF_IMAGE;
const ten = process.env.E085_TEN_IMAGE;
const state = 0xaea71900;
const snapshot = e => [0, 4, 8].map(i => e.r32(state + i));

function slowScan(e, post) {
  return (cb, desc, ...args) => {
    if (cb === 0x6e7bf223 && [17, 18].includes(e.r32(desc + 36) & 63)) {
      return e.at(e.labMs() + 0.5, () => post(cb, desc, ...args));
    }
    return post(cb, desc, ...args);
  };
}

// Reproduce the returned pair: ART10, 3:2, RAW + JPEG. The guest supplies
// the file names. Inspect both actual directories, not just the ready mask.
function checkScanShot(lab, disk, data) {
  const { e } = lab;
  attachRawEngine(e);
  selectEnglish(lab);
  enableAid(lab, 7042);
  for (const key of ['OK', 'DOWN', 'DOWN', 'RIGHT', 'RIGHT', 'OK', 'OK', 'DOWN', 'LEFT', 'LEFT', 'OK',
    'OK', ...Array(4).fill('UP'), ...Array(14).fill('RIGHT'), 'OK']) press(lab, key);
  const screen = capture(lab);
  assert.deepEqual([screen.picture, screen.aspect], [109, 2]);
  const shot = { mode: 109, name: 'CUSTOM 10', effect: 20, strength: 2304, aspect: [2, 4032, 2688, 2724608] };
  checkLabel(e, screen, shot.name);
  const records = rawShot(lab, shot);
  const volume = openVolume(disk.read.bind(disk));
  const photos = volume.list(volume.find('DCIM')).filter(d => d.dir).flatMap(d => volume.list(d));
  assert.equal(photos.length, 134);
  for (const [i, ext] of ['ORF', 'JPG'].entries()) {
    const file = photos.find(f => f.name === `P1010949.${ext}`);
    assert.ok(file, `missing ${ext}`);
    checkRawFile({ size: file.size, data: () => volume.data(file) }, records[i], shot);
  }
  assert.deepEqual(volume.check(), []);
  assert.deepEqual(Buffer.from(volume.data(volume.find('LOOKS/ART10.LUT'))), data);
}

async function lateMount(firmware, { sdxc = false, scan = false, all = false } = {}) {
  const files = trialLooks(), data = files.get('LOOKS/ART10.LUT');
  const disk = sdxc && populatedCard(data);
  if (all) {
    const fs = openCardFs(cardDevice(disk));
    for (const [path, contents] of files) if (path !== 'LOOKS/ART10.LUT') fs.put(path, contents);
  }
  // For SDXC the normal card supplies only the card-detect pin and hooks.
  const card = sdxc ? new Uint8Array(512) : buildFat16({ entries: [{ name: 'DCIM', dir: { entries: [] } },
    { name: 'LOOKS', dir: { entries: [{ name: 'ART10.LUT', data }] } }] }).img;
  const lab = await openLab(firmware, { card });
  const { e } = lab, post = e.post;
  if (sdxc) {
    verifyCard(disk, data);
    attachSdxc(e, disk);
  }
  const events = [];
  const sites = new Map([[0x6ea74600, 'worker'], [0x6e7a9c28, 'mount'], [0x6ea7380f, 'open'],
    [0x6ea73823, 'read'], [0x6ea73833, 'closed'], [0x6e89b159, 'through']]);
  setProbes(sites.keys(), pc => events.push([sites.get(pc), e.labMs()]));
  e.post = scan ? slowScan(e, post) : (cb, desc, ...args) => {
    if (cb !== 0x6e7bf223 || (e.r32(desc + 36) & 63) !== 17 || e.r32(desc + 40) !== 0) {
      return post(cb, desc, ...args);
    }
    assert.equal((disk || e.card).reads, 1, 'delay must apply to the first sector only');
    e.post = post;
    e.at(e.labMs() + 80, () => post(cb, desc, ...args));
  };
  try {
    const obs = runStart(lab);
    assert.deepEqual(startupChecks(obs).filter(([, ok]) => !ok), [], obs.message);
    assert.equal(e.r32(0x6059c92c), 1);
    if (sdxc) verifyCard(disk, data);
    assert.deepEqual(events.slice(0, 2).map(([name]) => name), ['worker', 'mount']);
    if (scan) {
      assert.ok(events[1][1] - events[0][1] < 90, 'card must mount before the reader wakes');
      assert.ok(events[3][1] - events[2][1] > 70, 'first open must overlap the native scan');
    } else {
      assert.ok(events[1][1] - events[0][1] > 90, 'card mounted before the original check');
    }
    assert.deepEqual(snapshot(e), [0xaea71b00, 1, all ? 0x3ff : 0x200],
      scan ? 'ART10 missed after native scan' : 'ART10 missed after late mount');
    const calls = all ? Array(10).fill(['open', 'read', 'closed']).flat() : [...Array(10).fill('open'), 'read', 'closed'];
    assert.deepEqual(events.slice(2).map(([name]) => name), [...calls, 'through']);
    const names = e.r32(e.r32(state) + 24 * 4);
    assert.deepEqual(Buffer.from(e.rd(names + 9 * 16, 16)), data.subarray(706));
    for (const i of [30, 31]) {
      const curve = e.r32(e.r32(state) + i * 4);
      assert.deepEqual(Buffer.from(e.rd(curve, 512)), data.subarray(16, 528));
    }
  } finally {
    setProbes([], null);
    e.post = post;
  }
  if (scan && !all) checkScanShot(lab, disk, data);
}

const mountImage = process.env.E085_MOUNT_IMAGE;
if (mountImage) test('E085: CUSTOM 10 loads after a late mount before live view', () => lateMount(mountImage));
const sdxcImage = process.env.E085_SDXC_IMAGE;
if (sdxcImage) test('E085: CUSTOM 10 on a populated late-mount exFAT card', () => lateMount(sdxcImage, { sdxc: true }));
const scanImage = process.env.E085_SCAN_IMAGE;
if (scanImage) test('E085: CUSTOM 10 after a long native directory scan', async () => {
  for (const all of [false, true]) await lateMount(scanImage, { sdxc: true, scan: true, all });
});

const retest = process.env.E085_RETEST_IMAGE;
function checkReaderHelp(lab) {
  const { e } = lab;
  const setup = 'MENU DOWN DOWN DOWN RIGHT DOWN RIGHT DOWN OK DOWN DOWN DOWN RIGHT RIGHT DOWN OK MENU LEFT UP RIGHT';
  for (const key of `${setup} DOWN DOWN DOWN RIGHT DOWN DOWN DOWN INFO`.split(' ')) press(lab, key);
  assert.deepEqual([e.r16(0x603536a0), e.r16(0x603536a2)], [3, 25]);
  assert.equal(createHash('sha256').update(display(e, plane(e)).rgb).digest('hex'),
    '4a122e2911396da63913f124225e9fbe384064d825e4aee55b8074b84fd19f8a', 'Film name help: SD 224');
}

async function returnedCard(first, each, all) {
  const files = trialLooks(), data = files.get('LOOKS/ART10.LUT');
  const disk = populatedCard(data), fs = openCardFs(cardDevice(disk));
  for (let n = 949; n <= 952; n++) {
    for (const ext of ['JPG', 'ORF']) fs.put(`DCIM/264OLYMP/P1020${n}.${ext}`, new Uint8Array(1024));
  }
  fs.put('DCOLYMP/E0859999.BIN', readFileSync(retest));
  if (all) for (const [name, bytes] of files) if (bytes !== data) fs.put(name, bytes);
  const volume = openVolume(disk.read.bind(disk));
  assert.equal(volume.list(volume.find('DCIM/264OLYMP')).length, 140);
  assert.deepEqual(volume.check(), []);
  const lab = await openLab(retest, { card: new Uint8Array(512) });
  const { e } = lab, post = e.post;
  attachSdxc(e, disk);
  let reads = 0;
  e.post = (cb, desc, ...args) => {
    if (cb === 0x6e7bf223 && [17, 18].includes(e.r32(desc + 36) & 63)) {
      const delay = ++reads === 1 ? first || each : each;
      if (delay) return e.at(e.labMs() + delay, () => post(cb, desc, ...args));
    }
    return post(cb, desc, ...args);
  };
  const events = [];
  const sites = new Map([[0x6e7a9c28, 'mount'], [0x6ea7380f, 'open'], [0x6ea73833, 'close'],
    [0x6e89b159, 'through']]);
  setProbes(sites.keys(), pc => events.push([sites.get(pc), e.labMs()]));
  try {
    const obs = runStart(lab);
    assert.deepEqual(startupChecks(obs).filter(([, ok]) => !ok), []);
    console.log({ first, each, all, reads, events });
    assert.ok(reads >= 140 && events[0][0] === 'mount' && events[0][1] >= first + 50);
    assert.deepEqual(snapshot(e), [0xaea71b00, 1, all ? 1023 : 512], 'ART10 missed on returned SDXC layout');
    assert.equal(Buffer.from(e.rd(0xaea760c0, 46)).toString('utf16le'), 'Show film name. SD 224\0');
    assert.deepEqual(events.map(([name]) => name), ['mount', ...(all ?
      Array(10).fill(['open', 'close']).flat() : [...Array(10).fill('open'), 'close']), 'through']);
    assert.ok(events.at(-1)[1] < 450);
    assert.deepEqual(Buffer.from(e.rd(0xaea73290, 16)), data.subarray(706));
    assert.deepEqual(volume.check(), []);
  } finally {
    e.post = post;
    setProbes([], null);
  }
  if (each && !all) checkReaderHelp(lab);
}

if (retest) test('E085: returned SDXC layout loads ART10 before first live view', async () => {
  for (const [first, each] of [[0, 0.925], [185, 0], [205, 0]]) {
    for (const all of [false, true]) await returnedCard(first, each, all);
  }
});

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
    const expected = [[state + 4, 4, 1], [state, 4, fallback[0]]];
    if (e.r8(0x6ea73816) === 0xdc) {
      expected.push([state + 12, 4, 1]);
      assert.equal(Buffer.from(e.rd(0xaea760e6, 6)).toString('utf16le'), slot === 1 ? '102' : '122');
    }
    assert.deepEqual(trace.stores.map(row => row.slice(0, 3)), expected);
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
