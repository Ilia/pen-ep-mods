// Sparse SDXC fixture for the E085 boot reader. Match the returned volume's
// byte length and cluster size, not its physical allocation or photo data.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { SdCard } from '../../third_party/om-emu/emu/src/lab/sdcard.mjs';
import { cardDevice, openCardFs } from '../../third_party/om-emu/emu/src/lab/cardfs.mjs';
import { bootChecksum, checksum32 } from '../../third_party/om-emu/emu/refs/exfat.mjs';
import { openVolume } from '../../third_party/om-emu/emu/refs/volume.mjs';

const start = 32768, sectors = 249539840, heap = 32768, spc = 256;
const clusters = (sectors - heap) / spc;

// Reproduce the camera trial files without depending on a local card dump.
export function trialLooks() {
  const files = new Map();
  for (let slot = 1; slot <= 10; slot++) {
    const data = Buffer.alloc(722);
    data.write('LUT1');
    data[6] = 0x38;
    const gamma = 0.70 + 0.06 * slot;
    for (let j = 0; j < 256; j++) data.writeUInt16LE(Math.round(1023 * (j / 255) ** gamma), 16 + j * 2);
    const shade = [2, 5, 6].includes(slot) ? 512 : 0;
    for (let k = 0; k < 64; k++) data.writeUInt16LE(1024 - Math.round(shade * (k / 63) ** 2), 574 + k * 2);
    data.set([slot % 7 - 3, 3 - slot % 7, -1], 702);
    data.write(`CUSTOM ${slot}`, 706);
    files.set(`LOOKS/ART${slot}.LUT`, data);
  }
  const hash = bytes => createHash('sha256').update(bytes).digest('hex');
  const manifest = [...files.keys()].sort().map(path => `${hash(files.get(path))}  ${path}\n`).join('');
  assert.equal(hash(manifest), '0574130b7b68f2bf57cc77e43bf52a31fef6d994f62ed1c2fb8be00e8ef4eaaa');
  return files;
}

function partition(dev) {
  const mbr = Buffer.alloc(512);
  mbr[450] = 7;
  mbr.writeUInt32LE(start, 454);
  mbr.writeUInt32LE(sectors, 458);
  mbr.writeUInt16LE(0xaa55, 510);
  dev.write(0, mbr);
  const boot = Buffer.alloc(12 * 512);
  boot.set([0xeb, 0x76, 0x90]);
  boot.write('EXFAT   ', 3);
  boot.writeUInt32LE(start, 64);
  boot.writeUInt32LE(sectors, 72);
  boot.writeUInt32LE(16384, 80);
  boot.writeUInt32LE(16384, 84);
  boot.writeUInt32LE(heap, 88);
  boot.writeUInt32LE(clusters, 92);
  boot.writeUInt32LE(4, 96);
  boot.writeUInt16LE(0x100, 104);
  boot.set([9, 8, 1, 0x80], 108);
  boot[112] = 0xff; // PercentInUse unknown, as E085 sets it on mount.
  for (let i = 1; i <= 9; i++) boot.writeUInt16LE(0xaa55, i * 512 - 2);
  const sum = bootChecksum(boot.subarray(0, 11 * 512));
  for (let i = 11 * 512; i < boot.length; i += 4) boot.writeUInt32LE(sum, i);
  dev.write(start, boot);
  dev.write(start + 12, boot);
}

function tables(dev) {
  // Single-cluster bitmap, ASCII up-case table and root, in that order.
  const fat = Buffer.alloc(512);
  fat.fill(255, 0, 20);
  fat[0] = 0xf8;
  dev.write(start + 16384, fat);
  const bits = Buffer.alloc(512);
  bits[0] = 7;
  dev.write(start + heap, bits);
  const upper = Buffer.alloc(512);
  for (let i = 0; i < 128; i++) upper.writeUInt16LE(String.fromCharCode(i).toUpperCase().charCodeAt(0), i * 2);
  upper.writeUInt16LE(0xffff, 256);
  upper.writeUInt16LE(65536 - 128, 258);
  dev.write(start + heap + spc, upper);
  const root = Buffer.alloc(512);
  root[0] = 0x81;
  root.writeUInt32LE(2, 20);
  root.writeUInt32LE(Math.ceil(clusters / 8), 24);
  root[32] = 0x82;
  root.writeUInt32LE(checksum32(upper.subarray(0, 260)), 36);
  root.writeUInt32LE(3, 52);
  root.writeUInt32LE(260, 56);
  dev.write(start + heap + 2 * spc, root);
}

export function populatedCard(data) {
  const card = new SdCard({ sectors: 249704448 });
  const dev = cardDevice(card);
  partition(dev);
  tables(dev);
  const fs = openCardFs(dev);
  for (let n = 883; n <= 948; n++) {
    for (const ext of ['JPG', 'ORF']) fs.put(`DCIM/264OLYMP/P1020${n}.${ext}`, new Uint8Array(1024));
  }
  fs.put('LOOKS/ART10.LUT', data);
  return card;
}

export function verifyCard(card, data) {
  const volume = openVolume(card.read.bind(card));
  assert.deepEqual([volume.type, volume.total, volume.spc, volume.backupMatches()], ['exFAT', 249539840, 256, true]);
  assert.deepEqual(volume.check(), []);
  assert.equal(volume.list(volume.find('DCIM/264OLYMP')).length, 132);
  assert.deepEqual(Buffer.from(volume.data(volume.find('LOOKS/ART10.LUT'))), data);
}

// Replace only the SD command exchange. The guest still mounts, scans,
// opens and reads. Store guest writes on the in-memory card.
export function attachSdxc(e, card) {
  e.sdCmd = c => {
    if (e.r16(c + 14) !== 3) return 0;
    const arg = e.r32(c + 40), count = e.r32(c + 64), size = e.r32(c + 68);
    const result = card.exec(e.r32(c + 36), arg, count, size);
    assert.equal(result.status, 0, JSON.stringify(card.log.slice(-3)));
    result.resp.forEach((v, i) => e.w32(c + 44 + 4 * i, v));
    const address = (e.r32(c + 60) & 0x3fffffff) | 0x40000000;
    if (result.data) {
      assert.equal(result.data.length, count * size);
      e.wr(address, result.data);
    }
    if (result.write) {
      assert.equal(size, 512);
      for (let i = 0; i < count; i++) card.writeSector(arg + i, e.rd(address + i * size, size));
    }
    return result.status;
  };
}
