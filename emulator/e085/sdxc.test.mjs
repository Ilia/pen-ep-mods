import assert from 'node:assert/strict';
import test from 'node:test';
import { openVolume } from '../../third_party/om-emu/emu/refs/volume.mjs';
import { createHash } from 'node:crypto';
import { attachSdxc, populatedCard, trialLooks, verifyCard } from './sdxc.mjs';

test('E085: returned ART10 file belongs to the ten-file trial', () => {
  const files = trialLooks();
  assert.equal(files.size, 10);
  assert.equal(createHash('sha256').update(files.get('LOOKS/ART10.LUT')).digest('hex'),
    '45b6164e86ceb5297dd096bd4f995c17800be70e546cfc121a4c2ed568707ea1');
});

test('E085: SDXC fixture checks both boot regions, cluster ownership and file bytes', () => {
  const data = Buffer.alloc(722, 0x2a);
  const card = populatedCard(data);
  assert.deepEqual([card.kind, card.sectors], ['SDXC', 249704448]);
  verifyCard(card, data);
  const volume = openVolume(card.read.bind(card));
  assert.equal(volume.percentInUse, 255);
  assert.deepEqual([volume.start, volume.partitionOffset, volume.heapOffset], [32768, 32768, 32768]);
  assert.equal(volume.upName('art10.lut'), 'ART10.LUT');
  const folder = volume.list(volume.find('DCIM/264OLYMP'));
  assert.deepEqual([folder[0].name, folder.at(-1).name], ['P1020883.JPG', 'P1020948.ORF']);
  assert.ok(folder.every(entry => entry.size === 1024));
  for (const sector of [32780, 65536, volume.sectorOf(volume.find('LOOKS/ART10.LUT').cluster)]) {
    const saved = card.data.get(sector);
    card.data.set(sector, new Uint8Array(512));
    assert.throws(() => verifyCard(card, data));
    card.data.set(sector, saved);
  }
});

test('E085: SDXC command bridge transfers whole blocks in both directions', () => {
  const ram = Buffer.alloc(2048, 0xff);
  const e = {
    r16: a => ram.readUInt16LE(a), r32: a => ram.readUInt32LE(a),
    w32: (a, v) => ram.writeUInt32LE(v, a),
    wr: (a, data) => ram.set(data, a - 0x40000000),
    rd: (a, n) => ram.subarray(a - 0x40000000, a - 0x40000000 + n),
  };
  const card = populatedCard(Buffer.alloc(722));
  card.state = 'tran';
  attachSdxc(e, card);
  assert.equal(e.sdCmd(0), 0);
  assert.deepEqual(card.log, []);
  ram.writeUInt16LE(3, 14);
  ram.writeUInt32LE(25, 36);
  ram.writeUInt32LE(200000000, 40);
  ram.writeUInt32LE(0x80000200, 60);
  ram.writeUInt32LE(2, 64);
  ram.writeUInt32LE(512, 68);
  ram.fill(3, 512, 1024);
  ram.fill(7, 1024, 1536);
  const sent = Buffer.from(ram.subarray(512, 1536));
  assert.equal(e.sdCmd(0), 0);
  assert.deepEqual(Buffer.from(card.read(200000000, 2)), sent);
  assert.deepEqual([44, 48, 52, 56].map(e.r32), [0x900, 0, 0, 0]);
  ram.fill(0, 512, 1536);
  ram.writeUInt32LE(18, 36);
  assert.equal(e.sdCmd(0), 0);
  assert.deepEqual(ram.subarray(512, 1536), sent);
  ram.writeUInt32LE(256, 68);
  assert.throws(() => e.sdCmd(0), /512|1024/);
  ram.writeUInt32LE(25, 36);
  assert.throws(() => e.sdCmd(0), /512/);
  card.remove();
  assert.throws(() => e.sdCmd(0), /5125/);
});
