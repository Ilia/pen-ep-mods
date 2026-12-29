// Run against the packed candidate with the firmware's own file services.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { buildFat16, listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { A, BASE, CALL, callAt, openLab, runStart, startupChecks } from './lv.mjs';
import { boot, capture, display, enableAid, press, selectEnglish } from './session.mjs';
import { checkPhoto } from './photo.mjs';
import { combinedBody, filmBody } from './film-text.mjs';
import { checkLabel } from './overlay.mjs';

const ten = process.env.E085_TEN_IMAGE;
const image = ten || process.env.E085_EXIF_IMAGE;
const curves = [0x6e948c64, 0x6e948a64, 0x6e948e64, 0x6e949064, 0x6ea7f200, 0x6e949264];
const open = 0x6e7b7518, read = 0x6e7b75d8, close = 0x6e7b7540;
const directory = 0xaff8a974;
const settings = [[-4, -5, -2], [4, 4, 1], [0, -2, 0], [1, 2, -1], [-3, 3, 1], [2, -3, -1]];
if (ten) {
  curves.push(0x6e949664, 0x6e949864, 0x6e949a64, 0x6e945e64);
  settings.push([-2, 1, 0], [3, -4, 1], [1, -2, -2], [-1, 3, -1]);
}
// Inspected Live Control labels and matching highlighted ART icons.
// From ART 2 onward the panel reopens before RIGHT. That puts the selected
// icon one cell left of its continuous-scroll position. Exclude the shot count.
const strips = [
  '63ee0230356c3b539482527dd48cbb57ce50d90229a1cdaff85474c710ade5f7',
  'f59cbb790ea3ebd81ab3091606f7d9bffa6ed8cf86821b73351b6e14e72b33dd',
  '93580f3c2a22ed2982089c1ef969d419accbb67241e8520f452a3404948651d7',
  '26665e7c38c33301f7e7a3e98c1d6ca907cc265a182aed4623320d8d771a842d',
  '4f19ed557f23e24a7900fd5cb79d2f10a7c3b0e6e6ce068005426255d18060a3',
  '89ee9cafce6e55cece4d6e188659d0e1cd7bf1f52e90dee51c4bd68ede050d48',
  '4c9d2cc684307678bf34a59b74becc3cb3d828ee44c58f0cb2e998aef6a22f6b',
  'ffa58baf3c3ba2352d94eb4bfb62770fb9b6cbf31090d6edda2fe16cf47708ee',
  'bbcbab423733691962598b7775c2c019e5232640673d584173893ae3b7bcba87',
  '2b72544f2c2e288d3077c75f92ae28c2435c891335fc220fa568a1fd1d4a7417',
];

function filesForCard() {
  return curves.map((_, i) => {
    const data = Buffer.alloc(722);
    data.write('LUT1');
    data[6] = i === 5 ? 49 : 57;
    data.set(settings[i], 702);
    for (let j = 0; j < 256; j++) data.writeUInt16LE(j * 3 + i, 16 + 2 * j);
    for (let j = 0; j < 64; j++) data.writeUInt16LE(1024 - j * (i + 1), 574 + 2 * j);
    data.write(`CUSTOM ${i + 1}`, 706);
    return { name: `ART${i + 1}.LUT`, data };
  });
}

function checkGain(e, selected, builtin, i, file, privateRow) {
  const pointers = ten ? 0x6ea71c80 : 0x6ea7f728;
  const pointer = selected(pointers + 4 * i, 4, 0xaea73300 + 4 * i).readUInt32LE();
  // ART7–10 have no adjacent built-in gain tables.
  if (i >= 6) {
    assert.equal(pointer, file ? privateRow + 574 : 0);
    if (file) assert.deepEqual(Buffer.from(e.rd(pointer, 128)), file.data.subarray(574, 702));
    return;
  }
  const table = 0x6ea7f740 + 128 * i;
  const gain = combinedBody(e) && file ? privateRow + 574 : table;
  assert.equal(pointer, file || i === 5 ? gain : 0);
  const gains = i === 5 ? Buffer.from('0004'.repeat(64), 'hex') : file?.data.subarray(574, 702);
  assert.deepEqual(selected(table, 128, gain), file ? gains : builtin(table, 128));
}

