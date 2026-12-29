// E085: follow the buffered file service from its card reads to _read_lut.
// CPU store probes alone cannot see the card model writing guest memory.
import assert from 'node:assert/strict';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { BASE, ROM_LEN } from './lv.mjs';

const buffer = 0xaea78400;

export function checkTransfers(writes, ranges) {
  for (const [offset, destination, size] of writes) {
    // The SD model normally passes a CPU address. Check the physical
    // and uncached aliases too, even if the model stops normalising them.
    const address = (destination & 0x3fffffff) | 0x40000000;
    assert.ok(address + size <= BASE || address >= BASE + ROM_LEN, 'card transfer into E085 MAIN');
    assert.ok(offset % 512 === 0 && size > 0 && size % 512 === 0, `short SD transfer at ${offset}`);
  }
  for (const [offset, length] of ranges) {
    for (let sector = offset; sector < offset + length; sector += 512) {
      assert.ok(writes.some(([start, , size]) => start <= sector && sector + 512 <= start + size),
        `missing LUT sector at ${sector}`);
    }
  }
}

export function checkReads(trace, files) {
  const expected = [];
  for (const [i, file] of files.entries()) {
    expected.push(['open', `C:\\LOOKS\\ART${i + 1}.LUT\0`, 'r\0']);
    if (!file) {
      expected.push(['stream', 0]);
      continue;
    }
    const handle = trace[expected.length]?.[1];
    assert.ok(handle > 0, 'missing LUT stream');
    const bytes = file.data.subarray(0, 1025);
    expected.push(['stream', handle], ['read', buffer, 1, 1025, handle],
      ['result', bytes.length, bytes, bytes], ['close', handle], ['status', 0]);
  }
  assert.deepEqual(trace, expected, 'E085 LUT service sequence and returned data');
}

export function observeReads({ e, cpu }, info, files, start, bank = false) {
  const { R } = cpu, img = e.card.img;
  const ranges = listFat(img).filter(f => f.path.startsWith('/LOOKS/')).map(f =>
    [(info.dataStart + (f.cluster - 2) * info.spc) * 512, Math.min(f.size, 1025)]);
  const writes = [], trace = [];
  const wr = e.wr;
  e.wr = (address, data) => {
    if (data.buffer === img.buffer) writes.push([data.byteOffset - img.byteOffset, address >>> 0, data.length]);
    return wr.call(e, address, data);
  };
  const snapshot = (at, n) => Buffer.from(e.rd(at, n));
  const open = bank ? 0x6ea7380f : 0x6ea77034;
  let slot = 0;
  const samples = new Map([
    [open, () => ['open', snapshot(R[4], ++slot === 10 ? 19 : 18).toString(), snapshot(R[5], 2).toString()]],
    [open + 7, () => ['stream', R[4] >>> 0]],
    [open + 20, () => ['read', R[4] >>> 0, R[0], R[1], R[5] >>> 0]],
    [open + 27, () => {
      const length = Math.min(R[0] >>> 0, 1025);
      return ['result', R[0], snapshot(buffer, length), snapshot(buffer - 0x40000000, length)];
    }],
    [open + 29, () => ['close', R[4] >>> 0]],
    [open + 36, () => ['status', R[0]]],
  ]);
  setProbes(samples.keys(), pc => trace.push(samples.get(pc)()));
  let obs;
  try {
    obs = start();
  } finally {
    setProbes([], null);
    e.wr = wr;
  }
  checkReads(trace, files);
  checkTransfers(writes, ranges);
  return obs;
}
