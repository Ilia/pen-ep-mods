// Run against the packed candidate with the firmware's own file services.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { buildFat16, listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { BASE, openLab, runStart, startupChecks } from './lv.mjs';
import { capture, display, press, selectEnglish } from './session.mjs';
import { checkPhoto } from './photo.mjs';
import { filmBody } from './film-text.mjs';

const image = process.env.E085_EXIF_IMAGE;
const curves = [0x6e948c64, 0x6e948a64, 0x6e948e64, 0x6e949064, 0x6ea7f200, 0x6e949264];
const open = 0x6e7b7518, read = 0x6e7b75d8, close = 0x6e7b7540;
const directory = 0xaff8a974;
// Inspected Live Control labels CUSTOM 1–6 and matching highlighted ART icons.
// Exclude the remaining-shot count, which changes between captures.
const strips = [
  '63ee0230356c3b539482527dd48cbb57ce50d90229a1cdaff85474c710ade5f7',
  '24b3ff7f3947f6927cf4538c0ed43a97535b4a0cbb58b1b30ba0e50c8fa5af3f',
  '3a9839faa97ca727fe63a2f9cfe6b236c0d3a65a49dae0c8f45d15bf0f2e2973',
  '737e5568fd94d4ad9ac4cf70af7e1050211e4f1916146ea94e71d6a4ae766126',
  'c823ba5e86eaa98777a445cf01ee137d2ae311311a64352aa052b741d661c9df',
  'e852eb5eb0ea294f9ef63aae0e7c45597845ed17273b4a9b8dcb1272cfa8874c',
];

function filesForCard() {
  return curves.map((_, i) => {
    const data = Buffer.alloc(722);
    data.write('LUT1');
    data[6] = i === 5 ? 33 : 41;
    for (let j = 0; j < 256; j++) data.writeUInt16LE(j * 3 + i, 16 + 2 * j);
    for (let j = 0; j < 64; j++) data.writeUInt16LE(1024 - j * (i + 1), 574 + 2 * j);
    data.write(`CUSTOM ${i + 1}`, 706);
    return { name: `ART${i + 1}.LUT`, data };
  });
}

function checkSlots({ e, fw }, files, mask) {
  assert.deepEqual([...e.rd(0x6ea78810, 3)], [1, mask, mask]);
  const builtin = (a, n) => Buffer.from(fw.rom.subarray(a - BASE, a - BASE + n));
  for (const [i, at] of curves.entries()) {
    const loaded = mask & (1 << i);
    const name = 0x6e87a780 + 16 * i;
    const text = Buffer.alloc(16);
    text.write(`CUSTOM ${i + 1}`);
    assert.deepEqual(Buffer.from(e.rd(at, 512)), loaded ? files[i].data.subarray(16, 528) : builtin(at, 512));
    assert.deepEqual(Buffer.from(e.rd(name, 16)), loaded ? text : builtin(name, 16));
    const table = 0x6ea7f740 + 128 * i;
    assert.equal(e.r32(0x6ea7f728 + 4 * i), loaded || i === 5 ? table : 0);
    const gains = i === 5 ? Buffer.from('0004'.repeat(64), 'hex') : files[i]?.data.subarray(574, 702);
    assert.deepEqual(Buffer.from(e.rd(table, 128)), loaded ? gains : builtin(table, 128));
  }
}

function checkFiles(e, files) {
  const looks = listFat(e.card.img).filter(f => f.path.startsWith('/LOOKS/'));
  assert.deepEqual(looks.map(f => [f.path, Buffer.from(f.data())]),
    files.filter(Boolean).map(f => [`/LOOKS/${f.name}`, f.data]));
}

async function start(files, mask) {
  const { img } = buildFat16({ entries: [{ name: 'DCIM', dir: { entries: [] } },
    { name: 'LOOKS', dir: { entries: files.filter(Boolean) } }] });
  const lab = await openLab(image, { card: img });
  const { e, cpu } = lab;
  const calls = [];
  for (const pc of [open, read, close]) {
    e.hook(pc, 'loader RPC', () => {
      if (cpu.R[cpu.MDR] >= 0x6ea77000 && cpu.R[cpu.MDR] < 0x6ea78000) {
        if (pc === open) {
          const path = Buffer.from(e.rd(cpu.R[4], 18)).toString();
          assert.equal(path, `C:\\LOOKS\\ART${1 + calls.filter(v => v === open).length}.LUT\0`);
        }
        calls.push(pc);
      }
    });
  }
  const obs = runStart(lab);
  assert.deepEqual(startupChecks(obs).filter(([, ok]) => !ok), [], obs.message);
  assert.equal(filmBody(e), 'S');
  const expected = files.flatMap(file => file ? [open, read, close] : [open]);
  assert.deepEqual(calls, expected);
  checkSlots(lab, files, mask);
  checkFiles(e, files);
  return { lab, calls, expected };
}

function checkName(e, i) {
  const plain = [67, 68, 66, 65, 64, 69][i];
  const icon = ['03F', '041', '042', '043', '044', '045'][i];
  for (const [id, prefix] of [[plain, ''], [597 + i, `@A${icon}@`]]) {
    const text = `${prefix}CUSTOM ${i + 1}\0`;
    const ptr = e.r32(directory + id * 4);
    assert.equal(Buffer.from(e.rd(ptr, text.length * 2)).toString('utf16le'), text);
  }
}

if (image) test('E085: six LUT1 slots, named captures and fallback on restart', async () => {
  const files = filesForCard();
  const { lab, calls, expected } = await start(files, 63);
  const { e } = lab;
  selectEnglish(lab);
  for (let i = 0; i < 6; i++) {
    checkName(e, i);
    press(lab, 'OK');
    if (!i) press(lab, 'UP');
    for (let j = 0; j < (i ? 1 : 5); j++) press(lab, 'RIGHT');
    const panel = capture(lab);
    assert.deepEqual([panel.guiSuper, panel.guiState, panel.picture], [4, 2, 100 + i]);
    const strip = display(e, panel.pixels).rgb.subarray(360 * 720 * 3, 475 * 720 * 3);
    assert.equal(createHash('sha256').update(strip).digest('hex'), strips[i], `ART ${i + 1} custom strip`);
    press(lab, 'OK');
    press(lab, 'SHUTTER');
    const after = capture(lab);
    assert.deepEqual([after.guiSuper, after.guiState, after.picture], [2, 3, 100 + i]);
    const photos = listFat(e.card.img).filter(f => f.path.startsWith('/DCIM/'));
    assert.equal(photos.length, i + 1);
    const file = photos.find(f => f.path === `/DCIM/100OLYMP/P101000${i + 1}.JPG`);
    assert.ok(file);
    checkPhoto(file, 4032, 3024, `CUSTOM ${i + 1}`);
  }
  assert.deepEqual(calls, expected, 'loader ran again');
  checkFiles(e, files);
  checkSlots(lab, files, 63);
  // Power cycle with a different card: no previous names or curves survive.
  files[0].data[0] = 0;
  files[1] = null;
  files[2].data.writeUInt16LE(0, 526);
  files[4].data.fill(65, 706);
  files[5].data = files[5].data.subarray(0, 721);
  await start(files, 8);
});