function checkSlots({ e, fw }, files, mask, version) {
  const bank = combinedBody(e);
  if (bank) assert.deepEqual([0, 4, 8].map(i => e.r32(0xaea71900 + i)), [0xaea71b00, 1, mask]);
  else assert.deepEqual([...e.rd(0x6ea78810, 3)], [1, mask, mask]);
  const builtin = (a, n) => Buffer.from(fw.rom.subarray(a - BASE, a - BASE + n));
  function selected(at, size, address) {
    if (!bank) return Buffer.from(e.rd(at, size));
    assert.deepEqual(Buffer.from(e.rd(at, size)), builtin(at, size), `changed built-in ${at.toString(16)}`);
    return Buffer.from(e.rd(address, size));
  }
  for (const [i, at] of curves.entries()) {
    const loaded = mask & (1 << i);
    if ('TOMBZ'.includes(version)) {
      const row = Buffer.alloc(4, 128);
      if (loaded) row.set(settings[i]);
      assert.deepEqual(selected(0x6ea78a10 + 4 * i, 4, 0xaea73340 + 4 * i), row, `ART ${i + 1} settings`);
    }
    const name = 0x6e87a780 + 16 * i;
    const text = Buffer.alloc(16);
    text.write(`CUSTOM ${i + 1}`);
    const privateRow = i < 6 ? 0xaea72000 + 736 * i : 0xaea76200 + 736 * (i - 6);
    const curve = loaded ? privateRow + 16 : at;
    if (bank) assert.equal(e.r32(0xaea71b00 + 4 * [1, 0, 2, 3, 5, 4, 27, 28, 29, 31][i]), curve);
    assert.deepEqual(selected(at, 512, curve), loaded ? files[i].data.subarray(16, 528) : builtin(at, 512));
    assert.deepEqual(selected(name, 16, 0xaea73200 + 16 * i), loaded ? text : builtin(name, 16));
    checkGain(e, selected, builtin, i, loaded ? files[i] : null, privateRow);
  }
}

function checkFiles(e, files) {
  const looks = listFat(e.card.img).filter(f => f.path.startsWith('/LOOKS/'));
  assert.deepEqual(looks.map(f => [f.path, Buffer.from(f.data())]),
    files.filter(Boolean).map(f => [`/LOOKS/${f.name}`, f.data]));
}

async function start(files, mask, flashState) {
  const { img } = buildFat16({ entries: [{ name: 'DCIM', dir: { entries: [] } },
    { name: 'LOOKS', dir: { entries: files.filter(Boolean) } }] });
  const lab = await openLab(image, { card: img, flashState });
  const { e, cpu } = lab;
  const calls = [];
  for (const pc of [open, read, close]) {
    e.hook(pc, 'loader RPC', () => {
      const caller = cpu.R[cpu.MDR];
      if ((caller >= 0x6ea77000 && caller < 0x6ea78000) || (caller >= 0x6ea73800 && caller < 0x6ea7383c)) {
        if (pc === open) {
          const path = `C:\\LOOKS\\ART${1 + calls.filter(v => v === open).length}.LUT\0`;
          assert.equal(Buffer.from(e.rd(cpu.R[4], path.length)).toString(), path);
        }
        calls.push(pc);
      }
    });
  }
  const obs = runStart(lab);
  assert.deepEqual(startupChecks(obs).filter(([, ok]) => !ok), [], obs.message);
  const version = filmBody(e);
  assert.ok(['S', 'T', 'O', 'M', 'B', 'Z'].includes(version));
  const expected = files.flatMap(file => file ? [open, read, close] : [open]);
  assert.deepEqual(calls, expected);
  checkSlots(lab, files, mask, version);
  checkFiles(e, files);
  return { lab, calls, expected, version };
}

// Observe the records after the installed stores, before MOV replaces
// Picture Mode with Natural. A previous selection cannot satisfy the test.
function watchParameters({ e, cpu }) {
  const live = [], shots = [];
  e.hook(0x6e89c7f7, 'live settings', () => {
    const a = cpu.R[6] >>> 0;
    live.push([76, 80, 81].map(i => e.r8(a + i) << 24 >> 24));
  });
  e.hook(0x6e793cdd, 'shot settings', () => {
    const a = cpu.R[2] >>> 0;
    shots.push([e.r8(a + 14947), e.r16(a + 14918) << 16 >> 16,
      e.r16(a + 14944) << 16 >> 16, e.r8(a + 14936) << 24 >> 24]);
  });
  return { live, shots };
}

// At an existing idle stop, use the same three getters as the unpatched
// shot path. None of these stored values should follow the LUT overrides.
function stored(lab) {
  return [0x8119, 0x8889, 0x9719].map(tag => {
    const value = callAt(lab, A.getter, CALL.getter, { 0: tag, 1: 0, 4: 0 });
    assert.ok(value.ok, `parameter ${tag.toString(16)}`);
    return value.d0 << 24 >> 24;
  });
}

