import assert from 'node:assert/strict';
import test from 'node:test';
import { buildFat16, listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { BASE, ROM_LEN, openLab, runStart, startupChecks } from './lv.mjs';
import { checkReads, checkTransfers, observeReads } from './lut-reads.mjs';

test('E085: reject direct SD transfers into MAIN and missing sectors', () => {
  const ranges = [[4096, 722]];
  const first = [4096, BASE - 512, 512], last = [4608, BASE + ROM_LEN, 512];
  checkTransfers([first, last], ranges);
  checkTransfers([[4096, 0x60100000, 16384]], ranges);
  for (const bad of [[first], [last], [[4096, BASE - 511, 1024]], [[4096, BASE + ROM_LEN - 1, 1024]],
    [[4096, 0xaea78400, 1024]], [[4096, 0x2ea78400, 1024]], [[4095, 0x60100000, 1536]],
    [first, last, [8192, 0x60100000, 0]],
    [first, last, [8192, 0x6ea78400, 512]], [first, last, [8192, 0x60100000, 511]]]) {
    assert.throws(() => checkTransfers(bad, ranges), /MAIN|sector|short SD/);
  }
});

test('E085: distinguish short reads, alias disagreement, direct mode and close errors', () => {
  const data = Buffer.alloc(722, 0x51);
  const trace = [['open', 'C:\\LOOKS\\ART1.LUT\0', 'r\0'], ['stream', 42], ['read', 0xaea78400, 1, 1025, 42],
    ['result', 722, data, data], ['close', 42], ['status', 0]];
  checkReads(trace, [{ data }]);
  // A failed open can be followed by the same null handle at both calls.
  // Consistent handles alone do not prove that the stream was opened.
  const unopened = trace.map(event => [...event]);
  unopened[1][1] = unopened[2][4] = unopened[4][1] = 0;
  assert.throws(() => checkReads(unopened, [{ data }]), /missing LUT stream/);
  for (const [row, field, value] of [[0, 2, 'rd'], [1, 1, 0], [2, 1, 0x6ea78400], [2, 3, 1024],
    [3, 1, 721], [3, 2, Buffer.alloc(722)], [3, 3, Buffer.alloc(722)], [4, 1, 41], [5, 1, -1]]) {
    const broken = trace.map(event => [...event]);
    broken[row][field] = value;
    assert.throws(() => checkReads(broken, [{ data }]), /stream|LUT service/);
  }
});

function cardFiles(sizes) {
  return sizes.map((size, i) => {
    if (!size) return null;
    const data = Buffer.alloc(size);
    data.write('LUT1');
    data[6] = 32;
    for (let j = 0; j < 256; j++) data.writeUInt16LE(j * 3 + i, 16 + j * 2);
    data.write(`TEST ${i + 1}`, 706);
    data.fill(0x81 + i, Math.min(722, size));
    return { name: `ART${i + 1}.LUT`, data };
  });
}

async function readCard(image, sizes, mask) {
  const files = cardFiles(sizes);
  const entries = files.filter(Boolean);
  const { img, info } = buildFat16({ entries: [
    { name: 'DCIM', dir: { entries: [] } }, { name: 'LOOKS', dir: { entries } },
  ] });
  const lab = await openLab(image, { card: img });
  assert.ok(!lab.fw.stock);
  const bank = Buffer.from(lab.fw.rom.subarray(0x47dbe0, 0x47dbea)).toString('utf16le') === '2.7\0\0';
  const obs = observeReads(lab, info, files, () => runStart(lab), bank);
  assert.deepEqual(startupChecks(obs).filter(([, ok]) => !ok), [], obs.message);
  if (files.length === 10) assert.ok(bank, 'ten slots require the isolated reader');
  if (bank) assert.deepEqual([0, 4, 8].map(i => lab.e.r32(0xaea71900 + i)), [mask ? 0xaea71b00 : 0xaea71c00, 1, mask]);
  else assert.deepEqual([...lab.e.rd(0x6ea78810, 3)], [1, mask, mask]);
  const rows = [0x6e948c64, 0x6e948a64, 0x6e948e64, 0x6e949064, 0x6ea7f200, 0x6e949264,
    0x6e949664, 0x6e949864, 0x6e949a64, 0x6e946064, 0x6e945e64];
  const active = bank && lab.e.r32(0xaea71900);
  for (const [i, at] of rows.slice(0, files.length === 10 ? 11 : 6).entries()) {
    const slot = Math.min(i, 9); // Both Dramatic Tone variants use ART10.
    const builtIn = lab.fw.rom.subarray(at - BASE, at - BASE + 512);
    const expected = mask & (1 << slot) ? files[slot].data.subarray(16, 528) : builtIn;
    const selected = bank ? lab.e.r32(active + 4 * [1, 0, 2, 3, 5, 4, 27, 28, 29, 30, 31][i]) : at;
    if (bank) assert.ok(Buffer.from(lab.e.rd(at, 512)).equals(builtIn), `overwritten built-in ${i + 1}`);
    assert.ok(Buffer.from(lab.e.rd(selected, 512)).equals(expected), `ART ${i + 1} curve`);
  }
  assert.deepEqual(listFat(img).filter(f => f.path.startsWith('/LOOKS/')).map(f => [f.path, Buffer.from(f.data())]),
    entries.map(f => [`/LOOKS/${f.name}`, f.data]));
}

const image = process.env.E085_EXIF_IMAGE;
if (image) test('E085: buffered LUT reads preserve both aliases and reject oversized files', async () => {
  await readCard(image, [722, 0, 1024, 1025, 721, 2048], 5);
});

const ten = process.env.E085_TEN_IMAGE;
if (ten) test('E085: buffered ART1–10 reads, ART10 alone and per-slot fallback', async () => {
  await readCard(ten, Array(10).fill(722), 1023);
  await readCard(ten, [...Array(9).fill(0), 1024], 512);
  await readCard(ten, [722, 0, 1024, 1025, 721, 2048, 1024, 721, 722, 1025], 325);
  await readCard(ten, [...Array(9).fill(0), 2048], 0);
});