async function checkRestart(lab, files, original) {
  // Commit the camera's settings banks, then give the new boot flash
  // pages only. The last selection survives but its truncated LUT cannot.
  const saved = await boot(image, { flashState: lab.e.flashStateDoc() });
  const mode = ten ? 109 : 105;
  const fallback = ten ? undefined : 'CINE 800';
  assert.equal(capture(saved).picture, mode);
  const { flash } = saved.e.flashStateDoc();
  const { lab: restored, version } = await start(files, 8, { flash });
  const after = capture(restored);
  assert.equal(after.picture, mode);
  if ('OMBZ'.includes(version)) checkLabel(restored.e, after, fallback);
  assert.deepEqual(stored(restored), original, 'stored settings after reboot');
  const records = watchParameters(restored);
  press(restored, 'SHUTTER');
  assert.deepEqual(records.shots.at(-1), [mode, ...original], 'fallback after restart');
  const photos = listFat(restored.e.card.img).filter(f => f.path.startsWith('/DCIM/'));
  assert.equal(photos.length, 1);
  checkPhoto(photos[0], 4032, 3024, fallback);
}

function checkName(e, i) {
  const plain = [67, 68, 66, 65, 64, 69, 61, 60, 63, 62][i];
  const icon = ['03F', '041', '042', '043', '044', '045', '046', '047', '048', '040'][i];
  const rich = [597, 598, 599, 600, 601, 602, 603, 582, 650, 583][i];
  for (const [id, prefix] of [[plain, ''], [rich, `@A${icon}@`]]) {
    const text = `${prefix}CUSTOM ${i + 1}\0`;
    let ptr = e.r32(directory + id * 4);
    if (combinedBody(e)) {
      const original = prefix
        ? [0xaff829b4, 0xaff829d0, 0xaff829f2, 0xaff82a20, 0xaff82a42,
           0xaff82a66, 0xaff82a84, 0xaff82702, 0xaff8310c, 0xaff8272a]
        : [0xaff7d2fc, 0xaff7d30c, 0xaff7d2da, 0xaff7d2c4, 0xaff7d2ac,
           0xaff7d322, 0xaff7d266, 0xaff7d24a, 0xaff7d292, 0xaff7d276];
      assert.equal(ptr, original[i], `English directory ${id}`);
      ptr = 0xaea73400 + 44 * i + (prefix ? 0 : 12);
    }
    assert.equal(Buffer.from(e.rd(ptr, text.length * 2)).toString('utf16le'), text);
  }
}

const title = ten ? 'E085: ten LUT1 slots, named captures and ART10 fallback on restart'
  : 'E085: six LUT1 slots, named captures and fallback on restart';
if (image) test(title, async () => {
  const files = filesForCard();
  const all = ten ? 1023 : 63;
  const { lab, calls, expected, version } = await start(files, all);
  const { e } = lab;
  selectEnglish(lab);
  if ('BZ'.includes(version)) enableAid(lab, 7042);
  const records = version === 'S' ? null : watchParameters(lab);
  const original = stored(lab);
  for (let i = 0; i < files.length; i++) {
    checkName(e, i);
    press(lab, 'OK');
    if (!i) press(lab, 'UP');
    for (let j = 0; j < (i ? 1 : 5); j++) press(lab, 'RIGHT');
    const panel = capture(lab);
    assert.deepEqual([panel.guiSuper, panel.guiState, panel.picture], [4, 2, 100 + i]);
    const strip = display(e, panel.pixels).rgb.subarray(360 * 720 * 3, 475 * 720 * 3);
    assert.equal(createHash('sha256').update(strip).digest('hex'), strips[i], `ART ${i + 1} custom strip`);
    press(lab, 'OK');
    if (records) {
      assert.deepEqual(records.live.at(-1), settings[i], `ART ${i + 1} live`);
      records.shots.length = 0;
    }
    press(lab, 'SHUTTER');
    if (records) {
      assert.deepEqual(records.shots.at(-1), [100 + i, ...settings[i]], `ART ${i + 1} shot`);
      records.live.length = 0;
    }
    const after = capture(lab);
    assert.deepEqual([after.guiSuper, after.guiState, after.picture], [2, 3, 100 + i]);
    if ('OMBZ'.includes(version)) checkLabel(e, after, `CUSTOM ${i + 1}`);
    assert.deepEqual(stored(lab), original, `ART ${i + 1} changed stored settings`);
    const photos = listFat(e.card.img).filter(f => f.path.startsWith('/DCIM/'));
    assert.equal(photos.length, i + 1);
    const file = photos.find(f => f.path === `/DCIM/100OLYMP/P101${String(i + 1).padStart(4, '0')}.JPG`);
    assert.ok(file);
    checkPhoto(file, 4032, 3024, `CUSTOM ${i + 1}`);
  }
  assert.deepEqual(calls, expected, 'loader ran again');
  checkFiles(e, files);
  checkSlots(lab, files, all, version);
  // Power cycle with a different card: no previous names or curves survive.
  files[0].data[0] = 0;
  files[1] = null;
  files[2].data.writeUInt16LE(0, 526);
  files[4].data.fill(65, 706);
  files[5].data = files[5].data.subarray(0, 721);
  if (ten) {
    files.fill(null, 6, 9);
    files[9].data = files[9].data.subarray(0, 721);
  }
  if (records) await checkRestart(lab, files, original);
  else await start(files, 8);
});
